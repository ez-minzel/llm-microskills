<p align="center">
  <img src="docs/assets/logo.svg" alt="LLM Microskills logo" width="72" height="72">
</p>

<h1 align="center">LLM Microskills</h1>

<p align="center">Plain-Markdown skills and rules for coding harnesses: <!-- auto:summary -->8 skills (204 lines, 12–39 each) and 2 rules (78 lines)<!-- /auto -->.</p>

<p align="center">
  <a href="https://ez-minzel.github.io/llm-microskills/">Browse catalog</a> ·
  <a href="#quick-start">Quick start</a> ·
  <a href="#install">Install</a> ·
  <a href="SECURITY.md">Security</a>
</p>

If you can't read and verify a skill before your coffee cools, it's too big. Oversized "ultimate coding suites" bury rules in filler, burn context, and reproduce documented instruction loss (Liu et al., 2024; Levy et al., 2024). Each microskill targets one documented failure mode, states when to skip, and stays auditable in seconds.

Repo scripts use only Python stdlib, Bash, or PowerShell (`validates-skills.py`, `generates-docs-data.py`, `installs-skills.sh`, `installs-skills.ps1`). Skills may call existing tools (`python3`, `rg`, `oasdiff`/`buf`, or solvers like SymPy, Z3, Lean).

## Quick start

Inspect before changing your machine:

```bash
npx skills add ez-minzel/llm-microskills --list
```

Use one skill for immediate output on existing prompts:

```bash
npx skills add ez-minzel/llm-microskills --skill compress-agent-skills
```

`compress-agent-skills` runs 13 regex checks on bloated `SKILL.md` or rule files, prints before/after match counts and line/token totals, and leaves triggers, literals, polarity, and recovery branches verbatim.

## Catalog

`~` = estimated token count until `docs/_token-counts.json` caches it; counts vary by model.

<!-- auto:catalog -->
### Drop-in microskills (7 skills)

They create no repository files; pick only the failure mode to patch.

| Skill | Lines | Tokens | Purpose |
| :--- | ---: | ---: | :--- |
| [`compress-agent-skills`](skills/compress-agent-skills/SKILL.md) | 39 | 1,134 | Compact SKILL.md or rule files; cut filler, bold-label bullets, arbitrary numbered lists, redundant wrappers, and prose-friendly lists; keep YAML schema, triggers, polarity, literals, and error branches. Use on bloated skills; skip general prose/docs. |
| [`map-context`](skills/map-context/SKILL.md) | 36 | 273 | Before you edit multiple files or unfamiliar code, create a read-only impact map; skip trivial single-file edits and questions. |
| [`complete-research`](skills/complete-research/SKILL.md) | 27 | 505 | Research complex topics with parallel subagents that independently search and analyze; then synthesize an evidence-based report. Use this skill to survey broadly, investigate from multiple angles, or compare exhaustively. To find simple facts, skip this skill. |
| [`run-external-solvers`](skills/run-external-solvers/SKILL.md) | 21 | 506 | Route exact arithmetic, algebra, combinatorics, constraint satisfaction, and formal verification to solvers (Python, SymPy, Z3, Lean); falsify externally. Use for computation/constraint-bound tasks; skip prose, opinions, recall, code/doc lookup. |
| [`write-email-prompts`](skills/write-email-prompts/SKILL.md) | 21 | 239 | Prompt subagents by email for every subagent prompt and strip chat filler. Skip direct user-facing replies unless requested. |
| [`derive-source-values`](skills/derive-source-values/SKILL.md) | 12 | 430 | Derive data from one canonical source—filesystems, JSON/TOML/YAML, databases, or build-time manifests; never hardcode lists, registries, configs, or duplicate literals. Use for hand-maintained copies. Skip one-off constants, test fixtures, migrations; for cross-service wire schemas, use verify-boundary-contracts. |
| [`verify-boundary-contracts`](skills/verify-boundary-contracts/SKILL.md) | 12 | 429 | Stop silent field drift, breaking changes, and happy-path-only tests across frontend/backend, service, or parallel-agent boundaries. Apply to shared HTTP, event, or RPC schema changes (OpenAPI, AsyncAPI, Protobuf, JSON Schema, TypeSpec). Skip single-module edits with no independent consumer. |

### Opt-in repository convention (1 skill)

Install separately only for per-folder static contract files.

| Skill | Lines | Tokens | Purpose |
| :--- | ---: | ---: | :--- |
| [`align-contracts`](skills/align-contracts/SKILL.md) | 36 | 725 | Require agents to read, create, and revise `aligns-contracts.yaml` in every code folder. Activate before exploring or editing code and after changes; skip non-code folders (e.g., docs, static assets). |

### Always-on rules (2 rules)

Always-on rules load every session; skills load only when invoked.

