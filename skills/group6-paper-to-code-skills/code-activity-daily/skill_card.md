# code-activity-daily

`code-activity-daily` is an OpenClaw skill for generating daily code activity reports from Gitee and GitHub **without cloning repositories** and **without reading diffs**.

It is designed for a workflow where repositories may be created at any time. Instead of maintaining a fixed repo list, you can configure account/org discovery so the script detects new repositories during each run.

## Features

- Gitee + GitHub support.
- Dynamic repo discovery from configured accounts/orgs.
- Static repo entries for repos you want to force-track.
- Branch tracking with `last_seen_head` state.
- Push-oriented detection by comparing previous branch head to current branch head.
- Commit-message-only reporting.
- Optional Obsidian vault output via `RESEARCH_VAULT`.
- Stdlib-only Python script; no required pip dependencies.

## Install

Unzip/copy this folder to:

```bash
~/.openclaw/skills/code-activity-daily
```

Then create runtime config/state folders:

```bash
mkdir -p ~/.openclaw/code-activity-daily
cp ~/.openclaw/skills/code-activity-daily/config/config.example.json \
   ~/.openclaw/code-activity-daily/config.json
```

Edit the config:

```bash
nano ~/.openclaw/code-activity-daily/config.json
```

Set tokens:

```bash
export GITEE_TOKEN="your-gitee-token"
export GITHUB_TOKEN="your-github-token"
```

For permanent shell config, add those exports to `~/.bashrc` / `~/.zshrc`, or put them in your systemd user service environment if scheduled by systemd.

## Run

```bash
python3 ~/.openclaw/skills/code-activity-daily/scripts/generate_daily.py \
  --config ~/.openclaw/code-activity-daily/config.json \
  --date today
```

Other useful commands:

```bash
# Generate yesterday's report in local timezone
python3 scripts/generate_daily.py --config ~/.openclaw/code-activity-daily/config.json --date yesterday

# Preview without updating state
python3 scripts/generate_daily.py --config ~/.openclaw/code-activity-daily/config.json --date today --dry-run

# Custom date window
python3 scripts/generate_daily.py --config ~/.openclaw/code-activity-daily/config.json \
  --start 2026-05-13T00:00:00+08:00 \
  --end 2026-05-13T23:59:59+08:00
```

## Dynamic tracking model

The script tracks activity in two layers:

1. **Repository discovery**
   - Every run lists repos from configured Gitee/GitHub accounts/orgs.
   - Newly created repos are discovered automatically.

2. **Branch-head state**
   - For each `provider/owner/repo/branch`, the script stores the last seen branch head SHA.
   - On the next run, if the branch head changed, it calls the provider compare API to collect commits between the old head and new head.
   - If no prior head exists, it falls back to listing commits in the selected report window.

This catches normal pushes better than a pure `since/until` query because pushed commits may have older author/commit dates.

## Obsidian integration

There are two recommended modes.

### Mode A: direct vault output

Set:

```bash
export RESEARCH_VAULT="/path/to/your/ObsidianVault"
```

In `config.json`:

```json
"obsidian": {
  "enabled": true,
  "vault_dir_env": "RESEARCH_VAULT",
  "relative_dir": "Inbox/Code Activity"
}
```

Reports will be written to:

```text
$RESEARCH_VAULT/Inbox/Code Activity/YYYY-MM-DD-code-activity.md
```

### Mode B: cross-skill handoff

Keep this skill simple: it only writes Markdown reports. Then let your research-vault or inbox skill process files from:

```text
$RESEARCH_VAULT/Inbox/Code Activity/
```

That second skill can add frontmatter, normalize tags, move files into daily notes, or create links. This avoids tight coupling between skills.

## Scheduling example

Cron example, 23:50 daily:

```cron
50 23 * * * GITEE_TOKEN=... GITHUB_TOKEN=... RESEARCH_VAULT=/path/to/vault /usr/bin/python3 /home/user/.openclaw/skills/code-activity-daily/scripts/generate_daily.py --config /home/user/.openclaw/code-activity-daily/config.json --date today >> /home/user/.openclaw/code-activity-daily/cron.log 2>&1
```

Systemd timer examples are in `docs/systemd.md`.

## Security notes

- Use read-only tokens where possible.
- Do not store tokens inside the skill folder.
- Do not commit runtime config if it contains private account names or tokens.
- This script never clones or modifies repositories.
