"""One-command demo: python demo.py. Builds demo_out/ from sample_data/. No network."""
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)

from vkit.capability import find_capability, load_capability  # noqa: E402
from vkit.csa import has_gap, plan  # noqa: E402
from vkit.inputs import first_by, load  # noqa: E402
from vkit.pack import build_pack, verify_pack  # noqa: E402
from vkit.protocol import write_protocols  # noqa: E402
from vkit.samplesize import success_run_n  # noqa: E402
from vkit.trace import build_matrix, finding_line, find, status_counts  # noqa: E402


def extended(paths, data, out):
    """Extra demo lines. They run only with --extended."""
    sample = os.path.join(ROOT, "sample_data")
    cap_path = os.path.join(sample, "capability.json")
    cap_findings = find_capability(load_capability(cap_path), data)
    print(f"Capability: {len(load_capability(cap_path))} characteristics, {len(cap_findings)} findings")
    for finding in cap_findings:
        print(f"  {finding_line(finding)}")
    rows = plan(load({"requirements": os.path.join(sample, "requirements_csa.csv"), "tests": paths["tests"]}))
    gaps = [f"{r['req_id']} {r['gap']}" for r in rows if r["gap"] != "OK"]
    print(f"CSA plan: {len(rows)} requirements, gaps: {', '.join(gaps) or 'none'} "
          f"(csa-plan exit code would be {1 if has_gap(rows) else 0})")
    _, count = build_pack(paths, os.path.join(out, "pack_extended"), "2026-01-31", capability=cap_path, csa=True)
    problems = verify_pack(os.path.join(out, "pack_extended"))
    print(f"Extended pack: demo_out/pack_extended ({count} files, "
          f"{'MANIFEST.sha256 verified' if not problems else f'FAILED: {problems}'})")


def main(argv=()):
    paths = {kind: os.path.join(ROOT, "sample_data", f"{kind}.csv")
             for kind in ("requirements", "limits", "tests", "results")}
    out = os.path.join(ROOT, "demo_out")
    data = load(paths)
    rows, findings = build_matrix(data), find(data)
    counts = status_counts(rows)

    print(f"Sample size (C=0.95, R=0.95, c=0): {success_run_n(0.95, 0.95, 0)}")
    print(f"Requirements: {len(first_by(data['requirements'], 'req_id'))}  "
          f"Tests: {len(first_by(data['tests'], 'test_id'))}  "
          + "  ".join(f"{status}: {count}" for status, count in counts.items()))
    errors = sum(1 for f in findings if f["severity"] == "ERROR")
    print(f"Findings: {errors} ERROR, {len(findings) - errors} WARN")
    for finding in findings:
        print(f"  {finding_line(finding)}")

    check = subprocess.run([sys.executable, "-m", "vkit", "check"]
                           + [arg for kind, path in paths.items() for arg in (f"--{kind}", path)],
                           cwd=ROOT, capture_output=True, text=True)
    print(f"vkit check exit code: {check.returncode} (1 = ERROR findings found)")

    write_protocols(data, "ALL", os.path.join(out, "protocols"), "2026-01-31")
    _, count = build_pack(paths, os.path.join(out, "pack"), "2026-01-31")
    problems = verify_pack(os.path.join(out, "pack"))
    state = "MANIFEST.sha256 verified" if not problems else f"MANIFEST.sha256 FAILED: {problems}"
    print(f"Evidence pack: demo_out/pack ({count} files, {state})")
    if "--extended" in argv:
        extended(paths, data, out)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
