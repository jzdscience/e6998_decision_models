"""Independent CPU-matrix metric audit, authored before fitting/evaluation.

Uses stdlib and NumPy only; never imports decision_study or fits a classifier.
The caller must explicitly supply the approved freeze SHA and protocol SHA. Before
opening the accepted matrix ZIP (the sole test-gold source), the script validates
the complete frozen artifact inventory and the freeze/access/evaluation chain.
Parameter-to-probability replay and feature construction are separate audits.
"""
from __future__ import annotations

import argparse
from collections import Counter
from datetime import datetime, timezone
import hashlib
import json
import math
from pathlib import Path, PurePosixPath
import stat
import sys
import unicodedata
import zipfile

import numpy as np

MATRIX_SHA = '689c0b68f5cb4fa094568ece96aea064e32de58aa8b78eea469db17a7e6875a2'
ORACLE_SHA = 'f9da817a84b706f8d25c22d0aace5676947ffea159dad6887e1a9acaa668b489'
DATASETS = ('squad1', 'squad2', 'anli')
RECIPES = ('tfidf400', 'tfidf1600', 'minilm400', 'minilm1600')
REFERENCES = ('startlux4b', 'startlux9b')
STAGES = ('prepared', 'preflight', 'features', 'fit')


class AuditFailure(RuntimeError):
    pass


def require(ok, description):
    if not ok:
        raise AuditFailure(description)


def canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, allow_nan=False,
                      separators=(',', ':')).encode('utf-8')


def fingerprint(value):
    return hashlib.sha256(canonical(value)).hexdigest()


def sha_file(path):
    h = hashlib.sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda: f.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest()


def seal(value, field, description):
    require(value.get(field) == fingerprint({k: v for k, v in value.items() if k != field}),
            f'{description}: invalid {field}')
    return value


def safe_name(name):
    p = PurePosixPath(name)
    require(isinstance(name, str) and not p.is_absolute() and p.parts
            and '..' not in p.parts and '\\' not in name and str(p) == name,
            f'Unsafe artifact name: {name!r}')
    return p.parts


class Reader:
    """Read members in-place; no archive extraction, import or unpickling."""
    def __init__(self, root=None, bundle=None):
        self.root = Path(root) if root is not None else None
        self.zip = zipfile.ZipFile(bundle) if bundle is not None else None
        if self.zip:
            self.names = self.zip.namelist()
            require(len(self.names) == len(set(self.names)), 'Duplicate ZIP member names')
            for info in self.zip.infolist():
                safe_name(info.filename)
                require(not info.is_dir() and not stat.S_ISLNK(info.external_attr >> 16),
                        f'Unexpected ZIP directory or symlink: {info.filename}')
        else:
            require(self.root.is_dir() and not self.root.is_symlink(), 'Missing/symlinked run root')
            self.names = []
            for p in self.root.rglob('*'):
                require(not p.is_symlink(), f'Symlink in run tree: {p.relative_to(self.root)}')
                if p.is_file():
                    self.names.append(p.relative_to(self.root).as_posix())
        self.names = set(self.names)

    def read(self, name):
        parts = safe_name(name)
        require(name in self.names, f'Missing artifact: {name}')
        return self.zip.read(name) if self.zip else self.root.joinpath(*parts).read_bytes()

    def js(self, name):
        return json.loads(self.read(name))

    def rows(self, name):
        return [json.loads(line) for line in self.read(name).splitlines() if line.strip()]

    def sha(self, name):
        return hashlib.sha256(self.read(name)).hexdigest()

    def close(self):
        if self.zip:
            self.zip.close()


def compare(actual, saved, path):
    """Exact structure/counts; only floating point metrics have a tolerance."""
    if isinstance(actual, dict):
        require(isinstance(saved, dict) and set(actual) == set(saved), f'{path}: keys differ')
        for key in actual:
            compare(actual[key], saved[key], f'{path}.{key}')
    elif isinstance(actual, list):
        require(isinstance(saved, list) and len(actual) == len(saved), f'{path}: list length differs')
        for n, (a, b) in enumerate(zip(actual, saved)):
            compare(a, b, f'{path}[{n}]')
    elif isinstance(actual, float):
        require(isinstance(saved, (float, int)) and not isinstance(saved, bool)
                and math.isfinite(saved) and abs(actual - saved) <= 1e-12,
                f'{path}: recomputed {actual!r}, saved {saved!r}')
    else:
        require(actual == saved and (not isinstance(actual, int) or type(actual) is type(saved)),
                f'{path}: recomputed {actual!r}, saved {saved!r}')


