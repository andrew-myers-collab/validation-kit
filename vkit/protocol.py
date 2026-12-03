"""IQ/OQ/PQ protocol drafts in Markdown (rule 4)."""
import os

from .inputs import STAGES, first_by
from .trace import limit_text, num

ROLES = [
    ("Validation Engineer", "Write the protocol, run or direct the tests, and record results."),
    ("Test Lead", "Assign testers and make sure tests follow the written steps."),
    ("Tester", "Do the steps and record actual results, initials, and date."),
    ("Quality Engineer", "Review the protocol, deviations, and results."),
]


def _cell(value):
    return str(value).replace("|", "\\|")


def render(data, stage, date=None, capability=None, cpk_min=1.33):
    """Return the Markdown text of the protocol draft for one stage."""
    reqs = first_by(data["requirements"], "req_id")
    limits = first_by(data["limits"], "param_id")
    tests = first_by(data["tests"], "test_id")
    stage_tests = [tests[t] for t in sorted(tests) if tests[t]["stage"] == stage]
    stage_reqs = sorted(r for r in reqs if reqs[r]["stage"] == stage)
    used = {t["param_id"] for t in stage_tests if t["param_id"]}
    params = sorted(p for p, lim in limits.items() if p in used or lim["req_id"] in stage_reqs)
    blank = lambda v: "" if v is None else num(v)

    out = [
        f"# {stage} Protocol (DRAFT)", "",
        "| Field | Value |", "|---|---|",
        "| Document ID | DOC-ID-TBD |", "| Revision | A |",
        f"| Date | {date or 'UNDATED'} |", f"| Stage | {stage} |", "",
        "> DRAFT made by validation-kit. This draft is not a validated, approved, or compliant protocol. "
        "A qualified person must review and complete it.", "",
        "## Purpose", "",
        f"Give objective evidence that the system meets the {stage} requirements in the Scope section.", "",
        "## Scope", "",
    ]
    out += [f"- {r}: {reqs[r]['text']} (risk: {reqs[r]['risk']}, source: {reqs[r]['source']})"
            for r in stage_reqs] or ["- No requirements for this stage."]
    out += ["", "## Responsibilities", "", "| Role | Responsibility |", "|---|---|"]
    out += [f"| {role} | {task} |" for role, task in ROLES]
    head = ["Param", "Name", "Unit", "Lower", "Upper", "Linked req"]
    shown = [p for p in params if limits[p].get("limit_text") and limits[p]["lower"] is None
             and limits[p]["upper"] is None]
    if shown:
        head.append("Limit text")  # only when a limit has text and no bounds
    cap_items = [c for c in (capability or []) if c["param_id"] in used]
    if cap_items:
        head += ["Target", "Prior evidence"]
    rows = []
    for p in params:
        row = [p, _cell(limits[p]["name"]), _cell(limits[p]["unit"]), blank(limits[p]["lower"]),
               blank(limits[p]["upper"]), limits[p]["req_id"]]
        if shown:
            row.append(_cell(limits[p].get("limit_text", "")) if p in shown else "")
        if cap_items:
            row += ["", ""]
        rows.append(row)
    for item in sorted(cap_items, key=lambda c: c["param_id"]):
        p = item["param_id"]
        row = [p, "Process capability", "", "", "", limits[p]["req_id"] if p in limits else ""]
        if shown:
            row.append("")
        row += [f"Cpk >= {num(cpk_min)}", f"cpk {num(item['cpk'])}, n = {item['n']}"]
        rows.append(row)
    out += ["", "## Acceptance Criteria", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    out += ["| " + " | ".join(row) + " |" for row in rows]
    out += ["", "## Test Procedure", ""]
    if not stage_tests:
        out += ["No tests for this stage.", ""]
    for test in stage_tests:
        param = test["param_id"]
        param_line = f"{param} ({limits[param]['name']}): {limit_text(limits[param])}" if param in limits else (
            param or "none")
        out += [f"### {test['test_id']}", "",
                f"- Requirements: {', '.join(test['req_ids']) or 'none'}",
                f"- Method: {test['method']}", f"- Parameter: {param_line}",
                f"- Samples planned: {test['samples_planned']}", "",
                "| Step | Step text | Expected | Actual | Pass/Fail | Initials/Date |",
                "|---|---|---|---|---|---|"]
        for number, step in enumerate(test["steps"], start=1):
            last = number == len(test["steps"])
            expected = limit_text(limits.get(param)) if last and param in limits else "Step done as written"
            out.append(f"| {number} | {_cell(step)} | {_cell(expected)} |  |  |  |")
        out.append("")
    out += ["## Deviations", "", "| No. | Description | Impact | Resolution |", "|---|---|---|---|",
            "|  |  |  |  |", "|  |  |  |  |", "",
            "## Approval", "", "| Function | Role | Signature | Date |", "|---|---|---|---|",
            "| Prepared by |  |  |  |", "| Reviewed by |  |  |  |", "| Approved by |  |  |  |", ""]
    return "\n".join(out)


def write_protocols(data, stage, out_dir, date=None, capability=None, cpk_min=1.33):
    """Write protocol-<STAGE>.md for one stage or ALL. Return the paths."""
    os.makedirs(out_dir, exist_ok=True)
    paths = []
    for one in (STAGES if stage == "ALL" else (stage,)):
        path = os.path.join(out_dir, f"protocol-{one}.md")
        with open(path, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(render(data, one, date, capability, cpk_min))
        paths.append(path)
    return paths
