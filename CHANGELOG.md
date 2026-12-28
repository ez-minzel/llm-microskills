# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Search indexing and link preview metadata (`docs/robots.txt`, `docs/sitemap.xml`, `docs/llms.txt`, `docs/assets/og.png`, Open Graph/Twitter Card tags, canonical link, and `SoftwareSourceCode` JSON-LD in `docs/_layouts/default.html`, `69ebaca`).
- Gemini CLI and Cursor plugin manifests (`gemini-extension.json`, `.cursor-plugin/plugin.json`) at version `1.0.0` (`042563c`).
- Site ownership verification meta tag in `docs/_layouts/default.html` (`b0e4d91`).
- `docs/llms-full.txt` and `scripts/generates_llms_docs.py`, wired into `scripts/generates-docs-data.py` and `.github/workflows/pages.yml` to regenerate `docs/llms.txt` and `docs/llms-full.txt` with fenced reference blocks.
- `scripts/updates-readme.py` (with `--check`) to sync `README.md` catalog line and token counts from repository sources.

### Changed
- Cached exact `gemini-helium` token counts in `docs/_token-counts.json` for all 9 catalog entries (`03989d2`).
- Documented `gemini-helium` as the token-count reference model in `CONTRIBUTING.md` and `scripts/generates-docs-data.py`, and updated `docs/aligns-contracts.yaml` (`af5a4b1`).
- Updated `README.md` catalog token counts from estimates to exact `gemini-helium` counts.

## [1.0.0] - 2026-12-27

Tag `1.0.0` matches `.claude-plugin/plugin.json` (`"version": "1.0.0"`).

### Added
- 8 plain-Markdown microskills (`204` `SKILL.md` lines): `align-contracts`, `complete-research`, `compress-agent-skills`, `derive-source-values`, `map-context`, `run-external-solvers`, `verify-boundary-contracts`, and `write-email-prompts` (`3a0c29c`, `ba12cde`).
- 1 always-on rule: `rules/check-process-rules.md` (`27` lines, `364` cached tokens).
- Claude Code plugin manifests live in `.claude-plugin/{marketplace,plugin}.json`.
- Installers handle 9 harnesses: they preview installs, create symlinks, install selectively, target project and user scopes, and remove (`scripts/installs-skills.sh`, `scripts/installs-skills.ps1`, `scripts/resolves-harnesses.sh`).
- The skill validator checks skills, and the docs generator builds docs data (`scripts/validates-skills.py`, `scripts/generates-docs-data.py`).
- The GitHub Pages catalog uses `docs/` and `.github/workflows/pages.yml`.
- The validator supports safe `references/` subdirectories (`b8bff4c`).

### Changed
- Module keys in `aligns-contracts` now use kebab-case (`9b04e66`).
- Compressed doc-style patterns (`4b36fee`).
- Standardized 8 skill directory names (`7f8763b`):
  - `aligns-contracts` -> `align-contracts`
  - `research` -> `complete-research`
  - `compact-agent-skill` -> `compress-agent-skills`
  - `derive-from-source` -> `derive-source-values`
  - `context-map` -> `map-context`
  - `solver-first-reasoning` -> `run-external-solvers`
  - `verify-boundary-contract` -> `verify-boundary-contracts`
  - `email-subagents` -> `write-email-prompts`
- Compressed `align-contracts` (`0f3b8b7`), `complete-research` (`5602727`), `map-context` (`47520ed`), and `run-external-solvers` (`de905f0`); moved the `align-contracts` example to `references/example.md`.
- Clarified `write-email-prompts` scope; added a trailing newline (`9533848`).

### Security
- The GitHub Pages checkout no longer persists credentials (`.github/workflows/pages.yml`, `f2643d3`).

### Added
- SECURITY.md (`371e00b`).
- CONTRIBUTING.md (`937f9fe`).

### Changed
- README.md (`9a76ecb`).
