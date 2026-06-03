# Obsidian / cross-skill handoff

Recommended design:

```text
code-activity-daily skill
  -> writes Markdown report
  -> $RESEARCH_VAULT/Inbox/Code Activity/YYYY-MM-DD-code-activity.md

research-vault-inbox or Obsidian skill
  -> reads the inbox file
  -> adds vault-specific frontmatter/tags/links
  -> moves or embeds it into the daily note
```

Why this is better than direct cross-skill calls:

- Skills remain decoupled.
- The report file is auditable.
- Obsidian remains the single source of truth for notes.
- You can re-run vault processing without re-querying Gitee/GitHub.

Suggested Obsidian frontmatter that a downstream vault skill may add:

```yaml
---
type: code-activity-report
date: 2026-05-13
source: code-activity-daily
providers:
  - gitee
  - github
tags:
  - code-daily
  - devlog
---
```

Suggested daily note embed/link:

```markdown
## Code Activity

![[Inbox/Code Activity/2026-05-13-code-activity]]
```
