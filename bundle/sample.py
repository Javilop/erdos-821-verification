#!/usr/bin/env python3
"""Offline end-to-end example using five source files from ZeHua Lu's work.

Supply the directory containing BlockATG, e.g. the .work/src prepared by
the source verification for problem 686. This does not check the final answer.
"""
import argparse
import hashlib
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay as r

# Topological order in the 10.5281/zenodo.25519038 distribution.
FILES = {
    "Reduction": "99e5a7b674f282606923961a7115d55e59855d906799d5687b43ff9c1e0f0d8b",
    "FactorMass": "f607f0878f0d5708f4b991653921af1b53470f4f07ba0d6a7477ebe9cf288f0d",
    "Estimate": "b03b235c04317d803244c186b86506ab89b4c70cbcb215416015788dfb4675d1",
    "Uniform": "89e3c3e5705fd1e7aef85d27b84019b0584e7dc41f2ac7ac3338ebe8ee3f8097",
    "ExactTarget": "8085040fe77ee723148df5bd026f79559e2869728edae7e973c12dd845962dfc",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--mathlib", type=Path, required=True)
    parser.add_argument("--interpreted", action="store_true")
    args = parser.parse_args()
    r.toolchain()
    libs = r.library(args.mathlib, "sample")
    entry, _, goals = r.CASE["sample"]
    lengths = {"BlockATG.large_lengths": "Expected.lengths"}
    with r.stage() as temp:
        t = Path(temp)
        objects = t / "objects"
        (objects / "BlockATG").mkdir(parents=True)
        (t / "BlockATG").mkdir()
        for module, digest in FILES.items():
            rel = Path("BlockATG") / (module + ".lean")
            source = (args.source / rel).read_bytes()
            r.require(hashlib.sha256(source).hexdigest() == digest, f"Source mismatch {rel}")
            (t / rel).write_bytes(source)
            log = r.run(["lean", "-j1", "-o", objects / rel.with_suffix(".olean"), rel],
                        t, [objects, *libs])
            r.require("declaration uses" not in log or "sorry" not in log, "Unexpected admission")
            print("SOURCE", rel, digest, flush=True)

        cmd = r.program(t, "Pack", args.interpreted)
        r.pack(t, cmd, entry, goals, [objects], libs, t / "example.lpr")
        example = (t / "example.lpr").read_bytes()
        print("SAMPLE SHA256", hashlib.sha256(example).hexdigest(), flush=True)

        # A separate, intentionally wrong structured statement.
        fixture = r.ROOT / "tests/Impossible.lean.in"
        (t / "Impossible.lean").write_bytes(fixture.read_bytes())
        r.run(["lean", "-j1", "-DwarningAsError=true", "-o", objects / "Impossible.olean",
               "Impossible.lean"], t, libs)
        r.pack(t, cmd, "Impossible", lengths, [objects], libs, t / "wrong.lpr")
        wrong = (t / "wrong.lpr").read_bytes()

    r.require(not objects.exists(), "Leaked producer object tree")
    with r.stage() as temp:
        tools = Path(temp)
        cmd = r.program(tools, "Check", args.interpreted)
        with r.stage() as child:
            d = Path(child)
            r.expected(d, "sample", libs)
            (d / "example.lpr").write_bytes(example)
            r.replay(d, cmd, "sample", d / "example.lpr", libs)
            changed = {**goals, "BlockATG.log_nat_nonneg": "Expected.block"}
            r.replay(d, cmd, "mini", d / "example.lpr", libs,
                     mapping=changed, rejection="target rejected")
            print("REJECT altered mathematical statement", flush=True)
        with r.stage() as child:
            d = Path(child)
            r.expected(d, "686", libs, shape=True)
            (d / "wrong.lpr").write_bytes(wrong)
            r.replay(d, cmd, "mini", d / "wrong.lpr", libs,
                     mapping=lengths, rejection="target rejected")
            print("REJECT vacuous representation with an impossible field", flush=True)
    print("PASS five intermediate results and two negative controls. No final answer was checked.")


if __name__ == "__main__":
    main()
