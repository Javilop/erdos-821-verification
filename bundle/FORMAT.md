# LPR1 data format

`LPR1` encodes Lean expressions as finite directed acyclic graphs. There are no object addresses, serialized module environments, program instructions, user-defined reduction rules, plugin references, import directives or checker options. [Pack.lean](Pack.lean) is the producer. [Check.lean](Check.lean) is a separate implementation of the reader.

## Framing and indices

- The file starts with the four ASCII bytes `LPR1`. Each declaration is a nonzero byte length followed by exactly that many bytes. A zero length terminates the file. At least one declaration is required and trailing bytes are rejected.
- All integers use unsigned little-endian base 128. Each byte contributes its low seven bits. The high bit requests another byte. Ten bytes is the maximum. A redundant most significant zero digit is invalid.
- A text field is a byte count and exactly that many bytes of valid UTF-8. A list is an element count followed by that many entries.
- There are three separate index spaces. Names and universe levels persist across frames. Name 0 is anonymous. Level 0 is zero. Expression indices start at 0 in each frame.
- A frame contains zero or more node records and exactly one declaration record. The integer tag is followed by the fields listed below. Each node appends one entry to the corresponding table. References must already exist, including references inside the same frame.
- Every expression node must be referenced by a later node or by the declaration. Because edges go strictly backwards, this excludes detached expression components. The checker also rejects top-level project declarations outside the dependency closure of the verified goals.

In the tables `n` denotes a name index, `u` a level index, `e` an expression index and `k` an unsigned integer. Brackets mean a length-prefixed list. Entries in a row occur in the displayed order.

## Node records

| Tag | Table | Fields | Meaning |
|---|---|---|---|
| 1 | Name | `n text` | String component after the given prefix |
| 2 | Name | `n k` | Numeric component after the given prefix |
| 3 | Level | `u` | Successor |
| 4 | Level | `u u` | Maximum |
| 5 | Level | `u u` | Impredicative maximum |
| 6 | Level | `n` | Named universe parameter |
| 10 | Expression | `k` | De Bruijn bound variable |
| 11 | Expression | `u` | Sort |
| 12 | Expression | `n [u]` | Constant with universe arguments |
| 13 | Expression | `e e` | Function applied to argument |
| 14 | Expression | `n e e k` | Lambda binder name, domain, body, binder information |
| 15 | Expression | `n e e k` | Forall binder name, domain, body, binder information |
| 16 | Expression | `n e e e k` | Let name, type, value, body, nondependent flag |
| 17 | Expression | `text` | Natural literal in canonical decimal form |
| 18 | Expression | `text` | String literal |
| 19 | Expression | `n k e` | Structure name, zero-based field index, object |

Binder information uses 0 for ordinary binders, 1 for implicit, 2 for strict implicit and 3 for instance implicit. The nondependent flag is 0 or 1. The producer removes expression metadata and refuses free variables and metavariables.

## Declaration records

| Tag | Fields | Meaning |
|---|---|---|
| 20 | `n [n] e e` | Theorem name, universe parameters, statement, proof |
| 21 | `n [n] e e hint` | Safe definition name, universe parameters, type, value, reducibility hint |
| 22 | `n [n] e e` | Safe opaque name, universe parameters, type, value |
| 23 | `[n] k [familyMember]` | Universe parameters, number of uniform parameters, nonempty inductive family |

A hint is 0 for an abbreviation, 1 for opaque reduction or 2 followed by a 32-bit height for regular reduction. A family member has fields `n e [constructor]`. A constructor has fields `n e`. These are names and types. The kernel generates the constructor and recursor declarations itself.

For safe non-inductive declarations the checker reconstructs ordinary single declarations. Compiler grouping information and editor metadata are absent. An unsupported declaration or unresolved dependency is a hard failure.

## Limits in this reader

| Field | Maximum |
|---|---:|
| Packet | 2,147,483,648 bytes |
| Frame | 268,435,456 bytes |
| Frames | 2,000,000 |
| List length or inductive parameter count | 65,536 |
| Name component | 65,536 bytes |
| Natural literal | 262,144 decimal digits |
| String literal | 16,777,216 bytes |
| Bound variable index | 16,777,215 |
| Projection index | 1,048,576 |

Limits are syntactic checks. The expression graph, kernel normalization and dependency maps can consume more memory than the raw file. Use external resource limits for unfamiliar packets.

## Checking rules

The profile and goals are caller-owned, and fixed again inside the checker for both production profiles. The file format contains no root list. The checker opens `Expected` and the predetermined library modules before reading any packet bytes. It builds a closure from the expected propositions and all packet references to library constants, including structure names and literal types. It replays this closure into a trust-level-zero kernel.

Packets must place dependencies before uses, except for a single mutually inductive family handled by the kernel. A submitted top-level name cannot be anonymous, replace a library or already checked declaration, or occupy the reviewer's `Expected` or `ProofChecked` namespace. Roots must be submitted theorem declarations with no universe parameters. For each one the checker adds another theorem whose type is the reviewer's closed proposition. The proof is the submitted constant or, solely for `BlockATG.large_lengths`, the specialization described in [INTEGRATION.md](INTEGRATION.md).

The final closure starts at those new theorems. Per-root axiom reports traverse the checked types and bodies via the reverse dependency graph. This handles cycles among inductive types and constructors. No stored axiom report enters the decision.
