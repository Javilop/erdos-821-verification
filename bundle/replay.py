#!/usr/bin/env python3
"""Check an inert proof packet, or export one from a completed source build.

Only 'send' accepts project modules. 'check' uses fixed, reviewer-owned goals
and never imports the project or the producer. No command downloads anything.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess as sp
import tempfile
import time

ROOT = Path(__file__).resolve().parent
LEAN = "5045d0056413266e57c625dcd7c365b10e377c52"
MATH = "d13f23b723b8a846827a245b89c10fc7d3f11612"
BASE686 = "7a1f2df1eb2f3449df221abcca3d4a6cf238ebd4fc1bce3ea55354d88d79efe6"
GOAL_HASH = {
    "686": "867365b96d59414edb7c7775ec4261c28b817582438b98e6cef38e3ba71dc788",
    "821": "887d64abea6460709e1eed08cf2e4b9b984f01dce65570c169bd538dc2033f73",
    "sample": "415f5ca5cc0267ed61a85ecd0ae92327f6ffd665663f2707174f669524b615bb",
    "mini": "0f91ef77d4e032ed158fa9d0f768cecdf3d30efa0d83f68a734395b66e9c5339",
}
MAX_PACKET = 2 ** 31
STANDARD = ["propext", "Classical.choice", "Quot.sound"]

# Names and goals come only from this reviewed source. The packet carries no
# goal list, import paths, proof tactics, syntax or serialized Lean objects.
CASE = {
    "686": ("Review686", "targets/Expected686.lean", {
        "BlockATG.large_lengths": "Expected.lengths",
        "BlockATG.forbidden_progression": "Expected.progression",
        "BlockATG.not_erdos_686": "Expected.mainNo",
        "BlockATG.not_erdos_686_square": "Expected.squareNo",
        "Review686.old_main_no": "Expected.oldMainNo",
        "Review686.old_square_no": "Expected.oldSquareNo",
        "Review686.main_no": "Expected.mainNo",
        "Review686.square_no": "Expected.squareNo",
        "Review686.main_same": "Expected.sameMain",
        "Review686.square_same": "Expected.sameSquare",
    }),
    "821": ("Review821", "targets/Expected821.lean", {
        "Erdos821.Final.supply": "Expected.supply",
        "Erdos821.Final.statement": "Expected.target",
        "Erdos821.erdos_821": "Expected.target",
        "Review821.target": "Expected.target",
        "Review821.explicit_of_infinite": "Expected.transfer",
        "Review821.positive_witnesses": "Expected.positive",
    }),
    "sample": ("BlockATG.ExactTarget", "tests/ExpectedSample.lean", {
        "BlockATG.blockEq_of_dvd": "Expected.block",
        "BlockATG.near_direction_bound": "Expected.nearby",
        "BlockATG.log_nat_nonneg": "Expected.logBound",
        "BlockATG.gcd_cost": "Expected.gcdBound",
        "BlockATG.integer_of_uniform": "Expected.blocks",
    }),
    "mini": ("Mini", "tests/ExpectedMini.lean", {
        "Demo.identity": "Expected.first",
        "Demo.more": "Expected.second",
        "Demo.stringCase": "Expected.third",
        "Demo.mutualCase": "Expected.fourth",
    }),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def stage():
    return tempfile.TemporaryDirectory(prefix=".stage-", dir=ROOT)


def clean_env(paths=()):
    # In particular ignore a caller's Lake / Lean search paths, including
    # LEAN_SYSROOT. Use only a fresh stage and the specified library roots.
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(("LEAN_", "LAKE_", "GIT_", "DYLD_", "LD_"))}
    env.update(LEAN_NUM_THREADS="1", OMP_NUM_THREADS="1", RAYON_NUM_THREADS="1")
    if paths:
        require(all(p.is_absolute() and os.pathsep not in str(p) for p in paths),
                "Invalid module search path")
        env["LEAN_PATH"] = os.pathsep.join(map(str, paths))
    return env


def run(cmd, cwd, paths=(), *, rejection=None):
    proc = sp.run(cmd, cwd=cwd, env=clean_env(paths), stdin=sp.DEVNULL,
                  stdout=sp.PIPE, stderr=sp.STDOUT)
    output = proc.stdout.decode("utf-8", "replace")
    if rejection is not None:
        require(proc.returncode == 1 and
                any(line.startswith("uncaught exception: " + rejection)
                    for line in output.splitlines()) and
                not any(line.startswith("PASS ") for line in output.splitlines()),
                f"Expected a controlled rejection for {rejection!r}, "
                f"received exit {proc.returncode} and {output[-1800:]!r}")
    elif proc.returncode:
        # Keep names and proof diagnostics from untrusted input off raw CI lines.
        raise RuntimeError(f"{Path(cmd[0]).name} exit {proc.returncode}: {output[-2400:]!r}")
    return output


def toolchain():
    output = run(["lean", "--version"], ROOT).strip()
    require("version 4.34.1," in output and f"commit {LEAN}," in output,
            "Expected the Lean 4.34.1 release")
    print(output, flush=True)


def git_pin(directory, rev, url):
    def git(*args):
        return run(["git", "--no-optional-locks", *args], directory).strip()

    require(re.fullmatch("[0-9a-f]{40}", rev) and git("rev-parse", "HEAD") == rev,
            f"Wrong revision in {directory}")
    require(git("remote", "get-url", "origin").removesuffix(".git") == url.removesuffix(".git"),
            f"Unexpected Git origin in {directory}")
    require(not git("status", "--porcelain", "--untracked-files=no"),
            f"Tracked changes in {directory}")


def base686():
    source = ROOT / "targets/Base686.txt"
    require(hashlib.sha256(source.read_bytes()).hexdigest() == BASE686, "Library list changed")
    names = source.read_text(encoding="utf-8").splitlines()
    require(len(names) == 381 and sorted(set(names)) == names and
            all(re.fullmatch(r"(Mathlib|Batteries)(?:\.[a-zA-Z0-9_]+)+", n) for n in names),
            "Malformed library list")
    return names


def library(math, case):
    math = math.resolve(strict=True)
    git_pin(math, MATH, "https://github.com/leanprover-community/mathlib4")
    require((math / "lean-toolchain").read_text().strip() == "leanprover/lean4:v4.34.1",
            "Wrong mathlib toolchain")
    pins = json.loads((math / "lake-manifest.json").read_bytes())["packages"]
    require(len(pins) == len({p["name"] for p in pins}) == 8,
            "Expected eight pinned mathlib packages")
    roots = [math]
    for pin in pins:
        require(re.fullmatch("[A-Za-z0-9_]+", pin["name"]) and pin["type"] == "git",
                "Unexpected package")
        package = math / ".lake/packages" / pin["name"]
        git_pin(package, pin["rev"], pin["url"])
        roots.append(package)
    paths = []
    for root in roots:
        lib = root / ".lake/build/lib/lean"
        if lib.is_dir():
            require(lib.resolve().is_relative_to(root.resolve()),
                    f"Unexpected redirected build directory {lib}")
            paths.append(lib.resolve())
    require(paths and paths[0] == math / ".lake/build/lib/lean", "Missing mathlib build")
    names = (base686() if case == "686" else ["Mathlib"] if case == "821" else [])
    for name in names:
        rel = Path(*name.split(".")).with_suffix(".olean")
        require(any((lib / rel).is_file() for lib in paths), "Missing library " + name)
    print(f"LIBRARY {MATH}, eight dependency revisions checked", flush=True)
    return paths


def program(directory, name, interpreted):
    """Compile the selected reviewed source in isolation. No project imports."""
    file = name + ".lean"
    shutil.copyfile(ROOT / file, directory / file)
    cmd = ["lean", "-j1", "-s65520", "-DwarningAsError=true"]
    if interpreted:
        return [*cmd, "--run", file]
    run([*cmd, "-c", name + ".c", file], directory)
    exe = directory / (name.lower() + "-local")
    run(["leanc", "-O2", "-o", exe, name + ".c"], directory)
    return [exe]


def expected(directory, case, libs, *, shape=False):
    """The reviewer's target file is freshly elaborated before reading proofs."""
    source = ROOT / CASE[case][1]
    data = source.read_bytes()
    require(hashlib.sha256(data).hexdigest() == GOAL_HASH[case], "Reviewed target file changed")
    (directory / "Expected.lean").write_bytes(data)
    if case == "686":
        base686()
        shutil.copyfile(ROOT / "targets/Base686.txt", directory / "Base686.txt")
    cmd = ["lean", "-j1", "-s65520", "-DwarningAsError=true"]
    run([*cmd, "-o", "Expected.olean", "Expected.lean"], directory, libs)
    require((directory / "Expected.olean").is_file(), "Missing target module")
    if shape and case == "686":
        shutil.copyfile(ROOT / "tests/Shape686.lean", directory / "Shape686.lean")
        run([*cmd, "Shape686.lean"], directory, [directory, *libs])
    print(f"GOALS {case} {GOAL_HASH[case]}", flush=True)


