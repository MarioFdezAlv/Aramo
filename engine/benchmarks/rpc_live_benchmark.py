#!/usr/bin/env python3
"""Interleaved live RPC comparison; requires two explicitly supplied local containers.

This is not a controlled-network benchmark. Only pairs with equivalent finding
id/status/severity/weight projections contribute to paired latency statistics.
Container cgroup CPU and memory include the entrypoint and all child processes.
"""
import argparse
from statistics import mean, median
import json
import os
from pathlib import Path
import subprocess
import time

import httpx

CATEGORIES = ('dns', 'email', 'tls', 'http', 'spf', 'dmarc', 'dkim')


def projection(payload):
    """Compare security-relevant outcomes, not resolver order or explanatory wording."""
    if not isinstance(payload, list) or len(payload) > 100:
        raise ValueError('Invalid scanner response')
    result = []
    for item in payload:
        if not isinstance(item, dict):
            raise ValueError('Invalid finding')
        result.append(tuple(item.get(key) for key in ('id', 'status', 'severity', 'weight')))
    return sorted(result, key=repr)


def cgroup(container):
    def read(name):
        return subprocess.run(
            ['docker', 'exec', container, 'cat', '/sys/fs/cgroup/' + name],
            check=True, capture_output=True, text=True,
        ).stdout

    cpu = dict(line.split() for line in read('cpu.stat').splitlines())
    return {
        'cpu_usage_s': int(cpu['usage_usec']) / 1_000_000,
        'nr_throttled': int(cpu['nr_throttled']),
        'memory_peak_kib': round(int(read('memory.peak')) / 1024),
        'memory_current_kib': round(int(read('memory.current')) / 1024),
    }


def request(client, url, token, domain, category):
    started = time.perf_counter()
    try:
        response = client.post(
            url,
            headers={'Authorization': 'Bearer ' + token},
            json={'domain': domain, 'selector': '', 'category': category},
        )
        elapsed = time.perf_counter() - started
        if response.status_code != 200:
            return {'seconds': elapsed, 'status': response.status_code, 'error': 'http_status'}
        try:
            payload = response.json()
            projected = projection(payload)
        except (ValueError, TypeError):
            return {'seconds': elapsed, 'status': response.status_code, 'error': 'invalid_response'}
        return {'seconds': elapsed, 'status': 200, 'projection': projected}
    except httpx.HTTPError as error:
        return {'seconds': time.perf_counter() - started, 'status': None, 'error': type(error).__name__}


def paired_summary(pairs):
    matched = [pair for pair in pairs if pair.get('matched')]
    result = {'pairs': len(pairs), 'matched_pairs': len(matched)}
    for engine in ('rust', 'python'):
        values = [pair[engine]['seconds'] for pair in matched]
        result[engine] = {
            'matched_mean_s': round(mean(values), 4) if values else None,
            'matched_median_s': round(median(values), 4) if values else None,
        }
    rust_mean = result['rust']['matched_mean_s']
    python_mean = result['python']['matched_mean_s']
    if rust_mean and python_mean is not None:
        # Ratio of aggregate means is not dominated by near-zero individual requests.
        result['python_rust_ratio_of_matched_means'] = round(python_mean / rust_mean, 3)
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--rust-url', required=True)
    parser.add_argument('--python-url', required=True)
    parser.add_argument('--rust-container', required=True)
    parser.add_argument('--python-container', required=True)
    parser.add_argument('--token-env', default='ARAMO_BENCHMARK_TOKEN')
    parser.add_argument('--domain', default='example.com')
    parser.add_argument('--rounds', type=int, choices=range(1, 6), default=3)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    token = os.environ.get(args.token_env, '')
    if not token:
        parser.error(f'{args.token_env} must be set; it is never written to the report')
    engines = {
        'rust': (args.rust_url, args.rust_container),
        'python': (args.python_url, args.python_container),
    }
    clients = {name: httpx.Client(trust_env=False, timeout=50, follow_redirects=False)
               for name in engines}
    pairs = []
    try:
        # Warm both implementations once; startup/warmup remains included in memory.peak.
        for name, (url, _) in engines.items():
            warmup = request(clients[name], url, token, args.domain, 'dns')
            if warmup['status'] != 200:
                raise RuntimeError(f'{name} warmup failed: {warmup["error"]}')
        started = {name: cgroup(container) for name, (_, container) in engines.items()}
        for round_index in range(args.rounds):
            shift = round_index % len(CATEGORIES)
            categories = CATEGORIES[shift:] + CATEGORIES[:shift]
            for category_index, category in enumerate(categories):
                order = ('rust', 'python') if (round_index + category_index) % 2 == 0 else ('python', 'rust')
                pair = {'round': round_index + 1, 'category': category}
                for name in order:
                    url, _ = engines[name]
                    pair[name] = request(clients[name], url, token, args.domain, category)
                rust, python = pair['rust'], pair['python']
                pair['matched'] = (
                    rust['status'] == python['status'] == 200
                    and rust.get('projection') == python.get('projection')
                )
                # Projections can be large; retain only whether they matched and any IDs
                # that differ, never evidence, explanations, URLs or submitted data.
                if not pair['matched'] and rust['status'] == python['status'] == 200:
                    rust_ids = {item[0] for item in rust['projection']}
                    python_ids = {item[0] for item in python['projection']}
                    pair['id_difference'] = sorted(rust_ids ^ python_ids)
                for name in ('rust', 'python'):
                    pair[name].pop('projection', None)
                pairs.append(pair)
                print(f'round={round_index + 1} category={category} matched={pair["matched"]}', flush=True)
        finished = {name: cgroup(container) for name, (_, container) in engines.items()}
    finally:
        for client in clients.values():
            client.close()
    resources = {}
    for name in engines:
        resources[name] = {
            'cpu_delta_s': round(finished[name]['cpu_usage_s'] - started[name]['cpu_usage_s'], 4),
            'throttled_periods_delta': finished[name]['nr_throttled'] - started[name]['nr_throttled'],
            'memory_peak_kib_since_container_start': finished[name]['memory_peak_kib'],
            'memory_current_kib': finished[name]['memory_current_kib'],
        }
    report = {
        'schema_version': 1,
        'scope': 'live_interleaved_full_rpc_not_controlled_network',
        'domain': args.domain,
        'rounds': args.rounds,
        'resources_per_container': {'cpus': 1, 'memory': '256m'},
        'summary': paired_summary(pairs),
        'by_category': {
            category: paired_summary([pair for pair in pairs if pair['category'] == category])
            for category in CATEGORIES
        },
        'resources': resources,
        'pairs': pairs,
        'limitations': [
            'Public DNS/HTTP/TLS answers and routes can change between interleaved requests.',
            'Python uses its original resolver and sequential HTTPServer; Rust uses DoH and bounded concurrency.',
            'memory.peak includes startup, entrypoint, warmup and children; CPU delta starts after warmup.',
            'No statistical significance or controlled-network capacity claim is made.',
        ],
    }
    encoded = json.dumps(report, indent=2, ensure_ascii=False) + '\n'
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(encoded)
    print(json.dumps({'summary': report['summary'], 'resources': resources}, indent=2))


if __name__ == '__main__':
    main()
