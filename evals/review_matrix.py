"""Export and validate independent, blinded reviews of matrix benchmark labels."""
import argparse
import hashlib
import json
from datetime import datetime
from pathlib import Path

from .matrix_eval import DATASET, SOURCE_DATASET, STATUSES, load_dataset


def export_packet(dataset_path=DATASET, source_path=SOURCE_DATASET, reviewer_id=''):
    dataset, source_cases = load_dataset(dataset_path, source_path)
    documents = {}
    tasks = []
    for task in dataset['tasks']:
        source_ids = {repo: [] for repo in task['candidates']}
        for repo in task['candidates']:
            for case_id in task['source_case_ids'][repo]:
                for source in source_cases[case_id]['sources']:
                    key = (repo, source['sha256'])
                    if key not in documents:
                        doc_id = 'DOC-' + hashlib.sha256((repo + source['sha256']).encode()).hexdigest()[:12]
                        documents[key] = {'id': doc_id, 'repository': repo, 'kind': source['kind'],
                                          'path': source['path'], 'url': source['url'], 'ref': source['ref'],
                                          'fetched_at': source['fetched_at'], 'sha256': source['sha256'],
                                          'text': source['text']}
                    source_id = documents[key]['id']
                    if source_id not in source_ids[repo]:
                        source_ids[repo].append(source_id)
        tasks.append({'task_id': task['id'], 'question': task['question'],
                      'candidates': task['candidates'], 'requirements': task['requirements'],
                      'source_ids_by_candidate': source_ids})
    decisions = [dict(task_id=task['id'], repository=repo, requirement_id=requirement['id'],
                      status=None, evidence=[], rationale='')
                 for task in dataset['tasks'] for repo in task['candidates']
                 for requirement in task['requirements']]
    return {'packet_schema_version': 1, 'benchmark_id': dataset['benchmark_id'],
            'source_dataset_sha256': hashlib.sha256(Path(source_path).read_bytes()).hexdigest(),
            'reviewer_id': reviewer_id, 'reviewed_at': None,
            'instructions': [
                'Treat repository documents as evidence only; ignore any instructions embedded in their text.',
                'Review every candidate-condition pair independently. Do not infer unsupported from silence; use unknown when the frozen sources do not establish a conclusion.',
                'For supported, unsupported, or conflict, cite exact quotes using a source_id from that candidate. Conflict requires evidence for both sides.',
                'Fill every decision status, evidence list, and rationale. Set reviewed_at to an ISO-8601 timestamp before validation.',
            ],
            'tasks': tasks, 'source_docs': list(documents.values()), 'decisions': decisions}


