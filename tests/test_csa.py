import json
import os
import unittest

from helpers import TempDirCase, file_args, run
from helpers2 import req_csv, tests_csv
from vkit.csa import COLUMNS, plan
from vkit.inputs import load


class CsaTest(TempDirCase, unittest.TestCase):
    def make(self, reqs, tests, name="csa", extra=True):
        folder = os.path.join(self.tmp, name)
        os.makedirs(folder, exist_ok=True)
        paths = {}
        for kind, text in (("requirements", req_csv(*reqs, extra=extra)), ("tests", tests_csv(*tests))):
            paths[kind] = os.path.join(folder, f"{kind}.csv")
            with open(paths[kind], "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        return paths

    def rows(self, reqs, tests, extra=True):
        return {r["req_id"]: r for r in plan(load(self.make(reqs, tests, extra=extra)))}

    def test_rule1_impact_derived_or_set(self):
        rows = self.rows([("R1", "high", "", ""), ("R2", "medium", "", ""), ("R3", "low", "high", "")],
                         [("T1", "R1;R2;R3", "scripted")])
        self.assertEqual([rows[r]["csa_impact"] for r in ("R1", "R2", "R3")], ["high", "not-high", "high"])

    def test_rule2_approach(self):
        rows = self.rows([("R1", "high", "", ""), ("R2", "medium", "", ""), ("R3", "low", "", ""),
                          ("R4", "medium", "", "yes"), ("R5", "high", "high", "yes")],
                         [("T1", "R1;R2;R3;R4;R5", "scripted")])
        self.assertEqual([rows[r]["approach"] for r in ("R1", "R2", "R3", "R4", "R5")],
                         ["scripted", "limited-scripted", "unscripted", "vendor-record", "scripted"])

    def test_rule3_record_level(self):
        rows = self.rows([("R1", "high", "", ""), ("R2", "medium", "", ""), ("R3", "low", "", ""),
                          ("R4", "low", "", "yes")], [("T1", "R1;R2;R3;R4", "scripted")])
        self.assertEqual(rows["R1"]["record_level"], "steps, expected result, actual result, pass or fail, tester, date")
        self.assertEqual(rows["R2"]["record_level"], "objective evidence and a pass or fail statement")
        self.assertEqual(rows["R3"]["record_level"], "what was tested, issues found, conclusion, tester, date")
        self.assertEqual(rows["R4"]["record_level"], "assessment of the vendor record, reference, conclusion")

    def test_rule4_ok_when_no_gap(self):
        rows = self.rows([("R1", "high", "", "")], [("T1", "R1", "scripted")])
        self.assertEqual(rows["R1"]["gap"], "OK")
        self.assertEqual((rows["R1"]["tests"], rows["R1"]["scripted_tests"]), ("T1", "T1"))

    def test_rule1_to_4_without_new_columns(self):
        rows = self.rows([("R1", "high", "", ""), ("R2", "low", "", "")],
                         [("T1", "R1;R2", "scripted")], extra=False)
        self.assertEqual((rows["R1"]["approach"], rows["R2"]["approach"]), ("scripted", "unscripted"))

    def test_gap_no_test(self):
        rows = self.rows([("R1", "low", "", "")], [("T1", "R9", "scripted")])
        self.assertEqual(rows["R1"]["gap"], "NO_TEST")

    def test_gap_under_tested(self):
        rows = self.rows([("R1", "high", "", "")], [("T1", "R1", "unscripted")])
        self.assertEqual(rows["R1"]["gap"], "UNDER_TESTED")

    def test_gap_justify_and_joined_sorted(self):
        rows = self.rows([("R1", "high", "not-high", ""), ("R2", "high", "high", "")], [("T1", "R1", "scripted")])
        self.assertEqual(rows["R1"]["gap"], "JUSTIFY")
        self.assertEqual(rows["R2"]["gap"], "NO_TEST;UNDER_TESTED")

    def test_exit_codes(self):
        ok = self.make([("R1", "high", "", "")], [("T1", "R1", "scripted")], "ok")
        self.assertEqual(run("csa-plan", "--requirements", ok["requirements"], "--tests", ok["tests"])[0], 0)
        just = self.make([("R1", "high", "not-high", "")], [("T1", "R1", "unscripted")], "just")
        self.assertEqual(run("csa-plan", "--requirements", just["requirements"], "--tests", just["tests"])[0], 0)
        bad = self.make([("R1", "high", "", "")], [("T1", "R1", "unscripted")], "bad")
        self.assertEqual(run("csa-plan", "--requirements", bad["requirements"], "--tests", bad["tests"])[0], 1)
        weird = self.make([("R1", "high", "maybe", "")], [("T1", "R1", "scripted")], "weird")
        code, _, err = run("csa-plan", "--requirements", weird["requirements"], "--tests", weird["tests"])
        self.assertEqual(code, 2)
        self.assertIn("csa_impact", err)
        vend = self.make([("R1", "high", "", "perhaps")], [("T1", "R1", "scripted")], "vend")
        self.assertEqual(run("csa-plan", "--requirements", vend["requirements"], "--tests", vend["tests"])[0], 2)

    def test_output_columns_order_and_determinism(self):
        paths = self.make([("R10", "low", "", ""), ("R2", "low", "", ""), ("R1", "high", "", "")],
                          [("T1", "R1;R2;R10", "scripted")])
        args = ("csa-plan", "--requirements", paths["requirements"], "--tests", paths["tests"], "--format", "json")
        first = run(*args)
        self.assertEqual(first, run(*args))
        rows = json.loads(first[1])
        self.assertEqual([r["req_id"] for r in rows], ["R1", "R2", "R10"])
        self.assertEqual(list(rows[0]), sorted(COLUMNS))  # JSON keys are sorted
        csv_path, md_path = os.path.join(self.tmp, "p.csv"), os.path.join(self.tmp, "p.md")
        for path in (csv_path, md_path):
            run("csa-plan", "--requirements", paths["requirements"], "--tests", paths["tests"], "--out", path)
        with open(csv_path, encoding="utf-8", newline="") as handle:
            self.assertEqual(handle.readline(), ",".join(COLUMNS) + "\n")
        with open(md_path, encoding="utf-8") as handle:
            self.assertTrue(handle.readline().startswith("| req_id | risk"))
        self.assertEqual(run("csa-plan", "--requirements", paths["requirements"], "--tests", paths["tests"],
                             "--out", os.path.join(self.tmp, "p.txt"))[0], 2)

    def test_vk005_unchanged(self):
        # REQ-001 is high risk with csa_impact not-high and only an unscripted test: VK005 still fires.
        paths = self.write_set(requirements=req_csv(("REQ-001", "high", "not-high", "")),
                               tests=tests_csv(("TC-001", "REQ-001", "unscripted")))
        code, out, _ = run("check", *file_args(paths))
        self.assertIn("VK005 WARN REQ-001", out)

    def test_pack_csa_flag(self):
        paths = self.write_set()
        out = os.path.join(self.tmp, "pack")
        run("pack", *file_args(paths), "--out", out)
        self.assertFalse(os.path.exists(os.path.join(out, "csa-plan.csv")))
        run("pack", *file_args(paths), "--out", out, "--csa")
        with open(os.path.join(out, "csa-plan.csv"), encoding="utf-8") as handle:
            self.assertEqual(handle.readline().strip(), ",".join(COLUMNS))
        with open(os.path.join(out, "MANIFEST.sha256"), encoding="utf-8") as handle:
            self.assertIn("csa-plan.csv", handle.read())


if __name__ == "__main__":
    unittest.main()
