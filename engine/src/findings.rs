//! Version-one finding wire contract and Python-compatible weighted scoring.
use serde::{Deserialize, Serialize};

#[derive(Debug, Clone, Copy, PartialEq, Eq, Serialize, Deserialize)]
pub enum Status {
    #[serde(rename = "Correcto")]
    Ok,
    #[serde(rename = "Recomendación")]
    Tip,
    #[serde(rename = "Advertencia")]
    Warn,
    #[serde(rename = "Error")]
    Error,
    #[serde(rename = "No verificable")]
    Unknown,
    #[serde(rename = "No aplicable")]
    NotApplicable,
}

#[derive(Debug, Clone, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Finding {
    pub id: String,
    pub name: String,
    pub category: String,
    pub status: Status,
    pub severity: String,
    pub evidence: String,
    pub explanation: String,
    pub consequences: String,
    pub recommendation: String,
    pub docs: Vec<String>,
    pub weight: u32,
}

#[derive(Debug, PartialEq, Eq, Serialize, Deserialize)]
#[serde(deny_unknown_fields)]
pub struct Score {
    pub value: Option<u32>,
    pub coverage: u32,
    pub assessed: usize,
    pub total: usize,
    pub version: String,
}

/// Match Python round (ties to even), using integer arithmetic.
fn rounded(numerator: u64, denominator: u64) -> u32 {
    let q = numerator / denominator;
    let r = numerator % denominator;
    (q + u64::from(r * 2 > denominator || (r * 2 == denominator && q % 2 == 1))) as u32
}

pub fn score(findings: &[Finding]) -> Score {
    let mut assessed = 0;
    let mut weight = 0_u64;
    let mut total = 0_u64;
    let mut weighted = 0_u64;
    for finding in findings {
        let w = u64::from(finding.weight);
        if finding.status != Status::NotApplicable {
            total += w;
        }
        let factor = match finding.status {
            Status::Ok => 100,
            Status::Tip => 80,
            Status::Warn => 40,
            Status::Error => 0,
            Status::Unknown | Status::NotApplicable => continue,
        };
        assessed += 1;
        weight += w;
        weighted += w * factor;
    }
    Score {
        value: (weight != 0).then(|| rounded(weighted, weight)),
        coverage: if total == 0 {
            0
        } else {
            rounded(100 * weight, total)
        },
        assessed,
        total: findings.len(),
        version: "1.0".into(),
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn production_corpora_roundtrip_and_score_parity() {
        for corpus in [
            include_str!("../fixtures/python-http-findings-v1.json"),
            include_str!("../fixtures/python-categories-v1.json"),
        ] {
            let corpus: serde_json::Value = serde_json::from_str(corpus).unwrap();
            assert_eq!(corpus["schema_version"], 1);
            for (name, case) in corpus["cases"].as_object().unwrap() {
                let findings: Vec<Finding> =
                    serde_json::from_value(case["findings"].clone()).unwrap();
                assert_eq!(
                    serde_json::to_value(&findings).unwrap(),
                    case["findings"],
                    "{name}"
                );
                assert_eq!(
                    serde_json::to_value(score(&findings)).unwrap(),
                    case["score"],
                    "{name}"
                );
            }
        }
    }

    #[test]
    fn rounds_half_to_even() {
        assert_eq!(rounded(25, 2), 12);
        assert_eq!(rounded(27, 2), 14);
        assert_eq!(rounded(100, 3), 33);
    }

    #[test]
    fn empty_is_not_a_pass() {
        assert_eq!(score(&[]).value, None);
        assert_eq!(score(&[]).coverage, 0);
    }

    #[test]
    fn unknown_status_fails_closed() {
        assert!(serde_json::from_str::<Status>("\"success\"").is_err());
    }
}
