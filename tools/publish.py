#!/usr/bin/env python3
"""Bring every generated resume file up to date with one command.

Runs the other tools in order and stops at the first failure:

    tools/sync_data.py          copy the latest resume.json files
    tools/make_anonymized.py    rebuild anonymized/resume.json
    tools/build_static.py       rebuild the static view of each page in PAGES

It starts by checking that this branch has everything on its upstream branch. It never
commits or pushes: review the changes it lists, then do that yourself.

    python3 tools/publish.py            # update everything in place
    python3 tools/publish.py --check    # run every tool's check; write nothing, exit 1 on any failure
"""

import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PAGES = ("resume.html", "resume-develop.html")

# One at a time, because each build runs headless Chromium.
STEPS = [["sync_data.py"], ["make_anonymized.py"], *(["build_static.py", "--page", p] for p in PAGES)]


def git(*args: str) -> str:
    result = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
    if result.returncode:
        sys.exit(f"git {' '.join(args)} failed:\n{result.stderr.strip()}")
    return result.stdout


def require_current_branch() -> None:
    git("fetch", "--quiet")
    behind = int(git("rev-list", "--count", "HEAD..@{upstream}"))
    if behind:
        sys.exit(f"This branch is {behind} commit(s) behind its upstream. Run `git pull` first.")


def run(step: list[str], *extra: str) -> bool:
    print(f"\n== {' '.join([*step, *extra])}", flush=True)
    script, *args = step
    return subprocess.run([sys.executable, str(ROOT / "tools" / script), *args, *extra], cwd=ROOT).returncode == 0


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--check", action="store_true", help="run every tool's check and write nothing")
    args = ap.parse_args()

    if args.check:
        failed = [" ".join(step) for step in STEPS if not run(step, "--check")]
        print("\nOut of date or failing: " + "; ".join(failed) if failed else "\nEverything is up to date.")
        return 1 if failed else 0

    require_current_branch()
    for step in STEPS:
        if not run(step):
            print(f"\nStopped: {' '.join(step)} failed.", file=sys.stderr)
            return 1

    changes = git("status", "--short")
    print("\n" + (f"Changed files:\n{changes}\nReview them, then commit and push." if changes else "Nothing changed."))
    return 0


if __name__ == "__main__":
    sys.exit(main())