def check_protocol(p):
    require(p['protocol'] == 'cpu-matrix-v1' and p['revision'] == 1, 'Unknown CPU protocol')
    require(p['datasets'] == list(DATASETS) and p['recipes'] == list(RECIPES), 'Dataset/recipe order differs')
    require(p['budgets'] == [400, 1600] and p['seed'] == 6998, 'Budgets/seed differ')
    fits = [f'{task}-{recipe}' for task in ['squad', 'anli'] for recipe in RECIPES]
    cells = [f'{recipe}-{dataset}' for dataset in DATASETS for recipe in RECIPES]
    require(p['fits'] == fits and p['cells'] == cells and p['total_predictions'] == 36800, 'Fit/cell scope differs')
    require(p['sources']['matrix_bundle']['sha256'] == MATRIX_SHA, 'Matrix bundle pin differs')
    require(p['evaluation']['reference_models'] == list(REFERENCES), 'LLM reference inventory differs')
    b = p['evaluation']['bootstrap']
    require((b['repetitions'], b['seed'], b['confidence_level'], b['cluster']) == (2000, 6998, .95, 'group_id'),
            'Bootstrap recipe differs')
    expected = []
    for ds in DATASETS:
        expected += [(ds, cpu, llm, 'cpu_minus_llm') for cpu in RECIPES for llm in REFERENCES]
    for ds in DATASETS:
        expected += [(ds, f'minilm{n}', f'tfidf{n}', 'feature_family_at_budget') for n in [400, 1600]]
    for ds in DATASETS:
        expected += [(ds, f'{family}1600', f'{family}400', 'budget_within_family') for family in ['tfidf', 'minilm']]
    declared = p['evaluation']['comparisons']
    require(len(declared) == 36, 'Expected exactly 36 comparisons')
    for row, (ds, a, b, family) in zip(declared, expected):
        require(row == {'id': f'{ds}:{a}-minus-{b}', 'dataset': ds, 'candidate': a, 'reference': b, 'family': family},
                'Comparison inventory/order differs from the fixed plan')


