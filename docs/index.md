---
layout: default
---

<section class="hero" aria-labelledby="hero-title">
  <h1 id="hero-title">Small skills and rules for coding harnesses.</h1>
  <p class="lead">Always-on rules load automatically; skills load only when invoked.</p>
  <div class="actions">
    <a class="button button-primary" href="#install">Install</a>
    <a class="button button-secondary" href="#rules">Browse catalog</a>
  </div>
  <p class="trust-note">Plain Markdown files. Preview or remove changes cleanly at any time. Token counts vary by model.</p>
</section>

<section id="rules" aria-labelledby="rules-title">
  <h2 id="rules-title">Always-on rules</h2>
  {% if site.data.rules.size > 0 %}
  <div class="card-grid">
    {% for rule in site.data.rules %}
    <article class="card">
      <h3><code>{{ rule.name | escape }}</code></h3>
      <p>{{ rule.description | escape }}</p>
      <div class="card-meta">
        <span class="num">{{ rule.lines | escape }} lines · {% if rule.is_estimated %}~{% endif %}{{ rule.tokens | escape }} tokens</span>
        {% assign rule_scheme = rule.url | slice: 0, 8 %}{% assign rule_rest = rule.url | slice: 8, 2048 %}{% assign rule_rem = rule_rest | replace: "a", "" | replace: "b", "" | replace: "c", "" | replace: "d", "" | replace: "e", "" | replace: "f", "" | replace: "g", "" | replace: "h", "" | replace: "i", "" | replace: "j", "" | replace: "k", "" | replace: "l", "" | replace: "m", "" | replace: "n", "" | replace: "o", "" | replace: "p", "" | replace: "q", "" | replace: "r", "" | replace: "s", "" | replace: "t", "" | replace: "u", "" | replace: "v", "" | replace: "w", "" | replace: "x", "" | replace: "y", "" | replace: "z", "" | replace: "A", "" | replace: "B", "" | replace: "C", "" | replace: "D", "" | replace: "E", "" | replace: "F", "" | replace: "G", "" | replace: "H", "" | replace: "I", "" | replace: "J", "" | replace: "K", "" | replace: "L", "" | replace: "M", "" | replace: "N", "" | replace: "O", "" | replace: "P", "" | replace: "Q", "" | replace: "R", "" | replace: "S", "" | replace: "T", "" | replace: "U", "" | replace: "V", "" | replace: "W", "" | replace: "X", "" | replace: "Y", "" | replace: "Z", "" | replace: "0", "" | replace: "1", "" | replace: "2", "" | replace: "3", "" | replace: "4", "" | replace: "5", "" | replace: "6", "" | replace: "7", "" | replace: "8", "" | replace: "9", "" | replace: ".", "" | replace: "_", "" | replace: "~", "" | replace: "/", "" | replace: "%", "" | replace: "-", "" %}{% if rule_scheme == "https://" %}{% if rule_rest.size > 0 %}{% if rule_rem == "" %}<a href="{{ rule.url | escape }}" aria-label="Read {{ rule.name | escape }} rule">Read rule</a>{% endif %}{% endif %}{% endif %}
      </div>
    </article>
    {% endfor %}
  </div>
  {% endif %}
  {% if site.data.rules.size == 0 %}
  <p class="empty-state">No rules published yet. View <a href="https://github.com/ez-minzel/llm-microskills/tree/main/rules">rules on GitHub</a>.</p>
  {% endif %}
  <details>
    <summary>Where each harness loads rules</summary>
    <ul>
      <li><strong>Antigravity:</strong> <code>.agents/rules/*.md</code> or user config rules folder.</li>
      <li><strong>Claude Code:</strong> <code>.claude/rules/*.md</code> or configured user rules folder.</li>
      <li><strong>Cursor:</strong> <code>.cursor/rules/*.mdc</code> with <code>alwaysApply: true</code>.</li>
      <li><strong>GitHub Copilot:</strong> <code>.github/instructions/*.instructions.md</code> or user instructions folder with <code>applyTo: "**"</code>.</li>
      <li><strong>Windsurf:</strong> project <code>.windsurf/rules/*.md</code> with <code>trigger: always_on</code>.</li>
      <li><strong>Single-file harnesses (AGENTS, Codex, Gemini, OpenCode):</strong> scripts skip rules; copy the rule Markdown files from above into your instruction file or config.</li>
    </ul>
  </details>
</section>

<section id="skills" aria-labelledby="skills-title">
  <h2 id="skills-title">On-demand skills</h2>
  <p class="section-intro">Follows the <a href="https://agentskills.io">Agent Skills</a> <code>SKILL.md</code> format.</p>
  {% if site.data.skills.size > 0 %}
  <div class="card-grid">
    {% for skill in site.data.skills %}
    <article class="card">
      <h3><code>{{ skill.name | escape }}</code></h3>
      <p>{{ skill.description | escape }}</p>
      <div class="card-meta">
        <span class="num">{{ skill.lines | escape }} lines · {% if skill.is_estimated %}~{% endif %}{{ skill.tokens | escape }} tokens</span>
        {% assign skill_scheme = skill.url | slice: 0, 8 %}{% assign skill_rest = skill.url | slice: 8, 2048 %}{% assign skill_rem = skill_rest | replace: "a", "" | replace: "b", "" | replace: "c", "" | replace: "d", "" | replace: "e", "" | replace: "f", "" | replace: "g", "" | replace: "h", "" | replace: "i", "" | replace: "j", "" | replace: "k", "" | replace: "l", "" | replace: "m", "" | replace: "n", "" | replace: "o", "" | replace: "p", "" | replace: "q", "" | replace: "r", "" | replace: "s", "" | replace: "t", "" | replace: "u", "" | replace: "v", "" | replace: "w", "" | replace: "x", "" | replace: "y", "" | replace: "z", "" | replace: "A", "" | replace: "B", "" | replace: "C", "" | replace: "D", "" | replace: "E", "" | replace: "F", "" | replace: "G", "" | replace: "H", "" | replace: "I", "" | replace: "J", "" | replace: "K", "" | replace: "L", "" | replace: "M", "" | replace: "N", "" | replace: "O", "" | replace: "P", "" | replace: "Q", "" | replace: "R", "" | replace: "S", "" | replace: "T", "" | replace: "U", "" | replace: "V", "" | replace: "W", "" | replace: "X", "" | replace: "Y", "" | replace: "Z", "" | replace: "0", "" | replace: "1", "" | replace: "2", "" | replace: "3", "" | replace: "4", "" | replace: "5", "" | replace: "6", "" | replace: "7", "" | replace: "8", "" | replace: "9", "" | replace: ".", "" | replace: "_", "" | replace: "~", "" | replace: "/", "" | replace: "%", "" | replace: "-", "" %}{% if skill_scheme == "https://" %}{% if skill_rest.size > 0 %}{% if skill_rem == "" %}<a href="{{ skill.url | escape }}" aria-label="Read {{ skill.name | escape }} skill">Read skill</a>{% endif %}{% endif %}{% endif %}
      </div>
    </article>
    {% endfor %}
  </div>
  {% endif %}
  {% if site.data.skills.size == 0 %}
  <p class="empty-state">No skills published yet. View <a href="https://github.com/ez-minzel/llm-microskills/tree/main/skills">skills on GitHub</a>.</p>
  {% endif %}
</section>

<section id="install" aria-labelledby="install-title">
  <h2 id="install-title">Install</h2>

  <article class="install-card install-card-default">
    <div class="install-head">
      <div>
        <h3>Universal Agent Skills CLI</h3>
        <p>Install all or selected skills.</p>
      </div>
      <span class="badge-default">Default</span>
    </div>
    <div class="code-block">
      <button class="copy-button" type="button" data-copy-target="cmd-cli" aria-label="Copy command to install all skills via Agent Skills CLI">Copy</button>
      <pre id="cmd-cli" tabindex="0" aria-label="Install all skills via Agent Skills CLI"><code>npx skills add ez-minzel/llm-microskills</code></pre>
    </div>
    {% if site.data.skills.size > 0 %}
    <div class="code-block">
      <button class="copy-button" type="button" data-copy-target="cmd-cli-selected" aria-label="Copy command to install selected skills via Agent Skills CLI">Copy</button>
      <pre id="cmd-cli-selected" tabindex="0" aria-label="Install selected skills via Agent Skills CLI"><code>npx skills add ez-minzel/llm-microskills{% for skill in site.data.skills limit: 2 %}{% assign skill_clean = skill.name | replace: "--", "!" | replace: "a", "" | replace: "b", "" | replace: "c", "" | replace: "d", "" | replace: "e", "" | replace: "f", "" | replace: "g", "" | replace: "h", "" | replace: "i", "" | replace: "j", "" | replace: "k", "" | replace: "l", "" | replace: "m", "" | replace: "n", "" | replace: "o", "" | replace: "p", "" | replace: "q", "" | replace: "r", "" | replace: "s", "" | replace: "t", "" | replace: "u", "" | replace: "v", "" | replace: "w", "" | replace: "x", "" | replace: "y", "" | replace: "z", "" | replace: "0", "" | replace: "1", "" | replace: "2", "" | replace: "3", "" | replace: "4", "" | replace: "5", "" | replace: "6", "" | replace: "7", "" | replace: "8", "" | replace: "9", "" | replace: "-", "" %}{% assign skill_head = skill.name | slice: 0, 1 | replace: "a", "" | replace: "b", "" | replace: "c", "" | replace: "d", "" | replace: "e", "" | replace: "f", "" | replace: "g", "" | replace: "h", "" | replace: "i", "" | replace: "j", "" | replace: "k", "" | replace: "l", "" | replace: "m", "" | replace: "n", "" | replace: "o", "" | replace: "p", "" | replace: "q", "" | replace: "r", "" | replace: "s", "" | replace: "t", "" | replace: "u", "" | replace: "v", "" | replace: "w", "" | replace: "x", "" | replace: "y", "" | replace: "z", "" | replace: "0", "" | replace: "1", "" | replace: "2", "" | replace: "3", "" | replace: "4", "" | replace: "5", "" | replace: "6", "" | replace: "7", "" | replace: "8", "" | replace: "9", "" %}{% if skill.name.size > 0 %}{% if skill_clean == "" %}{% if skill_head == "" %} --skill '{{ skill.name | escape }}'{% endif %}{% endif %}{% endif %}{% endfor %}</code></pre>
    </div>
    {% endif %}
  </article>

  <article class="install-card">
    <div class="install-head">
      <h3>Claude Code Plugin Marketplace</h3>
      <p>Register the marketplace and install the plugin.</p>
    </div>
    <div class="code-block">
      <button class="copy-button" type="button" data-copy-target="cmd-claude" aria-label="Copy Claude Code plugin install commands">Copy</button>
      <pre id="cmd-claude" tabindex="0" aria-label="Claude Code plugin install commands"><code>claude plugin marketplace add ez-minzel/llm-microskills
claude plugin install llm-microskills@llm-microskills</code></pre>
    </div>
  </article>

  <article class="install-card">
    <div class="install-head">
      <h3>Multi-harness scripts</h3>
      <p>Install skills, convert rules per harness, preview, or remove.</p>
    </div>
    <details>
      <summary>macOS / Linux / WSL</summary>
      <div class="code-block">
        <button class="copy-button" type="button" data-copy-target="cmd-bash-preview" aria-label="Copy macOS and Linux preview commands">Copy</button>
        <pre id="cmd-bash-preview" tabindex="0" aria-label="Clone repository and preview macOS and Linux installation"><code>git clone https://github.com/ez-minzel/llm-microskills.git
cd llm-microskills
./scripts/installs-skills.sh --harnesses all --execution-mode preview</code></pre>
      </div>
      <div class="code-block">
        <button class="copy-button" type="button" data-copy-target="cmd-bash-install" aria-label="Copy macOS and Linux install command">Copy</button>
        <pre id="cmd-bash-install" tabindex="0" aria-label="Install skills on macOS and Linux"><code>./scripts/installs-skills.sh --harnesses claude,codex,gemini</code></pre>
      </div>
      <div class="code-block">
        <button class="copy-button" type="button" data-copy-target="cmd-bash-remove" aria-label="Copy macOS and Linux remove command">Copy</button>
        <pre id="cmd-bash-remove" tabindex="0" aria-label="Remove skills on macOS and Linux"><code>./scripts/installs-skills.sh --operation remove --harnesses claude</code></pre>
      </div>
    </details>
    <details>
      <summary>Windows (PowerShell)</summary>
      <div class="code-block">
        <button class="copy-button" type="button" data-copy-target="cmd-pwsh-preview" aria-label="Copy PowerShell preview commands">Copy</button>
        <pre id="cmd-pwsh-preview" tabindex="0" aria-label="Clone repository and preview PowerShell installation"><code>git clone https://github.com/ez-minzel/llm-microskills.git
cd llm-microskills
.\scripts\installs-skills.ps1 -Harnesses all -ExecutionMode preview</code></pre>
      </div>
      <div class="code-block">
        <button class="copy-button" type="button" data-copy-target="cmd-pwsh-install" aria-label="Copy PowerShell install command">Copy</button>
        <pre id="cmd-pwsh-install" tabindex="0" aria-label="Install skills on Windows PowerShell"><code>.\scripts\installs-skills.ps1 -Harnesses "claude,codex,gemini"</code></pre>
      </div>
      <div class="code-block">
        <button class="copy-button" type="button" data-copy-target="cmd-pwsh-remove" aria-label="Copy PowerShell remove command">Copy</button>
        <pre id="cmd-pwsh-remove" tabindex="0" aria-label="Remove skills on Windows PowerShell"><code>.\scripts\installs-skills.ps1 -Operation remove -Harnesses claude</code></pre>
      </div>
    </details>
  </article>
</section>
