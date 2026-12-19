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

## Offline semantic baseline

`PYTHONPATH=backend .venv/bin/python engine/benchmarks/python_findings.py`
executes the production HTTP scanner against six deterministic in-memory transport
fixtures: missing/hardened HTML headers, JSON, HTTP 403, HTTPS downgrade and network
failure. `engine/fixtures/python-http-findings-v1.json` freezes all finding fields
and weighted score/coverage. `tests/test_engine_baseline.py` compares the complete
output and prohibits socket/DNS access. Changes to this golden file require review
of semantic differences; do not regenerate it just to silence a failing test.

This is an offline HTTP semantics baseline, not a network benchmark or evidence
of Rust equivalence. DNS/email/TLS findings, actual scanner resource measurements
and a Rust implementation producing equivalent findings remain pending. Production
and its network restrictions are unchanged.

The companion `python_categories.py` corpus freezes 13 additional DNS/email/TLS
scenarios in `python-categories-v1.json`. DNS uses an in-memory DoH transport;
TLS uses scoped mocked certificate parsing, sockets and a fixed clock. These
fixtures lock finding semantics only, NOT cryptographic trust or real DNS behavior.
The Rust transport's independent certificate/network tests remain necessary.
Validation: Python 192 passed / 3 skipped; Rust 24 passed / 1 benchmark ignored.
These corpora are representative, not exhaustive; MTA-STS success and the full SPF
state space are not covered by the golden files. Existing scanner tests complement them.

## Native findings port checkpoint

Rust now owns a typed Finding/Status wire contract, weighted scoring and pure
HTTP header assessment rules. Presentation metadata is bundled as static JSON;
statuses and evidence are computed by Rust, not loaded from expected findings
and not delegated to Python. All 19 golden cases round-trip and reproduce scores.
HTTP header findings match all fields over 768 deterministic combinations, with
a discovered duplicate-HSTS precedence difference corrected before acceptance.
CI runs this differential comparison. Rust: 29 passed, 1 benchmark ignored;
strict clippy and rustfmt pass.

This is NOT complete migration. HTTP rules are not yet wired to live transport;
DNS/email/TLS finding generation remains Python-only. Scanner RPC, deployment,
end-to-end parity and actual whole-scanner resource gates remain unfinished.
The offline header_fixture executable is a test adapter, not an exposed service.

Native HTTP header rules are now connected to the bounded pinned transport through
`check_headers`. Controlled socket tests verify findings and exclusion of cookie /
arbitrary-header values; trusted local TLS still verifies hostname/SNI and produces
findings. Final HTTP destinations suppress header findings. The original observation
JSON stays unchanged (six fields). 31 Rust tests pass, strict clippy is clean.
This does not complete the HTTP category: availability and redirect findings, safe
error-to-finding mapping and live cross-runtime equivalence remain pending. Historical
transport benchmarks predate header evaluation and require fresh measurement.

Native `http_category::scan` now emits HTTPS availability, header assessment,
HTTP-to-HTTPS redirect and unknown-on-error findings under one 35-second budget.
Category tests match complete Python findings for HTML, JSON, HTTP 403, downgrade
and timeout. Golden transport fixtures were corrected to model actual `chain`
entries (`url` + `status` dictionaries), rather than a list of URL strings.
35 Rust tests pass; 192 Python tests pass (3 PostgreSQL-only tests skipped locally).

Still experimental: ASCII hostname input only, URL normalization across redirects
and detailed error classification need live differential coverage; Rust timeout
and DNS behavior are not yet equivalent to the full Python Network budget. No
claim of whole-category live parity or migration readiness is made. DNS, email,
TLS category porting, private RPC and deployment remain unfinished.

## Native DNS transport checkpoint

`dns_transport::Resolver` is an experimental DNS-over-HTTPS client to the fixed
TLS-verified Cloudflare 1.1.1.1 endpoint. It disables proxies and redirects and
bounds each query to 3 seconds, each resolver lifetime to 35 seconds, query count
to 60, wire response to 65535 bytes, matching records to 32 and TXT evidence to
4096 characters. The hickory-proto parser is locked with default features disabled.
Response question/ID/opcode/type/truncation are checked, CNAME traversal is bounded
and loops rejected. NXDOMAIN/empty answers are distinct from resolver failures;
AD is meaningful only on this authenticated transport, not independent DNSSEC validation.

Eight offline tests cover parsing, identity mismatch, truncation, CNAME loops,
TXT chunk joining, size/count limits and exhaustion without network access.
43 Rust tests pass, strict clippy is clean. No external domains were queried.

This resolver is NOT yet used by HTTP or the application. It deliberately differs
from Python's UDP resolver with TCP fallback: live behavior, outage/fallback policy
and complete DNS finding parity must be measured before choosing it for migration.
It returns DNS records only, never permission to connect to the returned addresses;
all-address public validation/pinning must remain in any connection consumer.

Native `dns_category::scan` now evaluates A/AAAA/MX/NS/TXT, resolution, nonpublic
addresses, NS redundancy and DNSSEC observations. Complete findings and score match
all five frozen DNS scenarios (authenticated, unsigned, SERVFAIL, private address,
network failure). Partial A/AAAA failure does not falsely report missing resolution.
SERVFAIL remains distinct from other resolver errors. Rust total: 45 passing tests.

This category uses the fixed DoH resolver and does not connect to returned addresses.
The conservative public-address classifier is shared with the Rust transport;
exhaustive parity with Python ipaddress classification is not established. DoH vs
Python UDP/TCP behavior, error wording and live resolver equivalence remain migration
gates. No application deployment or scanner substitution accompanies this checkpoint.

