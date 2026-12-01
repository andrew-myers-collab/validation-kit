import unittest

from helpers import CLEAN, TempDirCase, file_args, run
from vkit.trace import find


class ChecksTest(TempDirCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.paths = self.sample()
        self.findings = find(self.load(self.paths))

    def subjects(self, code, findings=None):
        return [f["subject"] for f in (self.findings if findings is None else findings) if f["id"] == code]

    def test_vk003_vk004(self):
        self.assertEqual(self.subjects("VK003"), ["TC-004"])
        self.assertEqual(self.subjects("VK004"), ["TC-012"])

    def test_vk005(self):
        self.assertEqual(self.subjects("VK005"), ["REQ-002"])

    def test_vk006(self):
        findings = find(self.load(self.write_set(limits=CLEAN["limits"].replace("148,152", "152,148"))))
        self.assertEqual(self.subjects("VK006", findings), ["P-01"])

    def test_vk007(self):
        self.assertEqual(self.subjects("VK007"), ["TC-003"])
        self.assertIn("153.1", self.findings[[f["id"] for f in self.findings].index("VK007")]["message"])

    def test_vk008(self):
        self.assertEqual(self.subjects("VK008"), ["TC-010"])
        short = CLEAN["results"].replace("13.0,59,0", "13.0,58,0")
        self.assertEqual(self.subjects("VK008", find(self.load(self.write_set(results=short)))), ["TC-002"])
        # One failure raises the needed n for medium risk from 59 to 93.
        one_fail = CLEAN["results"].replace("13.0,59,0", "13.0,92,1")
        self.assertEqual(self.subjects("VK008", find(self.load(self.write_set(results=one_fail)))), ["TC-002"])

    def test_sample_planted_ids_and_exit_code(self):
        code, out, _ = run("check", *file_args(self.paths))
        self.assertEqual(code, 1)
        for code_id in ("VK001", "VK002", "VK003", "VK004", "VK005", "VK007", "VK008", "VK011"):
            self.assertEqual(out.count(code_id), 1, code_id)
        self.assertEqual(self.findings, sorted(self.findings, key=lambda f: (f["id"], f["subject"])))

    def test_clean_set_has_no_findings(self):
        paths = self.write_set()
        self.assertEqual(find(self.load(paths)), [])
        self.assertEqual(run("check", *file_args(paths))[:2], (0, "No findings.\n"))


if __name__ == "__main__":
    unittest.main()
