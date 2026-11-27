import copy
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from evals.matrix_eval import DATASET, SOURCE_DATASET, load_dataset
from evals.review_matrix import compare_reviews, export_packet, validate_review


class MatrixReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dataset, cls.source_cases = load_dataset(DATASET, SOURCE_DATASET)

    def reviewed_packet(self, reviewer_id, disagreements=False):
        packet = export_packet(reviewer_id=reviewer_id)
        packet['reviewed_at'] = '2026-11-26T12:00:00Z'
        labels = {(task['id'], label['repository'], label['requirement_id']): label
                  for task in self.dataset['tasks'] for label in task['labels']}
        docs = {doc['id']: doc for doc in packet['source_docs']}
        for index, decision in enumerate(packet['decisions']):
            label = labels[(decision['task_id'], decision['repository'], decision['requirement_id'])]
            status = label['status']
            if disagreements and index == 0:
                status = 'unknown' if status != 'unknown' else 'supported'
            decision['status'] = status
            decision['rationale'] = 'Reviewed against pinned repository sources.'
            if label['evidence_case_id']:
                case = self.source_cases[label['evidence_case_id']]
                quote = case['accepted'][0]
                source = next(s for s in case['sources'] if quote in s['text'])
                document = next(doc for doc in packet['source_docs']
                                if doc['repository'] == decision['repository'] and doc['sha256'] == source['sha256'])
                decision['evidence'] = [{'source_id': document['id'], 'quote': quote}]
        return packet

    def test_packet_contains_all_sources_and_full_blind_matrix(self):
        packet = export_packet(reviewer_id='reviewer-a')
        self.assertEqual(len(packet['decisions']), 18)
        self.assertTrue(packet['source_docs'])
        self.assertTrue(all(item['status'] is None and item['evidence'] == [] for item in packet['decisions']))
        serialized = json.dumps(packet)
        self.assertNotIn('evidence_case_id', serialized)
        self.assertNotIn('assistant_provisional', serialized)
        self.assertNotIn('labels', serialized)

    def test_complete_independent_review_validates_exact_source_quotes(self):
        packet = self.reviewed_packet('reviewer-a')
        result = validate_review(packet)
        self.assertEqual(result['decisions'], 18)
        self.assertEqual(result['integrity'], 'passed')

    def test_missing_decision_fabricated_quote_and_wrong_candidate_are_rejected(self):
        packet = self.reviewed_packet('reviewer-a')
        with self.assertRaisesRegex(ValueError, 'missing matrix decisions'):
            validate_review({**packet, 'decisions': packet['decisions'][:-1]})
        determinate = next(d for d in packet['decisions'] if d['evidence'])
        bad_quote = copy.deepcopy(packet)
        next(d for d in bad_quote['decisions'] if d['evidence'])['evidence'][0]['quote'] = 'invented quote'
        with self.assertRaisesRegex(ValueError, 'exactly match'):
            validate_review(bad_quote)
        wrong_repo = copy.deepcopy(packet)
        target = next(d for d in wrong_repo['decisions'] if d['evidence'])
        citation = target['evidence'][0]
        document = next(doc for doc in wrong_repo['source_docs'] if doc['repository'] != target['repository'])
        citation['source_id'] = document['id']
        citation['quote'] = document['text'][:40]
        with self.assertRaisesRegex(ValueError, 'same candidate'):
            validate_review(wrong_repo)

    def test_two_reviewer_agreement_and_disagreement_are_reported_without_adjudication(self):
        first = self.reviewed_packet('reviewer-a')
        second = self.reviewed_packet('reviewer-b')
        agreement = compare_reviews(first, second)
        self.assertEqual(agreement['status_agreement'], 1)
        self.assertEqual(agreement['disagreement_count'], 0)
        second = self.reviewed_packet('reviewer-b', disagreements=True)
        comparison = compare_reviews(first, second)
        self.assertEqual(comparison['status_agreement'], 17 / 18)
        self.assertEqual(comparison['disagreement_count'], 1)
        self.assertIn('does not change benchmark labels', comparison['interpretation'])

    def test_same_reviewer_or_different_source_snapshot_cannot_be_compared(self):
        first = self.reviewed_packet('reviewer-a')
        with self.assertRaisesRegex(ValueError, 'different reviewer_id'):
            compare_reviews(first, copy.deepcopy(first))
        second = self.reviewed_packet('reviewer-b')
        second['source_dataset_sha256'] = '0' * 64
        with self.assertRaisesRegex(ValueError, 'source_dataset_sha256'):
            compare_reviews(first, second)

    def test_review_requires_rationale_and_evidence_for_determinate_labels(self):
        packet = self.reviewed_packet('reviewer-a')
        packet['decisions'][0]['rationale'] = ''
        with self.assertRaisesRegex(ValueError, 'brief rationale'):
            validate_review(packet)
        packet = self.reviewed_packet('reviewer-a')
        determinate = next(d for d in packet['decisions'] if d['status'] != 'unknown')
        determinate['evidence'] = []
        with self.assertRaisesRegex(ValueError, 'need exact source evidence'):
            validate_review(packet)
        packet = self.reviewed_packet('reviewer-a')
        packet['reviewed_at'] = 'not-a-date'
        with self.assertRaisesRegex(ValueError, 'ISO-8601'):
            validate_review(packet)

    def test_cli_exports_blinded_packet(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'review.json'
            result = subprocess.run([sys.executable, '-m', 'evals.review_matrix', '--export', str(path),
                                     '--reviewer-id', 'reviewer-cli'], cwd=Path(__file__).parents[1],
                                    capture_output=True, text=True, encoding='utf-8',
                                    env={**os.environ, 'PYTHONIOENCODING': 'utf-8'})
            self.assertEqual(result.returncode, 0, result.stderr)
            packet = json.loads(path.read_text(encoding='utf-8'))
            self.assertEqual(packet['reviewer_id'], 'reviewer-cli')
            self.assertEqual(len(packet['decisions']), 18)
            self.assertNotIn('evidence_case_id', path.read_text(encoding='utf-8'))


if __name__ == '__main__':
    unittest.main()
