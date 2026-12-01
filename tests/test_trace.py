import json
import os
import unittest

from helpers import CLEAN, TempDirCase, file_args, run
from vkit.trace import build_matrix, find


def ids(findings, code):
    return [f["subject"] for f in findings if f["id"] == code]


class TraceTest(TempDirCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.data = self.load(self.sample())
        self.rows = build_matrix(self.data)
        self.findings = find(self.data)

    def row(self, req_id, test_id):
        return next(r for r in self.rows if r["req_id"] == req_id and r["test_id"] == test_id)

    def test_status_values(self):
        self.assertEqual(self.row("REQ-001", "TC-001")["status"], "PASS")
        self.assertEqual(self.row("REQ-003", "TC-004")["status"], "FAIL")
        self.assertEqual(self.row("REQ-010", "TC-012")["status"], "NOT RUN")
        self.assertEqual(self.row("REQ-009", "")["status"], "NO TEST")
        self.assertEqual(len(self.rows), 13)

    def test_latest_run_by_date(self):
        row = self.row("REQ-003", "TC-004")
        self.assertEqual((row["last_outcome"], row["runs"], row["samples_tested"], row["failures"]), ("fail", 2, 6, 1))

    def test_latest_run_ties_use_highest_run_id(self):
        results = CLEAN["results"] + "TC-001,R10,150,3,1,fail,Tester A,2026-01-10\n" \
                                     "TC-001,R9,150,3,0,pass,Tester A,2026-01-10\n"
        rows = build_matrix(self.load(self.write_set(results=results)))
        self.assertEqual(rows[0]["last_outcome"], "fail")

    def test_multi_req_test(self):
        self.assertEqual(self.row("REQ-006", "TC-007")["status"], "PASS")
        self.assertEqual(self.row("REQ-010", "TC-007")["limit"], "207 to 253 V")

    def test_vk001(self):
        self.assertEqual(ids(self.findings, "VK001"), ["REQ-009"])

    def test_vk002(self):
        self.assertEqual(ids(self.findings, "VK002"), ["TC-011"])
        self.assertIn("REQ-099", self.findings[1]["message"])

    def test_vk011(self):
        self.assertEqual(ids(self.findings, "VK011"), ["TC-006"])

    def test_trace_outputs(self):
        paths = self.sample()
        code, out, _ = run("trace", *file_args(paths), "--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(len(json.loads(out)["matrix"]), 13)
        for ext in ("csv", "md"):
            target = os.path.join(self.tmp, f"matrix.{ext}")
            self.assertEqual(run("trace", *file_args(paths), "--out", target)[0], 1)
            with open(target, encoding="utf-8") as handle:
                self.assertIn("req_id", handle.readline())
        self.assertEqual(run("trace", *file_args(self.write_set()))[0], 0)


if __name__ == "__main__":
    unittest.main()
