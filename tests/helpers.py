"""Shared test helpers: temp folders, sample and clean data sets, CLI runner."""
import contextlib
import io
import os
import tempfile

from vkit.cli import main
from vkit.inputs import load
from vkit.sample import write_sample_data

CLEAN = {
    "requirements": "req_id,text,risk,stage,source\n"
                    "REQ-001,Heater holds temperature,high,OQ,URS-TEST s1\n"
                    "REQ-002,Production seals are strong,medium,PQ,URS-TEST s2\n",
    "limits": "param_id,req_id,name,unit,lower,upper,nominal\n"
              "P-01,REQ-001,Temperature,degC,148,152,150\n"
              "P-02,REQ-002,Peel strength,N,12,,\n",
    "tests": "test_id,req_ids,stage,method,param_id,samples_planned,steps\n"
             "TC-001,REQ-001,OQ,scripted,P-01,3,Set 150|Record\n"
             "TC-002,REQ-002,PQ,scripted,P-02,59,Run lot|Peel test\n",
    "results": "test_id,run_id,measured,samples_tested,failures,outcome,executed_by,executed_on\n"
               "TC-001,R1,150.5,3,0,pass,Tester A,2026-01-10\n"
               "TC-002,R1,13.0,59,0,pass,Tester B,2026-01-11\n",
}


class TempDirCase:
    """Mixin: gives self.tmp, a temp folder removed after each test."""

    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = self._tmp.name

    def tearDown(self):
        self._tmp.cleanup()

    def sample(self):
        return write_sample_data(os.path.join(self.tmp, "sample"))

    def write_set(self, files=None, name="set", **changes):
        """Write the clean set, with any file text replaced by keyword. Return paths."""
        folder = os.path.join(self.tmp, name)
        os.makedirs(folder, exist_ok=True)
        paths = {}
        for kind, text in {**CLEAN, **(files or {}), **changes}.items():
            paths[kind] = os.path.join(folder, f"{kind}.csv")
            with open(paths[kind], "w", encoding="utf-8", newline="\n") as handle:
                handle.write(text)
        return paths

    def load(self, paths):
        return load(paths)


def run(*argv):
    """Run the CLI. Return (exit code, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = main([str(a) for a in argv])
    return code, out.getvalue(), err.getvalue()


def file_args(paths, kinds=("requirements", "limits", "tests", "results")):
    return [arg for kind in kinds for arg in (f"--{kind}", paths[kind])]
