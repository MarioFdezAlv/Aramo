//! Offline differential-test adapter, not the production scan service.
use serde::Deserialize;
use std::{
    collections::BTreeMap,
    io::{self, BufRead},
};
#[derive(Deserialize)]
struct Input {
    headers: BTreeMap<String, String>,
    status: u16,
}
fn main() {
    for line in io::stdin().lock().lines() {
        let input: Input = serde_json::from_str(&line.expect("input")).expect("fixture");
        println!(
            "{}",
            serde_json::to_string(&aramo_engine::http_findings::assess_headers(
                &input.headers,
                input.status
            ))
            .unwrap()
        );
    }
}
