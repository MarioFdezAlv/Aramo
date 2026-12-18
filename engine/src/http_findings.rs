//! Pure HTTP header rules; no I/O and no Python runtime dependency.
use crate::findings::{Finding, Status};
use std::collections::BTreeMap;

pub fn assess_headers(headers: &BTreeMap<String, String>, status: u16) -> Vec<Finding> {
    let h: BTreeMap<_, _> = headers
        .iter()
        .map(|(k, v)| (k.to_lowercase(), v.as_str()))
        .collect();
    let get = |key: &str| *h.get(key).unwrap_or(&"");
    let html = get("content-type").to_lowercase().contains("text/html");
    let mut directives = BTreeMap::new();
    for clause in get("content-security-policy").split(';') {
        let mut words = clause.split_whitespace();
        if let Some(key) = words.next() {
            directives
                .entry(key.to_lowercase())
                .or_insert_with(|| words.collect::<Vec<_>>());
        }
    }
    let script = directives
        .get("script-src")
        .or_else(|| directives.get("default-src"));
    let frame = directives.get("frame-ancestors");
    // Python re.search uses the first syntactically valid max-age, not any
    // positive occurrence. A later directive must not override max-age=0.
    let hsts = get("strict-transport-security")
        .split(';')
        .find_map(|clause| {
            let (key, value) = clause.split_once('=')?;
            let value = value.trim();
            (key.trim().eq_ignore_ascii_case("max-age")
                && !value.is_empty()
                && value.bytes().all(|c| c.is_ascii_digit()))
            .then(|| value.bytes().any(|c| c != b'0'))
        })
        .unwrap_or(false);
    let good = [
        hsts,
        script.is_some_and(|s| {
            !s.is_empty()
                && !s.iter().any(|v| {
                    ["'unsafe-inline'", "'unsafe-eval'", "*", "https:", "http:"].contains(v)
                })
        }),
        get("x-content-type-options").eq_ignore_ascii_case("nosniff"),
        ["DENY", "SAMEORIGIN"].contains(&get("x-frame-options").to_uppercase().as_str())
            || frame.is_some_and(|f| !f.is_empty() && !f.contains(&"*")),
        [
            "no-referrer",
            "same-origin",
            "strict-origin",
            "strict-origin-when-cross-origin",
        ]
        .contains(&get("referrer-policy").to_lowercase().as_str()),
        get("permissions-policy").contains('='),
    ];
    let applicable = [true, html, true, html, html, html];
    let metadata: Vec<serde_json::Value> =
        serde_json::from_str(include_str!("http_metadata.json")).expect("static metadata");
    metadata
        .into_iter()
        .enumerate()
        .map(|(i, mut data)| {
            let key = data["id"].as_str().unwrap().strip_prefix("http.").unwrap();
            let (state, evidence) = if i == 6 {
                let info = ["server", "x-powered-by"]
                    .iter()
                    .filter_map(|k| h.get(*k).map(|v| format!("{k}: {v}")))
                    .collect::<Vec<_>>()
                    .join("; ");
                if info.is_empty() {
                    (
                        Status::Ok,
                        "Sin cabeceras identificativas observadas.".into(),
                    )
                } else {
                    (Status::Tip, info)
                }
            } else {
                let mut evidence = h
                    .get(key)
                    .copied()
                    .unwrap_or("Cabecera no observada.")
                    .to_owned();
                if key == "x-frame-options"
                    && let Some(frame) = frame.filter(|f| !f.is_empty())
                {
                    evidence.push_str(&format!("; CSP frame-ancestors: {}", frame.join(" ")));
                }
                let state = if status >= 400 {
                    Status::Unknown
                } else if !applicable[i] {
                    Status::NotApplicable
                } else if good[i] {
                    Status::Ok
                } else {
                    Status::Tip
                };
                (state, evidence)
            };
            data["status"] = serde_json::to_value(state).unwrap();
            data["evidence"] = evidence.chars().take(2048).collect::<String>().into();
            serde_json::from_value(data).expect("static finding metadata")
        })
        .collect()
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_python_header_parity() {
        let corpus: serde_json::Value =
            serde_json::from_str(include_str!("../fixtures/python-http-findings-v1.json")).unwrap();
        for (name, status, pairs) in [
            ("html_missing", 200, vec![("content-type", "text/html")]),
            (
                "html_hardened",
                200,
                vec![
                    ("Content-Type", "text/html"),
                    ("Strict-Transport-Security", "max-age=31536000"),
                    (
                        "Content-Security-Policy",
                        "default-src 'self'; frame-ancestors 'none'",
                    ),
                    ("X-Content-Type-Options", "nosniff"),
                    ("Referrer-Policy", "no-referrer"),
                    ("Permissions-Policy", "camera=()"),
                ],
            ),
            ("json", 200, vec![("content-type", "application/json")]),
            (
                "forbidden",
                403,
                vec![("content-type", "text/html"), ("server", "fixture")],
            ),
        ] {
            let headers = pairs
                .into_iter()
                .map(|(k, v)| (k.into(), v.into()))
                .collect();
            let actual = serde_json::to_value(assess_headers(&headers, status)).unwrap();
            let expected: Vec<_> = corpus["cases"][name]["findings"]
                .as_array()
                .unwrap()
                .iter()
                .filter(|f| !["http.https", "http.redirect"].contains(&f["id"].as_str().unwrap()))
                .cloned()
                .collect();
            assert_eq!(actual, serde_json::json!(expected), "{name}");
        }
    }
}
