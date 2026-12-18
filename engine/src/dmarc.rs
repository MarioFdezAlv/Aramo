//! Native static DMARC assessment; no message alignment or organizational inheritance.
use crate::{
    dns_transport::Resolver,
    findings::{Finding, Status},
};
use hickory_proto::rr::RecordType;
use std::{collections::BTreeMap, sync::LazyLock};

static MAILTO: LazyLock<regex::Regex> =
    LazyLock::new(|| regex::Regex::new(r"^mailto:[^\s,@]+@[^\s,!]+(?:!\d+[kmgt]?)?$").unwrap());

fn finding(key: &str, status: Status, evidence: String) -> Finding {
    let templates: serde_json::Value =
        serde_json::from_str(include_str!("dmarc_metadata.json")).expect("static metadata");
    let mut value = templates[key].clone();
    value["status"] = serde_json::to_value(status).unwrap();
    value["evidence"] = evidence.into();
    serde_json::from_value(value).expect("static metadata")
}

fn validate(record: &str) -> Result<bool, &'static str> {
    let mut tags = BTreeMap::new();
    let mut order = Vec::new();
    for item in record.split(';').map(str::trim).filter(|s| !s.is_empty()) {
        let (key, value) = item.split_once('=').ok_or("Etiqueta sin valor.")?;
        let key = key.trim();
        if tags.insert(key, value.trim()).is_some() {
            return Err("Etiqueta duplicada.");
        }
        order.push(key);
    }
    let get = |key| tags.get(key).copied();
    if order.get(..2) != Some(&["v", "p"])
        || get("v") != Some("DMARC1")
        || !matches!(get("p"), Some("none" | "quarantine" | "reject"))
    {
        return Err("Versión, orden o política DMARC inválida.");
    }
    for key in ["adkim", "aspf"] {
        if !matches!(get(key).unwrap_or("r"), "r" | "s") {
            return Err("Alineación DMARC inválida.");
        }
    }
    if !matches!(
        get("sp").unwrap_or("none"),
        "none" | "quarantine" | "reject"
    ) {
        return Err("Política de subdominios inválida.");
    }
    let pct = get("pct").unwrap_or("100");
    let percent =
        pct.trim_start_matches('0')
            .parse::<u32>()
            .unwrap_or(if pct.bytes().all(|c| c == b'0') {
                0
            } else {
                u32::MAX
            });
    if pct.is_empty() || !pct.bytes().all(|c| c.is_ascii_digit()) || percent > 100 {
        return Err("Porcentaje DMARC inválido.");
    }
    for key in ["rua", "ruf"] {
        if let Some(value) = get(key)
            && value.split(',').any(|uri| !MAILTO.is_match(uri.trim()))
        {
            return Err("URI de informes DMARC inválida.");
        }
    }
    Ok(get("p") == Some("none") || percent < 100)
}

pub fn assess(values: &[String]) -> Finding {
    let values: Vec<_> = values
        .iter()
        .filter(|v| v.starts_with("v=DMARC1"))
        .collect();
    if values.is_empty() {
        return finding(
            "absent",
            Status::Unknown,
            "No hay DMARC en el nombre exacto consultado.".into(),
        );
    }
    let result = if values.len() != 1 {
        Err("Múltiples registros DMARC.")
    } else {
        validate(values[0])
    };
    match result {
        Ok(true) => finding("limited", Status::Tip, values[0].clone()),
        Ok(false) => finding("valid", Status::Ok, values[0].clone()),
        Err(error) => finding("invalid", Status::Error, error.into()),
    }
}

pub async fn scan(domain: &str, resolver: &mut Resolver) -> Finding {
    match resolver
        .records(&format!("_dmarc.{domain}"), RecordType::TXT)
        .await
    {
        Ok(answer) => assess(&answer.records),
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
    fn exact_corpus_parity() {
        let corpus: serde_json::Value =
            serde_json::from_str(include_str!("../fixtures/python-categories-v1.json")).unwrap();
        for (case, input) in [
            ("email_absent", vec![]),
            ("email_strict", vec!["v=DMARC1; p=reject".into()]),
            ("email_invalid", vec!["v=DMARC1; p=reject; pct=101".into()]),
        ] {
            let expected = corpus["cases"][case]["findings"]
                .as_array()
                .unwrap()
                .iter()
                .find(|f| f["id"] == "email.dmarc")
                .unwrap();
            assert_eq!(serde_json::to_value(assess(&input)).unwrap(), *expected);
        }
    }
}
