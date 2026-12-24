# Fresh Lean checks for Erdős 686 and 821

A reviewer can check selected proofs without running the authors’ project code or opening their object files. A separate producer extracts proof terms from one completed source build. The reviewer supplies the propositions, the checker and a pinned library installation. The only proof input from the producer is an inert data file with a recorded SHA-256 digest.

This checkout contains no packets. For problem 821 see [the public build](INTEGRATION.md#public-build). The decisive output of a successful run is a final PASS line for the full profile. The miniature and five-module tests alone establish only their own intermediate goals.

## Try it locally

Use Python 3.10 or later, Git, a writable checkout and the [Lean 4.34.1 release](https://github.com/leanprover/lean4/releases/tag/v4.34.1) on PATH. The normal route builds the checker from the included source with `lean` and `leanc`. Add `--interpreted` to run the same checker with `lean --run`.

The miniature uses only the Lean release. The test removes the sender’s build before starting the receiver.

```sh
python3 -I -B controls.py
```

The miniature checks recursive and mutually inductive types, a projection, an opaque definition, Unicode and literal expressions. It tests controlled failures for a circular proof, a term of the wrong type, a modified target, missing and superfluous declarations, an axiom, a placeholder behind an opaque definition, malformed data, a supplied Lean object, a wrong digest and incomplete audit reports. A crash or unrelated error fails the test.

For the real example, use the library described in [INTEGRATION.md](INTEGRATION.md). Set `LU_SRC` to a directory containing `BlockATG` from the [review archive](https://doi.org/10.5281/zenodo.25519038), such as `.work/src` from the 686 source verifier.

```sh
python3 -I -B sample.py --mathlib "$MATH" --source "$LU_SRC"
```

This example checks five source hashes and builds just the dependencies of `BlockATG.ExactTarget`. The receiver checks five [independently written propositions](tests/ExpectedSample.lean). Two further controls change a claim and add an impossible field to a structure. Neither control can be accepted as a proof of the intended result.

## Check a full packet

Use a fresh recipient checkout and a separate library installation. Obtain the expected digest from the reviewed build record. Set `N` to `686` or `821` and `PACKET` to the path of the raw packet. Keep the 686 packet local.

```sh
python3 -I -B replay.py check --case "$N" --mathlib "$MATH" \
    --packet "$PACKET" --sha256 "$DIGEST"
```

Check the exit status and the final line. The success markers are `PASS 686 10 target(s)` and `PASS 821 6 target(s)`, followed by the closure size and assumptions. The checker and Python driver independently specify the full list and order of targets. The `mini` and `sample` profiles have distinct success markers.

| Profile | Reviewer-owned propositions |
|---|---|
| [686](targets/Expected686.lean) | The negative answer and the negative square variant in two catalogue versions, equality of the old and new propositions, the stronger prime-power progression and an expanded large-length exclusion. |
| [821](targets/Expected821.lean) | The smooth shifted-prime supply, the resulting infinite set of large totient fibres, the catalogue theorem, its review statement and two results about finite positive preimages. |

## What the checker establishes

1. [replay.py](replay.py) checks the Lean version, nine Git revisions, tracked changes, the reviewer’s statement file and the packet digest. It builds `Expected.olean` anew in a private directory. The receiver accepts no project object directories and discards inherited Lean search paths.
2. [Check.lean](Check.lean) loads only the fresh targets and the profile’s fixed libraries. It parses the [packet](FORMAT.md) into ordinary Lean expressions and declarations. The data cannot specify a module to load, supply a tactic or set a trust level.
3. Starting with `mkEmptyEnvironment 0`, the checker replays the library constants used by the terms and the reviewer’s targets. It traverses types and bodies, including opaque values and inductive families. It rejects unsafe or partial dependencies and any axiom outside `propext`, `Classical.choice` and `Quot.sound`.
4. The checker submits each project declaration to `Lean.Kernel.Environment.addDeclCore`. The kernel generates constructors and recursors from the inductive declaration. The packet format has no axiom, quotient, unsafe definition or custom reduction-rule record.
5. For each requested theorem, the kernel checks a new theorem whose type is the reviewer’s proposition. In the structured 686 case the reviewer also supplies a fully checked elimination step. The checker recomputes reachability, rejects unused declarations and prints each root’s assumptions by traversing the reconstructed environment. The driver requires all expected reports.

A successful check establishes existence of proofs of the listed propositions under the reported assumptions. The separate source build documents who supplied the terms and how they were produced. The packet alone cannot authenticate that history or certify every statement in a manuscript.

## Trust boundary

The trusted components include the pinned Lean implementation, the reviewed checker and target files, the compiler used for the chosen route and the recipient’s library installation for elaboration. The selected library declaration bodies are also replayed by the kernel. A Git revision check by itself cannot authenticate arbitrary prebuilt library objects. Use an independently prepared installation and keep project objects and plugins away from the receiver.

The checker uses the same kernel as [Lean’s replay library](https://github.com/leanprover/lean4/blob/5045d0056413266e57c625dcd7c365b10e377c52/src/Lean/Replay.lean). [LeanChecker’s fresh mode](https://github.com/leanprover/lean4/blob/5045d0056413266e57c625dcd7c365b10e377c52/src/LeanChecker.lean) imports the project and replays its full environment. This tool changes the input boundary and selects the dependency closure of fixed goals. The independent re-elaboration of the statements and the axiom audit remain essential. There is only one kernel implementation here.

Use a separate process with suitable CPU, memory, disk and time limits for untrusted data. Size bounds and structural checks cannot guarantee a fast check of every expression. A killed process, timeout, failed import or missing success report leaves the result unverified.

[Integration instructions](INTEGRATION.md) cover the sender, the library and the limits of the two claims. [Attribution](CREDITS.md) identifies the mathematical and formal sources.
