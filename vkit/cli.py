"""Command line interface: python -m vkit <command>."""
import argparse
import datetime
import os
import sys

from .capability import CPK_MIN_DEFAULT, find_capability, lines as capability_lines, load_capability, merge
from .csa import has_gap, plan, plan_csv, plan_md, plan_text
from .inputs import RISKS, InputError, load
from .pack import build_pack, dumps, verify_pack
from .protocol import write_protocols
from .sample import write_sample_data
from .samplesize import load_risk_table, success_run_n
from .trace import build_matrix, finding_line, find, has_error, matrix_csv, matrix_md, matrix_text

DISCLAIMER = "Output is a draft. A qualified person must review it. It does not make a process validated or compliant."


def _date(text):
    try:
        if len(text) != 10:
            raise ValueError
        datetime.date.fromisoformat(text)
    except ValueError:
        raise argparse.ArgumentTypeError(f"bad date {text!r}, use YYYY-MM-DD") from None
    return text


def _paths(args, kinds=("requirements", "limits", "tests", "results")):
    return {kind: getattr(args, kind) for kind in kinds}


def _print_findings(findings, fmt):
    if fmt == "json":
        print(dumps(findings), end="")
    else:
        for finding in findings:
            print(finding_line(finding))
        if not findings:
            print("No findings.")


def cmd_samplesize(args):
    if args.risk and (args.confidence is not None or args.reliability is not None):
        raise InputError("give --risk or --confidence/--reliability, not both")
    if args.risk:
        level = load_risk_table(args.risk_table)[args.risk]
        confidence, reliability = float(level["confidence"]), float(level["reliability"])
    elif args.confidence is None or args.reliability is None:
        raise InputError("give --confidence and --reliability, or --risk")
    else:
        confidence, reliability = args.confidence, args.reliability
    n = success_run_n(confidence, reliability, args.failures)
    if args.format == "json":
        result = {"confidence": confidence, "reliability": reliability, "failures": args.failures, "n": n}
        if args.risk:
            result["risk"] = args.risk
        print(dumps(result), end="")
    else:
        print(n)
    return 0


def cmd_protocol(args):
    data = load(_paths(args, ("requirements", "limits", "tests")))
    items = load_capability(args.capability) if args.capability else None
    for path in write_protocols(data, args.stage, args.out, args.date, items, args.cpk_min):
        print(f"wrote {path}")
    return 0


def cmd_trace(args, findings_only=False):
    data = load(_paths(args))
    findings = find(data, load_risk_table(args.risk_table))
    if args.capability:
        findings = merge(findings, find_capability(load_capability(args.capability), data, args.cpk_min))
    if findings_only:
        _print_findings(findings, args.format)
        return 1 if has_error(findings) else 0
    rows = build_matrix(data)
    if args.out:
        ext = os.path.splitext(args.out)[1].lower()
        if ext not in (".csv", ".md"):
            raise InputError("--out must end in .csv or .md")
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(matrix_csv(rows) if ext == ".csv" else matrix_md(rows))
        if args.format == "text":
            print(f"wrote {args.out}")
        _print_findings(findings, args.format)
    elif args.format == "json":
        print(dumps({"findings": findings, "matrix": rows}), end="")
    else:
        print(matrix_text(rows))
        print()
        _print_findings(findings, "text")
    return 1 if has_error(findings) else 0


def cmd_pack(args):
    findings, count = build_pack(_paths(args), args.out, args.date, load_risk_table(args.risk_table),
                                 args.capability, args.cpk_min, args.csa)
    print(f"wrote {args.out} ({count} files)")
    _print_findings(findings, "text")
    return 1 if has_error(findings) else 0


def cmd_capability_import(args):
    data = load({"limits": args.limits})
    items = load_capability(args.capability_file)
    findings = find_capability(items, data, args.cpk_min)
    if args.format == "json":
        print(dumps({"characteristics": items, "findings": findings}), end="")
    else:
        print(chr(10).join(capability_lines(items)))
        print()
        _print_findings(findings, "text")
    return 1 if has_error(findings) else 0


def cmd_csa_plan(args):
    rows = plan(load(_paths(args, ("requirements", "tests"))))
    if args.out:
        ext = os.path.splitext(args.out)[1].lower()
        if ext not in (".csv", ".md"):
            raise InputError("--out must end in .csv or .md")
        with open(args.out, "w", encoding="utf-8", newline="\n") as handle:
            handle.write(plan_csv(rows) if ext == ".csv" else plan_md(rows))
        if args.format == "text":
            print(f"wrote {args.out}")
    if args.format == "json":
        print(dumps(rows), end="")
    elif not args.out:
        print(plan_text(rows))
    return 1 if has_gap(rows) else 0


