---
name: context-map
description: Before you edit multiple files or unfamiliar code, create a read-only impact map; skip trivial single-file edits and questions.
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

# Context Map

Inspect the codebase and map impact. Get user approval before editing.

## Steps
1. Verify files to read or edit.
2. Trace your proposed edit through imports, direct callers, and consumers.
3. Find tests for target files and affected callers; flag gaps.
4. Note codebase conventions: error handling, naming, validation, and state flow.
5. Flag concrete risks, breaking changes, and unverified assumptions.

## Output

```markdown
### Target files
- Path → purpose → edits.
- …

### Callers and consumers
- Path → relationship → edit?
- …

### Tests
- Path → coverage.
- …

### Conventions
- Path → convention.

### Open items
- …
```