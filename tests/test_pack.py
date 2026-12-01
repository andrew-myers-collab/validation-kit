import os
import unittest

from helpers import TempDirCase, file_args, run

EXPECTED = ["SUMMARY.md", "findings.json", "inputs/limits.csv", "inputs/requirements.csv", "inputs/results.csv",
            "inputs/tests.csv", "protocols/protocol-IQ.md", "protocols/protocol-OQ.md",
            "protocols/protocol-PQ.md", "sample-sizes.json", "trace-matrix.csv", "trace-matrix.md"]


class PackTest(TempDirCase, unittest.TestCase):
    def setUp(self):
        super().setUp()
        self.paths = self.sample()

    def build(self, name="pack"):
        out = os.path.join(self.tmp, name)
        code = run("pack", *file_args(self.paths), "--out", out, "--date", "2026-01-31")[0]
        return code, out

    def manifest(self, out):
        with open(os.path.join(out, "MANIFEST.sha256"), "rb") as handle:
            return handle.read()

    def test_manifest_lists_every_file(self):
        _, out = self.build()
        listed = [line.split("  ", 1)[1] for line in self.manifest(out).decode().splitlines()]
        expected = sorted(EXPECTED)
        self.assertEqual(listed, expected)
        on_disk = sorted(os.path.relpath(os.path.join(d, f), out).replace(os.sep, "/")
                         for d, _, names in os.walk(out) for f in names)
        self.assertEqual(on_disk, sorted(expected + ["MANIFEST.sha256"]))

    def test_byte_identical_rebuild(self):
        _, first = self.build("a")
        _, second = self.build("b")
        self.assertEqual(self.manifest(first), self.manifest(second))
        self.build("a")  # rebuild over an old pack
        self.assertEqual(self.manifest(first), self.manifest(second))

    def test_verify_pack_passes(self):
        _, out = self.build()
        self.assertEqual(run("verify-pack", out)[0], 0)

    def test_verify_pack_fails_after_edit(self):
        _, out = self.build()
        with open(os.path.join(out, "SUMMARY.md"), "a", encoding="utf-8") as handle:
            handle.write("edit\n")
        os.remove(os.path.join(out, "trace-matrix.md"))
        code, text, _ = run("verify-pack", out)
        self.assertEqual(code, 1)
        self.assertIn("changed: SUMMARY.md", text)
        self.assertIn("missing: trace-matrix.md", text)

    def test_exit_code_1_on_sample_data(self):
        self.assertEqual(self.build()[0], 1)
        clean = self.write_set()
        out = os.path.join(self.tmp, "clean")
        self.assertEqual(run("pack", *file_args(clean), "--out", out)[0], 0)


if __name__ == "__main__":
    unittest.main()
