"""Evidence pack with a SHA-256 manifest (rule 9)."""
import hashlib
import json
import os
import shutil

from .capability import CPK_MIN_DEFAULT, find_capability, load_capability, merge
from .csa import plan, plan_csv
from .inputs import KINDS, InputError, first_by, load
from .protocol import write_protocols
from .samplesize import DEFAULT_RISK_TABLE, success_run_n
from .trace import (STATUSES, build_matrix, finding_line, find, matrix_csv, matrix_md,
                    num, status_counts)

MANIFEST = "MANIFEST.sha256"


def dumps(obj):
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def _write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        handle.write(text)


def _sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def _files(root):
    found = []
    for folder, _, names in os.walk(root):
        for name in names:
            rel = os.path.relpath(os.path.join(folder, name), root).replace(os.sep, "/")
            if rel != MANIFEST:
                found.append(rel)
    return sorted(found)


def _prepare(out_dir):
    # Replace an old pack, but never delete a folder that is not a pack.
    if os.path.isdir(out_dir) and os.listdir(out_dir):
        if not os.path.isfile(os.path.join(out_dir, MANIFEST)):
            raise InputError(f"{out_dir}: folder is not empty and is not an evidence pack")
        shutil.rmtree(out_dir)
    os.makedirs(out_dir, exist_ok=True)


def build_pack(paths, out_dir, date=None, risk_table=None, capability=None, cpk_min=CPK_MIN_DEFAULT, csa=False):
    """Build the pack from input paths (dict kind -> path). Return (findings, file count).

    capability is the path of a capability JSON file. csa adds csa-plan.csv.
    """
    data = load(paths)
    cap_items = load_capability(capability) if capability else None
    csa_rows = plan(data) if csa else None  # read all optional input before the old pack goes
    _prepare(out_dir)
    for kind in KINDS:
        os.makedirs(os.path.join(out_dir, "inputs"), exist_ok=True)
        shutil.copyfile(paths[kind], os.path.join(out_dir, "inputs", f"{kind}.csv"))
    write_protocols(data, "ALL", os.path.join(out_dir, "protocols"), date, cap_items, cpk_min)
    rows = build_matrix(data)
    findings = find(data, risk_table)
    if cap_items is not None:
        shutil.copyfile(capability, os.path.join(out_dir, "inputs", "capability.json"))
        findings = merge(findings, find_capability(cap_items, data, cpk_min))
    if csa_rows is not None:
        _write(os.path.join(out_dir, "csa-plan.csv"), plan_csv(csa_rows))
    _write(os.path.join(out_dir, "trace-matrix.csv"), matrix_csv(rows))
    _write(os.path.join(out_dir, "trace-matrix.md"), matrix_md(rows))
    _write(os.path.join(out_dir, "findings.json"), dumps(findings))
    table = risk_table or DEFAULT_RISK_TABLE
    sizes = {level: {"confidence": float(v["confidence"]), "reliability": float(v["reliability"]),
                     "failures": 0, "n": success_run_n(float(v["confidence"]), float(v["reliability"]))}
             for level, v in table.items()}
    _write(os.path.join(out_dir, "sample-sizes.json"), dumps(sizes))
    _write(os.path.join(out_dir, "SUMMARY.md"), summary(data, rows, findings, date, cap_items, cpk_min))
    files = _files(out_dir)
    lines = [f"{_sha256(os.path.join(out_dir, rel))}  {rel}\n" for rel in files]
    _write(os.path.join(out_dir, MANIFEST), "".join(lines))
    return findings, len(files) + 1


def summary(data, rows, findings, date=None, capability=None, cpk_min=CPK_MIN_DEFAULT):
    counts = status_counts(rows)
    out = ["# Evidence pack summary", "", f"Date: {date or 'UNDATED'}", "",
           f"Requirements: {len(first_by(data['requirements'], 'req_id'))}  "
           f"Tests: {len(first_by(data['tests'], 'test_id'))}", "",
           "## Trace status", "", "| Status | Count |", "|---|---|"]
    out += [f"| {s} | {counts[s]} |" for s in STATUSES]
    out += ["", "## Findings by severity", "", "| Severity | Count |", "|---|---|"]
    out += [f"| {sev} | {sum(1 for f in findings if f['severity'] == sev)} |" for sev in ("ERROR", "WARN")]
    if capability is not None:
        out += ["", "## Capability", "", f"Minimum cpk: {num(cpk_min)}", "",
                "| Param | n | Cpk | Below minimum |", "|---|---|---|---|"]
        out += [f"| {c['param_id']} | {c['n']} | {num(c['cpk'])} | {'yes' if c['cpk'] < cpk_min else 'no'} |"
                for c in sorted(capability, key=lambda c: c["param_id"])]
    out += ["", "## Findings", ""] + ([f"- {finding_line(f)}" for f in findings] or ["- None."])
    out += ["", "This pack does not make a process validated or compliant. It checks file consistency and "
            "calculates numbers. A qualified person must review all output.", ""]
    return "\n".join(out)


def verify_pack(pack_dir):
    """Return a list of problems: changed, missing, or unlisted files. An empty list means OK."""
    manifest = os.path.join(pack_dir, MANIFEST)
    try:
        with open(manifest, encoding="utf-8") as handle:
            entries = [line.rstrip("\n").split("  ", 1) for line in handle if line.strip()]
    except OSError as exc:
        raise InputError(f"{manifest}: cannot read manifest: {exc}") from None
    problems, listed = [], set()
    for digest, rel in entries:
        listed.add(rel)
        path = os.path.join(pack_dir, *rel.split("/"))
        if not os.path.isfile(path):
            problems.append(f"missing: {rel}")
        elif _sha256(path) != digest:
            problems.append(f"changed: {rel}")
    problems += [f"not in manifest: {rel}" for rel in _files(pack_dir) if rel not in listed]
    return problems
