//! Offline differential adapter; no DNS or SMTP.
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let (records, resolved): (Vec<String>, bool) =
            serde_json::from_str(&line.expect("input")).expect("fixture");
        println!(
            "{}",
            serde_json::to_string(&aramo_engine::mx::assess(&records, resolved)).unwrap()
        );
    }
}
