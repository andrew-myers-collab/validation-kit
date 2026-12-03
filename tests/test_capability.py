import json
import os
import unittest

from helpers import TempDirCase, file_args, run
from helpers2 import cap_doc, write_json
from vkit.capability import find_capability, load_capability


class CapabilityTest(TempDirCase, unittest.TestCase):
    def ids(self, doc, *extra):
        path = write_json(self.tmp, "cap.json", doc)
        data = self.load(self.write_set())
        return [f["id"] for f in find_capability(load_capability(path), data, *extra)]

    def test_valid_file_has_no_findings(self):
        self.assertEqual(self.ids(cap_doc()), [])
        path = write_json(self.tmp, "cap.json", cap_doc())
        limits = self.write_set()["limits"]
        code, out, _ = run("capability-import", path, "--limits", limits)
        self.assertEqual(code, 0)
        self.assertIn("No findings.", out)
        self.assertIn("P-01", out)

    def test_vk012_unknown_param(self):
        self.assertEqual(self.ids(cap_doc({"param_id": "P-99"})), ["VK012"])

    def test_vk013_cpk_below_minimum(self):
        self.assertEqual(self.ids(cap_doc({"sigma_within": 1.0, "cpk": 0.667})), ["VK013"])

    def test_cpk_min_option(self):
        self.assertEqual(self.ids(cap_doc(), 2.0), ["VK013", "VK013"])

    def test_vk014_control_limits_outside_spec(self):
        doc = cap_doc({"control_limits": {"chart": "imr", "lcl": 147.5, "center": 150.0, "ucl": 151.2}})
        self.assertEqual(self.ids(doc), ["VK014"])

    def test_vk015_small_n(self):
        self.assertEqual(self.ids(cap_doc({"n": 29})), ["VK015"])

    def test_vk016_stale_limit(self):
        self.assertEqual(self.ids(cap_doc({"usl": 153.0})), ["VK016"])

    def test_vk017_rules_fired(self):
        self.assertEqual(self.ids(cap_doc({"rules_fired": ["rule 1"]})), ["VK017"])

    def test_vk018_cpk_mismatch(self):
        self.assertEqual(self.ids(cap_doc({"cpk": 1.5})), ["VK018"])

    def test_vk018_uses_limits_csv_without_lsl_usl(self):
        doc = cap_doc({"cpk": 1.5})
        del doc["characteristics"][0]["lsl"], doc["characteristics"][0]["usl"]
        self.assertEqual(self.ids(doc), ["VK018"])

    def test_one_sided_limit_uses_one_bound(self):
        # P-02 has only a lower bound: cpk = (14 - 12) / (3 * 0.4) = 1.667. No finding.
        self.assertEqual(self.ids(cap_doc()), [])

    def test_bad_schema_exits_2(self):
        limits = self.write_set()["limits"]
        path = write_json(self.tmp, "bad.json", cap_doc(schema="vkit-capability/2"))
        code, _, err = run("capability-import", path, "--limits", limits)
        self.assertEqual(code, 2)
        self.assertIn("capability: schema:", err)

    def test_missing_key_and_bad_number_exit_2(self):
        limits = self.write_set()["limits"]
        doc = cap_doc()
        del doc["characteristics"][0]["cpk"]
        self.assertEqual(run("capability-import", write_json(self.tmp, "a.json", doc), "--limits", limits)[0], 2)
        doc = cap_doc({"sigma_within": 0})
        self.assertEqual(run("capability-import", write_json(self.tmp, "b.json", doc), "--limits", limits)[0], 2)
        path = os.path.join(self.tmp, "c.json")
        with open(path, "w", encoding="utf-8") as handle:
            handle.write('{"schema": "vkit-capability/1", "characteristics": [{"param_id": "P-01", "n": 5, '
                         '"mean": NaN, "sigma_within": 1, "cpk": 1}]}')
        code, _, err = run("capability-import", path, "--limits", limits)
        self.assertEqual(code, 2)
        self.assertIn("capability:", err)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("{not json")
        self.assertEqual(run("capability-import", path, "--limits", limits)[0], 2)

    def test_error_finding_exits_1_and_json_output(self):
        paths = self.write_set()
        path = write_json(self.tmp, "cap.json", cap_doc({"param_id": "P-99"}))
        code, out, _ = run("capability-import", path, "--limits", paths["limits"], "--format", "json")
        self.assertEqual(code, 1)
        self.assertEqual(json.loads(out)["findings"][0]["id"], "VK012")

    def test_check_without_flag_is_unchanged(self):
        paths = self.sample()
        code, out, _ = run("check", *file_args(paths))
        self.assertEqual(code, 1)
        self.assertEqual([line.split()[0] for line in out.splitlines()],
                         ["VK001", "VK002", "VK003", "VK004", "VK005", "VK007", "VK008", "VK011"])

    def test_check_and_trace_with_flag_add_findings(self):
        paths = self.write_set()
        path = write_json(self.tmp, "cap.json", cap_doc({"n": 10}))
        for command in ("check", "trace"):
            code, out, _ = run(command, *file_args(paths), "--capability", path)
            self.assertEqual(code, 0)
            self.assertIn("VK015 WARN P-01", out)
        code, out, _ = run("check", *file_args(paths), "--capability", path, "--format", "json")
        self.assertEqual([f["id"] for f in json.loads(out)], ["VK015"])
        bad = write_json(self.tmp, "bad.json", cap_doc(schema="x"))
        self.assertEqual(run("check", *file_args(paths), "--capability", bad)[0], 2)


class CapabilityPackTest(TempDirCase, unittest.TestCase):
    def test_pack_with_capability(self):
        paths = self.write_set()
        cap = write_json(self.tmp, "cap.json", cap_doc({"n": 10}))
        out = os.path.join(self.tmp, "pack")
        code = run("pack", *file_args(paths), "--out", out, "--date", "2026-01-31", "--capability", cap)[0]
        self.assertEqual(code, 0)
        self.assertTrue(os.path.isfile(os.path.join(out, "inputs", "capability.json")))
        with open(os.path.join(out, "SUMMARY.md"), encoding="utf-8") as handle:
            summary = handle.read()
        self.assertIn("## Capability", summary)
        self.assertIn("VK015", summary)
        with open(os.path.join(out, "MANIFEST.sha256"), encoding="utf-8") as handle:
            self.assertIn("inputs/capability.json", handle.read())
        self.assertEqual(run("verify-pack", out)[0], 0)

    def test_pack_without_capability_is_unchanged(self):
        paths = self.write_set()
        out = os.path.join(self.tmp, "pack")
        run("pack", *file_args(paths), "--out", out, "--date", "2026-01-31")
        self.assertFalse(os.path.exists(os.path.join(out, "inputs", "capability.json")))
        with open(os.path.join(out, "SUMMARY.md"), encoding="utf-8") as handle:
            self.assertNotIn("Capability", handle.read())
        with open(os.path.join(out, "MANIFEST.sha256"), encoding="utf-8") as handle:
            self.assertEqual(len(handle.read().splitlines()), 12)