def project_modules(paths, entry):
    # This is used on the producing machine only.
    names = set()
    for path in paths:
        require(path.is_dir(), "Object directory missing")
        for file in path.rglob("*.olean"):
            rel = file.relative_to(path)
            name = ".".join(rel.with_suffix("").parts)
            require(re.fullmatch(r"[a-zA-Z0-9_]+(?:\.[a-zA-Z0-9_]+)*", name) and
                    name.split(".")[0] not in {"Lean", "Init", "Std", "Mathlib", "Batteries",
                                              "Expected", "ProofChecked"}, "Wrong object root")
            require(name not in names, "Duplicate project module " + name)
            names.add(name)
    require(entry in names, f"No compiled {entry} in supplied directories")
    return sorted(names)


def pack(directory, cmd, entry, roots, objects, libs, packet, *, rejection=None):
    names = project_modules(objects, entry)
    (directory / "project.txt").write_text("".join(n + "\n" for n in names), encoding="utf-8")
    output = run([*cmd, packet, entry, "project.txt", *roots],
                 directory, [*objects, *libs], rejection=rejection)
    if rejection:
        return
    require(re.fullmatch(r"PACK [1-9]\d* declarations, [1-9]\d* expression nodes, [1-9]\d* bytes\n",
                         output) and packet.stat().st_size <= MAX_PACKET,
            "Malformed or oversized producer output")
    print(output, end="", flush=True)


