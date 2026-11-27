"""Validate and score frozen candidate-by-condition RepoScout reports."""
import argparse
import hashlib
import json
from pathlib import Path

from .validate_dataset import validate as validate_source_dataset
DATASET = Path(__file__).with_name('matrix-cases.json')
SOURCE_DATASET = Path(__file__).with_name('multi-repo-cases.json')
STATUSES = {'supported', 'unsupported', 'unknown', 'conflict'}


def load_dataset(path=DATASET, source_path=SOURCE_DATASET):
    raw = json.loads(Path(path).read_text(encoding='utf-8'))
    source_bytes = Path(source_path).read_bytes().replace(b'\r\n', b'\n')
    source_hash = hashlib.sha256(source_bytes).hexdigest()
    if raw.get('schema_version') != 1:
        raise ValueError('Unsupported matrix dataset schema_version')
    if raw.get('source_dataset_sha256') != source_hash:
        raise ValueError('Pinned source dataset hash mismatch')
    source_cases = {case['id']: case for case in validate_source_dataset(source_path)}
    task_ids = set()
    for task in raw.get('tasks', []):
        if task['id'] in task_ids:
            raise ValueError('Duplicate task ID: ' + task['id'])
        task_ids.add(task['id'])
        candidates = task.get('candidates', [])
        requirements = task.get('requirements', [])
        if not 2 <= len(candidates) <= 3 or len(candidates) != len(set(candidates)):
            raise ValueError('Each task needs 2-3 unique candidates')
        if not requirements or len({r['id'] for r in requirements}) != len(requirements):
            raise ValueError('Each task needs uniquely identified requirements')
        source_map = task.get('source_case_ids', {})
        if set(source_map) != set(candidates):
            raise ValueError('Each candidate needs a frozen source case list')
        for repo, case_ids in source_map.items():
            if not case_ids:
                raise ValueError('Candidate source list cannot be empty: ' + repo)
            for case_id in case_ids:
                if case_id not in source_cases or source_cases[case_id]['repository'] != repo:
                    raise ValueError('Unknown or mismatched source case: ' + case_id)
        expected_keys = {(repo, req['id']) for repo in candidates for req in requirements}
        labels = {}
        for label in task.get('labels', []):
            key = (label.get('repository'), label.get('requirement_id'))
            if key not in expected_keys or key in labels:
                raise ValueError('Unexpected or duplicate matrix label: ' + repr(key))
            if label.get('status') not in STATUSES:
                raise ValueError('Invalid matrix status: ' + repr(key))
            evidence_case_id = label.get('evidence_case_id')
            if label['status'] == 'unknown':
                if evidence_case_id is not None:
                    raise ValueError('Unknown labels cannot cite a supporting label case')
            else:
                if evidence_case_id not in source_map[key[0]]:
                    raise ValueError('Determinate label needs a source case from the same candidate')
                if source_cases[evidence_case_id]['expected'] != label['status']:
                    raise ValueError('Matrix status disagrees with referenced source label: ' + evidence_case_id)
            labels[key] = label
        if set(labels) != expected_keys:
            raise ValueError('Matrix labels must cover every candidate-condition pair')
    if not task_ids:
        raise ValueError('Matrix dataset has no tasks')
    return raw, source_cases


def _evidence_support(label, report, source_cases):
    evidence_by_id = {item.get('id'): item for item in report.get('evidence', []) if item.get('id')}
    sources_by_id = {item.get('id'): item for item in report.get('sources', []) if item.get('id')}
    source_case = source_cases[label['evidence_case_id']]
    accepted = source_case['accepted']
    valid_ids = []
    wrong_target = 0
    invalid_reference = 0
    supported = False
    for evidence_id in label.get('_submitted_evidence_ids', []):
        evidence = evidence_by_id.get(evidence_id)
        if not evidence:
            invalid_reference += 1
            continue
        source = sources_by_id.get(evidence.get('source_id'))
        if (evidence.get('requirement_id') != label['requirement_id'] or not source
                or source.get('repository') != label['repository']):
            wrong_target += 1
            continue
        quote = evidence.get('quote', '')
        if not quote or quote not in source.get('text', ''):
            invalid_reference += 1
            continue
        valid_ids.append(evidence_id)
        if any(fragment and fragment in quote for fragment in accepted):
            supported = True
    return bool(valid_ids), supported, wrong_target, invalid_reference