def check_gate(run, p, protocol_bytes, approved_freeze):
    """All of these checks occur before any test-gold source is opened."""
    require(run.sha('freeze.json') == approved_freeze, 'Freeze bytes differ from explicitly approved SHA')
    frozen = seal(run.js('freeze.json'), 'freeze_hash', 'freeze')
    require(frozen['status'] == 'FROZEN' and frozen['protocol'] == p['protocol'], 'Invalid freeze state')
    require(frozen['cells'] == p['cells'] and frozen['total_predictions'] == 36800, 'Freeze lacks the full matrix')
    require(set(frozen['fits']) == set(p['fits']), 'Freeze must bind all eight fits')
    inventory = {n for n in run.names if n.split('/')[0] in STAGES}
    require(inventory == set(frozen['artifacts']), 'Frozen artifact inventory differs')
    for name, expected in frozen['artifacts'].items():
        require(run.sha(name) == expected, f'Frozen artifact changed: {name}')
    for stage in STAGES:
        manifest = seal(run.js(f'{stage}/manifest.json'), 'manifest_hash', stage)
        require(manifest['manifest_hash'] == frozen['manifest_hashes'][stage], f'{stage}: freeze manifest mismatch')
    require(run.read('prepared/protocol.json') == protocol_bytes, 'Prepared protocol differs from approved file')
    require(frozen['protocol_identity']['sha256'] == hashlib.sha256(protocol_bytes).hexdigest()
            and frozen['protocol_identity']['fingerprint'] == fingerprint(p), 'Frozen protocol identity differs')
    access = seal(run.js('evaluation-access.json'), 'access_hash', 'evaluation access')
    saved = seal(run.js('evaluation/evaluation.json'), 'evaluation_hash', 'evaluation')
    require(access['freeze_hash'] == frozen['freeze_hash'] == saved['freeze_hash'], 'Evaluation freeze binding differs')
    require(access['freeze_sha256'] == approved_freeze and saved['access_hash'] == access['access_hash'],
            'Access hash or approved freeze binding differs')
    require(access['matrix_bundle_sha256'] == MATRIX_SHA and access['gold'] == {d: p['gold'][d] for d in DATASETS},
            'Access must pin the accepted matrix and exact gold subsets')
    require(access['reference_hashes'] == {c: spec['compact_predictions_hash'] for c, spec in p['references'].items()},
            'Access reference hashes differ')
    stamps = [datetime.fromisoformat(x['created_at']) for x in [frozen, access, saved]]
    require(all(x.tzinfo is not None for x in stamps) and stamps[0] <= stamps[1] <= stamps[2],
            'Freeze/access/evaluation time order is invalid')
    require(saved['status'] == 'complete' and saved['protocol'] == p['protocol'], 'Evaluation is not complete')
    if run.zip:
        manifest = run.js('bundle_manifest.json')
        require(set(manifest['files']) | {'bundle_manifest.json'} == run.names, 'CPU bundle member inventory differs')
        require(manifest['freeze_hash'] == frozen['freeze_hash'] and manifest['evaluation_hash'] == saved['evaluation_hash'],
                'CPU bundle freeze/evaluation binding differs')
        for name, spec in manifest['files'].items():
            raw = run.read(name)
            require(hashlib.sha256(raw).hexdigest() == spec['sha256'] and len(raw) == spec['bytes'],
                    f'CPU bundle manifest mismatch: {name}')
        code = frozen['source_identity']['files']
        require({n for n in run.names if n.startswith('code/')} == {f'code/{n}' for n in code},
                'Bundled source inventory differs from frozen source identity')
        for name, expected in code.items():
            require(run.sha(f'code/{name}') == expected, f'Bundled source bytes differ: {name}')
    return frozen, access, saved


def check_training(run, p, oracle):
    require(oracle['status'] == 'PASS_TRAINING_ID_ORACLE_NO_SCORING' and oracle['sealed_gold_parsed'] is False,
            'Training oracle was not the independent pre-scoring oracle')
    selections, report = {}, {}
    for task in ['squad', 'anli']:
        pool = run.rows(f'prepared/training-{task}.jsonl')
        require(len(pool) == 1600 and [x['sample_id'] for x in pool] == sorted({x['sample_id'] for x in pool}),
                f'{task}: expected 1600 unique sorted training rows')
        for budget in [400, 1600]:
            rows = [r for r in pool if budget in r['budgets']]
            key = f'{task}{budget}'
            ref = oracle['selections'][key]
            ids = [r['sample_id'] for r in rows]
            require(ids == ref['sorted_ids'] and len(ids) == budget, f'{key}: ordered training IDs differ from oracle')
            require(fingerprint(ids) == ref['sorted_ids_hash'] == p['selection']['expected_ids_fingerprints'][task][str(budget)],
                    f'{key}: selected ID hash differs')
            records = [{k: r[k] for k in ['sample_id', 'label', 'input_hash']} for r in rows]
            require(fingerprint(records) == ref['training_label_input_hash'], f'{key}: fitting labels/input hashes differ')
            require(dict(Counter(r['original_split'] for r in rows)) == ref['original_role_counts'],
                    f'{key}: original fitting roles differ')
            selections[key] = rows
            report[key] = {'count': len(rows), 'ids_fingerprint': fingerprint(ids),
                           'label_input_fingerprint': fingerprint(records)}
        require(set(r['sample_id'] for r in selections[f'{task}400']) < set(r['sample_id'] for r in selections[f'{task}1600']),
                f'{task}: budgets are not strictly nested')
    for fit in p['fits']:
        task, recipe = fit.split('-')
        family = 'tfidf' if recipe.startswith('tfidf') else 'minilm'
        budget = int(recipe[len(family):])
        model = run.js(f'fit/{fit}/model.json')
        rows = selections[f'{task}{budget}']
        require(model['fit'] == fit and model['budget'] == budget and model['family'] == family, f'{fit}: model identity differs')
        require(model['label_order'] == p['tasks'][task]['labels'] and model['classifier'] == p['classifier'],
                f'{fit}: classifier or class order differs')
        require(model['training']['count'] == budget and model['training']['ordered_ids_fingerprint'] == fingerprint([r['sample_id'] for r in rows]),
                f'{fit}: model training membership differs')
        require(model['training']['input_hashes_fingerprint'] == fingerprint([r['input_hash'] for r in rows]),
                f'{fit}: model training input hashes differ')
        require(model['training']['label_counts'] == dict(Counter(r['label'] for r in rows)), f'{fit}: label counts differ')
        require(model['evaluation_datasets'] == p['tasks'][task]['evaluation_datasets'], f'{fit}: evaluation scope differs')
    return selections, report


