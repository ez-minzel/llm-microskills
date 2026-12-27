---
name: complete-research
description: Research complex topics with parallel subagents that independently search and analyze; then synthesize an evidence-based report. Use this skill to survey broadly, investigate from multiple angles, or compare exhaustively. To find simple facts, skip this skill.
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

## Workflow

1. Orient: clarify scope only when ambiguous. For unfamiliar topics, survey with one web search. Answer narrow or single-fact questions directly, or use at most 2 subagents. Split broad topics into 3–5 non-overlapping sub-questions (cap at 2–3 for slow or high-reasoning models).
2. Gather: spawn parallel `research` subagents (`browser` when a subagent must fully read live or authenticated pages), or run searches directly if you have no subagent tools. Give each a distinct angle, time frame, and source set; cap each at 8–12 web searches or tool steps. Tell subagents to verify claims against primary sources (not search snippets), capture exact quotes or raw outputs for key numbers, and return verified partial findings and remaining gaps at the cap without looping.
3. Resolve gaps: read findings as they arrive; cancel a stalled subagent once most others finish. If key gaps remain, run one targeted follow-up. Use a fresh subagent to verify only high-stakes or data-heavy reports.
4. Synthesize: when an Artifact Directory Path exists, write the report there and keep chat to a short pointer and key decisions; in headless runs, reply directly. Write concisely in the user's language (Simplified Technical English in English). Include inline clickable citations, a 2-sentence summary, and an Unresolved section for conflicts or missing data.

## Subagent Prompt Rules
Prompt each subagent by email:
```markdown
From: Your role name.
To: Subagent role name.
Subject: The subject of the email.

Email body.
```
