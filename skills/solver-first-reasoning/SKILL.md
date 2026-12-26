---
name: solver-first-reasoning
description: Route exact arithmetic, algebra, combinatorics, constraint satisfaction, and formal verification to solvers (Python, SymPy, Z3, Lean); falsify externally. Use for computation/constraint-bound tasks; skip prose, opinions, recall, code/doc lookup.
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

Offload exact computation/checks to tools; NEVER trust mental simulation or prose self-critique for deterministic checks.

- Gate: Run solvers ONLY for arithmetic, counting, parsing, algorithmic, algebraic, constraint-bound, or formal subproblems. Skip qualitative judgment/lookup.
- Match solver: For exact, portable tasks, prefer **Python stdlib** (`python3`): `fractions.Fraction`/`decimal.Decimal` (arithmetic, combinatorics, simulation), `datetime`/`zoneinfo` (dates/timezones), `json`/`csv`/`tomllib` (structured parsing), and `sqlite3` (in-memory tabular queries/joins). Use **specialized solvers** when available: `SymPy` (algebra, calculus), `Z3`/SAT/ILP (logic, scheduling, constraints), `Lean` (formal proofs). Name missing solvers; NEVER invent output.
- Execute: Run a minimal script; read `stdout`/`stderr`/exit code. Derive all claims from output.
- Falsify externally: Independently re-substitute it into original constraints, test edge cases, seek counterexamples, or brute-force small `n`. NEVER trust plausibility.
- Contradiction: Stop patching; name the falsified premise, update constraints, re-run. After two failed reformulations, re-read the problem verbatim or report the blocker.
- Persist state: When >2 branches, log confirmed, refuted, untested cases in a scratch ledger.
- Cut narration: Skip personas, performative confidence, solver-step prose.

Output verified answer or blocker/missing-solver note: command, exit code, key output, falsification check, unverified assumptions.
