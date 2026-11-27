import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evals.matrix_eval import DATASET, SOURCE_DATASET, evaluate, export_requests, load_dataset, score_task


class MatrixEvaluationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset, cls.source_cases = load_dataset(DATASET, SOURCE_DATASET)

    def test_frozen_matrix_has_complete_candidate_condition_products(self):
        self.assertEqual(len(self.dataset['tasks']), 2)
        self.assertEqual(sum(len(t['candidates']) * len(t['requirements']) for t in self.dataset['tasks']), 18)
        for task in self.dataset['tasks']:
            self.assertEqual(len(task['labels']), len(task['candidates']) * len(task['requirements']))

    def test_source_dataset_hash_is_line_ending_independent(self):
        source_bytes = SOURCE_DATASET.read_bytes().replace(b'\r\n', b'\n')
        with tempfile.TemporaryDirectory() as directory:
            for name, content in (
                ('lf.json', source_bytes),
                ('crlf.json', source_bytes.replace(b'\n', b'\r\n')),
            ):
                source_path = Path(directory) / name
                source_path.write_bytes(content)
                dataset, cases = load_dataset(DATASET, source_path)
                self.assertEqual(len(dataset['tasks']), 2)
                self.assertEqual(len(cases), 12)

    def test_scores_correct_grounded_matrix_and_costs(self):
        task = self.dataset['tasks'][0]
        report = {'task_id': task['id'], 'sources': [], 'evidence': [], 'assessments': [],
                  'metrics': {'model_requests': 8, 'tokens': {'total_tokens': 1200}, 'elapsed_seconds': 9.5}}
        for label in task['labels']:
            assessment = {'repository': label['repository'], 'requirement_id': label['requirement_id'],
                          'status': label['status'], 'evidence_ids': []}
            evidence_case_id = label['evidence_case_id']
            if evidence_case_id:
                case = self.source_cases[evidence_case_id]
                quote = case['accepted'][0]
                source = next(s for s in case['sources'] if quote in s['text'])
                source_id, evidence_id = f"source-{evidence_case_id}", f"evidence-{evidence_case_id}"
                report['sources'].append({'id': source_id, 'repository': label['repository'], 'text': source['text']})
                report['evidence'].append({'id': evidence_id, 'source_id': source_id,
                                           'requirement_id': label['requirement_id'], 'quote': quote})
                assessment['evidence_ids'].append(evidence_id)
            report['assessments'].append(assessment)
        result = score_task(task, report, self.source_cases)
        self.assertEqual(result['status_accuracy'], 1)
        self.assertEqual(result['strict_grounded_accuracy'], 1)
        self.assertEqual(result['candidate_coverage'], 1)
        self.assertEqual(result['cost']['total_tokens'], 1200)

    def test_wrong_candidate_evidence_is_not_grounded(self):
        task = self.dataset['tasks'][0]
        label = next(l for l in task['labels'] if l['evidence_case_id'])
        wrong_repo = next(repo for repo in task['candidates'] if repo != label['repository'])
        case = self.source_cases[label['evidence_case_id']]
        quote = case['accepted'][0]
        evidence_id = 'e1'
        report = {'assessments': [{'repository': label['repository'], 'requirement_id': label['requirement_id'],
                                   'status': label['status'], 'evidence_ids': [evidence_id]}],
                  'evidence': [{'id': evidence_id, 'source_id': 's1', 'requirement_id': label['requirement_id'], 'quote': quote}],
                  'sources': [{'id': 's1', 'repository': wrong_repo, 'text': quote}]}
        result = score_task(task, report, self.source_cases)
        cell = next(row for row in result['cells'] if row['repository'] == label['repository'] and row['requirement_id'] == label['requirement_id'])
        self.assertFalse(cell['strict_grounded_correct'])
        self.assertEqual(result['wrong_target_evidence'], 1)

    def test_wrong_condition_evidence_is_not_grounded(self):
        task = self.dataset['tasks'][0]
        label = next(l for l in task['labels'] if l['evidence_case_id'])
        case = self.source_cases[label['evidence_case_id']]
        quote = case['accepted'][0]
        report = {'assessments': [{'repository': label['repository'], 'requirement_id': label['requirement_id'],
                                   'status': label['status'], 'evidence_ids': ['e1']}],
                  'evidence': [{'id': 'e1', 'source_id': 's1', 'requirement_id': 'different-condition', 'quote': quote}],
                  'sources': [{'id': 's1', 'repository': label['repository'], 'text': quote}]}
        result = score_task(task, report, self.source_cases)
        cell = next(row for row in result['cells'] if row['repository'] == label['repository'] and row['requirement_id'] == label['requirement_id'])
        self.assertFalse(cell['strict_grounded_correct'])
        self.assertEqual(result['wrong_target_evidence'], 1)

    def test_missing_and_extra_cells_are_reported_and_unknown_usage_stays_null(self):
        task = self.dataset['tasks'][0]
        first = task['labels'][0]
        report = {'assessments': [{'repository': first['repository'], 'requirement_id': first['requirement_id'],
                                   'status': first['status'], 'evidence_ids': []},
                                  {'repository': 'other/repo', 'requirement_id': 'R99', 'status': 'unknown'}]}
        result = score_task(task, report, self.source_cases)
        self.assertEqual(len(result['missing_cells']), len(task['labels']) - 1)
        self.assertEqual(result['extra_cells'], [['other/repo', 'R99']])
        self.assertIsNone(result['cost']['total_tokens'])

    def test_cli_evaluation_writes_label_provenance_and_limits(self):
        task = self.dataset['tasks'][0]
        label = task['labels'][0]
        report = {'task_id': task['id'], 'assessments': [{'repository': label['repository'],
                  'requirement_id': label['requirement_id'], 'status': label['status'], 'evidence_ids': []}]}
        with tempfile.TemporaryDirectory() as directory:
            submission = Path(directory) / 'submission.json'
            submission.write_text(json.dumps(report), encoding='utf-8')
            scored = evaluate(DATASET, submission)
        self.assertEqual(scored['annotation_status'], 'assistant_provisional')
        self.assertIn('not been independently reviewed', scored['limitations'][0])

    def test_aggregate_accuracy_is_cell_weighted_and_duplicate_reports_fail(self):
        reports = []
        for task_index, task in enumerate(self.dataset['tasks']):
            assessments = []
            for label in task['labels']:
                status = label['status']
                if task_index == 1:
                    status = 'unknown' if status != 'unknown' else 'supported'
                assessments.append({'repository': label['repository'], 'requirement_id': label['requirement_id'],
                                    'status': status, 'evidence_ids': []})
            reports.append({'task_id': task['id'], 'assessments': assessments})
        with tempfile.TemporaryDirectory() as directory:
            submission = Path(directory) / 'submission.json'
            submission.write_text(json.dumps({'tasks': reports}), encoding='utf-8')
            scored = evaluate(DATASET, submission)
            self.assertEqual(scored['summary']['cells_expected'], 18)
            self.assertAlmostEqual(scored['summary']['status_accuracy'], 12 / 18)
            submission.write_text(json.dumps({'tasks': [reports[0], reports[0]]}), encoding='utf-8')
            with self.assertRaisesRegex(ValueError, 'duplicate task report'):
                evaluate(DATASET, submission)

    def test_exported_model_requests_do_not_leak_expected_labels(self):
        requests = export_requests(self.dataset)
        self.assertEqual(len(requests), 2)
        for item in requests:
            self.assertEqual(set(item), {'task_id', 'request'})
            self.assertNotIn('labels', item)
            self.assertNotIn('expected', json.dumps(item))
            self.assertIn('repositories', item['request'])

    def test_cli_export_writes_task_requests_to_requested_path(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'requests.json'
            result = subprocess.run([sys.executable, '-m', 'evals.matrix_eval',
                                     '--export-requests', str(path)], cwd=Path(__file__).parents[1],
                                    capture_output=True, text=True, encoding='utf-8',
                                    env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
            self.assertEqual(result.returncode, 0, result.stderr)
            data = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(len(data), 2)
            self.assertNotIn('labels', path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
