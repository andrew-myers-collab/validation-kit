import json
import os
import unittest

from helpers import TempDirCase, file_args, run
from helpers2 import cap_doc, write_json

LIMITS_TEXT = ("param_id,req_id,name,unit,lower,upper,nominal,limit_text\n"
               "P-01,REQ-001,Temperature,degC,148,152,150,ignored when bounds exist\n"
               "P-02,REQ-002,Peel strength,N,,,,Pass the peel test per DEMO-WI-1\n")
LIMITS_PLAIN = ("param_id,req_id,name,unit,lower,upper,nominal\n"
                "P-01,REQ-001,Temperature,degC,148,152,150\n"
                "P-02,REQ-002,Peel strength,N,,,\n")


class LimitTextTest(TempDirCase, unittest.TestCase):
    def protocol(self, paths, stage="PQ", *extra):
        out = os.path.join(self.tmp, "proto")
        run("protocol", "--requirements", paths["requirements"], "--limits", paths["limits"],
            "--tests", paths["tests"], "--stage", stage, "--out", out, *extra)
        with open(os.path.join(out, f"protocol-{stage}.md"), encoding="utf-8") as handle:
            return handle.read()

    def test_text_shown_in_matrix(self):
        paths = self.write_set(limits=LIMITS_TEXT)
        code, out, _ = run("trace", *file_args(paths), "--format", "json")
        limits = {r["param_id"]: r["limit"] for r in json.loads(out)["matrix"]}
        self.assertEqual(limits["P-02"], "Pass the peel test per DEMO-WI-1")
        self.assertEqual(limits["P-01"], "148 to 152 degC")  # a bound wins over the text

    def test_text_shown_in_protocol_acceptance_table(self):
        text = self.protocol(self.write_set(limits=LIMITS_TEXT))
        table = text.split("## Acceptance Criteria")[1].split("## Test Procedure")[0]
        self.assertIn("Limit text", table)
        self.assertIn("Pass the peel test per DEMO-WI-1", table)
        self.assertIn("Pass the peel test per DEMO-WI-1", text.split("## Test Procedure")[1])
        self.assertNotIn("see requirement text", text)

    def test_absent_column_unchanged(self):
        paths = self.write_set(limits=LIMITS_PLAIN)
        text = self.protocol(paths)
        self.assertIn("see requirement text", text)
        self.assertNotIn("Limit text", text)
        self.assertIn("| Param | Name | Unit | Lower | Upper | Linked req |", text)
        _, out, _ = run("trace", *file_args(paths), "--format", "json")
        self.assertIn("see requirement text", [r["limit"] for r in json.loads(out)["matrix"]])


class ProtocolCapabilityTest(TempDirCase, unittest.TestCase):
    def protocol(self, stage, *extra):
        paths = self.write_set()
        out = os.path.join(self.tmp, "proto")
        run("protocol", "--requirements", paths["requirements"], "--limits", paths["limits"],
            "--tests", paths["tests"], "--stage", stage, "--out", out, "--date", "2026-01-31", *extra)
        with open(os.path.join(out, f"protocol-{stage}.md"), encoding="utf-8") as handle:
            return handle.read()

    def test_row_present_for_stage_tests(self):
        cap = write_json(self.tmp, "cap.json", cap_doc())
        text = self.protocol("OQ", "--capability", cap)
        table = text.split("## Acceptance Criteria")[1].split("## Test Procedure")[0]
        self.assertIn("| P-01 | Process capability |", table)
        self.assertIn("Cpk >= 1.33", table)
        self.assertIn("cpk 1.667, n = 60", table)
        self.assertIn("Prior evidence", table)

    def test_row_absent_for_other_stage_and_cpk_min(self):
        cap = write_json(self.tmp, "cap.json", cap_doc())
        text = self.protocol("OQ", "--capability", cap, "--cpk-min", "1.67")
        self.assertIn("Cpk >= 1.67", text)
        self.assertNotIn("| P-02 | Process capability |", text)  # P-02 is tested in PQ only
        pq = self.protocol("PQ", "--capability", cap)
        self.assertIn("| P-02 | Process capability |", pq)
        self.assertNotIn("| P-01 | Process capability |", pq)

    def test_unchanged_without_flag(self):
        cap = write_json(self.tmp, "cap.json", cap_doc())
        plain = self.protocol("OQ")
        self.assertNotIn("Process capability", plain)
        self.assertNotIn("Prior evidence", plain)
        self.assertNotEqual(plain, self.protocol("OQ", "--capability", cap))
        bad = write_json(self.tmp, "bad.json", cap_doc(schema="x"))
        paths = self.write_set()
        code = run("protocol", "--requirements", paths["requirements"], "--limits", paths["limits"],
                   "--tests", paths["tests"], "--stage", "OQ", "--out", self.tmp, "--capability", bad)[0]
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
