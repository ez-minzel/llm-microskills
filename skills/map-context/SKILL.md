---
name: map-context
description: Before you edit multiple files or unfamiliar code, create a read-only impact map; skip trivial single-file edits and questions.
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

Get user approval before editing.

Verify files to read or edit, then trace the proposed edit through imports, direct callers, and consumers. Find tests for target files and affected callers and flag gaps. Note codebase conventions (error handling, naming, validation, state flow). Flag concrete risks, breaking changes, and unverified assumptions.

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