def score_task(task, report, source_cases):
    expected = {(item['repository'], item['requirement_id']): item for item in task['labels']}
    actual = {}
    duplicates = []
    for assessment in report.get('assessments', []):
        key = (assessment.get('repository'), assessment.get('requirement_id'))
        if key in actual:
            duplicates.append(key)
        actual[key] = assessment
    expected_keys, actual_keys = set(expected), set(actual)
    per_cell = []
    wrong_target_evidence = invalid_evidence = 0
    for key, label in expected.items():
        assessment = actual.get(key)
        status = assessment.get('status') if assessment else None
        status_correct = status == label['status']
        evidence_ids = list(assessment.get('evidence_ids') or []) if assessment else []
        evidence_label = dict(label, _submitted_evidence_ids=evidence_ids)
        exact_evidence, evidence_supported, wrong, invalid = _evidence_support(evidence_label, report, source_cases) if label['status'] != 'unknown' else (False, not evidence_ids and status_correct, 0, 0)
        wrong_target_evidence += wrong
        invalid_evidence += invalid
        per_cell.append({
            'repository': key[0], 'requirement_id': key[1],
            'expected_status': label['status'], 'actual_status': status,
            'status_correct': status_correct, 'evidence_present': exact_evidence,
            'evidence_supported': evidence_supported,
            'strict_grounded_correct': status_correct and evidence_supported,
        })
    total = len(expected)
    covered_candidates = sum(all((repo, req['id']) in actual for req in task['requirements']) for repo in task['candidates'])
    covered_conditions = sum(all((repo, req['id']) in actual for repo in task['candidates']) for req in task['requirements'])
    correct_cells = sum(row['status_correct'] for row in per_cell)
    strict_grounded_cells = sum(row['strict_grounded_correct'] for row in per_cell)
    return {
        'task_id': task['id'],
        'expected_cells': total,
        'reported_cells': len(actual),
        'missing_cells': [list(key) for key in sorted(expected_keys - actual_keys)],
        'extra_cells': [list(key) for key in sorted(actual_keys - expected_keys)],
        'duplicate_cells': [list(key) for key in duplicates],
        'candidate_coverage': covered_candidates / len(task['candidates']),
        'condition_coverage': covered_conditions / len(task['requirements']),
        'candidates_covered': covered_candidates,
        'candidates_expected': len(task['candidates']),
        'conditions_covered': covered_conditions,
        'conditions_expected': len(task['requirements']),
        'correct_cells': correct_cells,
        'strict_grounded_cells': strict_grounded_cells,
        'status_accuracy': correct_cells / total,
        'strict_grounded_accuracy': strict_grounded_cells / total,
        'wrong_target_evidence': wrong_target_evidence,
        'invalid_evidence_references': invalid_evidence,
        'cells': per_cell,
        'cost': _cost(report),
    }


def _cost(report):
    metrics = report.get('metrics') or {}
    usage = metrics.get('tokens') or metrics.get('token_usage') or report.get('tokens') or report.get('token_usage') or {}
    return {
        'model_requests': metrics.get('model_requests', metrics.get('requests')),
        'total_tokens': usage.get('total_tokens', metrics.get('total_tokens')),
        'elapsed_seconds': metrics.get('elapsed_seconds', metrics.get('seconds', report.get('seconds'))),
    }


