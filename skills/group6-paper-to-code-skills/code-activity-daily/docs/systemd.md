# systemd timer example

Create the service:

```bash
mkdir -p ~/.config/systemd/user
nano ~/.config/systemd/user/code-activity-daily.service
```

```ini
[Unit]
Description=Generate daily Gitee/GitHub code activity report

[Service]
Type=oneshot
Environment=GITEE_TOKEN=replace-me
Environment=GITHUB_TOKEN=replace-me
Environment=RESEARCH_VAULT=/home/user/ResearchVault
ExecStart=/usr/bin/python3 /home/user/.openclaw/skills/code-activity-daily/scripts/generate_daily.py --config /home/user/.openclaw/code-activity-daily/config.json --date today
```

Create the timer:

```bash
nano ~/.config/systemd/user/code-activity-daily.timer
```

```ini
[Unit]
Description=Run code activity report daily

[Timer]
OnCalendar=*-*-* 23:50:00
Persistent=true

[Install]
WantedBy=timers.target
```

Enable:

```bash
systemctl --user daemon-reload
systemctl --user enable --now code-activity-daily.timer
systemctl --user list-timers | grep code-activity
```

Manual run:

```bash
systemctl --user start code-activity-daily.service
journalctl --user -u code-activity-daily.service -n 100 --no-pager
```
