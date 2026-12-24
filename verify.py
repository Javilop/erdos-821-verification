"""Fresh compilation and kernel replay of the pinned project and statement checks."""
import argparse
import concurrent.futures as cf
import json
import os
from pathlib import Path
import re
import shutil
import subprocess as sp
import sys
import time
from graph import source, check
from inputs import ROOT, WORK, SRC, OBJ, PROJECT, LEAN, MATH, inputs, fetch, git

LOGS = WORK / "logs"
STANDARD = {"propext", "Classical.choice", "Quot.sound"}


def setup(pins, packages):
    math = WORK / "mathlib"
    fetch(math, pins["mathlib"]["url"], MATH)
    deps = json.loads((math / "lake-manifest.json").read_bytes())["packages"]
    check(len(deps) == 8, "Unexpected number of mathlib dependencies")
    paths = [math]
    for p in deps:
        check(pins[p["name"]]["rev"] == p["rev"] and re.fullmatch(r"\w+", p["name"]), p["name"])
        dest = math / ".lake/packages" / p["name"]
        fetch(dest, p["url"], p["rev"])
        paths.append(dest)
    cache = WORK / "mathlibCache"
    os.environ["MATHLIB_CACHE_DIR"] = str(cache)
    modules = PROJECT["mathlib_imports"]
    targets = ["Mathlib"] if "Mathlib" in modules else modules
    for attempt in range(3):
        if sp.run(["lake", "exe", "cache", "get", *targets], cwd=math).returncode == 0:
            break
        check(attempt < 2, "mathlib cache download failed")
    if cache.exists():
        shutil.rmtree(cache)
    for folder in paths:
        check(git(folder, "status", "--porcelain", "--untracked-files=no") == "", str(folder))
    libs = [p / ".lake/build/lib/lean" for p in paths]
    for m in set(packages) | set(modules):
        if m.split(".")[0] in {"Init", "Lean", "Std"}:
            continue
        check(any((p / source(m).with_suffix(".olean")).is_file() for p in libs), "Missing " + m)
    os.environ["LEAN_PATH"] = os.pathsep.join(map(str, [OBJ, *libs]))
    print("PASS mathlib dependencies", flush=True)


def compile_file(name, folder):
    cmd = ["lean", "-j1"]
    if name.startswith(("OAI.", "PrimeNumberTheoremAnd.", "FixedPointTheorems.", PROJECT["author"]["prefix"] + ".")):
        cmd.append("-DautoImplicit=false")
    obj = OBJ / source(name).with_suffix(".olean")
    obj.parent.mkdir(parents=True, exist_ok=True)
    proc = sp.run([*cmd, "-o", obj, source(name)], cwd=folder, stdout=sp.PIPE, stderr=sp.STDOUT,
                  text=True, encoding="utf-8")
    (LOGS / f"{name}.log").write_text(proc.stdout, encoding="utf-8")
    if proc.returncode or not obj.is_file():
        raise RuntimeError(f"Compilation failed in {name} (exit {proc.returncode})\n{proc.stdout[-18000:]}")
    check(not re.search(r"declaration uses ['`]sorry['`]", proc.stdout), "Placeholder in " + name)
    return proc.stdout


def build(deps, jobs):
    # Traverse the longest remaining dependency chains first.
    OBJ.mkdir(exist_ok=False)
    rank = {name: 0 for name in deps}
    for name in reversed(deps):
        for dep in deps[name]:
            rank[dep] = max(rank[dep], rank[name] + 1)
    pending = set(deps)
    running = {}
    finished = set()
    start = time.monotonic()
    with cf.ThreadPoolExecutor(max_workers=jobs) as pool:
        while pending or running:
            ready = [n for n in pending if deps[n] <= finished]
            for name in sorted(ready, key=lambda n: (-rank[n], n))[:jobs - len(running)]:
                pending.remove(name)
                job = pool.submit(compile_file, name, SRC)
                running[job] = name
            check(running, "No buildable module")
            for job in cf.wait(running, return_when=cf.FIRST_COMPLETED).done:
                name = running.pop(job)
                job.result()
                finished.add(name)
                print(f"{len(finished):4}/{len(deps)}  {time.monotonic()-start:6.1f}s  {name}", flush=True)
    check(finished == set(deps) and PROJECT["entry"] in finished, "Incomplete build")
    print("PASS complete source compilation", flush=True)


def audit(text, expected):
    found = {}
    pattern = r"'([^']+)' (?:does not depend on any axioms|depends on axioms:\s*\[([^\]]*)\])"
    for name, body in re.findall(pattern, text):
        check(name not in found, "Repeated axiom report for " + name)
        found[name] = {a.strip() for a in body.split(",") if a.strip()}
    check(found.keys() == set(expected), f"Unexpected reports {found.keys() ^ set(expected)}")
    for name, axioms in found.items():
        check(axioms <= STANDARD, f"{name} uses {axioms}")


def check_endpoints():
    manifest = json.loads((ROOT / "reports.json").read_text())
    for name in PROJECT["adapters"]:
        report = compile_file(name, ROOT)
        print(report, flush=True)
        audit(report, manifest[name])
        for bad in ["", report.replace("depends on axioms: [", "depends on axioms: [sorryAx, ", 1)]:
            try:
                audit(bad, manifest[name])
            except ValueError:
                continue
            raise RuntimeError("Bad audit accepted for " + name)
        print("PASS", name, "reports", len(manifest[name]), "and negative controls", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--jobs", type=int, default=1, help="concurrent lean -j1 processes")
    parser.add_argument("--sources-only", action="store_true", help="stop before building Lean")
    args = parser.parse_args()
    check(args.jobs > 0, "Invalid number of workers")
    os.environ.pop("LEAN_PATH", None)
    os.environ.update(LEAN_NUM_THREADS="1", MATHLIB_NO_CACHE_ON_UPDATE="1", OMP_NUM_THREADS="1")
    pins, graph, packages = inputs()
    sp.run([sys.executable, "-B", "compare_targets.py"], cwd=ROOT, check=True)
    if args.sources_only:
        print("Source and statement checks only. Lean was not run.")
        return
    version = sp.check_output(["lean", "--version"], cwd=ROOT, text=True)
    print(version)
    check("version 4.34.1," in version and LEAN in version, "Incorrect Lean toolchain")
    LOGS.mkdir()
    setup(pins, packages)
    build(graph, args.jobs)
    check_endpoints()
    last = PROJECT["adapters"][-1]
    print("Kernel replay from a fresh environment", last, flush=True)
    sp.run(["leanchecker", "--fresh", "-v", last], cwd=ROOT, check=True)
    print("PASS fresh kernel replay", last, "and all imports.", flush=True)


if __name__ == "__main__":
    main()