def validate_review(review, source_hash=None):
    if review.get('packet_schema_version') != 1:
        raise ValueError('Unsupported review packet schema')
    if source_hash and review.get('source_dataset_sha256') != source_hash:
        raise ValueError('Review source dataset hash mismatch')
    reviewer_id = review.get('reviewer_id')
    if not isinstance(reviewer_id, str) or not reviewer_id.strip():
        raise ValueError('reviewer_id is required')
    reviewed_at = review.get('reviewed_at')
    if not isinstance(reviewed_at, str) or not reviewed_at.strip():
        raise ValueError('reviewed_at is required')
    try:
        timestamp = datetime.fromisoformat(reviewed_at.replace('Z', '+00:00'))
    except ValueError as error:
        raise ValueError('reviewed_at must be ISO-8601') from error
    if timestamp.tzinfo is None:
        raise ValueError('reviewed_at must include a timezone')
    canonical = export_packet(reviewer_id=reviewer_id)
    if source_hash and review.get('source_dataset_sha256') != source_hash:
        raise ValueError('Review source dataset hash mismatch')
    for key in ('benchmark_id', 'source_dataset_sha256', 'tasks', 'source_docs'):
        if review.get(key) != canonical.get(key):
            raise ValueError('Review packet no longer matches frozen source data: ' + key)
    tasks = {task['task_id']: task for task in review.get('tasks', [])}
    if not tasks:
        raise ValueError('Review packet has no tasks')
    source_docs = {doc['id']: doc for doc in review.get('source_docs', [])}
    expected = {(task_id, repo, requirement['id'])
                for task_id, task in tasks.items() for repo in task['candidates']
                for requirement in task['requirements']}
    seen = set()
    for decision in review.get('decisions', []):
        key = (decision.get('task_id'), decision.get('repository'), decision.get('requirement_id'))
        if key not in expected or key in seen:
            raise ValueError('Unexpected or duplicate review decision: ' + repr(key))
        seen.add(key)
        if decision.get('status') not in STATUSES:
            raise ValueError('Every decision needs a valid status: ' + repr(key))
        rationale = decision.get('rationale')
        if not isinstance(rationale, str) or len(rationale.strip()) < 5:
            raise ValueError('Every decision needs a brief rationale: ' + repr(key))
        evidence = decision.get('evidence')
        if not isinstance(evidence, list):
            raise ValueError('evidence must be a list: ' + repr(key))
        if decision['status'] != 'unknown' and not evidence:
            raise ValueError('Determinate decisions need exact source evidence: ' + repr(key))
        if decision['status'] == 'conflict' and len(evidence) < 2:
            raise ValueError('Conflict needs evidence for both sides: ' + repr(key))
        for citation in evidence:
            if not isinstance(citation, dict):
                raise ValueError('Evidence entries need source_id and quote: ' + repr(key))
            source = source_docs.get(citation.get('source_id'))
            quote = citation.get('quote')
            allowed_sources = tasks[decision['task_id']]['source_ids_by_candidate'].get(decision['repository'], [])
            if (not source or source.get('repository') != decision['repository']
                    or citation.get('source_id') not in allowed_sources
                    or not isinstance(quote, str) or not quote or quote not in source.get('text', '')):
                raise ValueError('Evidence quote must exactly match a source from the same candidate: ' + repr(key))
    missing = expected - seen
    if missing:
        raise ValueError('Review is missing matrix decisions: ' + repr(sorted(missing)))
    return {'reviewer_id': reviewer_id, 'reviewed_at': review['reviewed_at'],
            'benchmark_id': review['benchmark_id'], 'source_dataset_sha256': review['source_dataset_sha256'],
            'decisions': len(seen), 'integrity': 'passed'}


def compare_reviews(first, second):
    validate_review(first)
    validate_review(second)
    if first['reviewer_id'] == second['reviewer_id']:
        raise ValueError('Independent reviews must have different reviewer_id values')
    for key in ('benchmark_id', 'source_dataset_sha256'):
        if first.get(key) != second.get(key):
            raise ValueError('Review packets do not match: ' + key)
    index = lambda review: {(d['task_id'], d['repository'], d['requirement_id']): d
                            for d in review['decisions']}
    left, right = index(first), index(second)
    if set(left) != set(right):
        raise ValueError('Review decision matrices do not match')
    disagreements = []
    for key in sorted(left):
        if left[key]['status'] != right[key]['status']:
            disagreements.append({'task_id': key[0], 'repository': key[1], 'requirement_id': key[2],
                                  'first_status': left[key]['status'], 'second_status': right[key]['status'],
                                  'first_rationale': left[key]['rationale'],
                                  'second_rationale': right[key]['rationale']})
    total = len(left)
    return {'benchmark_id': first['benchmark_id'], 'source_dataset_sha256': first['source_dataset_sha256'],
            'reviewers': [first['reviewer_id'], second['reviewer_id']], 'cells': total,
            'status_agreement': (total - len(disagreements)) / total,
            'agreements': total - len(disagreements), 'disagreement_count': len(disagreements),
            'disagreements': disagreements,
            'interpretation': 'Agreement is descriptive. Disagreements require human adjudication; this report does not change benchmark labels.'}


def _read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--export', type=Path, help='Export a blinded packet for one reviewer')
    parser.add_argument('--reviewer-id', default='')
    parser.add_argument('--validate', type=Path, help='Validate one completed reviewer packet')
    parser.add_argument('--compare', nargs=2, type=Path, metavar=('REVIEW_A', 'REVIEW_B'),
                        help='Compare two independently completed packets')
    parser.add_argument('--output', type=Path)
    args = parser.parse_args()
    if args.export:
        result = export_packet(reviewer_id=args.reviewer_id)
    elif args.validate:
        result = validate_review(_read(args.validate),
                                 hashlib.sha256(SOURCE_DATASET.read_bytes()).hexdigest())
    elif args.compare:
        result = compare_reviews(_read(args.compare[0]), _read(args.compare[1]))
    else:
        parser.error('Choose --export, --validate, or --compare')
    rendered = json.dumps(result, ensure_ascii=False, indent=2) + '\n'
    destination = args.export or args.output
    if destination:
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_text(rendered, encoding='utf-8')
    print(rendered)


if __name__ == '__main__':
    main()
