import unittest

from helpers import CLEAN, TempDirCase, file_args, run
from vkit.trace import find


class InputsTest(TempDirCase, unittest.TestCase):
    def test_each_file_parses(self):
        data = self.load(self.sample())
        self.assertEqual([len(data[k]) for k in ("requirements", "limits", "tests", "results")], [10, 8, 12, 16])
        test = next(t for t in data["tests"] if t["test_id"] == "TC-007")
        self.assertEqual(test["req_ids"], ["REQ-006", "REQ-010"])
        self.assertEqual(test["steps"], ["Measure supply voltage", "Check calibration label date"])
        self.assertEqual(data["limits"][0]["lower"], 148.0)
        self.assertEqual(data["results"][0]["samples_tested"], 3)

    def test_missing_column_exit_2(self):
        paths = self.write_set(requirements="req_id,text,risk,stage\nREQ-001,x,high,OQ\n")
        code, _, err = run("check", *file_args(paths))
        self.assertEqual(code, 2)
        self.assertIn("missing column", err)

    def test_bad_float_exit_2(self):
        paths = self.write_set(limits=CLEAN["limits"].replace("148,152", "abc,152"))
        code, _, err = run("check", *file_args(paths))
        self.assertEqual(code, 2)
        self.assertIn("bad number", err)

    def test_blank_bounds_and_blank_lines(self):
        paths = self.write_set(limits="param_id,req_id,name,unit,lower,upper,nominal\n\n"
                                      "P-01,REQ-001,Temperature,degC,,,\n,,,,,,\n")
        data = self.load(paths)
        self.assertEqual(len(data["limits"]), 1)
        self.assertIsNone(data["limits"][0]["lower"])
        self.assertIsNone(data["limits"][0]["upper"])

    def test_duplicate_ids_vk009(self):
        paths = self.write_set(
            requirements=CLEAN["requirements"] + "REQ-001,Again,high,OQ,s\n",
            limits=CLEAN["limits"] + "P-01,REQ-001,Again,degC,1,2,\n",
            tests=CLEAN["tests"] + "TC-001,REQ-001,OQ,scripted,P-01,3,Again\n",
            results=CLEAN["results"] + "TC-001,R1,150,3,0,pass,Tester A,2026-01-10\n")
        subjects = {f["subject"] for f in find(self.load(paths)) if f["id"] == "VK009"}
        self.assertEqual(subjects, {"REQ-001", "P-01", "TC-001", "TC-001/R1"})

    def test_unknown_enum_vk010(self):
        paths = self.write_set(
            requirements=CLEAN["requirements"].replace("high,OQ", "severe,XQ"),
            tests=CLEAN["tests"].replace("OQ,scripted", "OQ,manual"),
            results=CLEAN["results"].replace("0,pass,Tester A", "0,ok,Tester A"))
        found = [f for f in find(self.load(paths)) if f["id"] == "VK010"]
        self.assertEqual([f["subject"] for f in found], ["REQ-001", "TC-001", "TC-001/R1"])
        self.assertIn("risk='severe'", found[0]["message"])
        self.assertIn("stage='XQ'", found[0]["message"])
        self.assertEqual(run("check", *file_args(paths))[0], 1)


if __name__ == "__main__":
    unittest.main()
