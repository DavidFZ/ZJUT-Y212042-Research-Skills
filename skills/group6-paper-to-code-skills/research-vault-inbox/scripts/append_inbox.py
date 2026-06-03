#!/usr/bin/env python3
"""
Append structured OpenClaw captures to an Obsidian ResearchVault inbox.

This helper is intentionally conservative:
- only writes under 00_Inbox/
- appends instead of rewriting
- optionally runs git pull --rebase, add, commit, push
- stores pending entries in .openclaw/tmp/ if git/write fails
"""

from __future__ import annotations

import argparse
import datetime as dt
import os
import pathlib
import re
import subprocess
import sys
from typing import Iterable, List, Optional

ALLOWED_TYPES = {"idea", "openclaw", "tweet", "quick", "paper", "repo", "link", "digest"}
TRIAGE_TYPES = {"paper", "repo", "link", "digest"}
DECISIONS = {"to-zotero", "maybe", "discard"}
CONFIDENCES = {"high", "medium", "low"}

DEFAULT_PROJECTS = [
    "Project-Alpha",
    "Project-Beta",
    "Project-Gamma",
    "Project-Delta",
    "Project-Epsilon",
]

DEFAULT_PROJECTS_ENV = "RESEARCH_VAULT_DEFAULT_PROJECTS"


def run(cmd: List[str], cwd: pathlib.Path, check: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=str(cwd), text=True, capture_output=True, check=check)


def now_local(tz_name: Optional[str] = None) -> dt.datetime:
    if tz_name:
        try:
            import zoneinfo
            tz = zoneinfo.ZoneInfo(tz_name)
        except (ImportError, KeyError):
            try:
                from backports.zoneinfo import ZoneInfo
                tz = ZoneInfo(tz_name)
            except (ImportError, KeyError):
                print(f"[WARN] Unknown timezone '{tz_name}', falling back to local", file=sys.stderr)
                return dt.datetime.now().astimezone()
        return dt.datetime.now(tz)
    return dt.datetime.now().astimezone()


def ym(ts: dt.datetime) -> str:
    return ts.strftime("%Y-%m")


def stamp(ts: dt.datetime) -> str:
    return ts.strftime("%Y-%m-%d %H:%M:%S %z")


def safe_text(value: Optional[str]) -> str:
    if value is None:
        return ""
    # Preserve content, only normalize CRLF.
    return value.replace("\r\n", "\n").replace("\r", "\n").strip()


def ensure_vault(vault: pathlib.Path) -> None:
    if not vault.exists() or not vault.is_dir():
        raise SystemExit(f"Vault path does not exist or is not a directory: {vault}")
    (vault / "00_Inbox").mkdir(parents=True, exist_ok=True)
    (vault / "00_Inbox" / "ai_triage").mkdir(parents=True, exist_ok=True)
    (vault / "00_Inbox" / "ai_triage" / "processed").mkdir(parents=True, exist_ok=True)
    for fname in ["openclaw_inbox.md", "mobile_ideas.md", "tweet_inbox.md", "quick_capture.md"]:
        p = vault / "00_Inbox" / fname
        if not p.exists():
            p.write_text(f"# {fname}\n\n", encoding="utf-8")


def target_for(vault: pathlib.Path, capture_type: str, ts: dt.datetime) -> pathlib.Path:
    if capture_type == "idea":
        return vault / "00_Inbox" / "mobile_ideas.md"
    if capture_type == "openclaw":
        return vault / "00_Inbox" / "openclaw_inbox.md"
    if capture_type == "tweet":
        return vault / "00_Inbox" / "tweet_inbox.md"
    if capture_type == "quick":
        return vault / "00_Inbox" / "quick_capture.md"
    if capture_type in TRIAGE_TYPES:
        return vault / "00_Inbox" / "ai_triage" / f"{ym(ts)}.md"
    raise ValueError(f"Unsupported capture type: {capture_type}")


def validate_target(vault: pathlib.Path, target: pathlib.Path) -> None:
    vault_resolved = vault.resolve()
    target_resolved = target.resolve() if target.exists() else target.parent.resolve() / target.name
    allowed_root = (vault / "00_Inbox").resolve()
    try:
        target_resolved.relative_to(allowed_root)
    except ValueError:
        raise SystemExit(f"Refusing to write outside 00_Inbox: {target}")
    if target.suffix.lower() != ".md":
        raise SystemExit(f"Refusing to write non-Markdown file: {target}")
    try:
        target_resolved.relative_to(vault_resolved)
    except ValueError:
        raise SystemExit(f"Refusing to write outside vault: {target}")


