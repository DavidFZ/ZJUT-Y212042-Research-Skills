---
name: code-activity-daily
description: Generate daily Gitee/GitHub commit activity reports without cloning repositories, with optional Obsidian vault output.
version: 0.1.3
---

# Code Activity Daily

Use this skill when the user wants a daily code-change/activity report from Gitee and/or GitHub repositories without cloning repositories and without reading diffs.

## What this skill does

- Discovers repositories dynamically from configured Gitee/GitHub accounts or organizations.
- Tracks branch heads in a local state file.
- Detects pushed commits by comparing the previous seen branch head to the current branch head.
- Falls back to date-window commit listing when a repo or branch has no prior state.
- When `discover_all_branches` is enabled in tracking config, automatically fetches all branches for discovered repos (not just the default branch).
- Reads commit metadata and commit messages only.
- Does not clone, pull, fetch, push, or modify any repository.
- Writes a Markdown report to a normal directory or directly into an Obsidian vault folder.

## How to run

**IMPORTANT: You MUST determine the date from the user's request before running. Do NOT hardcode `--date today`.**

The script automatically loads tokens from `~/.config/openclaw/code-activity-daily.env` if the environment variables are not already set.

### Step 1: Determine the date

Look at what the user said and pick the correct `--date` value:

- "昨天的报告" / "昨天" / "yesterday" → `--date yesterday`
- "今天的报告" / "今天" / "today" / 未指定日期 → `--date today`
- "前天的" → `--date 2026-05-12` (calculate the actual date)
- "5月13日" / "5月13号" → `--date 2026-05-13` (use current year)
- If the user specifies a date range like "上周", use `--start` and `--end` instead of `--date`

**If the user says "昨天", you MUST use `--date yesterday`. If the user says "今天的", use `--date today`. Never ignore the date the user specified.**

### Step 2: Run the command

```bash
python3 ~/.openclaw/skills/code-activity-daily/scripts/generate_daily.py \
  --config ~/.openclaw/code-activity-daily/config.json \
  --date <the-date-you-determined>
```

### Step 3: Read the report

Read the generated Markdown file from the path printed by the command.

### Step 4: Summarize in chat

Read the commit messages and produce a **natural language summary** that tells the user what they worked on, not just a list of commits. Group by project/area, describe the purpose of the work, and mention key details.

Format:

```
<日期> 代码活动总结

<一句话概括当天的主要工作方向和涉及的项目数量>

**核心工作在 `<repo>`**，你在 <N> 个分支上做了 <M> 次提交：
- <自然语言描述具体做了什么，结合 commit message 理解意图>
- ...

**`<repo2>`**：<自然语言描述>
**`<repo3>`**：<自然语言描述>

<最后一段：总结整体工作趋势或方向>
```

Rules:
- Read each commit message carefully — understand the **intent** behind the code, not just the subject line.
- Group commits by repo, then by logical task within each repo.
- For repos with multiple commits on the same feature, merge them into one description.
- Use plain, conversational Chinese. Avoid technical jargon unless the commit messages are inherently technical.
- If a platform has zero commits, briefly mention it: "**GitHub**：无提交"
- Do not claim to have reviewed code diffs; the summary is based on commit metadata and messages only.
- Commit the user's exact date intent — if they said "昨天", the report must be for yesterday, not today.
- Keep it concise — aim for a summary that takes ~30 seconds to read, not a full report.

## Obsidian vault handoff

When asked to connect this report with an Obsidian/research-vault workflow:

1. Prefer setting the report output directory to an inbox folder inside the vault.
2. Avoid coupling this skill to another skill's internal implementation.
3. Use filesystem handoff: this skill writes Markdown; the vault/inbox skill can later normalize, rename, link, or tag those Markdown files.
