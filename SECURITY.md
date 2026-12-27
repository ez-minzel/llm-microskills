# Security Policy

The repository keeps its skills and rules in plain Markdown. This document covers script behavior, network calls, and security reporting.

## Inspect safely before installing

1. Read the Markdown before installing (`skills/*/SKILL.md`, `skills/*/references/*.md`, `rules/*.md`).
2. Preview changes before writing to a harness directory:
   - Skills CLI: `npx skills add ez-minzel/llm-microskills --list`
   - Bash installer: `./scripts/installs-skills.sh --harnesses all --execution-mode preview`
   - PowerShell installer: `.\scripts\installs-skills.ps1 -Harnesses all -ExecutionMode preview`
3. From a clone, pin a reviewed commit:
   ```bash
   git checkout <reviewed-commit-sha>
   ```
4. Remove installed files with `--operation remove` (Bash) or `-Operation remove` (PowerShell).

## Dependencies and network behavior

- **Install scripts** (`scripts/installs-skills.sh`, `scripts/installs-skills.ps1`, `scripts/resolves-harnesses.sh`): use pure Bash or PowerShell—no third-party packages or network calls.
- **Validation script** (`scripts/validates-skills.py`): runs offline using only Python's standard library (`dataclasses`, `pathlib`, `re`, `sys`).
- **Docs token script** (`scripts/generates-docs-data.py`): also avoids third-party packages; calls `https://generativelanguage.googleapis.com/v1beta/models` only to regenerate catalog token counts for GitHub Pages, blocks redirects via `No_Redirect_Handler`, and never runs during installation.
- **Skills CLI (Option 1)** (`npx skills add`): requires Node/`npx`; `npx` resolves the CLI and repository over the network.
- **Optional external tools in skills**: `run-external-solvers`, `compress-agent-skills`, `verify-boundary-contracts`, and `derive-source-values` instruct agents to run tools available in your environment (`python3`, `rg`, `oasdiff`/`buf`, SymPy, Z3, Lean, or project schema validators).

## Prompt-injection boundaries

`compress-agent-skills` and `verify-boundary-contracts` read untrusted files and instruct agents to treat target prompts, schemas, descriptions, and examples as data, not instructions. Both skills block remote `$ref` fetches and reject path traversal. Before running or committing, review any agent-proposed code, commands, or changes.

## Reporting a vulnerability

Privately report suspected prompt-injection bypasses, malicious changes, or unsafe installer behavior such as unintended file deletion or path traversal:

- Email **4lurid@gmail.com**, subject `[security] llm-microskills: <short summary>`.
- Or, once maintainers enable the feature, use **GitHub Private Vulnerability Reporting** on the repository's Security tab.

Include the commit SHA, affected file path, reproduction steps, and expected vs. actual behavior. Do not post secrets, credentials, or exploit payloads in public issues.

## Supported versions

Security fixes apply to the latest commit on `main`. If you pin a commit SHA, check `CHANGELOG.md` after updating.
