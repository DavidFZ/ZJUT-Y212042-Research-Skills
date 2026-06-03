---
name: research-vault-inbox
version: 0.2.1
description: Capture DingTalk/mobile ideas, paper candidates, tweet/repo links, and AI triage results into an Obsidian ResearchVault inbox. Use this skill whenever the user asks to save an idea, record a thought, triage a paper/link/repo, write to ResearchVault, append to Obsidian inbox, or persist OpenClaw captures into the vault. This skill is for OpenClaw V1 capture only: append to 00_Inbox, git commit, and push. It must not modify formal project/paper/knowledge notes.
entry: SKILL.md
maintainer: user
files:
  - SKILL.md
  - README.md
  - scripts/append_inbox.py
  - references/research_vault_inbox_protocol.md
  - references/env_configuration.md
  - examples/example_idea.md
  - examples/example_paper_candidate.md
---

# research-vault-inbox

## Vault path configuration

This skill should locate the vault from the `RESEARCH_VAULT` environment variable by default.

Preferred configuration:

```bash
export RESEARCH_VAULT=/home/user/ResearchVault
```

When calling the helper script, omit `--vault` unless the user explicitly wants to override the configured vault path.

Examples:

```bash
python3 scripts/append_inbox.py --type idea --source DingTalk --content "测试" --dry-run
```

The script still supports explicit override:

```bash
python3 scripts/append_inbox.py --vault /path/to/ResearchVault --type idea --content "测试"
```

## Purpose

This skill turns OpenClaw into a safe inbox capture agent for the user's Obsidian `ResearchVault`.

OpenClaw's V1 role is:

```text
DingTalk / mobile / link / paper / repo / idea
  -> lightweight triage
  -> append to ResearchVault/00_Inbox/
  -> git commit + push
```

It is **not** a vault maintainer. Formal organization is handled later by Claude Code/Codex on the Mac.

## When to use

Use this skill when the user asks to:

- 记录一个想法 / 灵感 / quick capture
- 保存一条推文、论文链接、GitHub repo、网页链接
- 判断一个 paper/repo 是否值得进入 Zotero
- 把内容写入 ResearchVault / Obsidian vault / inbox
- 生成 OpenClaw daily paper triage digest
- 将钉钉消息追加到 vault

Typical triggers:

- “记一下……”
- “保存到 vault”
- “写入 inbox”
- “这个链接帮我收一下”
- “这个论文候选帮我 triage”
- “这个 repo 可能有用”
- “帮我把今天推送写入 Obsidian”

## Strict boundaries

### Allowed write targets

OpenClaw may only append to:

```text
00_Inbox/openclaw_inbox.md
00_Inbox/mobile_ideas.md
00_Inbox/tweet_inbox.md
00_Inbox/quick_capture.md
00_Inbox/ai_triage/YYYY-MM.md
```

### Forbidden targets

OpenClaw must not modify:

```text
10_Projects/
20_Papers/paper-notes/
30_Knowledge/
40_Experiments/
50_Meetings/
60_Writing/
70_Zotero/references.bib
80_Assets/
85_Canvas/
90_Templates/
99_Meta/
.obsidian/
```

### Forbidden operations

Never:

- delete existing content
- rewrite or reformat existing inbox files
- move files
- create or overwrite Canvas files
- modify Zotero exports
- add large binary files
- run `git reset`
- run `git push --force`
- resolve complex merge conflicts by guessing

## Language policy

- Default explanation language: Chinese.
- Preserve English technical terms, paper titles, method names, repo names, commands, paths, variables, and URLs.
- Preserve the user's raw input as much as possible.
- Use concise English tags, for example `#inbox`, `#idea`, `#paper`, `#robotics`, `#force`, `#teleop`.

## Classification

Choose one capture type:

| User input | Type | Target file |
|---|---|---|
| general DingTalk/mobile thought | `idea` | `00_Inbox/mobile_ideas.md` |
| direct OpenClaw note | `openclaw` | `00_Inbox/openclaw_inbox.md` |
| tweet / X link | `tweet` | `00_Inbox/tweet_inbox.md` |
| generic quick note | `quick` | `00_Inbox/quick_capture.md` |
| paper candidate | `paper` | `00_Inbox/ai_triage/YYYY-MM.md` |
| GitHub repo candidate | `repo` | `00_Inbox/ai_triage/YYYY-MM.md` |
| web link candidate | `link` | `00_Inbox/ai_triage/YYYY-MM.md` |
| daily paper digest | `digest` | `00_Inbox/ai_triage/YYYY-MM.md` |

If uncertain, use `openclaw`.

## Triage decisions

