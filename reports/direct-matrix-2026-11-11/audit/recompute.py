"""Independent ZIP-only metric replay: stdlib + NumPy; no decision_study imports.

Frozen protocol supplies denominators, reference pins, model order and bootstrap recipe.
Reads raw new shards, independently parses every response, then recomputes all accuracy
and paired cluster-bootstrap results. Only writes to the caller-supplied output directory.
"""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import itertools
import json
import math
from pathlib import Path
import zipfile

import numpy as np


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def parse_raw(row, labels, role):
    assert row['status'] == 'ok', ('unexpected request failure', row['sample_id'])
    raw = row['raw_response']
    if role == 'qwen9b':
        answer = raw['choices'][0]
        assert answer['finish_reason'] == 'stop'
        content = json.loads(answer['message']['content'])
        assert set(content) == {'label'}
        prediction = content['label']
        assert row['probabilities'] is None
    else:
        answer = raw['answers']['decision']
        prediction = answer['choice']
        p = answer['probabilities']
        assert set(p) == set(labels)
        assert all(not isinstance(p[x], bool) and math.isfinite(p[x]) and 0 <= p[x] <= 1 for x in labels)
        assert max(p.values()) - p[prediction] <= 1e-8
        total = math.fsum(p.values())
        if role == 'kev4b':
            assert all(abs(p[x] * 10000 - round(p[x] * 10000)) <= 1e-8 for x in labels)
            assert total > 0 and abs(total - 1) <= len(labels) * 0.00005 + 1e-12
            p = {x: p[x] / total for x in labels}
        else:
            assert abs(total - 1) <= 1e-5
        assert all(abs(row['probabilities'][x] - p[x]) <= 1e-14 for x in labels)
    assert prediction in labels
    assert prediction == row['prediction']
    return prediction


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--output-dir', type=Path, required=True)
    parser.add_argument('--protocol', type=Path, default=Path('configs/direct_matrix_protocol.json'),
                        help='Frozen protocol JSON; default assumes execution from the repository root')
    parser.add_argument('--expected-bundle-sha256', default='689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2',
                        help='Expected input archive digest; override only when explicitly auditing another archive')
    args = parser.parse_args()
    bundle, out = args.bundle, args.output_dir
    out.mkdir(exist_ok=True, parents=True)
    pinned_commit = '4b4e38ab9c040fe7eb02ae5075e87c595399d980'
    proto_bytes = args.protocol.read_bytes()
    assert hashlib.sha256(proto_bytes).hexdigest() == '655aa727dba7650c52a1c77e23d5f611a37f2835ef50d672068fb3e1d7f08d98', 'Protocol bytes differ from the frozen specification'
    protocol = json.loads(proto_bytes)
    expected_sha = args.expected_bundle_sha256
    assert hashlib.sha256(bundle.read_bytes()).hexdigest() == expected_sha, 'Archive digest differs from --expected-bundle-sha256'
    matrix, confusion, comparisons, outcomes, datasets = {}, {}, {}, {}, {}
    shard_count = raw_count = reference_count = 0
    with zipfile.ZipFile(bundle) as z:
        names = z.namelist()
        assert len(names) == len(set(names))
        saved = json.loads(z.read('evaluation.json'))
        models = protocol['evaluation']['models']
        for ds in ['clinc', 'squad1', 'squad2', 'anli']:
            examples = [json.loads(line) for line in z.read(f'data/formal/{ds}.jsonl').splitlines() if line.strip()]
            ids = [x['sample_id'] for x in examples]
            assert len(ids) == len(set(ids))
            expected = set(ids)
            gold = json.loads(z.read(f'sealed/{ds}-gold.json'))
            assert digest(gold) == protocol['gold'][ds]['subset_fingerprint']
            assert set(gold) == expected
            labels = protocol['datasets'][ds]['labels']
            assert all(v in labels for v in gold.values())
            datasets[ds] = {'n': len(ids), 'labels': labels, 'gold_fingerprint': digest(gold)}
            for role in models:
                cell = f'{role}-{ds}'
                if cell in protocol['references']:
                    rows = [json.loads(line) for line in z.read(f'references/{cell}.jsonl').splitlines() if line.strip()]
                    assert digest(rows) == protocol['references'][cell]['compact_predictions_hash']
                    predictions = {r['sample_id']: r['prediction'] for r in rows}
                    source = 'historical_reference'
                    reference_count += len(rows)
                else:
                    shard_names = sorted(n for n in names if n.startswith(f'cells/{cell}/predictions/') and '/shard-' in n and n.endswith('.json'))
                    assert shard_names
                    rows = []
                    for name in shard_names:
                        payload = json.loads(z.read(name))
                        assert payload['count'] == len(payload['rows'])
                        assert digest(payload['rows']) == payload['sha256']
                        rows.extend(payload['rows'])
                    shard_count += len(shard_names)
                    predictions = {r['sample_id']: parse_raw(r, labels, role) for r in rows}
                    raw_count += len(rows)
                    source = 'new_retrospective'
                assert len(predictions) == len(rows) == len(ids), cell
                assert set(predictions) == expected, cell
                assert all(r['status'] == 'ok' and r['prediction'] in labels for r in rows), cell
                answers = np.array([predictions[sid] == gold[sid] for sid in ids], dtype=np.int64)
                outcomes[cell] = answers
                correct = int(np.sum(answers))
                result = {'model': role, 'dataset': ds, 'n': len(ids), 'correct': correct, 'accuracy': correct / len(ids), 'failures': 0, 'source': source}
                for key in ['model', 'dataset', 'n', 'correct', 'accuracy', 'failures']:
                    assert result[key] == saved['matrix'][cell][key], (cell, key)
                assert source == saved['matrix'][cell]['source']['kind']
                if source == 'historical_reference':
                    assert correct == protocol['references'][cell]['accepted_correct']
                matrix[cell] = result
                confusion[cell] = {a: {b: sum(gold[s] == a and predictions[s] == b for s in ids) for b in labels} for a in labels}
            cluster_field = protocol['datasets'][ds]['cluster']
            group_keys = [x[cluster_field] for x in examples]
            unique = sorted(set(group_keys))
            group_number = {k: n for n, k in enumerate(unique)}
            membership = np.array([group_number[k] for k in group_keys])
            sizes = np.bincount(membership)
            reps, seed = protocol['evaluation']['bootstrap_repetitions'], protocol['evaluation']['bootstrap_seed']
            # One 2-D draw per dataset, then all model pairs share the same resampled
            # cluster sequence, equivalent to resetting the protocol seed for each pair.
            sampled_groups = np.random.default_rng(seed).integers(len(unique), size=(reps, len(unique)))
            denominators = np.take(sizes, sampled_groups).sum(axis=1)
            datasets[ds]['cluster_count'] = len(unique)
            for role_a, role_b in itertools.combinations(models, 2):
                a, b = outcomes[f'{role_a}-{ds}'], outcomes[f'{role_b}-{ds}']
                difference = a - b
                total_by_group = np.zeros(len(unique), dtype=np.int64)
                np.add.at(total_by_group, membership, difference)
                replicates = np.take(total_by_group, sampled_groups).sum(axis=1) / denominators
                lower, upper = np.percentile(replicates, [2.5, 97.5])
                key = f'{ds}:{role_a}-minus-{role_b}'
                result = {'dataset': ds, 'candidate': role_a, 'reference': role_b,
                          'estimate': float(difference.sum() / len(ids)), 'lower': float(lower), 'upper': float(upper),
                          'candidate_only_correct': int(np.count_nonzero((a == 1) & (b == 0))),
                          'reference_only_correct': int(np.count_nonzero((a == 0) & (b == 1))),
                          'both_correct': int(np.count_nonzero((a == 1) & (b == 1))),
                          'both_wrong': int(np.count_nonzero((a == 0) & (b == 0))),
                          'cluster': cluster_field, 'cluster_count': len(unique), 'question_count': len(ids),
                          'confidence_level': .95, 'replicates': reps, 'seed': seed,
                          'method': 'paired_cluster_percentile_bootstrap',
                          'warning': 'degenerate_empirical_distribution_not_a_guarantee' if np.max(replicates) == np.min(replicates) else None}
                assert set(result) == set(saved['comparisons_descriptive'][key])
                for field, value in result.items():
                    target = saved['comparisons_descriptive'][key][field]
                    if field in ['estimate', 'lower', 'upper']:
                        assert abs(value - target) < 1e-14, (key, field, value, target)
                    else:
                        assert value == target, (key, field, value, target)
                comparisons[key] = result
    assert len(matrix) == 20 and len(comparisons) == 40
    assert raw_count == saved['new_predictions'] == 20400 and reference_count == 28600
    report = {'status': 'PASS', 'reviewed_at': datetime.now(timezone.utc).isoformat(), 'bundle_sha256': expected_sha,
              'pinned_source_commit': pinned_commit, 'protocol_sha256': hashlib.sha256(proto_bytes).hexdigest(),
              'implementation': 'Independent stdlib/NumPy ZIP reader and response parser; no decision_study imports. Vectorized cluster draws and scatter-added per-cluster signed correctness totals.',
              'new_raw_responses_reparsed': raw_count, 'new_shards_verified': shard_count, 'historical_reference_rows': reference_count,
              'historical_cells_pins_and_accepted_counts_match': 12, 'all_ids_unique_exact_and_gold_pinned': True,
              'accuracy_cells_recomputed': 20, 'paired_comparisons_recomputed': 40, 'ci_absolute_tolerance': 1e-14,
              'datasets': datasets, 'matrix': matrix, 'comparisons': comparisons, 'confusion_matrices': confusion,
              'claim_limits': saved['claim_limit'], 'multiplicity': saved['multiplicity']}
    (out / 'independent-metrics.json').write_text(json.dumps(report, indent=2) + '\n')
    with (out / 'matrix.csv').open('w') as f:
        writer = csv.DictWriter(f, fieldnames=list(next(iter(matrix.values()))));writer.writeheader();writer.writerows(matrix.values())
    with (out / 'comparisons.csv').open('w') as f:
        writer = csv.DictWriter(f, fieldnames=list(next(iter(comparisons.values()))));writer.writeheader();writer.writerows(comparisons.values())
    print(json.dumps({k: v for k, v in report.items() if k not in ['matrix', 'comparisons', 'confusion_matrices']}, indent=2))


if __name__ == '__main__':
    main()
