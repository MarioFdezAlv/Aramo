//! Experimental bounded execution and public HTTP transport; no production integration.
pub mod dkim;
pub mod dmarc;
pub mod dns_category;
pub mod dns_transport;
pub mod email_category;
pub mod findings;
pub mod http_category;
pub mod http_findings;
pub mod mail_transport;
pub mod mx;
pub mod rpc;
pub mod spf;
pub mod tls_category;
pub mod transport;
use serde::Serialize;
use std::{future::Future, time::Duration};
use tokio::{task::JoinSet, time::timeout};

pub const MAX_BATCH: usize = 1024;
pub const MAX_CONCURRENCY: usize = 32;

#[derive(Debug, PartialEq, Eq, Serialize)]
#[serde(rename_all = "snake_case")]
pub enum Outcome<T> {
    Completed(T),
    TimedOut,
    Failed,
}

/// Timeout covers execution, not waiting for a concurrency slot.
/// Dropping this future aborts the JoinSet: no detached work survives the batch.
/// The operation must cooperate with cancellation (never block the executor).
pub async fn run_batch<T, F, Fut>(
    jobs: Vec<u64>,
    concurrency: usize,
    deadline: Duration,
    operation: F,
) -> Result<Vec<(u64, Outcome<T>)>, &'static str>
where
    T: Send + 'static,
    F: Fn(u64) -> Fut,
    Fut: Future<Output = Result<T, ()>> + Send + 'static,
{
    if jobs.len() > MAX_BATCH
        || !(1..=MAX_CONCURRENCY).contains(&concurrency)
        || deadline.is_zero()
        || deadline > Duration::from_secs(60)
    {
        return Err("invalid_limits");
    }
    let mut pending = jobs.into_iter();
    let mut tasks = JoinSet::new();
    let mut results = Vec::new();
    loop {
        while tasks.len() < concurrency {
            let Some(id) = pending.next() else { break };
            let future = operation(id);
            tasks.spawn(async move {
                let outcome = match timeout(deadline, future).await {
                    Ok(Ok(value)) => Outcome::Completed(value),
                    Ok(Err(())) => Outcome::Failed,
                    Err(_) => Outcome::TimedOut,
                };
                (id, outcome)
            });
        }
        match tasks.join_next().await {
            Some(Ok(result)) => results.push(result),
            // Fail the batch on an executor panic; never invent an available service.
            Some(Err(_)) => return Err("task_failed"),
            None => break,
        }
    }
    Ok(results)
}

#[cfg(test)]
mod tests {
    use super::*;
    use std::sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    };
    #[tokio::test]
    async fn bounds_tasks_and_preserves_every_result() {
        let active = Arc::new(AtomicUsize::new(0));
        let peak = Arc::new(AtomicUsize::new(0));
        let results = run_batch((0..40).collect(), 4, Duration::from_secs(1), |id| {
            let active = active.clone();
            let peak = peak.clone();
            async move {
                let n = active.fetch_add(1, Ordering::SeqCst) + 1;
                peak.fetch_max(n, Ordering::SeqCst);
                tokio::time::sleep(Duration::from_millis(2)).await;
                active.fetch_sub(1, Ordering::SeqCst);
                Ok(id)
            }
        })
        .await
        .unwrap();
        assert_eq!(results.len(), 40);
        assert!(peak.load(Ordering::SeqCst) <= 4);
        for (id, outcome) in results {
            assert_eq!(outcome, Outcome::Completed(id));
        }
    }
    #[tokio::test]
    async fn timeout_is_not_a_service_failure() {
        let result = run_batch(vec![1], 1, Duration::from_millis(1), |_| async {
            std::future::pending::<Result<(), ()>>().await
        })
        .await
        .unwrap();
        assert_eq!(result, vec![(1, Outcome::TimedOut)]);
    }
    #[tokio::test]
    async fn rejects_invalid_limits() {
        for limit in [0, 33] {
            assert!(
                run_batch(vec![1], limit, Duration::from_secs(1), |_| async { Ok(()) })
                    .await
                    .is_err()
            );
        }
        assert!(
            run_batch(
                vec![1; MAX_BATCH + 1],
                1,
                Duration::from_secs(1),
                |_| async { Ok(()) }
            )
            .await
            .is_err()
        );
        assert!(
            run_batch(vec![1], 1, Duration::ZERO, |_| async { Ok(()) })
                .await
                .is_err()
        );
    }
    #[tokio::test]
    async fn reports_operation_errors() {
        let result = run_batch(vec![1], 1, Duration::from_secs(1), |_| async {
            Err::<(), ()>(())
        })
        .await
        .unwrap();
        assert_eq!(result, vec![(1, Outcome::Failed)]);
    }
    #[tokio::test]
    async fn empty_batch_is_valid() {
        assert!(
            run_batch(Vec::new(), 1, Duration::from_secs(1), |_| async { Ok(()) })
                .await
                .unwrap()
                .is_empty()
        );
    }
    #[tokio::test]
    async fn cancellation_drops_inflight_work() {
        struct Guard(Arc<AtomicUsize>);
        impl Drop for Guard {
            fn drop(&mut self) {
                self.0.fetch_add(1, Ordering::SeqCst);
            }
        }
        let dropped = Arc::new(AtomicUsize::new(0));
        let result = timeout(
            Duration::from_millis(20),
            run_batch(vec![1, 2], 2, Duration::from_secs(1), |_| {
                let guard = Guard(dropped.clone());
                async move {
                    let _guard = guard;
                    std::future::pending::<Result<(), ()>>().await
                }
            }),
        )
        .await;
        assert!(result.is_err());
        tokio::task::yield_now().await;
        assert_eq!(dropped.load(Ordering::SeqCst), 2);
    }
}
