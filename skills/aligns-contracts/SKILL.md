---
name: aligns-contracts
description: Require agents to read, create, and revise `aligns-contracts.yaml` in every code folder. Activate this skill before exploring or editing code and after changes to keep contracts aligned.
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

Treat each code folder's `aligns-contracts.yaml` as a binding static contract; never bypass it or let code drift.

## Workflow

1. **Read before understanding.** When exploring a codebase, tracing data flow, or answering architecture questions, read each relevant code folder's contract before inspecting implementation files. Each contract determines data shapes, domain bounds, and module boundaries.
2. **Cover every folder.** Every code folder needs an `aligns-contracts.yaml`; create any missing contract to match the folder's code. Do not create contracts for non-code folders (e.g., static assets, documentation).
3. **Read before editing.** Before editing a code file, read its folder's contract and every contract other folders reference. Obey every pattern, range, count, and exclusion rule.
4. **Revise with every edit.** Revise the affected folder's contract whenever an edit adds, renames, removes, or changes a type, field, boundary, or module interface. If editing creates a code folder, add its `aligns-contracts.yaml`.
5. **Verify alignment.** Confirm each modified file satisfies its local contract; delete obsolete entries.

## Contract Syntax

Do not use nonexistent primitive keywords (`Int`, `String`, `Bool`, `Float`); build every contract from these constructs. Reference reusable contracts by qualified name:

- `"pattern"` — Match the full string with I-Regexp (RFC 9485); forbid `\d`, `\w`, `\s`, `^`, `$`, and lookarounds. Wrap backslash-containing patterns in single quotes (`'...'`) so YAML does not escape them. A quoted pattern used as a map key matches 0+ keys.
- `min..max` — Inclusive numeric range. Floating-point bounds use a decimal point (`0.0..0.9999`); integer bounds use none (`0..255`).
- `key?:` — Suffix a key with `?` to allow omission; `key: T | null` requires the key but allows `null`; `key?: T | null` allows both.
- `true`, `false`, `null` — Literal values.
- `_` — Wildcard: as a value, matches exactly one value; as a map key, matches 0+ arbitrary keys (an open map).
- `[T, ...]` — Repeat previous elements in a list: `...` for 0+, `...+` for 1+, `...?` for 0 or 1, `...N` for exactly `N`, `...N+` for at least `N`, and `...min..max` for an inclusive count range.
- `...module.Contract` — Spread another map contract's fields into this map.
- `|`, `&`, `!` — Union, intersection, and negation.
- Define function keys with `arguments`, `variables`, `exceptions` (list), and `returns` (list).
- For module keys, include every shape (e.g., variables, functions, structures, types).
## Example
`src/shared/aligns-contracts.yaml` 
```yaml
shared:
  # Module variables
  default_currency: "USD"
  default_timeout_ms: 1000..30000

  # Core types (no primitive keywords)
  bool: true | false
  uuid: "[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}"
  iso_timestamp: '[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}(\.[0-9]{1,6})?Z'
  email: '[a-z0-9._%+\-]+@[a-z0-9.\-]+\.[a-z]{2,24}'
  https_url: 'https://[a-z0-9.\-]+(/[A-Za-z0-9._~/\-]+)?'
  slug: "[a-z0-9]+(-[a-z0-9]+)*"
  reserved_slug: "admin|api|internal|webhooks"
  public_slug: shared.slug & !shared.reserved_slug
  currency: "USD|EUR|GBP|JPY"
  country_code: "[A-Z]{2}"
  cents: 0..99999999
  signed_cents: -99999999..99999999
  tax_rate: 0.0..0.35
  ipv4_octets: [0..255, ...4]
  geo_point: [-90.0..90.0, -180.0..180.0]
  short_text: '[^\r\n]{1,200}'

  # Structures
  money:
    amount_cents: shared.cents
    currency: shared.currency

  metadata:
    "[a-z][a-z0-9_]{0,31}": "[ -~]{1,256}"

  audit_fields:
    created_at: shared.iso_timestamp
    updated_at: shared.iso_timestamp
    deleted_at: shared.iso_timestamp | null
    version: 1..999999

  error_base:
    code: "[A-Z][A-Z0-9_]{2,48}"
    message: shared.short_text
    retryable: shared.bool
    context?:
      _: _

  money_error:
    ...shared.error_base:
    code: "CURRENCY_MISMATCH|AMOUNT_OVERFLOW"

  # Functions
  add_money:
    arguments:
      left: shared.money
      right: shared.money
    variables:
      sum_cents: shared.signed_cents
    exceptions: [shared.money_error]
    returns: [shared.money]
```