def copy_packet(src, dst, digest=None):
    """Bind the check to one regular file, copied into the private stage."""
    hasher = hashlib.sha256()
    flags = os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
    with os.fdopen(os.open(src, flags), "rb") as source, dst.open("xb") as target:
        info = os.fstat(source.fileno())
        require(stat.S_ISREG(info.st_mode) and 0 < info.st_size <= MAX_PACKET, "Bad packet size")
        size = 0
        while data := source.read(1024 * 1024):
            size += len(data)
            require(size <= info.st_size, "Packet grew during copy")
            hasher.update(data)
            target.write(data)
        require(size == info.st_size, "Packet changed during copy")
    actual = hasher.hexdigest()
    if digest is not None:
        require(digest == actual, "Packet SHA-256 mismatch")
    print(f"PACKET {size} bytes SHA256 {actual}", flush=True)
    return actual


def check_axioms(body):
    names = body.split(", ") if body else []
    require(names == [a for a in STANDARD if a in names], "Unexpected axiom report")
    return set(names)


def validate(output, goals, case):
    """Reject missing / repeated / surplus reports even on process success."""
    lines = output.splitlines()
    require(len(lines) == 5 + 2 * len(goals), "Unexpected checker output length")
    require(re.fullmatch(r"PARSED [1-9]\d* expression nodes in \d+ ms", lines[0]), "No parse")
    base = re.fullmatch(r"BASE [1-9]\d* reachable declarations, permitted assumptions encountered \[(.*)\]",
                        lines[1])
    require(base, "Missing library report")
    allowed = check_axioms(base.group(1))
    require(re.fullmatch(r"BASE replayed into empty kernel in \d+ ms", lines[2]), "No base replay")
    require(re.fullmatch(r"PROOF rechecked [1-9]\d* declarations in \d+ ms", lines[3]),
            "No proof replay")
    reported = set()
    for i, (name, goal) in enumerate(goals.items()):
        require(lines[4 + i] == f"TARGET {name} checks against {goal}", "Wrong target")
        audit = re.fullmatch(r"AXIOMS " + re.escape(name) + r" \[(.*)\]", lines[4 + len(goals) + i])
        require(audit, f"Missing axiom report for {name}")
        reported.update(check_axioms(audit.group(1)))
    last = re.fullmatch(rf"PASS {case} {len(goals)} target\(s\), [1-9]\d* reachable constants, assumptions \[(.*)\]",
                        lines[-1])
    require(last, "Missing completion report")
    active = check_axioms(last.group(1))
    require(reported <= active <= allowed, "Inconsistent axiom reports")


