//! Native DNS findings, separate from permission to connect to returned addresses.
use crate::{
    dns_transport::{Error, Resolver},
    findings::{Finding, Status},
    transport,
};
use hickory_proto::rr::RecordType;
use std::net::IpAddr;

const DOC: &str = "https://www.rfc-editor.org/rfc/rfc1035";
type Records = Vec<(RecordType, Result<Vec<String>, String>)>;

#[derive(Clone, Copy)]
enum Dnssec {
    Authenticated,
    Unsigned,
    ServFail,
    ResolverFailure,
    Unavailable,
}

#[allow(clippy::too_many_arguments)]
fn finding(
    id: &str,
    name: &str,
    status: Status,
    severity: &str,
    evidence: String,
    explanation: &str,
    consequences: &str,
    recommendation: &str,
    doc: &str,
    weight: u32,
) -> Finding {
    Finding {
        id: id.into(),
        name: name.into(),
        category: "dns".into(),
        status,
        severity: severity.into(),
        evidence,
        explanation: explanation.into(),
        consequences: consequences.into(),
        recommendation: recommendation.into(),
        docs: vec![doc.into()],
        weight,
    }
}

fn evaluate(records: &Records, dnssec: Dnssec) -> Vec<Finding> {
    let mut findings = Vec::new();
    for (kind, result) in records {
        let kind = kind.to_string();
        let id = format!("dns.{}", kind.to_lowercase());
        let title = format!("Registros {kind}");
        findings.push(match result {
            Ok(values) => finding(
                &id,
                &title,
                if values.is_empty() {
                    Status::Tip
                } else {
                    Status::Ok
                },
                "informativa",
                if values.is_empty() {
                    "Sin registros en la respuesta.".into()
                } else {
                    values.join("\n")
                },
                &format!(
                    "Consulta pública de registros {kind}. Su ausencia puede ser intencionada."
                ),
                "La configuración afecta a la disponibilidad del servicio correspondiente.",
                "Revisa estos registros con tu proveedor DNS según los servicios que utilices.",
                DOC,
                1,
            ),
            Err(error) => finding(
                &id,
                &title,
                Status::Unknown,
                "informativa",
                error.clone(),
                "Consulta inconclusa.",
                "No se puede evaluar este registro.",
                "Vuelve a intentarlo o consulta al proveedor DNS.",
                DOC,
                1,
            ),
        });
    }
    let get = |kind| {
        records
            .iter()
            .find(|(k, _)| *k == kind)
            .and_then(|(_, v)| v.as_ref().ok())
    };
    if let (Some(a), Some(aaaa)) = (get(RecordType::A), get(RecordType::AAAA)) {
        let addresses: Vec<_> = a.iter().chain(aaaa).cloned().collect();
        let empty = addresses.is_empty();
        let evidence = if empty {
            "Sin A ni AAAA.".into()
        } else {
            addresses.join(", ")
        };
        findings.push(finding("dns.resolution", "Resolución del dominio", if empty { Status::Error } else { Status::Ok },
            if empty { "alta" } else { "informativa" }, evidence,
            "El dominio debe resolver para ofrecer una web; un dominio solo de correo puede no necesitarlo.",
            "Sin dirección no se puede conectar a la web del dominio.",
            "Configura A/AAAA si este dominio debe alojar una web.", DOC, 3));
        if addresses
            .iter()
            .any(|address| match address.parse::<IpAddr>() {
                Ok(IpAddr::V4(ip)) => !transport::public_v4(ip),
                Ok(IpAddr::V6(ip)) => !transport::public_v6(ip),
                Err(_) => true,
            })
        {
            findings.push(finding("dns.private", "Direcciones no públicas", Status::Warn, "media", addresses.join(", "),
                "La respuesta contiene una dirección no pública. No se conectará a ella.",
                "La web podría ser inaccesible desde Internet; puede tratarse de DNS dividido intencionado.",
                "Revisa el DNS público y separa los registros internos.", DOC, 3));
        }
    }
    if let Some(ns) = get(RecordType::NS).filter(|v| v.len() == 1) {
        findings.push(finding(
            "dns.redundancy",
            "Redundancia DNS",
            Status::Tip,
            "baja",
            ns.join("\n"),
            "Solo se ha observado un servidor NS.",
            "Un fallo del proveedor podría afectar a la resolución.",
            "Consulta la redundancia real de tu proveedor DNS.",
            DOC,
            1,
        ));
    }
    let (state, detail) = match dnssec {
        Dnssec::Authenticated => (Status::Ok, "AD=1: validación del resolver confirmada."),
        Dnssec::Unsigned => (Status::Tip, "AD=0: respuesta no autenticada por DNSSEC."),
        Dnssec::ServFail => (
            Status::Unknown,
            "SERVFAIL: podría ser DNSSEC inválido o un fallo del resolver.",
        ),
        Dnssec::ResolverFailure => (Status::Unknown, "El resolver no pudo determinar el estado."),
        Dnssec::Unavailable => (
            Status::Unknown,
            "No fue posible consultar el resolver validador por DoH.",
        ),
    };
    let unavailable = matches!(dnssec, Dnssec::Unavailable);
    findings.push(finding("dns.dnssec", "DNSSEC", state, "informativa", detail.into(),
        if unavailable { "Estado no determinado." } else { "Se consulta un resolver validador (Cloudflare) por HTTPS; no es una validación local de la cadena." },
        if unavailable { "No se puede afirmar si DNSSEC está activo o es válido." } else { "DNSSEC ayuda a detectar alteraciones de respuestas DNS; no cifra las consultas." },
        if unavailable { "Repite la comprobación y revisa DNSSEC con tu proveedor." } else { "Activa DNSSEC con tu proveedor y registra el DS correcto en el registrador." },
        "https://www.rfc-editor.org/rfc/rfc4033", 3));
    findings
}