Native `dmarc::assess` now handles exact-owner TXT selection, absent/duplicate
records, tag order/duplicates, policy, alignment, subdomain policy, percentage and
report URI syntax. `dmarc::scan` uses the shared bounded resolver; no report email
is sent and no report URL is visited. Organizational-domain inheritance and actual
message alignment remain unknown, exactly as in the Python product scope.

261 ASCII-record differential cases match every finding field, including long
leading-zero percentages and malformed records; this check is now part of CI.
Rust total: 46 tests pass, strict clippy clean. Remaining parity caveat: this port
requires ASCII percentage digits while Python accepts some Unicode decimal digits;
these inputs are not covered by the equivalence claim. Live DNS error classification
also remains pending. SPF, DKIM, MX, MTA-STS/TLS-RPT and TLS category still need porting.

Native `mx::scan` now handles Null MX, absent MX and bounded resolution of at most
five destinations with the shared resolver budget. Mixed private/public or empty
address sets never produce a successful resolution finding. No SMTP connection is
made. `mx::assess` matches all finding fields on 28 offline differential cases,
including contradictory Null MX, missing records, failed resolution and more than
five destinations. This test is part of CI. Rust: 48 passing tests, clippy clean.

As with DNS, the conservative address policy and DoH behavior still need live
cross-runtime verification; this checkpoint is not a production migration. SPF,
DKIM, MTA-STS/TLS-RPT, TLS findings, private RPC and end-to-end gates remain pending.

Native pure MTA-STS/TLS-RPT assessment now matches complete Python findings across
203 controlled ASCII-policy cases (missing/duplicate records, tags, modes, HTTPS
status, missing MX, duplicate mode and fetch failures). This includes the existing
product's deliberately limited syntax checks, not SMTP enforcement or MX-policy
matching. Report addresses are never contacted. CI runs the differential corpus.
Rust total: 50 tests pass, strict clippy clean.

The rules are not yet connected to a live MTA-STS body fetch: that requires a
bounded, nonserialized body path through the existing pinned transport. Unicode
max_age digits and exotic line separators still need parity review. SPF, DKIM,
TLS category and private service integration remain pending; production unchanged.

`mail_transport::scan` now connects DNS records to the existing pinned HTTP client
and bounded policy body. The caller's resolver lifetime supplies the remaining
35-second deadline; malformed/absent STS records do not trigger a policy fetch.
Bodies are capped at 64 KiB, omitted from serialized observations and redacted in
Debug output. The cap test verifies the actual retained buffer, not only its count.
No report URL or SMTP destination is contacted. 50 Rust tests and strict clippy pass.

Intentional stricter behavior requiring migration review: truncated policy bodies
and a final HTTP downgrade yield unknown, whereas the old Python syntax check can
accept a valid-looking truncated prefix or downgraded response. Full live adapter
coverage and equivalent error semantics remain pending. Added body retention changes
resource usage: prior transport-only benchmark results remain historical, not current.

Native `dkim::assess/scan` now parses selector TXT records and reports absent,
revoked, malformed, RSA public-key metadata and Ed25519 public-record length states.
RSA DER parsing uses the established rsa crate; no custom cryptographic algorithm,
private-key operation, mail signing or verification is implemented. No selector
means unknown without DNS; invalid selectors are rejected before DNS. The shared
resolver budget applies. Public-only DER fixtures compare parser interoperability
with Python cryptography; ephemeral fixture private keys are never written to disk.

78 differential cases match every finding field. CI includes this adapter; 52 Rust
tests and strict clippy pass. Malformed DER/Base64 edge-case parity and full live DNS
behavior still require review. SPF and TLS category remain unported; private service
integration, workload measurements and production migration gates remain open.

Native SPF static traversal now validates terms even after all, detects include/
redirect cycles, respects ignored redirects when all exists, bounds DNS terms to
10, preserves macro/context unknowns and allows DNS underscores without weakening
HTTP validation. An on-demand shared-budget resolver adapter caches answers and
never evaluates a real sender/message. 112 ASCII/CIDR differential cases match
Python analysis tuples or errors; CI runs the comparison. 54 Rust tests pass.

Still pending: conversion of SPF analysis into complete findings and combined
email category. SPF IDNA, Unicode numeric prefixes, dotted IPv4 netmasks and exact
query-count behavior differ or lack parity coverage. The cache reduces repeated
lookups relative to Python; outage/rate-budget behavior must be assessed before
migration. TLS category, private RPC and all end-to-end gates remain unfinished.

## Email and TLS category checkpoint (2026-12-19)

Native `email_category::scan` composes SPF findings, DMARC, DKIM, MX and
MTA-STS/TLS-RPT in the existing RPC selector scope (`spf`/`dmarc`/`dkim` or full
email) under one shared DNS resolver budget. Complete findings match all four
offline email goldens, and live comparisons matched Python on example.com,
cloudflare.com, github.com and google.com (7/7 findings per domain) after aligning
MTA-STS missing-address errors.

Native `tls_category::scan` performs verified Rustls handshakes to validated public
IPv4 addresses, parses issuer/expiry with x509-parser, probes TLS 1.2 and 1.3,
and emits legacy-unknown findings. Local CA fixtures test chain, SNI, wrong name,
expiry and untrusted certificates. All four TLS goldens match; live comparisons
matched Python exactly for cloudflare.com, github.com, google.com and example.com,
including issuer formatting and connection failures. 62 Rust tests pass; strict
clippy is clean.

Progress, not completion: still no private RPC binary, service image wiring or
Django opt-in adapter; HTTP live error/redirect corner cases, DNS budget/outage
wording and timeout semantics need parity review; production remains untouched.
Historical benchmarks predate these additions and do not establish full-scanner
performance. No new measurement claim is made yet.
