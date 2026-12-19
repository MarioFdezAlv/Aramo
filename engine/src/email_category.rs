//! Native email category (experimental): SPF, DMARC, DKIM, MX and transport.
//! Findings describe static DNS/configuration evidence; no mail is sent.
use crate::{
    dkim, dmarc,
    dns_transport::Resolver,
    findings::{Finding, Status},
    mail_transport, mx, spf,
};
use hickory_proto::rr::RecordType;

const SPF_DOC: &str = "https://www.rfc-editor.org/rfc/rfc7208";
const DNS_FAILURE: &str = "La consulta DNS no pudo completarse; no equivale a registro ausente.";

fn spf_template(key: &str, status: Status, evidence: String) -> Finding {
    let templates: serde_json::Value =
        serde_json::from_str(include_str!("spf_metadata.json")).expect("static metadata");
    let mut value = templates[key].clone();
    value["status"] = serde_json::to_value(status).unwrap();
    value["evidence"] = evidence.into();
    serde_json::from_value(value).expect("static metadata")
}

fn spf_extra(key: &str, status: Status, evidence: String, explanation: &str) -> Finding {
    let mut result = spf_template(key, status, evidence);
    result.explanation = explanation.into();
    result
}

fn spf_unknown(message: String) -> Finding {
    spf_template("unknown_spf", Status::Unknown, message)
}

/// Pure SPF findings from TXT answers and an analysis result (or its failure).
pub fn assess_spf(records: &[String], analysis: Result<spf::Analysis, spf::Error>) -> Vec<Finding> {
    // A DNS failure occurs before record absence can be claimed.
    let analysis = match analysis {
        Err(spf::Error::Dns(message)) => return vec![spf_unknown(message)],
        other => other,
    };
    let values: Vec<_> = records
        .iter()
        .filter(|record| record.to_lowercase().starts_with("v=spf1"))
        .collect();
    if values.is_empty() {
        return vec![spf_template(
            "absent_spf",
            Status::Warn,
            "Sin registro SPF.".into(),
        )];
    }
    if values.len() != 1 {
        let evidence = values
            .into_iter()
            .map(String::as_str)
            .collect::<Vec<_>>()
            .join("\n");
        return vec![spf_template("multiple_spf", Status::Error, evidence)];
    }
    match analysis {
        Ok(result) => {
            let spf::Analysis(record, count, warnings, unknown) = result;
            let explanation = if warnings.is_empty() {
                None
            } else {
                Some(warnings.join("; "))
            };
            let policy_status = if explanation.is_some() {
                Status::Warn
            } else {
                Status::Ok
            };
            let policy_explanation = explanation
                .as_deref()
                .unwrap_or("La política supera el análisis estático básico.");
            let mut findings = vec![spf_extra(
                "strict_spf",
                policy_status,
                record,
                policy_explanation,
            )];
            let evidence = format!(
                "{count} términos con consultas en el recorrido estático. {}",
                unknown.join(" ")
            );
            let lookups_status = if unknown.is_empty() {
                Status::Ok
            } else {
                Status::Unknown
            };
            findings.push(spf_template("strict_lookups", lookups_status, evidence));
            findings
        }
        Err(spf::Error::Invalid(message)) if message.contains("recorrido estático") => {
            vec![spf_extra(
                "error_spf",
                Status::Warn,
                message.clone(),
                "El recorrido estático detectó un riesgo; las consultas reales dependen de cada mensaje.",
            )]
        }
        Err(spf::Error::Invalid(message)) => {
            vec![spf_template("error_spf", Status::Error, message)]
        }
        Err(spf::Error::Dns(_)) => unreachable!("handled before record classification"),
        Err(spf::Error::NeedDns(_)) => {
            vec![spf_unknown("Presupuesto de consultas agotado.".into())]
        }
    }
}

async fn scan_spf(domain: &str, resolver: &mut Resolver) -> Vec<Finding> {
    let raw = match resolver.records(domain, RecordType::TXT).await {
        Ok(answer) => answer.records,
        Err(_) => return vec![spf_unknown(DNS_FAILURE.into())],
    };
    let is_single = {
        let values = raw
            .iter()
            .filter(|r| r.to_lowercase().starts_with("v=spf1"))
            .count();
        values == 1
    };
    if !is_single {
        return assess_spf(&raw, Err(spf::Error::Invalid(String::new())));
    }
    let mut cache = spf::Cache::new();
    cache.insert(domain.to_owned(), Ok(raw.clone()));
    let analysis = spf::analyze_live_with(domain, cache, resolver).await;
    assess_spf(&raw, analysis)
}

