//! Native MX assessment. DNS only: never opens SMTP connections.
use crate::{
    dns_transport::Resolver,
    findings::{Finding, Status},
    transport,
};
use hickory_proto::rr::RecordType;
use std::net::IpAddr;

fn finding(key: &str, status: Status, evidence: String) -> Finding {
    let templates: serde_json::Value =
        serde_json::from_str(include_str!("mx_metadata.json")).expect("static metadata");
    let mut value = templates[key].clone();
    value["status"] = serde_json::to_value(status).unwrap();
    value["evidence"] = evidence.into();
    serde_json::from_value(value).expect("static metadata")
}

pub fn assess(records: &[String], all_resolved: bool) -> Finding {
    if records
        .iter()
        .any(|r| r.split_whitespace().last() == Some("."))
    {
        let valid = records == ["0 ."];
        return finding(
            if valid { "null" } else { "invalid_null" },
            if valid {
                Status::NotApplicable
            } else {
                Status::Error
            },
            records.join("\n"),
        );
    }
    if records.is_empty() {
        return finding("absent", Status::Tip, "Sin MX explícito.".into());
    }
    finding(
        "normal",
        if all_resolved && records.len() <= 5 {
            Status::Ok
        } else {
            Status::Unknown
        },
        records.join("\n"),
    )
}

fn public_addresses(addresses: &[String]) -> bool {
    !addresses.is_empty()
        && addresses.iter().all(|value| match value.parse::<IpAddr>() {
            Ok(IpAddr::V4(ip)) => transport::public_v4(ip),
            Ok(IpAddr::V6(ip)) => transport::public_v6(ip),
            Err(_) => false,
        })
}

pub async fn scan(domain: &str, resolver: &mut Resolver) -> Finding {
    let records = match resolver.records(domain, RecordType::MX).await {
        Ok(answer) => answer.records,
        Err(_) => {
            return finding(
                "unknown",
                Status::Unknown,
                "La consulta DNS no pudo completarse; no equivale a registro ausente.".into(),
            );
        }
    };
    if records.is_empty()
        || records
            .iter()
            .any(|r| r.split_whitespace().last() == Some("."))
    {
        return assess(&records, true);
    }
    let mut all_resolved = true;
    for record in records.iter().take(5) {
        let Some(target) = record.split_whitespace().last() else {
            all_resolved = false;
            continue;
        };
        let target = target.trim_end_matches('.');
        let mut addresses = Vec::new();
        for kind in [RecordType::A, RecordType::AAAA] {
            match resolver.records(target, kind).await {
                Ok(answer) => addresses.extend(answer.records),
                Err(_) => all_resolved = false,
            }
        }
        if !public_addresses(&addresses) {
            all_resolved = false;
        }
    }
    assess(&records, all_resolved)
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
            ("email_strict", vec!["0 .".into()]),
        ] {
            let expected = corpus["cases"][case]["findings"]
                .as_array()
                .unwrap()
                .iter()
                .find(|f| f["id"] == "email.mx")
                .unwrap();
            assert_eq!(
                serde_json::to_value(assess(&input, true)).unwrap(),
                *expected
            );
        }
    }
    #[test]
    fn reject_all_mixed_or_missing_address_answers() {
        assert!(!public_addresses(&[]));
        assert!(!public_addresses(&["1.1.1.1".into(), "127.0.0.1".into()]));
        assert!(!public_addresses(&["::1".into()]));
        assert!(public_addresses(&["1.1.1.1".into()]));
        assert_eq!(
            assess(&vec!["10 mail.example.com.".into(); 6], true).status,
            Status::Unknown
        );
    }
}
