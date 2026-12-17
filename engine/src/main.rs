//! Synthetic scheduler benchmark, not an HTTP scanner.
use aramo_engine::{Outcome, run_batch};
use std::time::{Duration, Instant};
#[tokio::main(flavor = "current_thread")]
async fn main() {
    for concurrency in [1, 4, 16, 32] {
        let start = Instant::now();
        let results = run_batch(
            (0..128).collect(),
            concurrency,
            Duration::from_secs(1),
            |id| async move {
                tokio::time::sleep(Duration::from_millis(10)).await;
                Ok(id)
            },
        )
        .await
        .expect("valid benchmark configuration");
        assert!(
            results
                .iter()
                .all(|(_, r)| matches!(r, Outcome::Completed(_)))
        );
        println!(
            "{}",
            serde_json::json!({"schema_version":1,"benchmark":"synthetic_sleep_not_network","runtime":"rust_tokio","jobs":results.len(),"concurrency":concurrency,"elapsed_ms":start.elapsed().as_secs_f64()*1000.0})
        );
    }
}