def evaluate(dataset_path, submission_path):
    dataset, source_cases = load_dataset(dataset_path)
    submission = json.loads(Path(submission_path).read_text(encoding='utf-8'))
    reports = submission.get('tasks') if isinstance(submission, dict) else None
    if reports is None:
        reports = [submission]
    report_by_id = {}
    for report in reports:
        task_id = report.get('task_id', report.get('id'))
        if task_id in report_by_id:
            raise ValueError('Submission contains duplicate task report: ' + str(task_id))
        report_by_id[task_id] = report
    rows = []
    tasks_by_id = {task['id']: task for task in dataset['tasks']}
    for task_id, report in report_by_id.items():
        if task_id not in tasks_by_id:
            raise ValueError('Submission contains unknown task: ' + str(task_id))
    for task in dataset['tasks']:
        report = report_by_id.get(task['id'])
        if report is None:
            continue
        rows.append(score_task(task, report, source_cases))
    if not rows:
        raise ValueError('Submission contains no known matrix task reports')
    cost_fields = ('model_requests', 'total_tokens', 'elapsed_seconds')
    cost_totals = {}
    for field in cost_fields:
        known = [row['cost'][field] for row in rows if row['cost'][field] is not None]
        cost_totals[field] = {'known_task_reports': len(known), 'total_task_reports': len(rows),
                              'sum': sum(known) if known else None}
    cell_total = sum(row['expected_cells'] for row in rows)
    candidate_total = sum(row['candidates_expected'] for row in rows)
    condition_total = sum(row['conditions_expected'] for row in rows)
    return {
        'benchmark_id': dataset['benchmark_id'],
        'annotation_status': dataset['annotation_status'],
        'dataset_sha256': hashlib.sha256(Path(dataset_path).read_bytes()).hexdigest(),
        'submission': str(submission_path),
        'tasks_scored': len(rows),
        'summary': {
            'status_accuracy': sum(row['correct_cells'] for row in rows) / cell_total,
            'strict_grounded_accuracy': sum(row['strict_grounded_cells'] for row in rows) / cell_total,
            'cells_expected': cell_total,
            'candidate_coverage': sum(row['candidates_covered'] for row in rows) / candidate_total,
            'candidates_expected': candidate_total,
            'condition_coverage': sum(row['conditions_covered'] for row in rows) / condition_total,
            'conditions_expected': condition_total,
            'cost': cost_totals,
        },
        'limitations': [
            'Matrix labels are provisional and have not been independently reviewed.',
            'Unknown means not established by the frozen source corpus, not proof of absence.',
            'Exact accepted-quote matching is a strict proxy for evidence support, not semantic adjudication.',
            'Missing provider usage remains null; costs are reported only when present in the submitted report.',
        ],
        'tasks': rows,
    }


def export_requests(dataset):
    """Return model-facing task requests without labels or source-case references."""
    return [{'task_id': task['id'], 'request': {
        'question': task['question'],
        'requirements': task['requirements'],
        'repositories': task['candidates'],
        'mode': 'deepseek',
    }} for task in dataset['tasks']]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dataset', type=Path, default=DATASET)
    parser.add_argument('--submission', type=Path)
    parser.add_argument('--output', type=Path)
    parser.add_argument('--export-requests', type=Path,
                        help='Write model-facing task requests without expected labels')
    args = parser.parse_args()
    dataset, _ = load_dataset(args.dataset)
    if args.export_requests:
        rendered = json.dumps(export_requests(dataset), ensure_ascii=False, indent=2) + '\n'
        args.export_requests.parent.mkdir(parents=True, exist_ok=True)
        args.export_requests.write_text(rendered, encoding='utf-8')
        print(json.dumps({'exported_tasks': len(dataset['tasks']), 'path': str(args.export_requests),
                          'labels_included': False}, ensure_ascii=False))
        return
    elif args.submission:
        result = evaluate(args.dataset, args.submission)
    else:
        result = {'benchmark_id': dataset['benchmark_id'], 'tasks': len(dataset['tasks']),
                  'matrix_cells': sum(len(t['candidates']) * len(t['requirements']) for t in dataset['tasks']),
                  'annotation_status': dataset['annotation_status'], 'model_calls': 0}
    rendered = json.dumps(result, ensure_ascii=False, indent=2)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered + '\n', encoding='utf-8')
    print(rendered)


if __name__ == '__main__':
    main()
