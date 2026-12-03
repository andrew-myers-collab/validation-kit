"""Helpers for the round 1 tests: capability files and CSA fixtures."""
import copy
import json
import os

CAP_ITEM = {"param_id": "P-01", "n": 60, "mean": 150.0, "sigma_within": 0.4, "lsl": 148.0, "usl": 152.0,
            "cp": 1.667, "cpk": 1.667, "pp": 1.6, "ppk": 1.6,
            "control_limits": {"chart": "imr", "lcl": 148.8, "center": 150.0, "ucl": 151.2},
            "rules_fired": []}
CAP_ITEM_2 = {"param_id": "P-02", "n": 40, "mean": 14.0, "sigma_within": 0.4, "lsl": 12.0, "cpk": 1.667}


def cap_doc(*changes, **top):
    """Return a valid capability document. Each change is a dict merged into the first item."""
    item = copy.deepcopy(CAP_ITEM)
    for change in changes:
        item.update(change)
    doc = {"schema": "vkit-capability/1", "source": "synthetic", "generated_on": "2026-11-10",
           "characteristics": [item, copy.deepcopy(CAP_ITEM_2)]}
    doc.update(top)
    return doc


def write_json(folder, name, doc):
    path = os.path.join(folder, name)
    with open(path, "w", encoding="utf-8", newline="\n") as handle:
        json.dump(doc, handle, indent=2, sort_keys=True)
    return path


def req_csv(*rows, extra=True):
    """Build a requirements.csv text. Rows are (req_id, risk, csa_impact, vendor_evidence)."""
    head = "req_id,text,risk,stage,source" + (",csa_impact,vendor_evidence" if extra else "")
    lines = [head]
    for req_id, risk, impact, vendor in rows:
        line = f"{req_id},Text {req_id},{risk},OQ,URS-TEST"
        lines.append(line + (f",{impact},{vendor}" if extra else ""))
    return "\n".join(lines) + "\n"


def tests_csv(*rows):
    """Rows are (test_id, req_ids, method)."""
    lines = ["test_id,req_ids,stage,method,param_id,samples_planned,steps"]
    lines += [f"{t},{r},OQ,{m},,1,Do it|Record" for t, r, m in rows]
    return "\n".join(lines) + "\n"