def normalized(text):
    return ' '.join(unicodedata.normalize('NFKC', text).casefold().split())


def check_examples(run, matrix, p, train):
    examples = {}
    for ds in DATASETS:
        spec = p['evaluation_sets'][ds]
        raw = matrix.read(spec['member'])
        require(hashlib.sha256(raw).hexdigest() == spec['member_sha256'], f'{ds}: matrix inputs differ')
        original = [json.loads(line) for line in raw.splitlines() if line.strip()]
        rows = run.rows(f'prepared/evaluation-{ds}.jsonl')
        task = 'anli' if ds == 'anli' else 'squad'
        fields = p['tasks'][task]['fields']
        expected = []
        for source in original:
            require(source['state'].startswith(fields['prefix']), f'{ds}: field prefix differs')
            parts = source['state'][len(fields['prefix']):].split(fields['delimiter'])
            require(len(parts) == 2 and all(parts), f'{ds}: malformed text pair')
            a, b = parts
            first = hashlib.sha256(normalized(a).encode()).hexdigest()
            pair = hashlib.sha256((normalized(a) + '\0' + normalized(b)).encode()).hexdigest()
            require(pair == source['input_hash'] and first == source[fields['first_text_hash']], f'{ds}: normalized text hash differs')
            expected.append({'sample_id': source['sample_id'], 'group_id': source['group_id'], 'round': source.get('round'),
                             'field_a': a, 'field_b': b, 'first_text_hash': first, 'input_hash': pair})
        require(rows == expected, f'{ds}: prepared inputs differ from accepted matrix inputs')
        ids = [r['sample_id'] for r in rows]
        require(len(ids) == spec['count'] == len(set(ids)), f'{ds}: invalid input denominator/IDs')
        require(fingerprint(sorted(ids)) == spec['ids_fingerprint'], f'{ds}: input ID fingerprint differs')
        require(len({r['group_id'] for r in rows}) == spec['groups'], f'{ds}: group count differs')
        fitting = train[f'{task}1600']
        for key in ['sample_id', 'group_id', 'first_text_hash', 'input_hash']:
            require(not ({r[key] for r in rows} & {r[key] for r in fitting}), f'{ds}: train/test overlap in {key}')
        examples[ds] = rows
    return examples


def prediction_rows(run, p, examples):
    by_cell = {}
    for ds in DATASETS:
        task = 'anli' if ds == 'anli' else 'squad'
        labels = p['tasks'][task]['labels']
        ids = [r['sample_id'] for r in examples[ds]]
        for recipe in RECIPES:
            cell = f'{recipe}-{ds}'
            rows = run.rows(f'fit/{task}-{recipe}/predictions-{ds}.jsonl')
            require([r['sample_id'] for r in rows] == ids, f'{cell}: prediction ID/order differs')
            for row in rows:
                require(set(row) == {'sample_id', 'probabilities', 'predicted_label'}, f'{cell}: row schema differs')
                values = row['probabilities']
                require(len(values) == len(labels) and all(type(x) is float and math.isfinite(x) and 0 <= x <= 1 for x in values)
                        and abs(math.fsum(values) - 1) <= 1e-9, f'{cell}: invalid probabilities')
                require(row['predicted_label'] == labels[int(np.argmax(values))], f'{cell}: label is not first argmax')
            by_cell[cell] = rows
    return by_cell


