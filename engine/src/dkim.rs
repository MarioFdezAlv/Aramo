//! DKIM public-record syntax and key metadata only; never verifies or creates mail.
use crate::{
    dns_transport::Resolver,
    findings::{Finding, Status},
};
use base64::Engine;
use hickory_proto::rr::RecordType;
use rsa::{pkcs8::DecodePublicKey, traits::PublicKeyParts};
use std::collections::BTreeMap;

fn finding(key: &str, status: Status, evidence: String) -> Finding {
    let templates: serde_json::Value =
        serde_json::from_str(include_str!("dkim_metadata.json")).expect("static metadata");
    let mut value = templates[key].clone();
    value["status"] = serde_json::to_value(status).unwrap();
    value["evidence"] = evidence.into();
    serde_json::from_value(value).expect("static metadata")
}

fn key_metadata(record: &str) -> Result<Option<(bool, String)>, ()> {
    let mut tags = BTreeMap::new();
    for item in record.split(';').map(str::trim).filter(|s| !s.is_empty()) {
        let (key, value) = item.split_once('=').ok_or(())?;
        if tags.insert(key.trim(), value.trim()).is_some() {
            return Err(());
        }
    }
    if tags.get("v").copied().unwrap_or("DKIM1") != "DKIM1" {
        return Err(());
    }
    let encoded = tags.get("p").ok_or(())?;
    if encoded.is_empty() {
        return Ok(None);
    }
    let compact: String = encoded.chars().filter(|c| !c.is_whitespace()).collect();
    let raw = base64::engine::general_purpose::STANDARD
        .decode(compact)
        .map_err(|_| ())?;
    match tags.get("k").copied().unwrap_or("rsa") {
        "rsa" => {
            let key = rsa::RsaPublicKey::from_public_key_der(&raw).map_err(|_| ())?;
            let bits = key.n().bits();
            Ok(Some((bits < 2048, format!("RSA {bits} bits."))))
        }
        "ed25519" if raw.len() == 32 => Ok(Some((false, "Ed25519.".into()))),
        _ => Err(()),
    }
}

pub fn assess(selector: &str, records: &[String]) -> Finding {
    if selector.is_empty() {
        return finding(
            "no_selector",
            Status::Unknown,
            "No se ha proporcionado un selector.".into(),
        );
    }
    if records.is_empty() {
        return finding(
            "absent",
            Status::Warn,
            "No existe TXT para el selector indicado.".into(),
        );
    }
    let result = if records.len() == 1 {
        key_metadata(&records[0])
    } else {
        Err(())
    };
    match result {
        Ok(None) => finding("revoked", Status::Warn, "Clave revocada (p vacío).".into()),
        Ok(Some((legacy, description))) => finding(
            "valid",
            if legacy { Status::Tip } else { Status::Ok },
            format!("Selector {selector}; {description}"),
        ),
        Err(()) => finding(
            "invalid",
            Status::Error,
            "Clave o etiquetas DKIM inválidas.".into(),
        ),
    }
}

pub async fn scan(domain: &str, selector: &str, resolver: &mut Resolver) -> Finding {
    if selector.is_empty() {
        return assess(selector, &[]);
    }
    if selector.len() > 100
        || selector.split('.').any(|label| {
            label.is_empty()
                || label.len() > 63
                || !label
                    .bytes()
                    .all(|c| c.is_ascii_alphanumeric() || matches!(c, b'_' | b'-'))
        })
    {
        return finding(
            "unknown",
            Status::Unknown,
            "Selector DKIM no válido.".into(),
        );
    }
    match resolver
        .records(&format!("{selector}._domainkey.{domain}"), RecordType::TXT)
        .await
    {
        Ok(answer) => assess(selector, &answer.records),
        Err(_) => finding(
            "unknown",
            Status::Unknown,
            "La consulta DNS no pudo completarse; no equivale a registro ausente.".into(),
        ),
    }
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_golden_parity() {
        let corpus: serde_json::Value =
            serde_json::from_str(include_str!("../fixtures/python-categories-v1.json")).unwrap();
        for (case, selector, records) in [
            ("email_absent", "", vec![]),
            ("email_invalid", "s1", vec!["v=DKIM1; p=invalid!!!".into()]),
        ] {
            let expected = corpus["cases"][case]["findings"]
                .as_array()
                .unwrap()
                .iter()
                .find(|f| f["id"] == "email.dkim")
                .unwrap();
            assert_eq!(
                serde_json::to_value(assess(selector, &records)).unwrap(),
                *expected
            );
        }
    }
    #[tokio::test]
    async fn absent_or_invalid_selector_does_not_query() {
        let mut resolver = Resolver::new().unwrap();
        assert_eq!(
            scan("example.com", "", &mut resolver).await.status,
            Status::Unknown
        );
        assert_eq!(
            scan("example.com", "bad/selector", &mut resolver)
                .await
                .status,
            Status::Unknown
        );
    }
}
