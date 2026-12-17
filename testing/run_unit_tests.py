"""Run every unit test in this repository and print one summary.

    python testing/run_unit_tests.py

Runs the clinic's and the health plan's JavaScript tests with Node 22 or newer, and the
Python tests for databricks_app.py. Where Node is not installed (a Databricks notebook,
for example), install it from PyPI first:  %pip install nodejs-wheel-binaries
"""
import glob
import os
import shutil
import subprocess
import sys
import unittest

REPO = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def node_works(path):
    """True when this Node runs on this computer and is version 22 or newer.

    A Node built for another processor (an x86 build on an ARM computer, say) fails here
    with "Exec format error", so the next candidate is tried.
    """
    try:
        out = subprocess.run([path, "--version"], capture_output=True, text=True, timeout=30).stdout.strip()
        return int(out.lstrip("v").split(".")[0]) >= 22
    except (OSError, ValueError, subprocess.SubprocessError):
        return False


def node_command():
    """A working Node: from the nodejs-wheel-binaries package if installed, else from PATH."""
    candidates = []
    try:
        import nodejs_wheel
        folder = os.path.dirname(nodejs_wheel.__file__)
        candidates += [os.path.join(folder, name) for name in ("bin/node", "node.exe", "bin/node.exe")]
    except ImportError:
        pass
    if shutil.which("node"):
        candidates.append(shutil.which("node"))
    for path in candidates:
        if os.path.isfile(path) and node_works(path):
            return [path]
    return None


def run_js(site, node):
    """Run one site's tests; return (passed, failed, output)."""
    files = sorted(glob.glob(os.path.join(REPO, site, "tests", "*.test.mjs")))
    result = subprocess.run(node + ["--test", "--test-reporter=tap", *files], cwd=os.path.join(REPO, site),
                            capture_output=True, text=True)
    lines = result.stdout.splitlines()
    passed = sum(1 for line in lines if line.startswith("ok "))
    failed = [line for line in lines if line.startswith("not ok ")]
    return passed, failed, result.stdout + result.stderr


def main():
    rows = []
    node = node_command()
    for site in ("agentic_clinic", "health_plan"):
        if not node:
            rows.append((site, 0, ["No working Node 22+ found: run  %pip install nodejs-wheel-binaries  first"]))
            continue
        passed, failed, output = run_js(site, node)
        if failed:
            print(output[-6000:])
        rows.append((site, passed, failed))

    sys.path.insert(0, os.path.join(REPO, "testing"))
    suite = unittest.defaultTestLoader.discover(os.path.join(REPO, "testing"), pattern="test_*.py")
    py = unittest.TextTestRunner(verbosity=1, stream=sys.stdout).run(suite)
    py_failed = [f"{test.id()}" for test, _ in py.failures + py.errors]
    rows.append(("databricks_app.py", py.testsRun - len(py_failed), py_failed))

    print("\nUnit test summary")
    print(f"{'Suite':<20}{'Passed':>8}{'Failed':>8}")
    for name, passed, failed in rows:
        print(f"{name:<20}{passed:>8}{len(failed):>8}")
        for line in failed:
            print("   FAIL", line)
    total_failed = sum(len(failed) for _, _, failed in rows)
    print("\nRESULT:", "ALL PASSED" if total_failed == 0 else f"{total_failed} FAILED")
    return 1 if total_failed else 0


if __name__ == "__main__":
    sys.exit(main())
