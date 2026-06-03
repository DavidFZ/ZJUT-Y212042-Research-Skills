# research-vault-inbox

A custom OpenClaw skill for safely appending DingTalk/mobile/OpenClaw captures into an Obsidian `ResearchVault` inbox.

## What it does

- Captures ideas, paper candidates, tweet/repo links, and daily digests.
- Writes only to `00_Inbox/`.
- Optionally runs `git pull --rebase`, `git add 00_Inbox/`, `git commit`, and `git push`.
- Keeps OpenClaw as a capture agent, not a vault maintainer.
- Reads the vault path from `RESEARCH_VAULT` when `--vault` is not provided.

## Install

Unzip this folder into your OpenClaw skills directory, then reload/update OpenClaw skills.

Typical manual layout:

```text
~/.openclaw/skills/research-vault-inbox/
  SKILL.md
  scripts/append_inbox.py
  references/
  examples/
```

If your OpenClaw installation uses a workspace/custom skills path, place this folder there instead.

## Configure vault path

Preferred:

```bash
export RESEARCH_VAULT=/home/user/ResearchVault
```

Then the script can be called without `--vault`.

## Quick test with environment variable

```bash
export RESEARCH_VAULT=/home/user/ResearchVault

python3 scripts/append_inbox.py \
  --type idea \
  --source DingTalk \
  --content "测试：通过 RESEARCH_VAULT 写入 vault inbox" \
  --dry-run
```

Real append without git:

```bash
python3 scripts/append_inbox.py \
  --type idea \
  --source DingTalk \
  --content "测试：把一条想法写入 vault inbox"
```

Append and push:

```bash
python3 scripts/append_inbox.py \
  --type paper \
  --source DingTalk \
  --title "Example Paper" \
  --url "https://arxiv.org/abs/xxxx.xxxxx" \
  --content "这篇可能和 wrist F/T + contact-rich manipulation 有关" \
  --decision maybe \
  --confidence medium \
  --projects Project-Alpha Project-Beta \
  --git
```

You can still override the environment variable explicitly:

```bash
python3 scripts/append_inbox.py \
  --vault /tmp/AnotherResearchVault \
  --type quick \
  --content "This uses --vault instead of RESEARCH_VAULT" \
  --dry-run
```

## Safety model

The script and skill instructions are conservative. They only append to inbox files and never touch formal notes.