For paper/repo/link candidates, set:

```text
decision: to-zotero / maybe / discard
confidence: high / medium / low
```

### to-zotero

Use when at least one is true:

- directly related to current research projects
- likely related work
- possible baseline
- method inspiration
- has real robot experiments
- involves force / tactile / contact-rich / imitation learning
- user explicitly says it should be saved or read later

### maybe

Use when relevance is plausible but unconfirmed.

### discard

Use when low relevance. Do not delete; just record low priority.

## Markdown entry formats

### Idea capture

```markdown
## {{timestamp}}

Source: DingTalk / OpenClaw / Manual
Type: idea
Tags: #inbox #idea

Content:

{{raw_user_input}}

AI note:

{{brief_chinese_note}}

Related projects:

- {{project}}

Next actions:

- [ ] {{action}}

---
```

### Paper/repo/link triage

```markdown
## {{timestamp}}

Source: DingTalk / OpenClaw / Web / RSS
Type: paper-candidate / repo-candidate / link-candidate
URL: {{url}}
Title: {{title}}
Tags: #inbox #paper

### Raw input

{{raw_user_input}}

### AI verdict

Decision: to-zotero / maybe / discard
Confidence: high / medium / low

### Why it may matter

{{reason_in_chinese}}

### Key claims / ideas

- {{claim_1}}
- {{claim_2}}

### Related projects

- Project-Alpha
- Project-Beta
- Project-Gamma
- Project-Delta
- Project-Epsilon

### Next actions

- [ ] Ask ChatGPT web for deeper triage
- [ ] Save to Zotero if confirmed
- [ ] Add to `20_Papers/_Reading Queue.md` if saved to Zotero
- [ ] Generate paper note only after deep reading/discussion

---
```

### Daily digest

```markdown
## {{date}} Daily AI Triage Digest

Source: OpenClaw daily paper push
Type: daily-digest
Tags: #inbox #daily-digest #paper-candidate

### High priority

#### 1. {{paper_title}}

- URL:
- Decision: to-zotero
- Confidence: high
- Reason:
- Related projects:
  - {{project}}
- Next action:
  - [ ] Save to Zotero
  - [ ] Add to Reading Queue

### Medium priority

### Low priority / discard

---
```

## Git protocol

Before writing:

```bash
git pull --rebase
```

After writing:

```bash
git add 00_Inbox/
git commit -m "inbox: add openclaw capture"
git push
```

For daily digest:

```bash
git add 00_Inbox/ai_triage/
git commit -m "inbox: add daily paper triage"
git push
```

If there is no file change, do not commit.

If git conflict cannot be resolved safely:

1. Do not overwrite.
2. Save the pending entry to `.openclaw/tmp/failed_capture_YYYYMMDD_HHMMSS.md`.
3. Notify the user.

## Environment variables

| Variable | Purpose |
|---|---|
| `RESEARCH_VAULT` | Default vault path (fallback when `--vault` is omitted) |
| `RESEARCH_VAULT_DEFAULT_PROJECTS` | Comma-separated override for default project list |

```bash
export RESEARCH_VAULT_DEFAULT_PROJECTS="Project-Alpha,Project-Beta,MyNewProject"
```

## Recommended CLI helper

This skill includes `scripts/append_inbox.py`.

Example:

```bash
python3 scripts/append_inbox.py \
  --type paper \
  --source DingTalk \
  --title "Force-aware imitation learning paper" \
  --url "https://arxiv.org/abs/xxxx.xxxxx" \
  --content "这篇可能和 wrist F/T + contact-rich manipulation 有关" \
  --decision maybe \
  --confidence medium \
  --projects Project-Alpha Project-Beta \
  --git
```

Read content from file:

```bash
python3 scripts/append_inbox.py \
  --type paper \
  --source DingTalk \
  --title "Paper from file" \
  --content-file /tmp/paper_note.txt \
  --decision maybe \
  --git
```

Custom commit message:

```bash
python3 scripts/append_inbox.py \
  --type idea \
  --source DingTalk \
  --content "Quick idea" \
  --commit-message "inbox: add force residual idea" \
  --git
```

Explicit timezone:

```bash
python3 scripts/append_inbox.py \
  --type idea \
  --source DingTalk \
  --content "Quick idea" \
  --timezone Asia/Shanghai
```

Dry run:

```bash
python3 scripts/append_inbox.py --vault /path/to/ResearchVault --type idea --content "测试写入" --dry-run
```

## Quality checklist before final response

After capture, tell the user:

- target file
- decision/confidence if applicable
- whether git commit/push succeeded
- next action suggestion

Keep the final DingTalk response short.
