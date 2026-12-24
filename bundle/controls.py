#!/usr/bin/env python3
"""Exercise the data boundary with only the pinned Lean release, no mathlib."""
import argparse
import os
from pathlib import Path
import shutil
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
import replay as r


def num(n):
    return bytes([n]) if n < 128 else bytes([128 + n % 128]) + num(n // 128)


def name(parent, text):
    b = text.encode("utf-8")
    return num(1) + num(parent) + num(len(b)) + b


def packet(*frames):
    return b"LPR1" + b"".join(num(len(f)) + f for f in frames) + b"\x00"


def negative(label, fn):
    try:
        fn()
    except ValueError:
        print("REJECT", label, flush=True)
        return
    raise AssertionError("Unexpected success: " + label)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--interpreted", action="store_true")
    args = parser.parse_args()
    r.toolchain()
    _, _, good = r.CASE["mini"]

    # Sender. This directory is destroyed before creating the recipient.
    with r.stage() as temp:
        sender = Path(temp)
        pack = r.program(sender, "Pack", args.interpreted)
        objects = sender / "obj"
        objects.mkdir()
        for module, filename in [("Mini", "Mini.lean"), ("BadInput", "BadInput.lean.in")]:
            shutil.copyfile(r.ROOT / "tests" / filename, sender / (module + ".lean"))
            log = r.run(["lean", "-j1", "-o", objects / (module + ".olean"), module + ".lean"], sender)
            r.require(("uses `sorry`" in log) == (module == "BadInput"), "Fixture mismatch")
        sample = sender / "clean.lpr"
        r.pack(sender, pack, "Mini", good, [objects], [], sample)
        correct = sample.read_bytes()
        olean = (objects / "Mini.olean").read_bytes()
        holes = {}
        for label in ["hole", "hiddenHole"]:
            out = sender / (label + ".lpr")
            r.pack(sender, pack, "BadInput", ["Demo." + label], [objects], [], out)
            holes[label] = out.read_bytes()
        r.pack(sender, pack, "BadInput", ["Demo.bad"], [objects], [], sender / "bad.lpr",
               rejection="forbidden declaration")
        print("REJECT project axiom at producer", flush=True)

    r.require(not objects.exists(), "Leaked producer object tree")
    os.environ["LEAN_PATH"] = str(objects)  # Must be ignored by the wrapper.
    os.environ["LEAN_SYSROOT"] = str(objects)
    with r.stage() as temp:
        recipient = Path(temp)
        r.expected(recipient, "mini", [])
        check = r.program(recipient, "Check", args.interpreted)
        file = recipient / "test.lpr"
        file.write_bytes(correct)
        output = r.replay(recipient, check, "mini", file, [])
        negative("wrong artifact digest", lambda: r.copy_packet(file, recipient / "copy", "0" * 64))
        negative("missing audit", lambda: r.validate(output.replace("AXIOMS Demo.identity []\n", ""), good, "mini"))
        negative("forged audit", lambda: r.validate(output.replace("Demo.identity []", "Demo.identity [sorryAx]"), good, "mini"))
        negative("missing completion", lambda: r.validate(output.split("PASS ")[0], good, "mini"))

        def reject(label, data, why, mapping=good):
            file.write_bytes(data)
            r.replay(recipient, check, "mini", file, [], mapping=mapping, rejection=why)
            print("REJECT", label, "(", why, ")", flush=True)

        for profile in ("686", "821", "sample"):
            goals = dict(r.CASE[profile][2])
            goals.pop(next(iter(goals)))
            r.replay(recipient, check, profile, file, [], mapping=goals,
                     rejection="wrong target list for this profile")
            print("REJECT omitted root in profile", profile, flush=True)
        reject("changed mathematical claim", correct, "target rejected",
               {**good, "Demo.identity": "Expected.altered"})
        reject("unproved root", correct, "missing project root",
               {**good, "Demo.absent": "Expected.yes"})
        reject("unused project theorem", correct, "unreachable declaration",
               {name: goal for name, goal in good.items() if name != "Demo.stringCase"})
        for label, payload in holes.items():
            reject(label, payload, "disallowed assumption", {"Demo." + label: "Expected.refute"})

        # Manufacture data without using the sender. Name indices 1..5 are
        # Demo, Demo.forged, False, True, True.intro. Terms 0 and 1 are constants.
        names = name(0, "Demo") + name(1, "forged") + name(0, "False") + name(0, "True") + name(4, "intro")
        def terms(t=3, value=5):
            return bytes([12, t, 0, 12, value, 0])

        theorem = bytes([20, 2, 0, 0, 1])
        false = {"Demo.forged": "Expected.refute"}
        true = {"Demo.forged": "Expected.yes"}
        valid = terms(4) + theorem
        file.write_bytes(packet(names + valid))
        r.replay(recipient, check, "mini", file, [], mapping=true)
        reject("True.intro as a proof of False", packet(names + terms() + theorem), "kernel rejected", false)
        reject("circular proof", packet(names + terms(3, 2) + theorem), "kernel rejected", false)
        reject("valid proof under wrong target", packet(names + valid), "target rejected", false)
        reject("double definition", packet(names + valid, valid), "reserved or duplicate declaration", true)
        reject("library collision", packet(names + terms(4) + bytes([20, 4, 0, 0, 1])),
               "reserved or duplicate declaration", true)
        reject("definition substituted for theorem",
               packet(names + terms(4) + bytes([21, 2, 0, 0, 1, 0])), "root is not a theorem", true)
        reject("opaque substituted for theorem",
               packet(names + terms(4) + bytes([22, 2, 0, 0, 1])), "root is not a theorem", true)
        reject("spurious universe parameter",
               packet(names + terms(4) + bytes([20, 2, 1, 1, 0, 1])), "root must be universe-closed", true)
        reject("unresolved constant", packet(names + name(0, "Unknown") + terms(3, 6) + theorem),
               "kernel rejected", false)

        for label, data, message in [
            ("object file as packet", olean, "wrong packet format"),
            ("truncated header", b"LPR", "truncated input"),
            ("extra byte", correct + b"\0", "trailing bytes"),
            ("missing terminator", correct[:-1], "truncated input"),
            ("truncated frame", b"LPR1\x10\x00", "truncated frame"),
            ("empty packet", packet(), "empty packet"),
            ("overlong integer", b"LPR1\x80\x00", "overlong integer"),
            ("excessive length", b"LPR1" + num(2 ** 28 + 1), "field outside size limit"),
            ("bad string", packet(bytes([1, 0, 1, 255])), "invalid UTF-8"),
            ("missing string", packet(bytes([1, 0, 5])), "truncated string"),
            ("forward expression reference", packet(bytes([13, 0, 0])), "bad expression reference"),
            ("forward name reference", packet(bytes([1, 1])), "bad name reference"),
            ("forward level reference", packet(bytes([3, 1])), "bad level reference"),
            ("unknown node", packet(bytes([7])), "unknown node opcode"),
            ("unknown declaration", packet(bytes([24])), "forbidden declaration opcode"),
            ("unused expression", packet(names + terms(4) + bytes([11, 0]) + theorem), "unused expression node"),
            ("extra frame data", packet(names + valid + b"\x00"), "extra bytes in declaration"),
        ]:
            reject(label, data, message)
    print("PASS miniature replay and controlled rejections. No problem solution was tested.")


if __name__ == "__main__":
    main()
