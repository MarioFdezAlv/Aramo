//! Pure MTA-STS/TLS-RPT assessment; never sends reports or visits report URLs.
use crate::findings::{Finding, Status};
use std::{collections::BTreeMap, sync::LazyLock};

static STS_ID: LazyLock<regex::Regex> =
    LazyLock::new(|| regex::Regex::new(r"^[A-Za-z0-9]{1,32}$").unwrap());
static REPORT_URI: LazyLock<regex::Regex> =
    LazyLock::new(|| regex::Regex::new(r"^(mailto:[^\s@]+@[^\s@]+|https://[^\s]+)$").unwrap());

fn tags(record: &str) -> Result<BTreeMap<&str, &str>, &'static str> {
    let mut result = BTreeMap::new();
    for item in record.split(';').map(str::trim).filter(|s| !s.is_empty()) {
        let (key, value) = item.split_once('=').ok_or("Etiqueta sin valor.")?;
        if result.insert(key.trim(), value.trim()).is_some() {
            return Err("Etiqueta duplicada.");
        }
    }
    Ok(result)
}

fn finding(
    sts: bool,
    state: Status,
    evidence: String,
    explanation: &str,
    recommendation: &str,
) -> Finding {
    Finding {
        id: if sts { "email.mta-sts" } else { "email.tls-rpt" }.into(),
        name: if sts { "MTA-STS" } else { "TLS-RPT" }.into(),
        category: "email".into(), status: state, severity: "baja".into(), evidence,
        explanation: explanation.into(),
        consequences: "Una configuración incorrecta puede facilitar suplantaciones o afectar a la entrega del correo.".into(),
        recommendation: recommendation.into(),
        docs: vec![if sts { "https://www.rfc-editor.org/rfc/rfc8461" } else { "https://www.rfc-editor.org/rfc/rfc8460" }.into()],
        weight: 1,
    }
}

fn unknown(sts: bool, error: &str) -> Finding {
    finding(
        sts,
        Status::Unknown,
        error.into(),
        "No se pudo validar completamente la configuración.",
        "Revisa el registro y, en MTA-STS, el fichero de política HTTPS.",
    )
}

fn sts_state(
    data: &BTreeMap<&str, &str>,
    policy: Result<(u16, &str), &str>,
) -> Result<Status, String> {
    if data.get("v") != Some(&"STSv1") || !STS_ID.is_match(data.get("id").unwrap_or(&"")) {
        return Err("Versión o id no válido.".into());
    }
    let (status, policy) = policy.map_err(str::to_owned)?;
    let mut lines: BTreeMap<&str, Vec<&str>> = BTreeMap::new();
    for line in policy.lines() {
        if let Some((key, value)) = line.split_once(':') {
            lines.entry(key.trim()).or_default().push(value.trim());
        }
    }
    let first = |key| {
        lines
            .get(key)
            .and_then(|v| v.first())
            .copied()
            .unwrap_or("")
    };
    if status != 200
        || lines.get("version").map(Vec::as_slice) != Some(&["STSv1"])
        || !matches!(first("mode"), "none" | "testing" | "enforce")
        || first("max_age").is_empty()
        || !first("max_age").bytes().all(|c| c.is_ascii_digit())
    {
        return Err("Política HTTPS no válida.".into());
    }
    if first("mode") != "none" && !lines.contains_key("mx") {
        return Err("Política sin destinos MX.".into());
    }
    Ok(
        if lines.get("mode").map(Vec::as_slice) == Some(&["enforce"]) {
            Status::Ok
        } else {
            Status::Tip
        },
    )
}

/// Input body is supplied by the bounded caller; this function performs no I/O.
pub fn assess(sts: &[String], rpt: &[String], policy: Result<(u16, &str), &str>) -> Vec<Finding> {
    let mut findings = Vec::new();
    for (is_sts, records, prefix) in [(true, sts, "v=STSv1"), (false, rpt, "v=TLSRPTv1")] {
        let records: Vec<_> = records.iter().filter(|v| v.starts_with(prefix)).collect();
        if records.is_empty() {
            findings.push(finding(
                is_sts,
                Status::Tip,
                "Sin registro.".into(),
                "Protección adicional no publicada.",
                "Consulta si tu proveedor permite activar esta protección.",
            ));
            continue;
        }
        if records.len() != 1 {
            findings.push(unknown(is_sts, "Más de un registro."));
            continue;
        }
        let data = match tags(records[0]) {
            Ok(data) => data,
            Err(error) => {
                findings.push(unknown(is_sts, error));
                continue;
            }
        };
        let state = if is_sts {
            sts_state(&data, policy)
        } else if data.get("v") != Some(&"TLSRPTv1") || data.get("rua").is_none_or(|v| v.is_empty())
        {
            Err("Registro sin versión o destinatarios válidos.".into())
        } else if data["rua"]
            .split(',')
            .any(|uri| !REPORT_URI.is_match(uri.trim()))
        {
            Err("Destinatario de informes inválido.".into())
        } else {
            Ok(Status::Ok)
        };
        match state {
            Ok(state) => findings.push(finding(is_sts, state, records[0].clone(),
                if is_sts { "Política recuperada; revisión sintáctica básica, no se prueba SMTP ni coincidencia con todos los MX." }
                else { "Destinos de informes publicados; no se envían informes ni se visitan sus URLs." },
                "Verifica la recepción de informes y la política con tu proveedor.")),
            Err(error) => findings.push(unknown(is_sts, &error)),
        }
    }
    findings
}

