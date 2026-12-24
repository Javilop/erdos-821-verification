# Reproducing a proof packet

Run the producer once on a machine capable of the original source build. A recipient can then check the raw packet with a clean copy of this directory and the fixed library. Each command below uses one Lean worker. Keep the 686 packet local. These instructions include no upload or publication step.

## Select the tools

Use the [Lean 4.34.1 release](https://github.com/leanprover/lean4/releases/tag/v4.34.1) at commit `5045d0056413266e57c625dcd7c365b10e377c52`, Python 3.10+, Git, curl, a C toolchain and zstd. The source verifier for 821 requests Python 3.11+. On Linux x86-64 the pinned `lean-4.34.1-linux.tar.zst` SHA-256 used by the original workflows is `47bf4bbd78f70c2e9670598ab7124d92b6efb7330ff33e5fbb4030f6fd72e4e4`. Other platforms have different release files.

Run the remaining examples from this directory. Use an absolute path for every supplied directory. The working directory and scratch storage must be writable and support executing a locally compiled checker. The `--interpreted` option removes the latter requirement for the checker.

```sh
set -euo pipefail
TOOL="$PWD"
SENDER=$(mktemp -d)
lean --version
```

### Produce 686 from Lu’s originals

This uses the [686 source verifier](https://github.com/Javilop/erdos-686-verification/tree/6a56b532893458b75e28c3c5aba0ab7cbc66156b). Its `inputs.py` downloads [Lu’s revised archive](https://doi.org/10.5281/zenodo.25519038), checks its SHA-256 `08c18b38691397a44900a85e86a6ff9fe95a80b991cb2c4877b7619e008d0150`, both upstream checksum lists, 754 file hashes, the 751-module graph and both catalogue revisions.

```sh
source686="$SENDER/source686"
revision=6a56b532893458b75e28c3c5aba0ab7cbc66156b
git init -q "$source686"
git -C "$source686" remote add origin https://github.com/Javilop/erdos-686-verification
git -C "$source686" fetch --no-tags --depth=1 origin "$revision"
git -C "$source686" checkout --detach -q "$revision"
test "$(git -C "$source686" rev-parse HEAD)" = "$revision"
(cd "$source686" && python3 -u -B verify.py --jobs 1)
work="$source686/.work"
python3 -I -B "$TOOL/replay.py" send --case 686 --mathlib "$work/mathlib" \
    --objects "$work/obj" --objects "$work/questions" \
    --packet "$SENDER/686.lpr" --report-base "$SENDER/686-modules.txt" | tee "$SENDER/send686.log"
```

If the pinned source verifier has already completed and its local build is intact, start at `work=...`. The two object directories contain different parts of the proof. In particular, `Questions.olean` supplies the two equalities. The upstream `--skip-fresh` option can omit that source verifier’s last full replay when generating an input for this separate check. Record that choice accurately. It does not change the receiver.

For the much smaller demonstration, use `python3 -B inputs.py` in the pinned source checkout, then `python3 -I -B sample.py --source "$source686/.work/src" --mathlib "$MATH"` with a library prepared for 686. The demonstration checks five intermediate results and never needs the full project build.

### Produce 821 from Xu’s formalization

This uses the [821 source verifier](https://github.com/Javilop/erdos-821-verification/tree/373af79be40d0bc4ab85dfb090406a5a59907c30). The source stage checks 1,011 module hashes plus the toolchain, Lake inputs and OpenAI compatibility patch. Its catalogue comparison covers the count definition, inequality and quantifiers.

```sh
source821="$SENDER/source821"
revision=373af79be40d0bc4ab85dfb090406a5a59907c30
git init -q "$source821"
git -C "$source821" remote add origin https://github.com/Javilop/erdos-821-verification
git -C "$source821" fetch --no-tags --depth=1 origin "$revision"
git -C "$source821" checkout --detach -q "$revision"
test "$(git -C "$source821" rev-parse HEAD)" = "$revision"
(cd "$source821" && python3 -u -B verify.py --jobs 1)
work="$source821/.work"
python3 -I -B "$TOOL/replay.py" send --case 821 --mathlib "$work/mathlib" \
    --objects "$work/objects" --packet "$SENDER/821.lpr" \
    --report-base "$SENDER/821-modules.txt" | tee "$SENDER/send821.log"
```

The source stage includes `Review821.olean` and all non-mathlib project dependencies. In particular, the receiver will reconstruct the necessary declarations originating in `OAI`, `PrimeNumberTheoremAnd` and `Erdos821` from the data.

### Record what was produced

Keep the producer log, exact source-verifier commit, tool commit, library pins and the printed packet size and SHA-256. The optional module report is a producer diagnostic. Never use it to configure the receiver. The producer’s `PACK` line describes serialization only.

## Build a clean receiver

Use a separate machine, container or clean local directory with its own reviewed copy of this checker. For a local 686 review, keep the file on the same machine and give the checker access only to the raw data, its trusted software and its own scratch space. Do not copy the sender’s source checkout, compiled objects, scripts, library build or search paths. Get the SHA-256 from the producer log independently of the received file.

The library revision is [mathlib d13f23b](https://github.com/leanprover-community/mathlib4/tree/d13f23b723b8a846827a245b89c10fc7d3f11612). [library.py](library.py) can prepare it in a new directory. The eight dependency checkouts follow the revisions in that revision’s `lake-manifest.json`. Choose one mode.

| Mode | Operation |
|---|---|
| `source` | Fetch the pinned repositories and request local `.olean` builds with `lake --no-cache build`. This is the slowest setup. |
| `cache` | Fetch the same pinned repositories and use mathlib’s own cache. This assumes a trusted cache for library loading and elaboration. |
| `inspect` | Use an existing, independently prepared library. Check all Git pins, origins, tracked changes and required module paths. No downloads. |

```sh
N=686                     # or 821
RECEIVER=$(mktemp -d)
MATH="$RECEIVER/mathlib"
python3 -I -B library.py --case "$N" --mode source --mathlib "$MATH"
python3 -I -B controls.py
python3 -I -B replay.py goals --case "$N" --mathlib "$MATH"
```

Use `--mode cache` in place of `--mode source` if relying on the official mathlib cache. The `goals` command only elaborates the target language. For 686 it also checks the structured adapter under a hypothesis, verifies rational division by explicit casts, and checks definitional equality of the old and new propositions.

With the software prepared, the actual checker needs no network. In the local recipe, copy only the raw data into the receiving directory and take the digest from the separate producer record. If using a different machine, supply that digest separately.

```sh
set -euo pipefail
PACKET="$RECEIVER/$N.lpr"
install -m 600 "$SENDER/$N.lpr" "$PACKET"
DIGEST=$(awk '/^PACKET [0-9]+ bytes SHA256 / {print $5}' "$SENDER/send$N.log")
python3 -I -B replay.py check --case "$N" --mathlib "$MATH" \
    --packet "$PACKET" --sha256 "$DIGEST" | tee "$RECEIVER/check.log"
```

The driver copies and hashes one regular file into a fresh private directory. Only the reviewer’s checker, freshly compiled goals and explicitly selected library paths enter the receiving process. `check` does not run Lake, fetch content or accept `--objects`. The checker reads the packet as bytes only after loading its fixed libraries. Preserve the full report and exit status.

## What to inspect in the statements

**686.** The denominator block starts at `n + 1` with `n` a natural number. Its length is at least two and `m ≥ n + k` allows adjacent blocks. The quotient is rational. Both the unrestricted question and the restriction to squares are negated in both catalogue versions. The progression excludes all `p^(2*M*r)` for a single positive `M`, every prime `p` and positive `r`. The proof does not extract a numerical `M`.

`BlockATG.large_lengths` mentions a project-defined proposition `Representation N a b k`. The recipient’s theorem `Expected.expand` takes an arbitrary predicate `R`, a constructor from four explicit arithmetic hypotheses and the large-length exclusion for `R`. The kernel specializes it to the reconstructed inductive type, its own generated constructor and the supplied theorem. This yields the exclusion stated entirely in the language of natural numbers. The implication from the four hypotheses to `R` is sufficient. The [negative fixture](tests/Impossible.lean.in) adds a hidden impossible hypothesis, so a vacuous exclusion becomes provable for the wrong predicate. The constructor fails the required type check.

**821.** The fibre counts all natural preimages via `Set.ncard`. The positive-witness conclusion gives a finite set beyond every cutoff and an exact membership condition for positive preimages. The supply for smooth shifted primes is a separate required theorem. Omitting it, replacing the full theorem by an implication from supply or changing the strict bound cannot satisfy the fixed goal list.

## Public build

The [public verification workflow](../.github/workflows/verify.yml) builds all the submitted proof modules and runs their original fresh kernel replay. The extra steps verify the produced term file against the fixed statements. A second runner receives the packet and licence records. The digest of the packet is supplied separately as a job output. This runner checks out the same revision of the checker and obtains its own copy of the pinned libraries. It does not import proof-project object files. The temporary transfer artifact has no verdict. Only the final artifact includes the receiver log and the completed manifest. See the [companion record](notices821/PROVENANCE.md).

## Why use a packet?

| Route | Question it answers | Practical consequence |
|---|---|---|
| Original source verification | Do the pinned sources elaborate and supply the intended adapters? | Keep this as the provenance record. It requires the complete source build. |
| `leanchecker --fresh` | Does the imported environment replay in a fresh Lean kernel? | It opens project objects and traverses the full environment. Its replay algorithm accepts axiom declarations and skips unsafe and partial constants. Apply a separate assumption policy. |
| Re-elaborating pretty-printed terms | Can a reconstructed source text be made to elaborate again? | Implicit arguments, generated names and local syntax add extra reconstruction work. |
| LPR1 and this checker | Do the submitted proof terms establish a fixed list of fresh propositions? | Only the reviewer’s software and libraries are loaded. The sender's project is represented by ordinary data records. The independent source record still matters for attribution. |

The 686 library list is the union of the direct Mathlib and Batteries imports of the 751-module graph and `Questions.lean`. It has 381 entries and a SHA-256 pin. A meta import from Lean comes with the toolchain. The 821 development imports the aggregate `Mathlib`, so its receiver may need several gigabytes just to load the library. Each receiver replays only the library proof dependencies it needs. Configuration, syntax extensions and project binaries cannot arrive in the packet.