def references(matrix, p, examples):
    result = {}
    for cell, spec in p['references'].items():
        ds = cell.split('-')[1]
        ids = [e['sample_id'] for e in examples[ds]]
        if 'member' in spec:
            rows = matrix.rows(spec['member'])
        else:
            names = sorted(n for n in matrix.names if n.startswith(spec['member_prefix']) and '/shard-' in n)
            require(len(names) == spec['shards'], f'{cell}: reference shard count differs')
            found = {}
            for name in names:
                block = matrix.js(name)
                require(block['config_hash'] == spec['config_hash'] and fingerprint(block['rows']) == block['sha256'],
                        f'{cell}: reference shard integrity differs')
                for row in block['rows']:
                    require(row['sample_id'] not in found, f'{cell}: duplicate reference ID')
                    found[row['sample_id']] = row
            require(set(found) == set(ids), f'{cell}: reference IDs differ')
            require(fingerprint(sorted(found.values(), key=lambda x: x['sample_id'])) == spec['predictions_hash'],
                    f'{cell}: full reference predictions differ')
            rows = [{k: found[sid][k] for k in ['sample_id', 'status', 'prediction']} for sid in ids]
        require([r['sample_id'] for r in rows] == ids and fingerprint(rows) == spec['compact_predictions_hash'],
                f'{cell}: compact reference identity differs')
        result[cell] = rows
    require(len(result) == 6, 'Expected six StartLux reference cells')
    return result


def classification_metrics(examples, predictions, gold, labels, task):
    positions = {label: n for n, label in enumerate(labels)}
    targets = np.array([positions[gold[e['sample_id']]] for e in examples])
    predicted = np.array([positions[r['predicted_label']] for r in predictions])
    table = np.zeros((len(labels), len(labels)), dtype=np.int64)
    np.add.at(table, (targets, predicted), 1)
    hits = np.diag(table)
    true_n, pred_n = table.sum(axis=1), table.sum(axis=0)
    f1 = np.divide(2 * hits, true_n + pred_n, out=np.zeros(len(labels)), where=true_n + pred_n != 0)
    detail = {}
    for n, label in enumerate(labels):
        detail[label] = {'support': int(true_n[n]), 'predicted': int(pred_n[n]),
                         'precision': float(hits[n] / pred_n[n]) if pred_n[n] else 0.0,
                         'recall': float(hits[n] / true_n[n]) if true_n[n] else 0.0, 'f1': float(f1[n])}
    correctness = (targets == predicted).astype(np.int64)
    answer = {'n': len(examples), 'correct': int(correctness.sum()), 'accuracy': float(correctness.mean()), 'failures': 0,
              'macro_f1': float(f1.mean()), 'per_label': detail, 'confusion_label_order': list(labels),
              'confusion_matrix': table.tolist()}
    if task == 'anli':
        answer['per_round'] = {}
        for value in sorted({e['round'] for e in examples}):
            mask = np.array([e['round'] == value for e in examples])
            n, hits = int(mask.sum()), int(correctness[mask].sum())
            answer['per_round'][value] = {'n': n, 'correct': hits, 'accuracy': hits / n}
    return answer, correctness


def paired_metrics(examples, a, b, sampled, denominators, membership, ngroups, p):
    delta = a - b
    sums = np.zeros(ngroups, dtype=np.int64)
    np.add.at(sums, membership, delta)
    replicate = sums[sampled].sum(axis=1) / denominators
    lower, upper = np.percentile(replicate, [2.5, 97.5])
    return {'estimate': float(delta.sum() / len(delta)), 'lower': float(lower), 'upper': float(upper),
            'confidence_level': .95, 'method': 'paired_cluster_percentile_bootstrap', 'cluster': 'group_id',
            'cluster_count': ngroups, 'question_count': len(examples), 'replicates': p['repetitions'], 'seed': p['seed'],
            'candidate_only_correct': int(np.count_nonzero((a == 1) & (b == 0))),
            'reference_only_correct': int(np.count_nonzero((a == 0) & (b == 1))),
            'both_correct': int(np.count_nonzero((a == 1) & (b == 1))),
            'both_wrong': int(np.count_nonzero((a == 0) & (b == 0))),
            'warning': 'degenerate_empirical_distribution_not_a_guarantee' if np.max(replicate) == np.min(replicate) else None}


