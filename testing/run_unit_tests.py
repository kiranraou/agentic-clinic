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


def node_command():
    """The Node executable: the one on PATH, else the one from the nodejs-wheel-binaries package."""
    found = shutil.which("node")
    if found:
        return [found]
    try:
        import nodejs_wheel
    except ImportError:
        return None
    folder = os.path.dirname(nodejs_wheel.__file__)
    for name in ("bin/node", "node.exe", "bin/node.exe"):
        if os.path.isfile(os.path.join(folder, name)):
            return [os.path.join(folder, name)]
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
            rows.append((site, 0, ["Node is not installed: run  %pip install nodejs-wheel-binaries  first"]))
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
