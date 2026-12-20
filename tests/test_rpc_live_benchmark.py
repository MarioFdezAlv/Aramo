import importlib.util
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location(
    'rpc_live_benchmark', ROOT / 'engine/benchmarks/rpc_live_benchmark.py')
benchmark = importlib.util.module_from_spec(spec)
spec.loader.exec_module(benchmark)


def finding(identifier='dns.a', status='Correcto', evidence='192.0.2.1'):
    return {'id': identifier, 'status': status, 'severity': 'informativa', 'weight': 1,
            'evidence': evidence, 'explanation': 'Mutable wording', 'docs': []}


def test_projection_ignores_wording_and_order_but_not_outcome():
    first = [finding(), finding('dns.b', evidence='198.51.100.2')]
    second = [finding('dns.b', evidence='203.0.113.9'), finding(evidence='different')]
    assert benchmark.projection(first) == benchmark.projection(second)
    changed = [finding(), finding('dns.b', status='Advertencia')]
    assert benchmark.projection(first) != benchmark.projection(changed)


@pytest.mark.parametrize('payload', [None, {}, [None], list(range(101))])
def test_projection_rejects_malformed_or_unbounded_responses(payload):
    with pytest.raises(ValueError):
        benchmark.projection(payload)


def test_only_equivalent_pairs_contribute_to_paired_latency():
    pairs = [
        {'matched': True, 'rust': {'seconds': 2.0}, 'python': {'seconds': 4.0}},
        {'matched': True, 'rust': {'seconds': 1.0}, 'python': {'seconds': 1.0}},
        {'matched': False, 'rust': {'seconds': 100.0}, 'python': {'seconds': 0.01}},
    ]
    summary = benchmark.paired_summary(pairs)
    assert summary['pairs'] == 3
    assert summary['matched_pairs'] == 2
    assert summary['rust']['matched_mean_s'] == 1.5
    assert summary['python']['matched_mean_s'] == 2.5
    assert summary['python_rust_ratio_of_matched_means'] == 1.667


def test_no_matched_pairs_does_not_invent_a_winner():
    summary = benchmark.paired_summary([
        {'matched': False, 'rust': {'seconds': 1.0}, 'python': {'seconds': 2.0}},
    ])
    assert summary['matched_pairs'] == 0
    assert summary['rust']['matched_mean_s'] is None
    assert 'python_rust_ratio_of_matched_means' not in summary