def cmd_verify(args):
    problems = verify_pack(args.dir)
    for problem in problems:
        print(problem)
    print("FAIL" if problems else "OK: every hash matches")
    return 1 if problems else 0


def cmd_sample(args):
    for path in write_sample_data(args.out).values():
        print(f"wrote {path}")
    return 0


def _capability_options(p):
    p.add_argument("--capability", metavar="FILE.json", help="capability file (schema vkit-capability/1)")
    p.add_argument("--cpk-min", type=float, default=CPK_MIN_DEFAULT, help="minimum cpk (default 1.33)")


def build_parser():
    parser = argparse.ArgumentParser(prog="vkit", description="Validation file checks and drafts. " + DISCLAIMER)
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("samplesize", help="success-run sample size")
    p.add_argument("--confidence", type=float, help="confidence C in (0,1)")
    p.add_argument("--reliability", type=float, help="reliability R in (0,1)")
    p.add_argument("--risk", choices=RISKS, help="look up C and R in the risk table")
    p.add_argument("--risk-table", help="JSON risk table (default: example defaults)")
    p.add_argument("--failures", type=int, default=0, help="allowed failures c (default 0)")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.set_defaults(func=cmd_samplesize)

    p = sub.add_parser("protocol", help="write IQ/OQ/PQ protocol drafts")
    for name in ("requirements", "limits", "tests"):
        p.add_argument(f"--{name}", required=True, metavar="FILE")
    p.add_argument("--stage", choices=("IQ", "OQ", "PQ", "ALL"), required=True)
    p.add_argument("--out", required=True, metavar="DIR")
    p.add_argument("--date", type=_date, help="YYYY-MM-DD (default: UNDATED)")
    _capability_options(p)
    p.set_defaults(func=cmd_protocol)

    for name, helptext, func in (("trace", "print or write the trace matrix and findings", cmd_trace),
                                 ("check", "print only the findings", lambda a: cmd_trace(a, True))):
        p = sub.add_parser(name, help=helptext)
        for kind in ("requirements", "tests", "results", "limits"):
            p.add_argument(f"--{kind}", required=True, metavar="FILE")
        if name == "trace":
            p.add_argument("--out", metavar="FILE.csv|FILE.md")
        p.add_argument("--risk-table", help="JSON risk table for VK008 (default: example defaults)")
        p.add_argument("--format", choices=("text", "json"), default="text")
        _capability_options(p)
        p.set_defaults(func=func)

    p = sub.add_parser("pack", help="build the evidence pack")
    for kind in ("requirements", "limits", "tests", "results"):
        p.add_argument(f"--{kind}", required=True, metavar="FILE")
    p.add_argument("--out", required=True, metavar="DIR")
    p.add_argument("--date", type=_date, help="YYYY-MM-DD (default: UNDATED)")
    p.add_argument("--risk-table", help="JSON risk table (default: example defaults)")
    _capability_options(p)
    p.add_argument("--csa", action="store_true", help="add csa-plan.csv to the pack")
    p.set_defaults(func=cmd_pack)

    p = sub.add_parser("capability-import", help="check a capability file against limits.csv")
    p.add_argument("capability_file", metavar="FILE.json")
    p.add_argument("--limits", required=True, metavar="FILE")
    p.add_argument("--cpk-min", type=float, default=CPK_MIN_DEFAULT, help="minimum cpk (default 1.33)")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.set_defaults(func=cmd_capability_import)

    p = sub.add_parser("csa-plan", help="draft a risk-based CSA test plan")
    p.add_argument("--requirements", required=True, metavar="FILE")
    p.add_argument("--tests", required=True, metavar="FILE")
    p.add_argument("--out", metavar="FILE.csv|FILE.md")
    p.add_argument("--format", choices=("text", "json"), default="text")
    p.set_defaults(func=cmd_csa_plan)

    p = sub.add_parser("verify-pack", help="check every hash in MANIFEST.sha256")
    p.add_argument("dir", metavar="DIR")
    p.set_defaults(func=cmd_verify)

    p = sub.add_parser("sample-data", help="write the synthetic data set")
    p.add_argument("--out", required=True, metavar="DIR")
    p.set_defaults(func=cmd_sample)
    return parser


def main(argv=None):
    try:
        args = build_parser().parse_args(argv)
    except SystemExit as exc:
        return exc.code if isinstance(exc.code, int) else 2
    try:
        return args.func(args)
    except (InputError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
