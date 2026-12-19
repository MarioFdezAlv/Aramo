//! Offline SPF parser adapter; absent fixture owners are empty answers.
use aramo_engine::spf::{self, Error};
use std::{
    collections::BTreeMap,
    io::{self, BufRead},
};
fn main() {
    for line in io::stdin().lock().lines() {
        let records: BTreeMap<String, Vec<String>> =
            serde_json::from_str(&line.expect("input")).expect("fixture");
        let mut cache: spf::Cache = records.into_iter().map(|(k, v)| (k, Ok(v))).collect();
        loop {
            let value = match spf::analyze("example.com", &cache) {
                Ok(value) => serde_json::json!({"ok": value}),
                Err(Error::NeedDns(name)) => {
                    cache.insert(name, Ok(vec![]));
                    continue;
                }
                Err(Error::Invalid(message) | Error::Dns(message)) => {
                    serde_json::json!({"error":message})
                }
            };
            println!("{value}");
            break;
        }
    }
}
