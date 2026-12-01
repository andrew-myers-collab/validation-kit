import os
import unittest

from helpers import TempDirCase, file_args, run
from vkit.trace import limit_text


class ProtocolTest(TempDirCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.paths = self.sample()
        self.out = os.path.join(self.tmp, "out")

    def make(self, stage, *extra):
        return run("protocol", *file_args(self.paths, ("requirements", "limits", "tests")),
                   "--stage", stage, "--out", self.out, *extra)[0]

    def read(self, stage):
        with open(os.path.join(self.out, f"protocol-{stage}.md"), encoding="utf-8") as handle:
            return handle.read()

    def test_one_file_per_stage(self):
        self.assertEqual(self.make("OQ", "--date", "2026-02-01"), 0)
        self.assertEqual(os.listdir(self.out), ["protocol-OQ.md"])
        text = self.read("OQ")
        for part in ("DOC-ID-TBD", "| Revision | A |", "| Date | 2026-02-01 |", "## Purpose", "## Scope",
                     "## Responsibilities", "## Acceptance Criteria", "## Test Procedure", "## Deviations",
                     "## Approval"):
            self.assertIn(part, text)
        order = [text.index(f"### {t}") for t in ("TC-001", "TC-002", "TC-003", "TC-004")]
        self.assertEqual(order, sorted(order))

    def test_all_writes_three(self):
        self.assertEqual(self.make("ALL"), 0)
        self.assertEqual(sorted(os.listdir(self.out)), ["protocol-IQ.md", "protocol-OQ.md", "protocol-PQ.md"])

    def test_actual_columns_blank(self):
        self.make("PQ")
        step_rows = [line for line in self.read("PQ").splitlines() if line.startswith("| 1 |")
                     or line.startswith("| 2 |") or line.startswith("| 3 |")]
        self.assertTrue(step_rows)
        for line in step_rows:
            cells = [c.strip() for c in line.strip("|").split("|")]
            self.assertEqual(cells[3:], ["", "", ""], line)  # Actual, Pass/Fail, Initials/Date

    def test_limit_text_forms(self):
        def lim(lower, upper, unit="degC"):
            return {"lower": lower, "upper": upper, "unit": unit}
        self.assertEqual(limit_text(lim(148.0, 152.0)), "148 to 152 degC")
        self.assertEqual(limit_text(lim(12.0, None, "N")), ">= 12 N")
        self.assertEqual(limit_text(lim(None, 0.5, "%")), "<= 0.5 %")
        self.assertEqual(limit_text(lim(None, None)), "see requirement text")

    def test_undated_header(self):
        self.make("IQ")
        self.assertIn("| Date | UNDATED |", self.read("IQ"))
        self.assertEqual(self.make("IQ", "--date", "31-01-2026"), 2)


if __name__ == "__main__":
    unittest.main()
