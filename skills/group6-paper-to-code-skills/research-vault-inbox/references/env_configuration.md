# RESEARCH_VAULT environment variable

This skill reads `RESEARCH_VAULT` when `--vault` is omitted.

Recommended value on the Aliyun server:

```bash
export RESEARCH_VAULT=/home/user/ResearchVault
```

Priority:

1. `--vault /explicit/path`
2. `$RESEARCH_VAULT`

If neither is set, the script exits with a clear error.

## Check current value

```bash
echo "$RESEARCH_VAULT"
test -d "$RESEARCH_VAULT" && echo OK
```

## Common permanent locations

Interactive shell:

```bash
echo 'export RESEARCH_VAULT=/home/user/ResearchVault' >> ~/.bashrc
source ~/.bashrc
```

Login shell:

```bash
echo 'export RESEARCH_VAULT=/home/user/ResearchVault' >> ~/.profile
source ~/.profile
```

Systemd service:

```ini
[Service]
Environment="RESEARCH_VAULT=/home/user/ResearchVault"
```

Cron job:

```cron
RESEARCH_VAULT=/home/user/ResearchVault
```
