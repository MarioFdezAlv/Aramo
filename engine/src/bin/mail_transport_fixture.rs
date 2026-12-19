//! Offline rule comparison adapter; no network I/O.
use std::io::{self, BufRead};
#[derive(serde::Deserialize)]
struct Input {
    sts: Vec<String>,
    rpt: Vec<String>,
    status: u16,
    body: String,
    error: Option<String>,
}
fn main() {
    for line in io::stdin().lock().lines() {
        let input: Input = serde_json::from_str(&line.expect("input")).expect("fixture");
        let policy = match input.error.as_deref() {
            Some(e) => Err(e),
            None => Ok((input.status, input.body.as_str())),
        };
        println!(
            "{}",
            serde_json::to_string(&aramo_engine::mail_transport::assess(
                &input.sts, &input.rpt, policy
            ))
            .unwrap()
        );
    }
}
