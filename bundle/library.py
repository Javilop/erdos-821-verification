#!/usr/bin/env python3
"""Optional library preparation in a new directory, separate from the checker."""
import argparse
import json
from pathlib import Path
import re
import subprocess as sp
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay as r


def fetch(directory, url, revision):
    r.require(re.fullmatch(r"https://github.com/[\w.-]+/[\w.-]+", url), "Expected a GitHub origin")
    r.require(re.fullmatch("[a-f0-9]{40}", revision), "Expected a full revision")
    directory.mkdir(parents=True, exist_ok=False)
    for args in (["init", "-q"], ["remote", "add", "origin", url],
                 ["fetch", "--depth=1", "--no-tags", "origin", revision],
                 ["checkout", "--detach", "-q", revision]):
        r.run(["git", *args], directory)
    r.git_pin(directory, revision, url)
    print("PIN", url, revision, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--case", choices=["686", "821"], required=True)
    parser.add_argument("--mathlib", type=Path, required=True)
    parser.add_argument("--mode", choices=["cache", "source", "inspect"], required=True,
                        help="cache and source contact upstream services, inspect is local only")
    args = parser.parse_args()
    r.toolchain()
    math = args.mathlib.resolve()
    if args.mode != "inspect":
        r.require(not math.exists(), "Use a new directory for the library checkout")
        fetch(math, "https://github.com/leanprover-community/mathlib4", r.MATH)
        packages = json.loads((math / "lake-manifest.json").read_bytes())["packages"]
        r.require(len(packages) == 8, "Unexpected number of pinned packages")
        for pkg in packages:
            r.require(re.fullmatch("[a-zA-Z0-9_]+", pkg["name"]) and pkg["type"] == "git",
                      "Unexpected package")
            fetch(math / ".lake/packages" / pkg["name"], pkg["url"], pkg["rev"])
        env = r.clean_env()
        env.update(MATHLIB_NO_CACHE_ON_UPDATE="1", MATHLIB_CACHE_DIR=str(math / ".lake/cache"))
        targets = r.base686() if args.case == "686" else ["Mathlib"]
        if args.mode == "cache":
            cmd = ["lake", "exe", "cache", "get", *targets]
        else:
            env.update(LAKE_NO_CACHE="true", LAKE_ARTIFACT_CACHE="false")
            cmd = ["lake", "--no-cache", "build", *["+" + name + ":olean" for name in targets]]
        sp.run(cmd, check=True, cwd=math, env=env)
    r.library(math, args.case)
    print("Library inputs checked. No submitted proof was checked.")


if __name__ == "__main__":
    main()
