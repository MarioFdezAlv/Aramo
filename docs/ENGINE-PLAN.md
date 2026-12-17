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
- [ ] Controlled network fixture suite and actual scanner baseline.
- [ ] Rust HTTP/TLS transport with SSRF parity and adversarial tests.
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

Docker is the initial development/build path. A systemd deployment must separately
preserve user/resource/network isolation. Agent work is explicitly excluded.
