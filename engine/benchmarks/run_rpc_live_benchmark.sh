#!/bin/sh
# Run equivalent, temporary Rust/Python scanner containers on loopback only.
# Optional environment: ROUNDS=3 DOMAIN=example.com OUTPUT=artifacts/report.json
# RUST_IMAGE/PYTHON_IMAGE/RUST_PORT/PYTHON_PORT may override the defaults.
set -eu
ROOT=$(CDPATH= cd -- "$(dirname -- "$0")/../.." && pwd)
cd "$ROOT"
ROUNDS=${ROUNDS:-3}
DOMAIN=${DOMAIN:-example.com}
OUTPUT=${OUTPUT:-artifacts/rpc-live-benchmark-$(date +%Y%m%d-%H%M%S).json}
RUST_IMAGE=${RUST_IMAGE:-aramo-scanner:latest}
PYTHON_IMAGE=${PYTHON_IMAGE:-aramo-scanner:python-fallback}
RUST_PORT=${RUST_PORT:-19101}
PYTHON_PORT=${PYTHON_PORT:-19102}
if [ -x .venv/bin/python ]; then PYTHON_BIN=.venv/bin/python; else PYTHON_BIN=python3; fi
suffix="$(date +%s)-$$"
net="aramo-bench-net-$suffix"
rust="aramo-bench-rust-$suffix"
python="aramo-bench-python-$suffix"
cleanup() {
  docker stop "$rust" "$python" >/dev/null 2>&1 || true
  docker network rm "$net" >/dev/null 2>&1 || true
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
docker image inspect "$RUST_IMAGE" "$PYTHON_IMAGE" >/dev/null
docker network create "$net" >/dev/null
token=$("$PYTHON_BIN" -c 'import secrets; print(secrets.token_hex(24))')
# Both images retain their real fail-closed entrypoint and drop to UID 10001.
# No host files, Docker socket, database network or non-loopback published port.
set -- --rm -d --network "$net" --cpus 1 --memory 256m --pids-limit 50 \
  --cap-drop ALL --cap-add NET_ADMIN --cap-add SETUID --cap-add SETGID --cap-add SETPCAP \
  --security-opt no-new-privileges:true \
  --sysctl net.ipv6.conf.all.disable_ipv6=1 --sysctl net.ipv6.conf.default.disable_ipv6=1 \
  -e SCANNER_TOKEN="$token"
docker run "$@" --name "$rust" -p "127.0.0.1:$RUST_PORT:9000" "$RUST_IMAGE" >/dev/null
docker run "$@" --name "$python" -p "127.0.0.1:$PYTHON_PORT:9000" "$PYTHON_IMAGE" >/dev/null
for port in "$RUST_PORT" "$PYTHON_PORT"; do
  ready=0
  attempt=0
  while [ "$attempt" -lt 60 ]; do
    code=$(curl -s -o /dev/null -w '%{http_code}' -X POST "http://127.0.0.1:$port/scan" || true)
    if [ "$code" = 403 ]; then ready=1; break; fi
    attempt=$((attempt + 1))
    sleep 0.25
  done
  if [ "$ready" != 1 ]; then echo "Benchmark container on $port did not start" >&2; exit 1; fi
done
ARAMO_BENCHMARK_TOKEN="$token" "$PYTHON_BIN" engine/benchmarks/rpc_live_benchmark.py \
  --rust-url "http://127.0.0.1:$RUST_PORT/scan" \
  --python-url "http://127.0.0.1:$PYTHON_PORT/scan" \
  --rust-container "$rust" --python-container "$python" \
  --domain "$DOMAIN" --rounds "$ROUNDS" --output "$OUTPUT"
