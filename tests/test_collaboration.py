import unittest
from test_reflection import sample
from reposcout.collaboration import run_collaborative_review
from reposcout.verifier import verify, VerificationResult, INDEPENDENT_MODEL


class CollaborationTests(unittest.TestCase):
    def test_four_stop_reasons(self):
        self.assertEqual(run_collaborative_review(sample(), [])['terminated_reason'], 'no_gaps')
        report=sample();report['assessments'][0]['evidence_ids']=[]
        for kwargs, reason in [({},'no_progress'),({'max_rounds':1},'max_rounds'),({'max_actions':0},'budget_exhausted')]:
            result=run_collaborative_review(report, [], **kwargs)
            self.assertEqual(result['terminated_reason'],reason)
            self.assertEqual(result['final_report'],report)
            self.assertEqual(result['budget']['model_requests'],0)
            self.assertTrue(result['budget']['offline'])
            self.assertEqual(result['gaps_resolved'],0)
            self.assertEqual([m['round'] for m in result['messages']],sorted(m['round'] for m in result['messages']))

    def test_verifier_contract_and_no_implicit_model(self):
        self.assertIs(INDEPENDENT_MODEL,False)
        self.assertFalse(verify(sample()).independent_model)
        with self.assertRaises(TypeError): VerificationResult([], independent_model=True)
        for kwargs in [{'runtime':object()}, {'allow_model':True}, {'runtime':object(),'service':object()}]:
            with self.assertRaises(ValueError): verify(sample(),**kwargs)
        def reviewer(report):
            report.clear()
            return VerificationResult([{'verdict':'objection'}])
        report=sample();report['assessments'][0]['evidence_ids']=[]
        result=run_collaborative_review(report,[],verifier=reviewer)
        self.assertEqual(result['false_positive_gaps'],0)
        self.assertTrue(result['objections'])
        self.assertEqual(result['final_report'],report)

    def test_budget_boundaries(self):
        for kwargs in [{'max_rounds':0},{'max_rounds':True},{'max_actions':-1}]:
            with self.assertRaises(ValueError):run_collaborative_review(sample(),[],**kwargs)