async fn scan_dns_checks(
    domain: &str,
    selector: &str,
    resolver: &mut Resolver,
    only: Option<&str>,
) -> Vec<Finding> {
    let mut findings = Vec::new();
    let wanted = |key: &str| only.is_none_or(|requested| requested == key);
    if wanted("spf") {
        findings.extend(scan_spf(domain, resolver).await);
    }
    if wanted("dmarc") {
        findings.push(dmarc::scan(domain, resolver).await);
    }
    if wanted("dkim") {
        findings.push(dkim::scan(domain, selector, resolver).await);
    }
    if wanted("mx") {
        findings.push(mx::scan(domain, resolver).await);
    }
    if wanted("transport") {
        findings.extend(mail_transport::scan(domain, resolver).await);
    }
    findings
}

fn local_failure(only: Option<&str>) -> Vec<Finding> {
    let key = only.unwrap_or("email");
    if only == Some("spf") {
        return vec![spf_unknown(DNS_FAILURE.into())];
    }
    let name = match key {
        "dmarc" => "DMARC",
        "dkim" => "DKIM",
        "mx" => "MX",
        "transport" => "TRANSPORT",
        _ => "Email",
    };
    vec![Finding {
        id: format!("email.{key}"), name: name.into(), category: "email".into(),
        status: Status::Unknown, severity: "informativa".into(),
        evidence: "No se pudo inicializar el cliente DNS acotado.".into(),
        explanation: "Comprobación inconclusa.".into(),
        consequences: "Una configuración incorrecta puede facilitar suplantaciones o afectar a la entrega del correo.".into(),
        recommendation: "Repite la consulta y revisa el estado del servicio.".into(),
        docs: vec![SPF_DOC.into()], weight: 3,
    }]
}

/// `only` is the existing RPC selector: spf/dmarc/dkim or None for email.
/// The full email category shares one DNS budget across its five checks.
pub async fn scan(domain: &str, selector: &str, only: Option<&str>) -> Vec<Finding> {
    let Ok(mut resolver) = Resolver::new() else {
        return local_failure(only);
    };
    scan_dns_checks(domain, selector, &mut resolver, only).await
}

#[cfg(test)]
mod tests {
    use super::*;

    fn corpus() -> serde_json::Value {
        serde_json::from_str(include_str!("../fixtures/python-categories-v1.json")).unwrap()
    }

    fn has_exact(case: &str, findings: Vec<Finding>) {
        let corpus = corpus();
        assert_eq!(
            serde_json::to_value(&findings).unwrap(),
            corpus["cases"][case]["findings"],
            "{case}"
        );
    }

    #[test]
    fn assembled_email_category_matches_python_goldens() {
        has_exact("email_absent", {
            let mut findings = assess_spf(&[], Err(spf::Error::Invalid(String::new())));
            findings.push(dmarc::assess(&[]));
            findings.push(dkim::assess("", &[]));
            findings.push(mx::assess(&[], true));
            findings.extend(mail_transport::assess(&[], &[], Err("unused")));
            findings
        });
        has_exact("email_strict", {
            let raw = vec!["v=spf1 -all".into()];
            let mut cache = spf::Cache::new();
            cache.insert("example.com".into(), Ok(raw.clone()));
            let mut findings = assess_spf(&raw, spf::analyze("example.com", &cache));
            findings.push(dmarc::assess(&["v=DMARC1; p=reject".into()]));
            findings.push(dkim::assess("", &[]));
            findings.push(mx::assess(&["0 .".into()], true));
            findings.extend(mail_transport::assess(&[], &[], Err("unused")));
            findings
        });
        has_exact("email_invalid", {
            let raw = vec!["v=spf1 +all".into(), "v=spf1 -all".into()];
            let mut findings = assess_spf(&raw, Err(spf::Error::Invalid(String::new())));
            findings.push(dmarc::assess(&["v=DMARC1; p=reject; pct=101".into()]));
            findings.push(dkim::assess("s1", &["v=DKIM1; p=invalid!!!".into()]));
            findings.push(mx::assess(&[], true));
            findings.extend(mail_transport::assess(&[], &[], Err("unused")));
            findings
        });
    }

    #[test]
    fn spf_outer_dns_failure_is_unknown_not_absent() {
        let findings = assess_spf(&[], Err(spf::Error::Dns(DNS_FAILURE.into())));
        assert_eq!(findings.len(), 1);
        assert_eq!(findings[0].status, Status::Unknown);
        assert_eq!(findings[0].evidence, DNS_FAILURE);
        assert_eq!(findings[0].severity, "informativa");
    }

    #[test]
    fn spf_static_limit_is_warning() {
        let records = vec!["v=spf1 include:d0.example.com -all".into()];
        let findings = assess_spf(
            &records,
            Err(spf::Error::Invalid(
                "El recorrido estático supera el límite de 10 términos con consultas DNS.".into(),
            )),
        );
        assert_eq!(findings[0].status, Status::Warn);
        assert!(findings[0].evidence.contains("límite de 10"));
    }
}
