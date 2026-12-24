"""Check the published statements independently of the dependency closure."""
import hashlib
from pathlib import Path
import re
import subprocess as sp
from graph import check

ROOT = Path(__file__).resolve().parent
SRC = ROOT / ".work/src"
BASE = "https://raw.githubusercontent.com/google-deepmind/formal-conjectures/5f2098d5aa4410777edbbc2d49b5b8671eec7835/"


def read(path, digest):
    data = sp.check_output(["curl", "--max-time", "75", "--retry", "4", "-fsSL", BASE + path])
    check(hashlib.sha256(data).hexdigest() == digest, "Catalogue file mismatch " + path)
    return data.decode("utf-8")


def statement(text, name):
    hits = re.findall(r"^theorem " + re.escape(name) + r"\s*:\s*(.*?)\s*:=", text, re.M | re.S)
    check(len(hits) == 1, "Theorem multiplicity " + name)
    return hits[0]


def compare(ref, test, label, old, new):
    # All inputs have been pinned and inspected. Spacing here is typographical.
    trim = lambda s: "".join(s.split())
    expected = trim(ref)
    check(trim(test) == expected, label + " mismatch")
    check(old in test, "Missing control in " + label)
    check(trim(test.replace(old, new, 1)) != expected, label + " mutation was missed")
    print("PASS", label, "and control", old, "->", new)


catalogue = read("FormalConjectures/ErdosProblems/821.lean",
                 "4b78da4cbe3615af74b1ff2046b996d6ef8e4ff25f20ade1d40447f3ac288800")
goal = statement(catalogue, "erdos_821")
endpoint = (SRC / "Erdos821/Theorem.lean").read_text()
review = (ROOT / "Review821.lean").read_text()
compare(goal, statement(endpoint, "erdos_821"), "Published statement", "> (n", "≥ (n")
compare(goal, statement(review, "target"), "Review target", "> (n", "≥ (n")

def fibre(text):
    return text.split("noncomputable def g ", 1)[1].split("\n\n", 1)[0].strip()


check("open Nat Filter" in catalogue, "Scope of totient")
definition = (SRC / "Erdos821/Challenge.lean").read_text()
compare(fibre(catalogue), fibre(definition).replace("Nat.totient", "totient"), "Totient fibre", "= n", "≤ n")