/// Experimental category, fixed DoH resolver and one shared resolver budget.
/// Does not open connections to any of the addresses in DNS answers.
pub async fn scan(domain: &str) -> Vec<Finding> {
    let mut resolver = Resolver::new();
    let mut records = Vec::new();
    for kind in [
        RecordType::A,
        RecordType::AAAA,
        RecordType::MX,
        RecordType::NS,
        RecordType::TXT,
    ] {
        let answer = match resolver.as_mut() {
            Ok(resolver) => resolver.records(domain, kind).await.map(|a| a.records),
            Err(_) => Err(Error::Network),
        };
        records.push((
            kind,
            answer.map_err(|error| {
                match error {
                    Error::TooLarge => {
                        "Demasiados registros DNS para esta comprobación de bajo impacto."
                    }
                    Error::Timeout => "Tiempo máximo de comprobación agotado.",
                    Error::Budget => "Presupuesto de consultas agotado.",
                    _ => "La consulta DNS no pudo completarse; no equivale a registro ausente.",
                }
                .to_owned()
            }),
        ));
    }
    let dnssec = match resolver.as_mut() {
        Ok(resolver) => match resolver.records(domain, RecordType::A).await {
            Ok(answer) if answer.authenticated => Dnssec::Authenticated,
            Ok(_) => Dnssec::Unsigned,
            Err(Error::ServFail) => Dnssec::ServFail,
            Err(Error::Resolver) => Dnssec::ResolverFailure,
            Err(_) => Dnssec::Unavailable,
        },
        Err(_) => Dnssec::Unavailable,
    };
    evaluate(&records, dnssec)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_finding_parity_for_dns_corpus() {
        let corpus: serde_json::Value =
            serde_json::from_str(include_str!("../fixtures/python-categories-v1.json")).unwrap();
        for (name, addresses, state, failure) in [
            (
                "dns_authenticated",
                vec!["1.1.1.1"],
                Dnssec::Authenticated,
                false,
            ),
            ("dns_unsigned", vec!["1.1.1.1"], Dnssec::Unsigned, false),
            ("dns_servfail", vec![], Dnssec::ServFail, false),
            ("dns_private", vec!["127.0.0.1"], Dnssec::Unsigned, false),
            ("dns_network_unknown", vec![], Dnssec::Unavailable, true),
        ] {
            let records = [
                RecordType::A,
                RecordType::AAAA,
                RecordType::MX,
                RecordType::NS,
                RecordType::TXT,
            ]
            .into_iter()
            .map(|kind| {
                (
                    kind,
                    if failure {
                        Err(
                            "La consulta DNS no pudo completarse; no equivale a registro ausente."
                                .into(),
                        )
                    } else {
                        Ok(if kind == RecordType::A {
                            addresses.iter().map(|s| s.to_string()).collect()
                        } else {
                            vec![]
                        })
                    },
                )
            })
            .collect();
            let findings = evaluate(&records, state);
            assert_eq!(
                serde_json::to_value(&findings).unwrap(),
                corpus["cases"][name]["findings"],
                "{name}"
            );
            assert_eq!(
                serde_json::to_value(crate::findings::score(&findings)).unwrap(),
                corpus["cases"][name]["score"],
                "{name}"
            );
        }
    }
    #[test]
    fn partial_address_failure_does_not_claim_missing_resolution() {
        let records = vec![
            (RecordType::A, Ok(vec![])),
            (RecordType::AAAA, Err("fixture".into())),
            (RecordType::NS, Ok(vec!["ns.example.com.".into()])),
        ];
        let findings = evaluate(&records, Dnssec::Unavailable);
        assert!(!findings.iter().any(|f| f.id == "dns.resolution"));
        assert!(findings.iter().any(|f| f.id == "dns.redundancy"));
    }
}
