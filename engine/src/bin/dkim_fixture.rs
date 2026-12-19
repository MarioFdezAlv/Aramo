//! Offline public-record parser adapter.
use std::io::{self, BufRead};
fn main() {
    for line in io::stdin().lock().lines() {
        let (selector, records): (String, Vec<String>) =
            serde_json::from_str(&line.expect("input")).expect("fixture");
        println!(
            "{}",
            serde_json::to_string(&aramo_engine::dkim::assess(&selector, &records)).unwrap()
        );
    }
}
