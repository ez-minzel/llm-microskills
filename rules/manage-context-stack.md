---
description: Track tasks, prerequisites, and searchable post-mortems in ./agents/context.db (SQLite LIFO stack with FTS5). Skip raw chat history.
---

# Context & Task Stack (`./agents/context.db`)

Use `./agents/context.db` as local SQLite working memory for tasks, prerequisites, and searchable post-mortems—not raw chat history.

## Runtime Probe
Probe for `sqlite3` and `python3` (e.g., `command -v sqlite3`, `command -v python3`) before running database commands.

If `sqlite3` exists:
```bash
sqlite3 -box ./agents/context.db <<'EOF'
query
EOF
```

Otherwise, if `python3` exists (using stdlib `sqlite3`):
```bash
python3 - <<'EOF'
code
EOF
```

If neither exists, stop and advise the user to install `sqlite3`.

## Initialization & Migrations
- Check `PRAGMA user_version;` on `./agents/context.db`; SQLite creates missing files at version `0`.
- Apply each migration in [migrations/](/migrations/) whose numeric prefix exceeds `user_version`, in ascending order.
- Check column constraints and fields in [0001-initial.sql](/migrations/0001-initial.sql) or `SELECT sql FROM sqlite_master WHERE name = 'Agent_Task';`.

## Working Loop (LIFO)

### Wake/Next
List only `queue_identifier`, `status`, and `summary` for `pending` and `blocked` rows. Fetch `body` and `completion_signal` for the highest-ID `pending` row. Optionally fetch `lesson_adjustment` from the latest three `done` rows.

### Push Prerequisites
Push one `pending` row per uncovered prerequisite. Always fill `summary`, `keywords` (aliases, file paths, symbols, error codes), `body` (core problem and constraints), and `completion_signal` (first observable sign of resolution).

### Search History (FTS5)
Never dump `Agent_Task_FTS`; query and rank with `bm25()`. Return snippets and IDs first, then fetch full rows by `queue_identifier` only when relevant. Double-quote each term (e.g., `"refresh-token" OR "auth.ts"`) so hyphens and slashes do not break FTS5 syntax.

## State Transitions (Enforced)
`CHECK` constraints reject incomplete transitions; SQLite refreshes `update_time` automatically.

### On `done`
Fill all four fields only after observing `completion_signal`: `assumption_verification` (what you assumed and how you verified it), `verification_evidence` (concrete tool/test outputs supporting completion, plus contradicting caveats), `outside_critique` (independent review: flaw, edge case, or blind spot a strict reviewer would flag), and `lesson_adjustment` (what you learned and one concrete next-task adjustment).

### On `blocked`
Mark the task `blocked`, do not retry failed approaches, and fill `missing_information` (missing information, permission, or feedback) and `next_strategies` (concrete alternatives or tools).