def replay(directory, cmd, case, packet, libs, *, mapping=None, rejection=None):
    goals = CASE[case][2] if mapping is None else mapping
    bindings = [name + "=" + goal for name, goal in goals.items()]
    before = time.monotonic()
    output = run([*cmd, packet, case, *bindings], directory, [directory, *libs], rejection=rejection)
    if rejection is None:
        validate(output, goals, case)
        print(f"CHECK {time.monotonic() - before:.2f} seconds including library import", flush=True)
        print(output, end="", flush=True)
    return output


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    for action in ("send", "check", "goals"):
        sub = subs.add_parser(action)
        sub.add_argument("--case", choices=["686", "821", "sample"], required=True)
        sub.add_argument("--mathlib", type=Path, required=True)
        if action != "goals":
            sub.add_argument("--packet", type=Path, required=True)
            sub.add_argument("--interpreted", action="store_true", help="use lean --run without leanc")
        if action == "send":
            sub.add_argument("--objects", action="append", type=Path, required=True)
            sub.add_argument("--report-base", type=Path,
                             help="save a producer diagnostic only, never input to check")
        if action == "check":
            sub.add_argument("--sha256", required=True)
    args = parser.parse_args()
    toolchain()
    libs = library(args.mathlib, args.case)
    with stage() as temp:
        directory = Path(temp)
        packet = directory / "proof.lpr"
        if args.action == "goals":
            expected(directory, args.case, libs, shape=True)
            print("Target elaboration only. No submitted proof was checked.")
        elif args.action == "send":
            require(not args.packet.exists(), "Use a new output file")
            if args.report_base:
                require(not args.report_base.exists() and
                        args.packet.resolve() != args.report_base.resolve(), "Use a new diagnostic filename")
            entry, _, goals = CASE[args.case]
            objects = [d.resolve(strict=True) for d in args.objects]
            cmd = program(directory, "Pack", args.interpreted)
            pack(directory, cmd, entry, goals, objects, libs, packet)
            copy_packet(packet, args.packet)
            if args.report_base:
                with args.report_base.open("xb") as diag:
                    diag.write((directory / "proof.lpr.base").read_bytes())
        else:
            require(re.fullmatch("[a-f0-9]{64}", args.sha256), "Expected a lowercase SHA-256")
            expected(directory, args.case, libs)
            cmd = program(directory, "Check", args.interpreted)
            copy_packet(args.packet, packet, args.sha256)
            replay(directory, cmd, args.case, packet, libs)


if __name__ == "__main__":
    main()
