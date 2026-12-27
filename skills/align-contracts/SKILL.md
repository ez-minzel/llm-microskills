---
name: align-contracts
description: Require agents to read, create, and revise `aligns-contracts.yaml` in every code folder. Activate before exploring or editing code and after changes; skip non-code folders (e.g., docs, static assets).
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

Treat each code folder's `aligns-contracts.yaml` as a binding static contract; never bypass it or let code drift.

## Workflow

1. When exploring a codebase, tracing data flow, or answering architecture questions, read each relevant code folder's contract before implementation files; it defines data shapes, domain bounds, and module boundaries.
2. Give every code folder an `aligns-contracts.yaml` matching its code; skip non-code folders (e.g., static assets, documentation).
3. Before editing a code file, read its folder's contract and every referenced contract; obey every pattern, range, count, and exclusion rule.
4. Revise the affected contract whenever an edit adds, renames, removes, or changes a type, field, boundary, or module interface, and add one for any newly created code folder.
5. Verify each modified file satisfies its local contract and delete obsolete entries.

## Contract Syntax

Build every contract from these constructs (no `Int`, `String`, `Bool`, `Float`); reference reusable contracts by qualified name. Include every shape (variables, functions, structures, types) under module keys, and define function keys with `arguments`, `variables`, `exceptions` (list), and `returns` (list):

- `"pattern"` — Full-string I-Regexp (RFC 9485); forbid `\d`, `\w`, `\s`, `^`, `$`, and lookarounds. Single-quote backslash patterns (`'...'`) so YAML does not escape them. Quoted pattern keys match 0+ keys.
- `min..max` — Inclusive range: use a decimal point for floats (`0.0..0.9999`), none for integers (`0..255`).
- `key?:` — Optional key; `key: T | null` requires the key but allows `null`; `key?: T | null` allows both.
- `true`, `false`, `null` — Literals; `|`, `&`, `!` — union, intersection, negation.
- `_` — Wildcard: as a value, one value; as a map key, 0+ arbitrary keys (open map).
- `[T, ...]` — Repeat previous elements: `...` (0+), `...+` (1+), `...?` (0 or 1), `...N` (exact `N`), `...N+` (at least `N`), `...min..max` (inclusive count range).
- `...module.Contract` — Spread another map contract's fields into this map.

## Example

See [references/example.md](references/example.md).
