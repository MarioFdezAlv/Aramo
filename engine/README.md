# Aramo Engine — experimental foundation

Experimental native scanner library and manual probes; not yet connected to Django, PostgreSQL, or the active Compose stack. HTTP, DNS, email and TLS findings are implemented natively, with incomplete parity/migration gates.
The executable still runs a **synthetic scheduler benchmark**, never network checks.
The library exposes `transport::check` for public HTTP/HTTPS targets and
`transport::check_headers` for native header findings over the same bounded
transport. `http_category::scan`, `dns_category::scan`, `email_category::scan`
and `tls_category::scan` compose native findings under bounded DNS/TLS clients.
`email_probe` and `tls_probe` are manual diagnostics, not services. No production
RPC or deployment uses them. IDNA, DNS outage/budget behavior and some live HTTP
corner cases still need parity review.

TLS uses rustls with webpki-roots, pinned validated public IPv4 addresses, SNI and
hostname verification; x509-parser extracts issuer/expiry for findings. Local
rcgen CA fixtures test trust, wrong hostname, expiry and untrusted chains. No
SMTP connection, report delivery or mail signing is performed.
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
The slim compiler image does not include rustfmt/clippy. CI runs them in the
full `rust:1.93` image (`rustup component add rustfmt clippy`, then
`cargo fmt --check` and `cargo clippy --locked --all-targets -- -D warnings`).
Locally, a derived image with those components works the same way, e.g.:

```sh
docker run --name aramo-rust-tools-tmp rust:1.93 rustup component add rustfmt clippy
docker commit aramo-rust-tools-tmp aramo-rust-tools:1.93
docker rm aramo-rust-tools-tmp
```

## Interpretation

128 jobs, each waiting 10 ms, at concurrency 1/4/16/32. This demonstrates scheduling
and backpressure, **not HTTP performance, production capacity, CPU or RAM savings**.
Timer granularity differs across runtimes. Repeat on the same isolated machine,
record versions and resource limits, and exclude compilation from measurements.
Never justify a migration using this synthetic result alone.

## Next implementation gates

1. [x] Controlled HTTP/TLS/DNS fixtures: slow headers, oversized bodies/headers,
   malformed responses, redirects, rebinding logic, mixed public/private answers,
   certificate trust/SNI/expiry. (Real authoritative-zone rebinding still pending.)
2. [ ] Production Python scanner baseline against the same fixtures and semantic
   equivalence of findings. The concurrent httpx baseline exists, but the engine
   has no findings/scoring yet, so parity cannot be claimed.
3. [x] Rust validated transport: IP pinning, Host/SNI, certificate validation, no
   inherited proxies, explicit revalidated redirects, deadline and body limits.
4. [x] Reqwest/rustls added without logging cookie values, bodies, credentials or
   sensitive URL query strings.
5. [~] Transport-level comparison done (see measured results above); full-check
   comparison at equal concurrency/resources remains pending gate 2.
6. [ ] Versioned private job/result contract and opt-in Django adapter. Keep Python
   fallback and current scoring/localization/PDF. No public engine port or DB credentials.
7. [ ] Recurring monitoring requires a separate authorized-target/client model, quotas,
   leased jobs, incident confirmation, unknown states, retention and tenant tests.

No mass migration or replacement of the current service until these gates pass.

## Initial observation

See `benchmarks/initial-results.json` for the first single-run samples. At concurrency
32, both implementations took approximately 44–45 ms. At concurrency 1, asyncio
was faster in this synthetic run (~1328 ms vs ~1434 ms). These results demonstrate
no Rust advantage for this workload; they only validate scheduling/backpressure.

## Measured HTTP transport comparison (2026-12-17)

See `benchmarks/http-results.json` for runs, resources and methodology. Same
loopback fixture in both runtimes: 128 requests at concurrency 1/4/16, fresh
client per request, 10 ms server delay, 2-byte body. Whole-process CPU and peak
RSS measured with `engine/benchmarks/measure.py` (wait4/rusage).

- Concurrency 16: Rust ~118 ms vs Python httpx ~737 ms (~6.3x).
- Total CPU: ~0.15 s (Rust) vs ~2.76 s (Python). Peak RSS: ~11 MiB vs ~105 MiB.
- Caveats: transport only (no DNS/TLS/findings/scoring), single run on a developer
  host, Python baseline already concurrent. This exceeds the transport-level
  resource gate but does NOT establish semantic equivalence with the production
  scanner, so it does not justify integration by itself.

Reproduce (release build first, then run the ignored benchmark and the Python
baseline under the measurement wrapper):

```sh
docker run --rm --user "$(id -u):$(id -g)" -e CARGO_HOME=/work/target/cargo-home \
  -v "$PWD/engine:/work" -w /work rust:1.93-slim cargo test --locked --release
BIN=$(ls -t engine/target/release/deps/aramo_engine-* | grep -v '\.d$' | head -1)
python3 engine/benchmarks/measure.py rust_reqwest -- "$BIN" benchmark_real_http --ignored --nocapture --test-threads=1
python3 engine/benchmarks/measure.py python_httpx -- .venv/bin/python engine/benchmarks/python_http.py
```

## Experimental network transport

Reqwest with rustls, explicit validated DNS resolution and IP pinning, original
hostname for Host/SNI, no environment proxy, no automatic redirects, and a total
check deadline (including DNS). Maximum three redirects, 64 KiB inspected body,
32 KiB header-size validation after parsing. There is no decompression feature.
The header check is not a pre-parser memory bound: container memory limits remain
necessary, and adversarial parser/resource testing is still outstanding.

Only conservative public IPv4 connections are supported. Public AAAA answers
are accepted alongside public A answers, but every address is validated and
unsafe IPv6 answers reject the entire check. IPv6-only targets remain unsupported.
This prototype is NOT feature-parity with Python and must not replace it yet. Domain ownership authorization belongs to a future caller;
public address validation is not authorization.

Loopback fixtures exercise a private transport primitive only inside unit tests;
there is no environment/configuration switch to bypass public target validation.
24 unit tests pass (plus one ignored release-mode HTTP benchmark); `cargo fmt`
and strict clippy are clean. Coverage includes:

- HTTP pinning/Host, rejection when the actual connection address differs from
  the pinned one, oversized bodies and headers, chunked bodies without
  Content-Length, malformed status lines and invalid chunked encoding.
- Redirects toward metadata IPs, redirect loops, missing Location headers, and
  DNS-rebinding defenses: every hop re-resolves, re-validates all answers and
  pins the fresh address before connecting (injectable resolver/fetch in tests).
- TLS with controlled local certificates: trusted test root + preserved SNI,
  untrusted certificate rejection, wrong-hostname rejection, expired-certificate
  rejection. Test roots are scoped to test clients, never installed globally.
- Mixed public/private DNS answers (IPv4 and IPv6) and cancellation of stalled
  headers.

Remaining adversarial work: parser memory bounds under container limits (the
header check is post-parse, not a pre-parser bound), real-network DNS rebinding
against a controlled authoritative zone, and semantic parity with the Python
scanner's findings. No claim of complete SSRF parity is made.

Serialized transport observations still expose only status, elapsed time, redirect
count and bounded body size. Native header findings retain bounded evidence from an
explicit assessment-header allowlist; cookies and arbitrary headers are excluded.
The transport now computes header findings, so the historical transport-only
benchmark numbers above must not be presented as measurements of this revision.
TLS expiry, full category findings, retries and Django integration remain future work.
