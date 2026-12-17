# Engine implementation plan

## Scope

Aramo Agent is deferred. Preserve the analysis-and-interest product, Django, React,
PostgreSQL, scoring, localization, PDF and the existing Python scanners.

Current baseline (52fc121): PostgreSQL queue of at most 20 pending/running audits,
one worker enforced by advisory lock, sequential category RPC to an isolated
Python HTTPServer, subprocess wall-clock deadline per category. No recurring
customer monitoring or tenant data model exists.

## Delivery sequence

- [x] Isolated Rust scheduler foundation and synthetic asyncio comparison.
- [x] Controlled network fixture suite (TLS trust/SNI/expiry, SSRF, rebinding logic,
      malformed responses, header/body caps) and concurrent Python httpx baseline.
- [x] Rust HTTP/TLS transport with adversarial tests (24 tests; IPv6-only targets
      unsupported; real authoritative-zone rebinding test still pending).
- [ ] Actual Python scanner baseline and semantic equivalence of findings.
- [ ] Versioned result contract and reversible opt-in worker integration.
- [ ] Verified targets, tenant authorization and recurrent scheduling.
- [ ] Incident lifecycle, availability with coverage and bounded retention.
- [ ] Scale only after measured workload justifies it.

Keep the existing scanner isolated from PostgreSQL. Do not remove the worker lock
until leased/idempotent job ownership is implemented and tested. Bound resources
both globally and per customer/destination. Distinguish probe infrastructure errors
from target outages; do not convert monitoring checks into anonymous audit records.

Suggested migration decision gate: equivalent semantics and protections plus at
least 30% resource reduction at equal load OR 2x capacity at equal resource limits.
These are proposed thresholds, not performance promises. Compare concurrent Python
as well as the current implementation to avoid attributing concurrency gains to Rust.

Measured so far (2026-12-17, `engine/benchmarks/http-results.json`): transport-only
loopback comparison, 128 requests at concurrency 1/4/16. At concurrency 16 Rust
reqwest finished in ~118 ms vs ~737 ms for concurrent Python httpx; whole-process
CPU ~0.15 s vs ~2.76 s and peak RSS ~11 MiB vs ~105 MiB. The resource gate is
exceeded at transport level, but the semantic-equivalence gate is unmet (the engine
has no findings/scoring), so the decision is: keep the Python scanner in production;
Engine stays experimental and unintegrated. Single developer-host run; repeat under
controlled conditions before any migration decision.

Docker is the initial development/build path. A systemd deployment must separately
preserve user/resource/network isolation. Agent work is explicitly excluded.
