import json
import os
import unittest

from helpers import TempDirCase, run
from vkit.samplesize import success_run_n, zero_failure_n


class SampleSizeTest(TempDirCase, unittest.TestCase):
    def test_rule1_check_values(self):
        for c, r, n in ((0.95, 0.95, 59), (0.95, 0.99, 299), (0.90, 0.90, 22), (0.90, 0.95, 45)):
            self.assertEqual(zero_failure_n(c, r), n, (c, r))

    def test_rule2_one_failure(self):
        self.assertEqual(success_run_n(0.95, 0.95, 1), 93)

    def test_rule2_two_failures(self):
        self.assertEqual(success_run_n(0.95, 0.95, 2), 124)

    def test_c0_equals_rule1(self):
        for c, r in ((0.95, 0.95), (0.95, 0.99), (0.9, 0.9), (0.9, 0.95), (0.75, 0.5), (0.99, 0.999)):
            self.assertEqual(success_run_n(c, r, 0), zero_failure_n(c, r))

    def test_cli_prints_n(self):
        self.assertEqual(run("samplesize", "--confidence", 0.95, "--reliability", 0.95)[:2], (0, "59\n"))
        self.assertEqual(run("samplesize", "--confidence", 0.95, "--reliability", 0.95, "--failures", 1)[1], "93\n")

    def test_out_of_range_exit_2(self):
        for c, r in ((1.0, 0.9), (0.0, 0.9), (0.9, 1.0), (0.9, -0.1)):
            self.assertEqual(run("samplesize", "--confidence", c, "--reliability", r)[0], 2)
        self.assertEqual(run("samplesize", "--confidence", 0.9, "--reliability", 0.9, "--failures", -1)[0], 2)

    def test_n_over_limit_exit_2(self):
        self.assertEqual(run("samplesize", "--confidence", 0.99, "--reliability", 0.99999)[0], 2)

    def test_risk_lookup(self):
        self.assertEqual(run("samplesize", "--risk", "high")[1], "299\n")
        self.assertEqual(run("samplesize", "--risk", "medium")[1], "59\n")
        self.assertEqual(run("samplesize", "--risk", "low")[1], "22\n")

    def test_custom_risk_table(self):
        path = os.path.join(self.tmp, "risk.json")
        table = {"high": {"confidence": 0.90, "reliability": 0.95}, "medium": {"confidence": 0.9, "reliability": 0.9},
                 "low": {"confidence": 0.5, "reliability": 0.5}}
        with open(path, "w", encoding="utf-8") as handle:
            json.dump(table, handle)
        self.assertEqual(run("samplesize", "--risk", "high", "--risk-table", path)[1], "45\n")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertEqual(run("samplesize", "--risk", "high", "--risk-table", path)[0], 2)

    def test_json_output_shape(self):
        code, out, _ = run("samplesize", "--risk", "medium", "--failures", 1, "--format", "json")
        self.assertEqual(code, 0)
        self.assertEqual(json.loads(out), {"confidence": 0.95, "failures": 1, "n": 93, "reliability": 0.95,
                                           "risk": "medium"})
        self.assertEqual(out, json.dumps(json.loads(out), indent=2, sort_keys=True) + "\n")


if __name__ == "__main__":
    unittest.main()
