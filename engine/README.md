# Aramo Engine — experimental foundation

Experimental HTTP/HTTPS transport library; not a complete scanner. Not connected to Django, PostgreSQL, or the active Compose stack.
The executable still runs a **synthetic scheduler benchmark**, never network checks.
The library exposes `transport::check` for public HTTP/HTTPS targets.
No customer agent, monitoring subscriptions, notifications, or migrations are included.

## Implemented

- Tokio execution with at most 32 in-flight tasks and 1024 jobs per batch.
- Execution deadline capped at 60 seconds; queue waiting is not included.
- Completed, timed-out, and failed operations remain distinct.
- Structured synthetic benchmark output with schema version.
- Batch cancellation drops its JoinSet; pending tasks are aborted.
- Tests for concurrency, deadlines, invalid limits, errors, empty batches and cancellation.
- Comparable Python asyncio scheduler baseline (not the existing synchronous scanner).

Operations must cooperate with cancellation. Blocking parsers or CPU-heavy work must
not execute on the Tokio event loop. This foundation is not a replacement for the
existing scanner's process-enforced wall-clock deadline.

## Reproduce without installing Rust on the host

From the repository root:

```sh
docker run --rm --user "$(id -u):$(id -g)" \
  -e CARGO_HOME=/work/target/cargo-home \
  -v "$PWD/engine:/work" -w /work rust:1.93-slim \
  sh -c 'cargo test --locked && cargo run --locked --release'
python3 engine/benchmarks/python_scheduler.py
```

The first build needs registry access. Cargo.lock pins resolved dependencies.
Compilation happens in Docker; no application containers are recreated.
The slim compiler image does not include rustfmt/clippy. For a full development
toolchain, install those components and run cargo fmt --check and cargo clippy
--all-targets -- -D warnings as additional checks.

## Interpretation

128 jobs, each waiting 10 ms, at concurrency 1/4/16/32. This demonstrates scheduling
and backpressure, **not HTTP performance, production capacity, CPU or RAM savings**.
Timer granularity differs across runtimes. Repeat on the same isolated machine,
record versions and resource limits, and exclude compilation from measurements.
Never justify a migration using this synthetic result alone.

## Next implementation gates

1. Controlled HTTP/TLS/DNS fixtures, including slow headers, oversized bodies,
   malformed responses, redirects, rebinding and mixed public/private DNS answers.
2. Production Python baseline against those fixtures, with a test-only transport
   that cannot be enabled in the production scanner. No weakening public-IP rules.
3. Rust validated transport: IP pinning, Host/SNI, certificate validation, no inherited
   proxies, explicit redirects, deadline and body limits, preserved repeated headers.
4. Add Reqwest, TLS/DNS libraries and Tracing only as needed. Never log cookie values,
   response bodies, credentials or sensitive URL query strings.
5. Compare identical checks at equal concurrency/resources: throughput, queue delay,
   p50/p95/p99, CPU, peak RSS, errors, cancellation and semantic parity.
6. Versioned private job/result contract and opt-in Django adapter. Keep Python
   fallback and current scoring/localization/PDF. No public engine port or DB credentials.
7. Recurring monitoring requires a separate authorized-target/client model, quotas,
   leased jobs, incident confirmation, unknown states, retention and tenant tests.

No mass migration or replacement of the current service until these gates pass.

## Initial observation

See `benchmarks/initial-results.json` for the first single-run samples. At concurrency
32, both implementations took approximately 44–45 ms. At concurrency 1, asyncio
was faster in this synthetic run (~1328 ms vs ~1434 ms). These results demonstrate
no Rust advantage for this workload; network, resource and repeated-run measurements
remain outstanding. Six Rust unit tests passed. Formatting and clippy have not yet
been run because the slim toolchain does not ship those components.

## Experimental network transport

Reqwest with rustls, explicit validated DNS resolution and IP pinning, original
hostname for Host/SNI, no environment proxy, no automatic redirects, and a total
check deadline (including DNS). Maximum three redirects, 64 KiB inspected body,
32 KiB header-size validation after parsing. There is no decompression feature.
The header check is not a pre-parser memory bound: container memory limits remain
necessary, and adversarial parser/resource testing is still outstanding.

Only conservative public IPv4 targets are supported. Any IPv6 address in a DNS
answer currently rejects the entire check, including normal dual-stack domains.
This deliberately restrictive prototype is NOT feature-parity with Python and
must not replace it yet. Domain ownership authorization belongs to a future caller;
public address validation is not authorization.

Loopback fixtures exercise a private transport primitive only inside unit tests;
there is no environment/configuration switch to bypass public target validation.
Tests cover HTTP pinning/Host, oversized bodies, redirects toward metadata IPs,
unsafe URLs, mixed DNS answers and cancellation of stalled headers. Local TLS
certificate/SNI fixtures and full DNS-rebinding end-to-end coverage remain pending.
No claim of complete SSRF parity or performance improvement is made.

Responses expose status, elapsed time, redirect count and bounded body size, not
raw bodies, cookie values, URLs or headers. Header/cookie assessments, TLS expiry,
pattern matching, retries and integration with Django remain future work.
