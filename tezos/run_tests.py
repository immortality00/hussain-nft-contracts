"""Run every SmartPy test file; exit 1 if any fails.

    tezos/.venv/bin/python tezos/run_tests.py [--jobs N]

Each file runs in its own process, from tezos/build/, where SmartPy writes
each scenario's compiled contracts and log in a folder named after the
scenario: files run side by side, so no two may share a scenario name.
"""

import argparse
import glob
import os
import re
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
BUILD = os.path.join(HERE, "build")
# Reads what test_interface.py compiled, so it runs once the others are done.
LAST = "test_michelson.py"


def shared_scenarios(paths):
    owners = {}
    for path in paths:
        with open(path) as handle:
            for name in re.findall(r'(?:test_scenario|every_step)\("([^"]+)"', handle.read()):
                owners.setdefault(name, []).append(os.path.basename(path))
    return {name: files for name, files in owners.items() if len(files) > 1}


def run(path):
    started = time.monotonic()
    result = subprocess.run(
        [sys.executable, path], cwd=BUILD, env=dict(os.environ, PYTHONPATH=HERE),
        capture_output=True, text=True,
    )
    ok = result.returncode == 0
    report = "%s %s (%d s)" % ("ok     " if ok else "FAILED ", os.path.basename(path),
                               time.monotonic() - started)
    if not ok:
        lines = [l for l in result.stderr.splitlines() if "is deprecated" not in l]
        report += "\n" + "\n".join("        " + l for l in lines[-15:])
    print(report, flush=True)
    return ok


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--jobs", type=int, default=min(4, os.cpu_count() or 1))
    jobs = max(1, parser.parse_args().jobs)
    paths = sorted(glob.glob(os.path.join(HERE, "tests", "test_*.py")))
    shared = shared_scenarios(paths)
    if shared:
        sys.exit("scenario names used twice: %s" % shared)
    os.makedirs(BUILD, exist_ok=True)
    last = [path for path in paths if os.path.basename(path) == LAST]
    with ThreadPoolExecutor(jobs) as pool:
        passed = list(pool.map(run, [path for path in paths if path not in last]))
    passed += [run(path) for path in last]
    failed = passed.count(False)
    print("%d failed" % failed if failed else "all passed")
    sys.exit(1 if failed else 0)


if __name__ == "__main__":
    main()