| Rule | Lines | Tokens | Purpose |
| :--- | ---: | ---: | :--- |
| [`manage-context-stack`](rules/manage-context-stack.md) | 51 | ~680 | Track tasks, prerequisites, and searchable post-mortems in ./agents/context.db (SQLite LIFO stack with FTS5). Skip raw chat history. |
| [`check-process-rules`](rules/check-process-rules.md) | 27 | 389 | Extract explicit process rules from prompts, active SKILL.md files, AGENTS.md/CLAUDE.md, specs, and system instructions into a testable checklist; verify each rule with observable evidence before irreversible actions and at completion. |
<!-- /auto -->

## Install

Before installing, read the target `.md`, preview with `--list` or `--execution-mode preview`, or pin a reviewed commit SHA.

### Option 1: Universal Agent Skills CLI (requires Node/`npx`)

```bash
# List skills without installing
npx skills add ez-minzel/llm-microskills --list

# Install all
npx skills add ez-minzel/llm-microskills

# Install selected
npx skills add ez-minzel/llm-microskills --skill map-context --skill complete-research
```

### Option 2: Claude Code Plugin Marketplace

The repo includes `.claude-plugin/marketplace.json` and `.claude-plugin/plugin.json`:

```bash
# Register marketplace and install plugin
claude plugin marketplace add ez-minzel/llm-microskills
claude plugin install llm-microskills@llm-microskills

# Or run both (Claude Code v2.1.292+)
claude plugin install llm-microskills --marketplace ez-minzel/llm-microskills

# Optional: register repo in `.claude/settings.json`
claude plugin marketplace add ez-minzel/llm-microskills --scope project
```

### Option 3: Multi-harness scripts (stdlib-only Bash / PowerShell)

The scripts support 9 harnesses: `agents`, `antigravity`, `claude`, `codex`, `gemini`, `cursor` (plus legacy `cursor-rules`), `copilot`, `windsurf`, and `opencode`.

**macOS / Linux / WSL:**

```bash
git clone https://github.com/ez-minzel/llm-microskills.git
cd llm-microskills
# Optional: pin a reviewed commit
# git checkout <commit-sha>

# Preview changes first
./scripts/installs-skills.sh --harnesses all --execution-mode preview

# Auto-detect harnesses; install user-scope microskills
./scripts/installs-skills.sh

# Target specific harnesses
./scripts/installs-skills.sh --harnesses claude,codex,gemini

# Install at project scope
./scripts/installs-skills.sh --harnesses claude,cursor,copilot --scope project

# Install legacy Cursor `.mdc` rules project-wide
./scripts/installs-skills.sh --harnesses cursor-rules --scope project

# Install selected skills
./scripts/installs-skills.sh --harnesses claude --skills map-context,complete-research

# Symlink, don't copy, so edits stay live
./scripts/installs-skills.sh --harnesses all --transfer-mode link

# Remove microskills from a harness
./scripts/installs-skills.sh --operation remove --harnesses claude
```

**Windows (PowerShell):**

```powershell
git clone https://github.com/ez-minzel/llm-microskills.git
cd llm-microskills
# Optional: pin a reviewed commit
# git checkout <commit-sha>

# Preview changes first
.\scripts\installs-skills.ps1 -Harnesses all -ExecutionMode preview

# Auto-detect harnesses
.\scripts\installs-skills.ps1

# Set harnesses and scope; remove microskills
.\scripts\installs-skills.ps1 -Harnesses "claude,codex,gemini"
.\scripts\installs-skills.ps1 -Harnesses cursor-rules -Scope project
.\scripts\installs-skills.ps1 -Operation remove -Harnesses claude
```

<details>
<summary>Old skill names on <code>skills.sh</code> before commit <code>7f8763b</code></summary>

Commit `7f8763b` standardized names on `2026-12-27`; external registries like `skills.sh` retain older slugs from historical install telemetry. Use current names:

| Old slug | Current name |
| :--- | :--- |
| `aligns-contracts` | `align-contracts` |
| `research` | `complete-research` |
| `compact-agent-skill` | `compress-agent-skills` |
| `derive-from-source` | `derive-source-values` |
| `context-map` | `map-context` |
| `solver-first-reasoning` | `run-external-solvers` |
| `verify-boundary-contract` | `verify-boundary-contracts` |
| `email-subagents` | `write-email-prompts` |

</details>

## Validate

```bash
python3 scripts/validates-skills.py
bash -n scripts/installs-skills.sh scripts/resolves-harnesses.sh
```

## Releases and contributing

Watch **Custom → Releases** on GitHub (or `releases.atom`) for new microskills and token-count updates.

- [Security policy](SECURITY.md): audit steps, network behavior, and vulnerability reporting.
- [Contributing guide](CONTRIBUTING.md) explains Coffee Rule size expectations and validator checks.
- [Changelog](CHANGELOG.md): release history linked to commits.

## License

Apache-2.0. See [LICENSE](LICENSE).
