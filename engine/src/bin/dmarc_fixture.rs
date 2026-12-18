//! Offline DMARC differential adapter. No DNS queries.
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let values: Vec<String> = serde_json::from_str(&line.expect("input")).expect("fixture");
        println!(
            "{}",
            serde_json::to_string(&aramo_engine::dmarc::assess(&values)).unwrap()
        );
    }
}
