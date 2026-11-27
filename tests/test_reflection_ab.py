import unittest
from unittest.mock import patch
from evals.reflection_ab import evaluate, SCOPE, markdown
from evals.matrix_eval import score_task
from test_reflection import sample


class ComparisonTests(unittest.TestCase):
    def test_real_frozen_dataset_without_network(self):
        with patch('socket.socket.connect', side_effect=AssertionError('Network prohibited')):
            result=evaluate()
        self.assertEqual(result['scope'],SCOPE)
        self.assertEqual(result['schema_version'],1)
        self.assertEqual(len(result['rows']),72)
        for group in ['baseline','reflection','reflection+verifier']:
            self.assertEqual(sum(r['group']==group for r in result['rows']),24)
        self.assertEqual(result['model_requests'],0)
        self.assertTrue(all(r['false_positive_gaps']>=0 and r['independent_model'] is False for r in result['rows']))
        self.assertIn('Per-run details', markdown(result))
        self.assertEqual(len(result['hashes']),7)

    def test_scoring_positive_negative_control(self):
        report=sample()
        task={'id':'demo','candidates':['fixture/demo'],'requirements':report['requirements'],
              'labels':[{'repository':'fixture/demo','requirement_id':'R1','status':'supported','evidence_case_id':'demo'}]}
        cases={'demo':{'accepted':['Feature exists']}}
        self.assertEqual(score_task(task,report,cases)['strict_grounded_cells'],1)
        report['evidence'][0]['quote']='fabricated'
        self.assertEqual(score_task(task,report,cases)['strict_grounded_cells'],0)