def bullet_list(items: Iterable[str]) -> str:
    cleaned = [safe_text(i) for i in items if safe_text(i)]
    if not cleaned:
        return "- (none)"
    return "\n".join(f"- {item}" for item in cleaned)


def task_list(items: Iterable[str]) -> str:
    cleaned = [safe_text(i) for i in items if safe_text(i)]
    if not cleaned:
        return "- [ ] Review this capture on Mac with Claude Code"
    return "\n".join(f"- [ ] {item}" for item in cleaned)


def infer_tags(capture_type: str, tags: List[str]) -> List[str]:
    base = ["#inbox"]
    if capture_type == "idea":
        base.append("#idea")
    elif capture_type == "tweet":
        base.append("#tweet")
    elif capture_type == "repo":
        base.append("#repo")
    elif capture_type == "paper":
        base.append("#paper")
    elif capture_type == "digest":
        base.extend(["#daily-digest", "#paper-candidate"])
    elif capture_type == "link":
        base.append("#link")
    normalized = []
    for tag in base + tags:
        tag = tag.strip()
        if not tag:
            continue
        if not tag.startswith("#"):
            tag = "#" + tag
        if tag not in normalized:
            normalized.append(tag)
    return normalized


def render_entry(args: argparse.Namespace, ts: dt.datetime) -> str:
    content = safe_text(args.content)
    ai_note = safe_text(args.ai_note)
    title = safe_text(args.title) or "untitled"
    url = safe_text(args.url)
    source = safe_text(args.source) or "OpenClaw"
    tags = " ".join(infer_tags(args.type, args.tags or []))
    projects = args.projects or []
    if args.type in TRIAGE_TYPES and not projects:
        projects = resolve_default_projects()

    if args.type == "digest":
        return f"""
## {ts.strftime('%Y-%m-%d')} Daily AI Triage Digest

Source: {source}
Type: daily-digest
Tags: {tags}

### Digest

{content or '- '}

### Next actions

{task_list(args.next_actions or ['Review high-priority items', 'Save confirmed papers to Zotero', 'Add saved papers to Reading Queue'])}

---
""".lstrip()

    if args.type in TRIAGE_TYPES:
        decision = args.decision or "maybe"
        confidence = args.confidence or "medium"
        return f"""
## {stamp(ts)}

Source: {source}
Type: {args.type}-candidate
URL: {url}
Title: {title}
Tags: {tags}

### Raw input

{content or '- '}

### AI verdict

Decision: {decision}
Confidence: {confidence}

### Why it may matter

{ai_note or '待进一步判断。'}

### Key claims / ideas

{bullet_list(args.claims or [])}

### Related projects

{bullet_list(projects)}

### Next actions

{task_list(args.next_actions or ['Ask ChatGPT web for deeper triage', 'Save to Zotero if confirmed', 'Add to Reading Queue if saved to Zotero'])}

---
""".lstrip()

    return f"""
## {stamp(ts)}

Source: {source}
Type: {args.type}
Tags: {tags}

Content:

{content or '- '}

AI note:

{ai_note or '待整理。'}

Related projects:

{bullet_list(projects)}

Next actions:

{task_list(args.next_actions or ['Review and archive this capture on Mac'])}

---
""".lstrip()


def append_entry(path: pathlib.Path, entry: str) -> None:
    resolved = path.resolve()
    resolved.parent.mkdir(parents=True, exist_ok=True)
    if not resolved.exists():
        resolved.write_text(f"# {resolved.name}\n\n", encoding="utf-8")
    with resolved.open("a", encoding="utf-8") as f:
        if resolved.stat().st_size > 0:
            f.write("\n")
        f.write(entry.rstrip() + "\n")


def fallback_write(vault: pathlib.Path, entry: str, reason: str) -> pathlib.Path:
    tmp = vault / ".openclaw" / "tmp"
    tmp.mkdir(parents=True, exist_ok=True)
    fname = "failed_capture_" + dt.datetime.now().strftime("%Y%m%d_%H%M%S") + ".md"
    path = tmp / fname
    path.write_text(f"# Failed capture\n\nReason: {reason}\n\n---\n\n{entry}\n", encoding="utf-8")
    return path


def git_has_changes(vault: pathlib.Path) -> bool:
    cp = run(["git", "status", "--short", "00_Inbox/"], cwd=vault, check=False)
    return bool(cp.stdout.strip())


