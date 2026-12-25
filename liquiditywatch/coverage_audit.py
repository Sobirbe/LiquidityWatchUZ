"""Stdlib line-coverage audit for the unit suite (B29).

No third-party coverage dependency: CPython 3.12 ``sys.monitoring`` LINE
events are collected for ``liquiditywatch`` modules while unittest runs
in-process.  The denominator is every line number appearing in compiled
code objects of each module (executable lines).  This is line coverage
only -- it does not claim branch coverage.
"""
import argparse
import json
from pathlib import Path
import sys
import unittest

PACKAGE = Path(__file__).resolve().parent


def _executable_lines(path):
    code = compile(path.read_text(encoding="utf-8"), str(path), "exec")
    lines = set()
    stack = [code]
    while stack:
        current = stack.pop()
        lines.update(line for _, _, line in current.co_lines() if line)
        stack.extend(const for const in current.co_consts
                     if hasattr(const, "co_lines"))
    return lines


def run_coverage(start_dir="tests"):
    if not hasattr(sys, "monitoring"):
        raise RuntimeError("coverage audit needs Python 3.12+ sys.monitoring")
    modules = {str(path): path for path in sorted(PACKAGE.glob("*.py"))}
    executed = {name: set() for name in modules}
    tool = sys.monitoring.PROFILER_ID
    if sys.monitoring.get_tool(tool) is not None:
        raise RuntimeError("sys.monitoring profiler slot already in use")

    def on_line(code, line):
        bucket = executed.get(code.co_filename)
        if bucket is not None:
            bucket.add(line)
        return None

    sys.monitoring.use_tool_id(tool, "liquiditywatch-coverage")
    try:
        sys.monitoring.register_callback(tool, sys.monitoring.events.LINE, on_line)
        sys.monitoring.set_events(tool, sys.monitoring.events.LINE)
        suite = unittest.defaultTestLoader.discover(start_dir)
        result = unittest.TextTestRunner(verbosity=1).run(suite)
    finally:
        sys.monitoring.set_events(tool, 0)
        sys.monitoring.register_callback(tool, sys.monitoring.events.LINE, None)
        sys.monitoring.free_tool_id(tool)

    rows = []
    total_lines = total_hit = 0
    for name, path in modules.items():
        lines = _executable_lines(path)
        hit = lines & executed[name]
        total_lines += len(lines)
        total_hit += len(hit)
        rows.append({
            "module": f"liquiditywatch/{path.name}",
            "executable_lines": len(lines),
            "executed_lines": len(hit),
            "line_coverage_percent": round(100 * len(hit) / len(lines), 1) if lines else 100.0,
            "missed_lines": sorted(lines - hit),
        })
    return {
        "tool": "sys.monitoring LINE events (stdlib, line coverage only)",
        "tests_run": result.testsRun,
        "tests_passed": result.wasSuccessful(),
        "failures": len(result.failures),
        "errors": len(result.errors),
        "executable_lines": total_lines,
        "executed_lines": total_hit,
        "line_coverage_percent": round(100 * total_hit / total_lines, 1),
        "modules": rows,
    }


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--tests", default="tests")
    parser.add_argument("--json", type=Path, help="write full report JSON here")
    args = parser.parse_args(argv)
    report = run_coverage(args.tests)
    if args.json:
        args.json.write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print(f"{report['tests_run']} tests, passed={report['tests_passed']}, "
          f"line coverage {report['executed_lines']}/{report['executable_lines']} "
          f"= {report['line_coverage_percent']}%")
    for row in sorted(report["modules"], key=lambda r: r["line_coverage_percent"]):
        print(f"  {row['line_coverage_percent']:5.1f}%  {row['module']} "
              f"({row['executed_lines']}/{row['executable_lines']})")
    return 0 if report["tests_passed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
