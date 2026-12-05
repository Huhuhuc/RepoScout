import copy
import unittest
from reposcout.reflection import reflect


def sample():
    return {"request": {"repositories": ["fixture/demo"]},
            "requirements": [{"id": "R1", "text": "Feature"}],
            "assessments": [{"repository": "fixture/demo", "requirement_id": "R1", "status": "supported",
                             "evidence_ids": ["E1"], "evidence_basis": "explicit_statement"}],
            "sources": [{"id": "S1", "repository": "fixture/demo", "text": "Feature exists"}],
            "evidence": [{"id": "E1", "source_id": "S1", "requirement_id": "R1", "quote": "Feature exists"}]}


class ReflectionTests(unittest.TestCase):
    def test_ambiguous_identities_are_rejected_instead_of_overwritten(self):
        for key in ('requirements', 'assessments', 'sources', 'evidence'):
            with self.subTest(key=key):
                report = sample()
                report[key].append(copy.deepcopy(report[key][0]))
                before = copy.deepcopy(report)
                with self.assertRaisesRegex(ValueError, 'Duplicate'):
                    reflect(report, [])
                self.assertEqual(report, before)

    def test_invalid_status_and_reference_shape_cannot_pass_review(self):
        for change in ({'status': 'verified'}, {'evidence_ids': 'E1'}, {'evidence_ids': [None]}):
            report = sample()
            report['assessments'][0].update(change)
            with self.assertRaises(ValueError):
                reflect(report, [])

    def test_five_gap_types(self):
        changes = [("missing_cell", lambda r: r.update(assessments=[])),
                   ("missing_evidence", lambda r: r['assessments'][0].update(evidence_ids=[])),
                   ("unsupported_basis", lambda r: r['assessments'][0].update(status='unsupported', evidence_basis='uncertain')),
                   ("conflict_evidence", lambda r: r['assessments'][0].update(status='conflict')),
                   ("unknown_ratio", lambda r: r['assessments'][0].update(status='unknown'))]
        for kind, change in changes:
            with self.subTest(kind=kind):
                report = sample(); change(report)
                gaps = reflect(report, [{'id':'demo','repository':'actual/demo','requirement':'Feature'}])['gaps']
                self.assertIn(kind, [g['kind'] for g in gaps])
                self.assertEqual(gaps[0]['case_ids'], ['demo'])

    def test_deterministic_and_no_mutation(self):
        report = sample(); before = copy.deepcopy(report)
        self.assertEqual(reflect(report, []), reflect(report, []))
        self.assertEqual(report, before)
        self.assertEqual(reflect(report, [])['gaps'], [])

    def test_invalid_reference(self):
        report = sample(); report['sources'][0]['repository'] = 'other'
        self.assertIn('invalid_reference', [g['kind'] for g in reflect(report, [])['gaps']])

    def test_boundaries(self):
        for kwargs in [{'round':0}, {'round':True}, {'unknown_threshold':-1}, {'unknown_threshold':2}]:
            with self.assertRaises(ValueError): reflect(sample(), [], **kwargs)

    def test_other_cases_not_missing_cells(self):
        self.assertEqual(reflect(sample(), [{'id':'other','repository':'other','requirement':'Other'}])['gaps'], [])
