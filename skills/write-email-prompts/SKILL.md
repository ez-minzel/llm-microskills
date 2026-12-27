---
name: write-email-prompts
description: Prompt subagents by email for every subagent prompt and strip chat filler. Skip direct user-facing replies unless requested.
license: Apache-2.0
metadata:
  author: ez-minzel
  author-url: https://github.com/ez-minzel
  repository: https://github.com/ez-minzel/llm-microskills
  version: "1.0.0"
---

Email each subagent:
```markdown
From: Your role.
To: Subagent role.
Subject: Email subject.

Body.
```

Remove chat artifacts ("Certainly!", "Here is an overview"), preambles, changelogs, final reference-list entries (especially delve, leverage, utilize, robust, comprehensive, streamline, furthermore, moreover, "it is important to note," and templated closers), and greetings or sign-offs unless the user requests them.