/// Live lookup/fetch adapter; no connection to SMTP or report destinations.
/// Body evidence is never returned; incomplete or downgraded policies are unknown.
pub async fn scan(domain: &str, resolver: &mut crate::dns_transport::Resolver) -> Vec<Finding> {
    use hickory_proto::rr::RecordType;
    let lookup = async {
        let sts = resolver
            .records(&format!("_mta-sts.{domain}"), RecordType::TXT)
            .await?;
        let rpt = resolver
            .records(&format!("_smtp._tls.{domain}"), RecordType::TXT)
            .await?;
        Ok::<_, crate::dns_transport::Error>((sts.records, rpt.records))
    }
    .await;
    let (sts, rpt) = match lookup {
        Ok(records) => records,
        Err(_) => return vec![Finding {
            id: "email.transport".into(), name: "TRANSPORT".into(), category: "email".into(),
            status: Status::Unknown, severity: "informativa".into(),
            evidence: "La consulta DNS no pudo completarse; no equivale a registro ausente.".into(),
            explanation: "Comprobación inconclusa.".into(),
            consequences: "Una configuración incorrecta puede facilitar suplantaciones o afectar a la entrega del correo.".into(),
            recommendation: "Repite la consulta; un fallo de red no demuestra ausencia de configuración.".into(),
            docs: vec!["https://www.rfc-editor.org/rfc/rfc7208".into()], weight: 3,
        }],
    };
    let selected: Vec<_> = sts.iter().filter(|v| v.starts_with("v=STSv1")).collect();
    let fetch = selected.len() == 1
        && tags(selected[0]).is_ok_and(|data| {
            data.get("v") == Some(&"STSv1") && STS_ID.is_match(data.get("id").unwrap_or(&""))
        });
    if !fetch {
        return assess(&sts, &rpt, Err("Política no solicitada."));
    }
    let remaining = resolver.remaining();
    if remaining.is_zero() {
        return assess(&sts, &rpt, Err("Tiempo máximo de comprobación agotado."));
    }
    let page = crate::transport::check(
        &format!("https://mta-sts.{domain}/.well-known/mta-sts.txt"),
        remaining,
    )
    .await;
    match page {
        Ok(page) if page.truncated => assess(
            &sts,
            &rpt,
            Err("Política HTTPS incompleta: respuesta truncada."),
        ),
        Ok(page) if !page.final_url.starts_with("https://") => {
            assess(&sts, &rpt, Err("La política debe recuperarse por HTTPS."))
        }
        Ok(page) => {
            let text = String::from_utf8_lossy(page.body.bytes());
            assess(&sts, &rpt, Ok((page.status, &text)))
        }
        Err(error) => {
            let message = match error {
                crate::transport::Error::Timeout => "Tiempo máximo de comprobación agotado.",
                crate::transport::Error::Dns => {
                    "No se encontraron direcciones A/AAAA para el dominio."
                }
                crate::transport::Error::BlockedAddress => {
                    "Destino bloqueado: solo se permiten direcciones públicas."
                }
                crate::transport::Error::Headers => "Cabeceras demasiado grandes.",
                crate::transport::Error::Redirects => "Demasiadas redirecciones.",
                crate::transport::Error::InvalidTarget => "URL o redirección no permitida.",
                crate::transport::Error::Network => {
                    "Petición HTTP fallida o certificado no verificable."
                }
            };
            assess(&sts, &rpt, Err(message))
        }
    }
}
#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_absent_corpus_parity() {
        let corpus: serde_json::Value =
            serde_json::from_str(include_str!("../fixtures/python-categories-v1.json")).unwrap();
        let expected: Vec<_> = corpus["cases"]["email_absent"]["findings"]
            .as_array()
            .unwrap()
            .iter()
            .filter(|f| ["email.mta-sts", "email.tls-rpt"].contains(&f["id"].as_str().unwrap()))
            .cloned()
            .collect();
        assert_eq!(
            serde_json::to_value(assess(&[], &[], Err("unused"))).unwrap(),
            serde_json::json!(expected)
        );
    }
    #[test]
    fn failed_policy_is_unknown_not_disabled() {
        let findings = assess(&["v=STSv1; id=abc".into()], &[], Err("fixture"));
        assert_eq!(findings[0].status, Status::Unknown);
        assert_eq!(findings[0].evidence, "fixture");
    }
}