def git_commit_push(vault: pathlib.Path, message: str) -> None:
    if not (vault / ".git").exists():
        print("[WARN] .git not found; skipping git operations", file=sys.stderr)
        return
    print("[INFO] git pull --rebase", file=sys.stderr)
    cp = run(["git", "pull", "--rebase"], cwd=vault, check=False)
    if cp.returncode != 0:
        run(["git", "rebase", "--abort"], cwd=vault, check=False)
        raise RuntimeError(f"git pull --rebase failed (aborted):\nSTDOUT:\n{cp.stdout}\nSTDERR:\n{cp.stderr}")
    run(["git", "add", "00_Inbox/"], cwd=vault)
    if not git_has_changes(vault):
        print("[INFO] No inbox changes to commit", file=sys.stderr)
        return
    run(["git", "commit", "-m", message], cwd=vault)
    print("[INFO] git push", file=sys.stderr)
    cp = run(["git", "push"], cwd=vault, check=False)
    if cp.returncode != 0:
        raise RuntimeError(f"git push failed:\nSTDOUT:\n{cp.stdout}\nSTDERR:\n{cp.stderr}")


def resolve_vault_path(vault_arg: Optional[str]) -> pathlib.Path:
    """Resolve the ResearchVault path from --vault or RESEARCH_VAULT.

    Priority:
    1. explicit --vault argument
    2. RESEARCH_VAULT environment variable

    The path is expanded with ~ and resolved before validation.
    """
    raw = safe_text(vault_arg) or safe_text(os.environ.get("RESEARCH_VAULT"))
    if not raw:
        raise SystemExit(
            "ResearchVault path is not configured. Pass --vault /path/to/ResearchVault "
            "or set environment variable RESEARCH_VAULT=/path/to/ResearchVault"
        )
    return pathlib.Path(os.path.expandvars(os.path.expanduser(raw))).resolve()


def resolve_default_projects() -> List[str]:
    raw = os.environ.get(DEFAULT_PROJECTS_ENV, "")
    if raw.strip():
        return [p.strip() for p in raw.split(",") if p.strip()]
    return DEFAULT_PROJECTS


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Append OpenClaw capture to ResearchVault inbox")
    parser.add_argument("--vault", required=False, default=None, help="Path to ResearchVault. If omitted, reads RESEARCH_VAULT environment variable")
    parser.add_argument("--type", required=True, choices=sorted(ALLOWED_TYPES), help="Capture type")
    parser.add_argument("--source", default="OpenClaw", help="Source label, e.g. DingTalk")
    parser.add_argument("--content", default="", help="Raw user input or digest content")
    parser.add_argument("--content-file", help="Read raw content from file")
    parser.add_argument("--title", default="", help="Paper/repo/link title")
    parser.add_argument("--url", default="", help="Source URL")
    parser.add_argument("--ai-note", default="", help="Short Chinese triage note")
    parser.add_argument("--decision", choices=sorted(DECISIONS), help="Triage decision")
    parser.add_argument("--confidence", choices=sorted(CONFIDENCES), help="Triage confidence")
    parser.add_argument("--projects", nargs="*", default=[], help="Related projects")
    parser.add_argument("--claims", nargs="*", default=[], help="Key claims or ideas")
    parser.add_argument("--next-actions", nargs="*", default=[], help="Next action checklist items")
    parser.add_argument("--tags", nargs="*", default=[], help="Extra tags, with or without #")
    parser.add_argument("--git", action="store_true", help="Run git pull/rebase, commit, push")
    parser.add_argument("--commit-message", default="", help="Custom git commit message")
    parser.add_argument("--timezone", default=None, help="IANA timezone name, e.g. Asia/Shanghai. Falls back to system local")
    parser.add_argument("--dry-run", action="store_true", help="Print target and entry without writing")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    vault = resolve_vault_path(args.vault)
    if args.content_file:
        args.content = pathlib.Path(args.content_file).read_text(encoding="utf-8")

    if args.type in TRIAGE_TYPES:
        if args.decision is None:
            args.decision = "maybe"
        if args.confidence is None:
            args.confidence = "medium"

    ts = now_local(args.timezone)
    ensure_vault(vault)
    target = target_for(vault, args.type, ts)
    validate_target(vault, target)
    entry = render_entry(args, ts)

    if args.dry_run:
        print(f"TARGET: {target}")
        print("--- ENTRY ---")
        print(entry)
        return 0

    try:
        append_entry(target, entry)
        if args.git:
            message = args.commit_message
            if not message:
                message = "inbox: add daily paper triage" if args.type == "digest" else "inbox: add openclaw capture"
            git_commit_push(vault, message)
    except Exception as exc:  # conservative fallback
        fallback = fallback_write(vault, entry, str(exc))
        print(f"[ERROR] Capture failed; pending entry saved to {fallback}", file=sys.stderr)
        print(str(exc), file=sys.stderr)
        return 2

    print(f"OK: appended to {target.relative_to(vault)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
