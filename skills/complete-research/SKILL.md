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
2. Gather: spawn parallel `research` subagents (use `browser` when a subagent must fully read live pages or pages needing authentication). If you have no subagent tools, run the searches directly. Give each subagent a distinct angle, time frame, and source set; cap each at 8–12 web searches or tool steps.
3. Prioritize primary sources: tell subagents to verify claims against those sources, not search snippets, capture exact quotes or raw outputs for key numbers, and return verified partial findings and remaining gaps at the cap without looping.
4. Resolve gaps and cancel stalled subagents: read findings as they arrive; if one subagent stalls while most others finish, cancel it and move on. If key gaps remain, run one targeted follow-up. Use a fresh subagent to verify only high-stakes or data-heavy reports.
5. Synthesize: write the report to the Artifact Directory Path when one exists; in headless runs, reply directly. Write concisely in the user's language (Simplified Technical English in English). Include inline clickable citations and a 2-sentence summary; add an Unresolved section for conflicts or missing data. If one exists, keep chat to a short pointer and key decisions.

## Subagent Prompt Rules
Prompt each subagent by email:
```markdown
From: Your role name.
To: Subagent role name.
Subject: The subject of the email.

Email body.
```