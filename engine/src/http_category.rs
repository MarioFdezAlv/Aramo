//! Native HTTP category. Experimental; not wired into the production RPC service.
use crate::{
    findings::{Finding, Status},
    transport::{self, Error, Observation},
};
use std::time::{Duration, Instant};

fn finding(key: &str, status: Status, evidence: String) -> Finding {
    let templates: serde_json::Value =
        serde_json::from_str(include_str!("http_category_metadata.json")).expect("static metadata");
    let mut value = templates[key].clone();
    value["status"] = serde_json::to_value(status).unwrap();
    value["evidence"] = evidence.into();
    serde_json::from_value(value).expect("static metadata")
}

fn safe_error(error: Error) -> String {
    match error {
        Error::Timeout => "Tiempo máximo de comprobación agotado.",
        Error::BlockedAddress => "Destino bloqueado: solo se permiten direcciones públicas.",
        Error::Headers => "Cabeceras demasiado grandes.",
        Error::Redirects => "Demasiadas redirecciones.",
        Error::Dns => "No se encontraron direcciones A/AAAA para el dominio.",
        Error::InvalidTarget => "URL o redirección no permitida.",
        Error::Network => "Petición HTTP fallida o certificado no verificable.",
    }
    .into()
}

// Render Python-style string repr for legacy evidence compatibility.
fn repr(value: &str) -> String {
    let quote = if value.contains('\'') && !value.contains('"') {
        '"'
    } else {
        '\''
    };
    let mut result = String::new();
    result.push(quote);
    for c in value.chars() {
        match c {
            '\\' => result.push_str("\\\\"),
            '\n' => result.push_str("\\n"),
            '\r' => result.push_str("\\r"),
            '\t' => result.push_str("\\t"),
            c if c == quote => {
                result.push('\\');
                result.push(c);
            }
            c => result.push(c),
        }
    }
    result.push(quote);
    result
}

fn assemble(https: Result<Observation, Error>, http: Result<Observation, Error>) -> Vec<Finding> {
    let mut findings = Vec::new();
    match https {
        Ok(result) => {
            let secure = result.final_url.starts_with("https://");
            let status = if secure && result.status < 400 {
                Status::Ok
            } else {
                Status::Warn
            };
            findings.push(finding(
                "available_http.https",
                status,
                format!("HTTP {}; destino: {}", result.status, result.final_url),
            ));
            if secure {
                findings.extend(result.header_findings);
            }
        }
        Err(error) => findings.push(finding(
            "unavailable_http.https",
            Status::Unknown,
            safe_error(error),
        )),
    }
    match http {
        Ok(result) => {
            let status = if result.chain.len() > 1 && result.final_url.starts_with("https://") {
                Status::Ok
            } else {
                Status::Tip
            };
            let chain = result
                .chain
                .iter()
                .map(|(url, status)| format!("{{'url': {}, 'status': {status}}}", repr(url)))
                .collect::<Vec<_>>()
                .join(", ");
            findings.push(finding(
                "available_http.redirect",
                status,
                format!("[{chain}]"),
            ));
        }
        Err(error) => findings.push(finding(
            "unavailable_http.redirect",
            Status::Unknown,
            safe_error(error),
        )),
    }
    findings
}

/// Two sequential probes under one shared 35s budget; no Python subprocess.
/// The caller must authorize domain ownership separately.
pub async fn scan(domain: &str) -> Vec<Finding> {
    // Category input is a hostname, not a URL or a path. IDNA normalization
    // belongs to the validated caller; reject everything outside ASCII labels here.
    if !domain
        .bytes()
        .all(|c| c.is_ascii_alphanumeric() || c == b'.' || c == b'-')
    {
        return assemble(Err(Error::InvalidTarget), Err(Error::InvalidTarget));
    }
    let start = Instant::now();
    let budget = Duration::from_secs(35);
    let https = transport::check(&format!("https://{domain}"), budget).await;
    let remaining = budget.saturating_sub(start.elapsed());
    let http = if remaining.is_zero() {
        Err(Error::Timeout)
    } else {
        transport::check(&format!("http://{domain}"), remaining).await
    };
    assemble(https, http)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn unavailable_matches_production() {
        let corpus: serde_json::Value =
            serde_json::from_str(include_str!("../fixtures/python-http-findings-v1.json")).unwrap();
        assert_eq!(
            serde_json::to_value(assemble(Err(Error::Timeout), Err(Error::Timeout))).unwrap(),
            corpus["cases"]["network_unknown"]["findings"]
        );
    }
    #[test]
    fn successful_and_downgraded_category_match_python() {
        let corpus: serde_json::Value =
            serde_json::from_str(include_str!("../fixtures/python-http-findings-v1.json")).unwrap();
        for (name, code, mime, downgrade) in [
            ("html_missing", 200, "text/html", false),
            ("json", 200, "application/json", false),
            ("forbidden", 403, "text/html", false),
            ("downgrade", 200, "", true),
        ] {
            let destination = if downgrade {
                "http://example.com"
            } else {
                "https://example.com"
            };
            let mut headers = std::collections::BTreeMap::new();
            headers.insert("content-type".into(), mime.into());
            if code == 403 {
                headers.insert("server".into(), "fixture".into());
            }
            let observation = |initial: &str| Observation {
                schema_version: 1,
                status: code,
                elapsed_ms: 0,
                redirects: usize::from(initial != destination),
                body_bytes: 0,
                truncated: false,
                body: crate::transport::Body::default(),
                header_findings: crate::http_findings::assess_headers(&headers, code),
                final_url: destination.into(),
                chain: if initial == destination {
                    vec![(initial.into(), code)]
                } else {
                    vec![(initial.into(), 301), (destination.into(), code)]
                },
            };
            let actual = assemble(
                Ok(observation("https://example.com")),
                Ok(observation("http://example.com")),
            );
            assert_eq!(
                serde_json::to_value(actual).unwrap(),
                corpus["cases"][name]["findings"],
                "{name}"
            );
        }
    }

    #[test]
    fn legacy_repr_escapes_urls() {
        assert_eq!(
            repr("https://example.com/a'b"),
            "\"https://example.com/a'b\""
        );
        assert_eq!(repr("https://example.com/"), "'https://example.com/'");
    }
    #[tokio::test]
    async fn private_targets_never_become_successes() {
        let findings = scan("127.0.0.1").await;
        assert_eq!(findings.len(), 2);
        assert!(findings.iter().all(|f| f.status == Status::Unknown));
    }
}
