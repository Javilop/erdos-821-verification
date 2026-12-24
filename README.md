# Erdős #821 · Large fibres of Euler’s totient

**Answer.** Yes. For every real ε > 0 there are infinitely many n with more than n^(1−ε) preimages under Euler’s totient.

**Where the difficult input enters.** The October article below discussed a checked implication from a supply of primes with smooth predecessors to a lower bound for the fibres. The later Lean development by Yao Xu provides the supply itself. In [Final/Assembly.lean](https://github.com/cadamcat/totient-fibers-lean4/blob/dfce35707a67fce7362cb2bd95af8b80a0b0373e/Erdos821/Final/Assembly.lean), inspect the fields `extraction` and `count` of `packageInterfaces`, then `supply` and `statement`. The axiom audit includes the supply separately. The [finite record calculation by David Balsa](https://erdosproblemaday.com/submission/9l9yiq) addresses a different, bounded question.

**Additional check.** The target in the catalogue counts natural numbers and uses `Set.ncard`, which returns zero on an infinite set. The theorem `Review821.positive_witnesses` works beyond every prescribed cutoff B, produces an actual finite set and proves membership equivalent to being a positive solution. Choose n > B from the infinite set. The real power is positive, so the count is nonzero and the fibre is finite. Convert it to a finite set and remove the possibility of m = 0 using φ(0) = 0. This verifies the strict inequality including ε ≥ 1 and eliminates both zero conventions without any appeal to the finite computation.

## Provenance

- Mathematical result by OpenAI, [Weighted dilation graphs, smooth shifted primes and totient fibers](https://github.com/openai/math/blob/adc7f1241b42e322a6451854ab7e4b4c146bf78a/preprints/Weighted-Dilation-Graphs-Smooth-Shifted-Primes-and-Totient-Fibers-September-24-2026/paper.pdf).
- Lean formalization by [Yao Xu](https://github.com/cadamcat/totient-fibers-lean4/blob/dfce35707a67fce7362cb2bd95af8b80a0b0373e/README.md), with [the author’s attribution](https://github.com/cadamcat/totient-fibers-lean4/blob/dfce35707a67fce7362cb2bd95af8b80a0b0373e/AUTHORS.md) and [third-party credits](https://github.com/cadamcat/totient-fibers-lean4/blob/dfce35707a67fce7362cb2bd95af8b80a0b0373e/THIRD_PARTY.md). Sources are fetched at their recorded commits.
- [Catalogue statement](https://github.com/google-deepmind/formal-conjectures/blob/5f2098d5aa4410777edbbc2d49b5b8671eec7835/FormalConjectures/ErdosProblems/821.lean), copyright 2026 The Formal Conjectures Authors, Apache-2.0. In [Review821.lean](Review821.lean) the proposition is renamed and supplied with a proof. The catalogue file is read as text only.
- [Problem](https://erdosproblemaday.com/problem/821) and [earlier analysis](https://erdosproblemaday.com/day/821-openai-totient-fibers-refereed). The status of a community database is separate from the result of this build.

## Reproduce

Use a fresh checkout, Lean 4.34.1, Python 3.11 or newer, Git, curl and network access. The [workflow](.github/workflows/verify.yml) records the release digest and commands.

```sh
python3 -u verify.py --jobs 3
```

The program reconstructs the import graph, checks the SHA-256 manifest for **1,011 source modules** plus build metadata, and compares the stated goal and the published endpoint to a separately pinned copy of the catalogue. It exercises negative controls for a corrupted source and an altered statement. These text checks are for provenance. Type checking is done by Lean.

The build uses the pinned mathlib cache, compiles the proof and its non-mathlib source dependencies in the manifest, then compiles the review module. A successful run must account for every axiom report in [reports.json](reports.json), permitting only `propext`, `Classical.choice` and `Quot.sound`. Missing reports and a simulated forbidden axiom must fail. Finally `leanchecker --fresh -v Review821` replays the imports and review module. Check the [public run log](https://github.com/Javilop/erdos-821-verification/actions) for the outcome.

For just the input and target checks, use `python3 verify.py --sources-only` in a separate clean checkout. That command does not compile Lean.

## Verification credit

Javi Lopez coordinated this check. OpenAI Codex (GPT-6) prepared the verification files and automated tests. The original authors retain full credit for the mathematical result and its formalization. This is a reproducibility check, with no claim to a first solution or to human peer review.

## Additional proof-term check

After the full build, the workflow exports proof terms from the six roots and sends the data to a second runner. That runner obtains its own copy of the pinned libraries, elaborates [the target propositions](bundle/targets/Expected821.lean) independently and checks the reachable declarations in an empty kernel. It receives no proof-project object files. The extra check is complete only if the second job ends successfully. The temporary transfer artifact is unverified. The final artifact, when present, is named `verified-terms-821` and includes the packet, attribution, manifest and receiver log.

To repeat just the latter check on Lean 4.34.1, extract the final artifact outside the checkout. Use the SHA-256 printed by the producer in the public run. Replace the three paths and digest below. The library preparation requires an unused destination.

```sh
python3 -IB bundle/library.py --case 821 --mode cache --mathlib /path/to/clean-library
python3 -IB bundle/replay.py check --case 821 --mathlib /path/to/clean-library \
  --packet /path/to/821.lpr --sha256 DIGEST_FROM_BUILD
```

The paper and solution are OpenAI's. Yao Xu supplied the formalization. See the [companion files](bundle/notices821/PROVENANCE.md) for all sources and conversion details.

See [the checker](bundle/README.md), [trust assumptions](bundle/README.md#trust-boundary) and [input format](bundle/FORMAT.md). Javi Lopez coordinated this additional check, prepared with OpenAI Codex (GPT-6). It uses the same Lean kernel as the source audit.
