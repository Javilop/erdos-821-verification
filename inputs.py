"""Reconstruct the exact source closure using the pinned Git trees and published patches."""
import hashlib
import json
from pathlib import Path
import re
import subprocess as sp
from graph import make_graph, source, check

ROOT = Path(__file__).resolve().parent
WORK = ROOT / ".work"
PROJECT = json.loads((ROOT / "project.json").read_text())
MATH = "d13f23b723b8a846827a245b89c10fc7d3f11612"
LEAN = "5045d0056413266e57c625dcd7c365b10e377c52"
OBJ = WORK / "objects"
SRC = WORK / "src"


def git(folder, *args, data=None):
    return sp.check_output(["git", *args], cwd=folder, input=data, text=True).strip()


def fetch(folder, url, rev, partial=False):
    check(re.fullmatch(r"https://github.com/[\w.-]+/[\w.-]+", url), url)
    check(re.fullmatch("[a-f0-9]{40}", rev), rev)
    folder.mkdir(parents=True, exist_ok=False)
    git(folder, "init", "-q")
    git(folder, "remote", "add", "origin", url)
    flags = []
    if partial:
        git(folder, "config", "remote.origin.promisor", "true")
        git(folder, "config", "remote.origin.partialCloneFilter", "blob:none")
        flags.append("--filter=blob:none")
    git(folder, "fetch", "-q", "--depth=1", "--no-tags", *flags, "origin", rev)
    check(git(folder, "rev-parse", "FETCH_HEAD") == rev, str(folder))
    if not partial:
        git(folder, "checkout", "-q", "--detach", rev)
        check(git(folder, "rev-parse", "HEAD") == rev, str(folder))
    print("Pinned", url, rev, flush=True)


def verify_digest(data, expected, label):
    check(hashlib.sha256(data).hexdigest() == expected, "Source mismatch " + label)


def extract(digests):
    folder = WORK / "openai"
    rev = PROJECT["source"]
    fetch(folder, "https://github.com/openai/math", rev, True)
    files = {"lean/" + s: s for s in digests if s.startswith("OAI/") or s in PROJECT["meta"]}
    tree = git(folder, "ls-tree", "-r", rev, "lean").splitlines()
    blobs = {}
    for line in tree:
        loc, path = line.split("\t", 1)
        if path in files:
            mode, kind, key = loc.split()
            check(mode == "100644" and kind == "blob", path)
            blobs[files[path]] = key
    check(set(blobs) == set(files.values()), "Missing OpenAI source path")
    git(folder, "-c", "fetch.negotiationAlgorithm=noop", "fetch", "origin",
        "--no-tags", "--no-write-fetch-head", "--recurse-submodules=no",
        "--filter=blob:none", "--stdin", "-q", data="".join(k + "\n" for k in blobs.values()))
    with sp.Popen(["git", "cat-file", "--batch"], cwd=folder, stdin=sp.PIPE, stdout=sp.PIPE) as proc:
        for path, key in blobs.items():
            proc.stdin.write(key.encode() + b"\n")
            proc.stdin.flush()
            header = proc.stdout.readline().split()
            check(header[:2] == [key.encode(), b"blob"], path)
            data = proc.stdout.read(int(header[2]))
            check(proc.stdout.read(1) == b"\n", path)
            verify_digest(data, digests[path], path)
            dest = SRC / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
        proc.stdin.close()
        check(proc.wait() == 0, "cat-file failed")
    print("PASS OpenAI tree and byte checks", len(blobs), flush=True)


def inputs():
    digests = {name: h for h, name in (line.split("  ", 1) for line in
               (ROOT / "sources.sha256").read_text().splitlines())}
    check(all(not Path(k).is_absolute() and ".." not in Path(k).parts for k in digests), "Invalid path")
    check(len(digests) == PROJECT["modules"] + len(PROJECT["meta"]), "Wrong size")
    check(not WORK.exists(), "Use a clean checkout without .work/")
    WORK.mkdir()
    extract(digests)
    check((ROOT / "lean-toolchain").read_text().strip() ==
          (SRC / "lean-toolchain").read_text().strip(), "Toolchain mismatch")
    pins = {p["name"].strip("«»"): p for p in json.loads((SRC / "lake-manifest.json").read_bytes())["packages"]}
    check(pins["mathlib"]["rev"] == MATH, "Mathlib revision")
    roots = {"OAI": SRC}
    author = PROJECT["author"]
    proof = WORK / "formalization"
    fetch(proof, author["url"], author["rev"])
    roots[author["prefix"]] = proof
    for extra in PROJECT["extra"]:
        roots[extra.split(".")[0]] = proof
    check((proof / "lean-toolchain").read_text().strip() ==
          (SRC / "lean-toolchain").read_text().strip(), "Formalization toolchain mismatch")
    for name in PROJECT["packages"]:
        p = pins[name]
        dest = WORK / name
        fetch(dest, p["url"], p["rev"])
        patch = SRC / "patches" / (name + "-lean4341.patch")
        if patch.is_file():
            git(dest, "apply", "--whitespace=nowarn", "--check", str(patch))
            git(dest, "apply", "--whitespace=nowarn", str(patch))
            git(dest, "apply", "--reverse", "--check", "--whitespace=nowarn", str(patch))
        rename = {"LeanArchitect": "Architect", "fixed-point-theorems": "FixedPointTheorems"}
        roots[rename.get(name, name)] = dest
    graph, packages, files = make_graph(roots, [PROJECT["entry"], *PROJECT["extra"]])
    check(len(graph) == PROJECT["modules"], "Incomplete dependency graph")
    check(set(digests) == set(PROJECT["meta"]) | {source(n).as_posix() for n in files}, "Source coverage")
    for name, file in files.items():
        path = source(name).as_posix()
        data = file.read_bytes()
        verify_digest(data, digests[path], path)
        if name.startswith("OAI."):
            check(not re.search(rb"(?m)^\s*(?:axiom\s|sorry\b|admit\b|set_option debug.skipKernelTC)", data),
                  "Review OpenAI source " + path)
        else:
            dest = SRC / path
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
    check(not list(SRC.rglob("*.olean")), "Upstream compiled objects")
    try:
        verify_digest(data + b"!", digests[path], path)
    except ValueError:
        print("PASS corrupted source rejected", flush=True)
    else:
        raise RuntimeError("Failed hash control")
    print("PASS input graph and source digests", len(graph), "modules", flush=True)
    return pins, graph, packages
