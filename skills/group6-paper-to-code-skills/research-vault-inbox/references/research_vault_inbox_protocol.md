# ResearchVault Inbox Protocol

## V1 scope

OpenClaw V1 only handles capture:

```text
input -> triage -> append 00_Inbox -> git commit/push
```

Formal knowledge work is deferred to Mac-side Claude Code/Codex.

## Inbox files

| File | Use |
|---|---|
| `00_Inbox/openclaw_inbox.md` | Default OpenClaw captures |
| `00_Inbox/mobile_ideas.md` | Mobile/DingTalk raw ideas |
| `00_Inbox/tweet_inbox.md` | Tweet/X/link captures |
| `00_Inbox/quick_capture.md` | Very short notes |
| `00_Inbox/ai_triage/YYYY-MM.md` | Paper/repo/link candidates and daily digests |

## Processing lifecycle

1. OpenClaw appends raw capture.
2. User reviews on Mac.
3. Claude Code moves or links content to:
   - `20_Papers/_To Zotero.md`
   - `20_Papers/_Reading Queue.md`
   - `20_Papers/paper-notes/`
   - `30_Knowledge/`
   - `10_Projects/*/_MOC.md`
   - `85_Canvas/`
4. Original inbox entry remains traceable or is moved to `processed/` only after explicit processing.

## Decision rules

- `to-zotero`: worth saving to Zotero.
- `maybe`: keep for later triage.
- `discard`: low relevance, no immediate action.

## Safety

Never delete or rewrite existing notes. Never modify `.obsidian/`, Zotero exports, Canvas files, or formal notes.
