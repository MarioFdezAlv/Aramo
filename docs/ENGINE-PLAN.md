# Engine implementation plan and status

## Scope

Aramo Agent remains deferred. The analysis-and-interest product, Django, React,
PostgreSQL, scoring, localization and PDF are preserved.

The scanner process has been migrated from the private Python HTTP service to a
native Rust binary (`aramo-scanner`) at the same private `/scan` contract. The
worker still owns the single PostgreSQL advisory lock and sends sequential category
requests. No recurring customer monitoring or tenant data model exists.

## Delivered

- [x] Bounded Rust async scheduler foundation and synthetic asyncio comparison.
- [x] Controlled network fixture suite (TLS trust/SNI/expiry, SSRF, rebinding logic,
      malformed responses, header/body caps) and concurrent Python httpx baseline.
- [x] Native HTTP/HTTPS transport and HTTP category findings (availability, redirect,
      headers, disclosure, unknown on error) with differential coverage.
- [x] Native DNS category findings over a bounded, authenticated DNS-over-HTTPS client.
- [x] Native email category: SPF, DMARC, DKIM, MX, MTA-STS and TLS-RPT findings.
- [x] Native TLS category: verified handshake, issuer/expiry, TLS 1.2/1.3 probes,
      legacy-unknown; local CA fixtures cover trust, hostname and expiry.
- [x] Typed Finding/Status v1 wire contract and scoring parity with Python.
- [x] Private authenticated `/scan` HTTP RPC compatible with the existing worker.
- [x] Docker scanner image builds the Rust binary, applies the fail-closed iptables
      firewall, drops to UID 10001 with zero capabilities, and preserves resource limits.
- [x] Local Compose scanner process replaced and verified from the real worker container.
- [ ] Recurring authorized-target monitoring, incident lifecycle and tenant isolation:
      explicitly out of scope for this single-scan migration.
- [x] RPC header bounds and HTTP-responsive healthcheck regression tests (2026-12-20).
- [ ] Independent full-scanner load/resource benchmark. Historical transport-only
      numbers below are not a migration performance promise.

## Verification (2026-12-19)

- Rust: 67 tests passed, 1 ignored manual benchmark; rustfmt and strict clippy clean.
- Python: 192 passed, 4 skipped locally (3 PostgreSQL-only + 1 opt-in live); with
  ephemeral PostgreSQL the optional live test still requires explicit configuration. Full CI previously green with native engine jobs.
- Differential corpora: complete finding equality for 19 frozen scenarios, 768 HTTP
  header combinations, 261 DMARC records, 28 MX scenarios, 203 MTA-STS/TLS-RPT cases,
  78 DKIM keys and 112 SPF traversals.
- Live comparisons matched Python for example.com, cloudflare.com, github.com and
  google.com across HTTP, email and TLS (TLS can differ on transient connection resets;
  DNS address order/sets can rotate between resolvers, as normal).
- Real worker container called all seven categories (dns, email, tls, http, spf, dmarc,
  dkim) through the native scanner; unauthorized request returned 403.
- Opt-in test `tests/test_engine_live_optional.py` ran an Audit through real worker
  execution and native RPC, scored it and generated a PDF.
- Scanner isolation rechecked: UID 10001, CapEff zero, no PostgreSQL/Django secrets,
  metadata IP unreachable. Python scanner fallback image was preserved under the local
  Docker tag `aramo-scanner:python-fallback` (environment-specific rollback; not in Git).

## Initial full-RPC sample (2026-12-20)

Reproducible with `engine/benchmarks/run_rpc_live_benchmark.sh`. The previous Python
fallback image and current Rust image each ran with their real fail-closed entrypoint,
1 CPU, 256 MiB, UID 10001 and no host mounts/database. Three interleaved rounds covered
all seven categories against example.com, one request at a time (21 pairs). All pairs
matched finding ID/status/severity/weight; evidence and resolver ordering were not used
for equality. Raw local output is ignored under `artifacts/`.

| Category | Rust mean s | Python mean s | Python/Rust ratio of means |
| --- | ---: | ---: | ---: |
| DNS | 0.1618 | 0.8449 | 5.222 |
| Email | 0.1570 | 0.7295 | 4.646 |
| TLS | 0.2989 | 0.8609 | 2.880 |
| HTTP | 0.1008 | 0.8354 | 8.288 |
| SPF | 0.0722 | 0.6433 | 8.910 |
| DMARC | 0.0884 | 0.6256 | 7.077 |
| DKIM, no selector | 0.0022 | 0.6102 | 277.364 |
| **All matched pairs** | **0.1259** | **0.7357** | **5.844** |

Whole-container cgroup CPU delta after warmup was 0.2804 s Rust vs 13.7165 s Python;
memory.peak since container start (including entrypoint/warmup/children) was 9,872 KiB
vs 72,488 KiB. Throttled-period deltas were 0 vs 1. These are observations from this
small sample, not statistically significant or general capacity claims. Public network
conditions were uncontrolled; Python uses its original resolver/sequential HTTPServer
and spawns a process per category (including no-selector DKIM), while Rust uses DoH.
Only concurrency one and example.com were measured. A separate one-round runner smoke
test also matched 7/7 pairs and gave a 5.731 aggregate ratio; this is a consistency
check, not statistical proof. Do not use the DKIM ratio as a headline: near-zero Rust work magnifies ratios. Historical transport-only numbers below
remain separate and are not evidence for this full-RPC result.

## Known conservative differences and limits

- DNS uses authenticated DoH to 1.1.1.1 rather than Python's UDP/TCP resolver. Answer
  sets/order can vary per resolver (normal DNS rotation). Timeout/budget wording and
  exact mixed-error classification are conservative and may differ on outages.
- Public-address filtering is conservative and IPv4-egress only, matching the existing
  container firewall. IPv6-only targets are unsupported; all A/AAAA answers are checked.
- MTA-STS truncated or downgraded policy bodies yield unknown, stricter than the old
  syntax check's prefix acceptance. No SMTP connection or report URL is contacted.
- Unicode IDNA edge cases and some DNS error budget wording are not exhaustively
  covered. The existing product limitations in `docs/CHECKS.md` still apply.
- Benchmarks below are historical transport-only loopback measurements from 2026-12-17,
  made before header assessment, DNS/email/TLS categories and the RPC service existed.
  At concurrency 16 Rust reqwest took ~118 ms vs ~737 ms concurrent Python httpx; CPU
  ~0.15 s vs ~2.76 s, RSS ~11 MiB vs ~105 MiB. They are not full-scanner claims.

## Isolation and deployment

Keep the scanner isolated from PostgreSQL; no DB credentials or public port. The
worker advisory lock remains. Bound resources globally and per target. Distinguish
probe infrastructure errors from target findings; do not convert monitoring checks
into anonymous audit records. Docker Compose is the initial deployment; a systemd
deployment must separately preserve user/resource/network isolation. Agent work is
explicitly excluded.

Offline semantic corpora live in `engine/fixtures/`; regeneration scripts are in
`engine/benchmarks/` and CI runs the differential adapters. Do not regenerate a golden
file to hide a semantic difference—review it first.
