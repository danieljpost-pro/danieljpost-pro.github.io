#!/usr/bin/env python3
"""Download the published resume.json files from danieljpost/resume-json.

tools/data_sources.json maps each served path to a branch. For every entry this script
finds the branch's latest commit with `git ls-remote`, downloads resume.json at exactly
that commit, checks that it parses as JSON and writes it to the path. Only resume.json is
copied: nothing else from the data repository is served on the site.

    python3 tools/sync_data.py            # update the files in place
    python3 tools/sync_data.py --check    # exit 1 if any file is out of date

The root resume.json is a symlink to resume-json/resume.json, so it follows master.
Afterwards, rebuild the pages' static views with tools/build_static.py and commit.
"""

import argparse
import json
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SOURCES = ROOT / "tools" / "data_sources.json"
RAW = "https://raw.githubusercontent.com/{repo}/{sha}/resume.json"


def branch_tips(repo: str, branches: set[str]) -> dict[str, str]:
    refs = [f"refs/heads/{b}" for b in sorted(branches)]
    out = subprocess.run(
        ["git", "ls-remote", f"https://github.com/{repo}", *refs],
        check=True, capture_output=True, text=True,
    ).stdout
    tips = {}
    for line in out.splitlines():
        sha, ref = line.split("\t")
        tips[ref.removeprefix("refs/heads/")] = sha
    missing = branches - tips.keys()
    if missing:
        sys.exit(f"Branch not found in {repo}: {', '.join(sorted(missing))}")
    return tips


def download(repo: str, sha: str) -> bytes:
    with urllib.request.urlopen(RAW.format(repo=repo, sha=sha), timeout=30) as resp:
        body = resp.read()
    json.loads(body)  # refuse to publish a file that doesn't parse
    return body


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--check", action="store_true", help="report stale files, change nothing")
    args = ap.parse_args()

    config = json.loads(SOURCES.read_text())
    repo, sources = config["repo"], config["sources"]
    tips = branch_tips(repo, {s["branch"] for s in sources})

    bodies: dict[str, bytes] = {}
    stale = 0
    for src in sources:
        branch, sha = src["branch"], tips[src["branch"]]
        if sha not in bodies:
            bodies[sha] = download(repo, sha)
        target = ROOT / src["path"]
        current = target.read_bytes() if target.is_file() else None
        if current == bodies[sha]:
            state = "unchanged"
        else:
            stale += 1
            state = "stale" if args.check else "updated"
            if not args.check:
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(bodies[sha])
        print(f"{state:9}  {src['path']:40}  {branch} @ {sha[:7]}")

    return 1 if args.check and stale else 0


if __name__ == "__main__":
    sys.exit(main())