def score(p, examples, predictions, refs, gold):
    cells, reference_cells, outcomes, differences = {}, {}, {}, {}
    for ds in DATASETS:
        task = 'anli' if ds == 'anli' else 'squad'
        labels, rows = p['tasks'][task]['labels'], examples[ds]
        for recipe in RECIPES:
            cell = f'{recipe}-{ds}'
            metric, outcomes[cell] = classification_metrics(rows, predictions[cell], gold[ds], labels, task)
            family = 'tfidf' if recipe.startswith('tfidf') else 'minilm'
            cells[cell] = {'recipe': recipe, 'family': family, 'budget': int(recipe[len(family):]),
                           'dataset': ds, 'fit': f'{task}-{recipe}', **metric}
        for model in REFERENCES:
            cell = f'{model}-{ds}'
            rr = refs[cell]
            require(all(r['status'] in ['ok', 'error'] and (r['status'] != 'ok' or r['prediction'] in labels) for r in rr),
                    f'{cell}: malformed reference prediction')
            binary = np.array([r['status'] == 'ok' and r['prediction'] == gold[ds][r['sample_id']] for r in rr], dtype=np.int64)
            hits = int(binary.sum())
            require(hits == p['references'][cell]['accepted_correct'], f'{cell}: accepted reference correct count changed')
            outcomes[cell] = binary
            reference_cells[cell] = {'model': model, 'dataset': ds, 'n': len(rr), 'correct': hits, 'accuracy': hits / len(rr),
                                     'failures': sum(r['status'] != 'ok' for r in rr), 'kind': p['references'][cell]['kind'],
                                     'compact_predictions_hash': p['references'][cell]['compact_predictions_hash']}
        groups = sorted({e['group_id'] for e in rows})
        lookup = {g: n for n, g in enumerate(groups)}
        membership = np.array([lookup[e['group_id']] for e in rows])
        sizes = np.bincount(membership)
        recipe = p['evaluation']['bootstrap']
        sampled = np.random.default_rng(recipe['seed']).integers(len(groups), size=(recipe['repetitions'], len(groups)))
        denominators = sizes[sampled].sum(axis=1)
        for spec in p['evaluation']['comparisons']:
            if spec['dataset'] == ds:
                metric = paired_metrics(rows, outcomes[f'{spec["candidate"]}-{ds}'], outcomes[f'{spec["reference"]}-{ds}'],
                                        sampled, denominators, membership, len(groups), recipe)
                differences[spec['id']] = {**spec, **metric}
    return cells, reference_cells, differences


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument('--output-dir', type=Path, help='Completed CPU run root, read-only')
    source.add_argument('--bundle', type=Path, help='Completed CPU result ZIP, read-only')
    parser.add_argument('--matrix-bundle', type=Path, required=True)
    parser.add_argument('--protocol', type=Path, required=True)
    parser.add_argument('--expected-protocol-sha256', required=True)
    parser.add_argument('--approved-freeze-sha256', required=True, help='SHA-256 approved independently after all fits/predictions froze')
    parser.add_argument('--training-oracle', type=Path, required=True)
    parser.add_argument('--out', type=Path, required=True)
    args = parser.parse_args()
    require(not args.out.exists(), 'Output report already exists; use a new path')
    if args.output_dir is not None:
        require(not args.out.absolute().is_relative_to(args.output_dir.absolute()),
                'Write the audit report outside the read-only run root')
    protocol_bytes = args.protocol.read_bytes()
    require(hashlib.sha256(protocol_bytes).hexdigest() == args.expected_protocol_sha256, 'Protocol SHA differs from approval')
    p = json.loads(protocol_bytes)
    check_protocol(p)
    require(sha_file(args.training_oracle) == ORACLE_SHA, 'Training oracle differs from independently accepted file')
    oracle = json.loads(args.training_oracle.read_bytes())
    run = Reader(root=args.output_dir, bundle=args.bundle)
    matrix = None
    try:
        frozen, access, saved = check_gate(run, p, protocol_bytes, args.approved_freeze_sha256)
        training, training_report = check_training(run, p, oracle)
        # The matrix ZIP is intentionally not opened before the preceding approval,
        # complete-freeze inventory and access-receipt checks have passed.
        require(sha_file(args.matrix_bundle) == MATRIX_SHA, 'Accepted matrix archive SHA differs')
        matrix = Reader(bundle=args.matrix_bundle)
        examples = check_examples(run, matrix, p, training)
        predictions = prediction_rows(run, p, examples)
        refs = references(matrix, p, examples)
        gold = {}
        for ds in DATASETS:
            gold[ds] = matrix.js(p['gold'][ds]['member'])
            require(fingerprint(gold[ds]) == p['gold'][ds]['subset_fingerprint'], f'{ds}: gold fingerprint differs')
            require(set(gold[ds]) == {e['sample_id'] for e in examples[ds]}, f'{ds}: gold IDs differ')
            labels = p['tasks']['anli' if ds == 'anli' else 'squad']['labels']
            require(all(v in labels for v in gold[ds].values()), f'{ds}: invalid gold label')
        cells, ref_cells, differences = score(p, examples, predictions, refs, gold)
        compare(cells, saved['cells'], 'cells')
        compare(ref_cells, saved['reference_cells'], 'reference_cells')
        compare(differences, saved['comparisons_descriptive'], 'comparisons_descriptive')
        require(sum(len(r) for r in predictions.values()) == saved['new_predictions'] == 36800, 'New prediction count differs')
        expected_gold = {ds: {'member': p['gold'][ds]['member'], 'subset_fingerprint': p['gold'][ds]['subset_fingerprint'],
                              'count': len(gold[ds]), 'label_counts': dict(sorted(Counter(gold[ds].values()).items()))} for ds in DATASETS}
        compare(expected_gold, saved['gold'], 'gold_summary')
        for key in ['claim_limit', 'multiplicity']:
            require(saved[key] == p['evaluation'][key], f'{key}: interpretation boundary changed')
        require(saved['retrospective_notice'] == p['retrospective_notice'], 'Retrospective disclosure changed')
        report = {'status': 'PASS', 'reviewed_at': datetime.now(timezone.utc).isoformat(),
                  'implementation': 'Independent stdlib/NumPy auditor; no production package imports or model fitting.',
                  'scope': 'Numerical/identity replay; coefficient-to-probability and feature audits are separate.',
                  'protocol_sha256': args.expected_protocol_sha256, 'approved_freeze_sha256': args.approved_freeze_sha256,
                  'freeze_hash': frozen['freeze_hash'], 'access_hash': access['access_hash'], 'evaluation_hash': saved['evaluation_hash'],
                  'matrix_bundle_sha256': MATRIX_SHA, 'training_oracle_sha256': ORACLE_SHA,
                  'training': training_report, 'new_predictions': 36800, 'cpu_cells': 12, 'reference_cells_checked': 6,
                  'paired_intervals_checked': 36, 'float_absolute_tolerance': 1e-12,
                  'cells': cells, 'reference_cells': ref_cells, 'comparisons_descriptive': differences,
                  'claim_limit': p['evaluation']['claim_limit'], 'multiplicity': p['evaluation']['multiplicity']}
        args.out.parent.mkdir(exist_ok=True, parents=True)
        with args.out.open('x') as handle:
            handle.write(json.dumps(report, indent=2, ensure_ascii=False, allow_nan=False) + '\n')
        print(json.dumps({k: v for k, v in report.items() if k not in ['cells', 'reference_cells', 'comparisons_descriptive']}, indent=2))
    finally:
        run.close()
        if matrix is not None:
            matrix.close()


if __name__ == '__main__':
    try:
        main()
    except (AuditFailure, OSError, ValueError, KeyError, TypeError, zipfile.BadZipFile) as exc:
        print(f'FAIL: {type(exc).__name__}: {exc}', file=sys.stderr)
        sys.exit(1)
