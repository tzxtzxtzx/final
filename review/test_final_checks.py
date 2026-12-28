"""Run from the project root with python review/test_final_checks.py."""
import unittest
from final_checks import classify, verdict


class TestChecks(unittest.TestCase):
    def test_no_call(self):
        self.assertEqual(classify([], 1)['terminal'], 'no_call')

    def test_unseen_tail(self):
        r = classify([(2,'pass','A',0),(3,'unobserved','B',0)], 1)
        self.assertEqual((r['observed_pass'], r['terminal_pass']), (1,0))

    def test_repeat_is_not_pass(self):
        r = classify([(1,'pass','A',0),(4,'fail','A',1)], 3)
        self.assertEqual((r['pass_then_edit'],r['unrepeated_pass'],r['last_failure']), (1,0,1))

    def test_case(self):
        case = 'test_example (mod.Tests)'
        self.assertEqual(verdict('FAIL: '+case, case), '')
        self.assertEqual(verdict(case+' ... ok', case), 'ok')
        self.assertEqual(verdict('file.py::test_x FAILED [100%]', 'file.py::test_x'), 'FAILED')
        self.assertEqual(verdict('file.py::test_x[1] PASSED', 'file.py::test_x'), '')


if __name__ == '__main__':
    unittest.main()
