"""Unit tests for append_inbox.py core functions."""

from __future__ import annotations

import argparse
import datetime as dt
import os
import pathlib
import sys
import tempfile

import pytest

# Add scripts/ to path so we can import the module.
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "scripts"))

import append_inbox as ai


# ---------------------------------------------------------------------------
# safe_text
# ---------------------------------------------------------------------------


class TestSafeText:
    def test_none_returns_empty(self):
        assert ai.safe_text(None) == ""

    def test_strips_whitespace(self):
        assert ai.safe_text("  hello  ") == "hello"

    def test_normalizes_crlf(self):
        assert ai.safe_text("a\r\nb\r\nc") == "a\nb\nc"

    def test_normalizes_bare_cr(self):
        assert ai.safe_text("a\rb\rc") == "a\nb\nc"

    def test_empty_string(self):
        assert ai.safe_text("") == ""


# ---------------------------------------------------------------------------
# ym / stamp
# ---------------------------------------------------------------------------


class TestTimestampFormats:
    def test_ym(self):
        ts = dt.datetime(2026, 5, 7, 14, 30, 0)
        assert ai.ym(ts) == "2026-05"

    def test_stamp(self):
        ts = dt.datetime(2026, 5, 7, 14, 30, 0, tzinfo=dt.timezone(dt.timedelta(hours=8)))
        result = ai.stamp(ts)
        assert result == "2026-05-07 14:30:00 +0800"


# ---------------------------------------------------------------------------
# infer_tags
# ---------------------------------------------------------------------------


class TestInferTags:
    def test_idea_type(self):
        tags = ai.infer_tags("idea", [])
        assert tags == ["#inbox", "#idea"]

    def test_paper_type(self):
        tags = ai.infer_tags("paper", [])
        assert tags == ["#inbox", "#paper"]

    def test_link_type(self):
        tags = ai.infer_tags("link", [])
        assert tags == ["#inbox", "#link"]

    def test_digest_type(self):
        tags = ai.infer_tags("digest", [])
        assert tags == ["#inbox", "#daily-digest", "#paper-candidate"]

    def test_extra_tags_normalized(self):
        tags = ai.infer_tags("idea", ["robotics", "#force"])
        assert "#robotics" in tags
        assert "#force" in tags

    def test_no_duplicate_inbox(self):
        tags = ai.infer_tags("idea", ["#inbox"])
        assert tags.count("#inbox") == 1

    def test_empty_extra_tags(self):
        tags = ai.infer_tags("tweet", ["", "  "])
        assert tags == ["#inbox", "#tweet"]


# ---------------------------------------------------------------------------
# bullet_list / task_list
# ---------------------------------------------------------------------------


class TestBulletList:
    def test_normal_items(self):
        result = ai.bullet_list(["a", "b", "c"])
        assert result == "- a\n- b\n- c"

    def test_empty_returns_placeholder(self):
        result = ai.bullet_list([])
        assert result == "- (none)"

    def test_none_items_filtered(self):
        result = ai.bullet_list([None, "", "hello"])
        assert result == "- hello"


class TestTaskList:
    def test_normal_items(self):
        result = ai.task_list(["do A", "do B"])
        assert result == "- [ ] do A\n- [ ] do B"

    def test_empty_returns_default(self):
        result = ai.task_list([])
        assert "Review this capture" in result


# ---------------------------------------------------------------------------
# target_for
# ---------------------------------------------------------------------------


class TestTargetFor:
    def test_idea(self):
        vault = pathlib.Path("/tmp/testvault")
        ts = dt.datetime(2026, 5, 7)
        assert ai.target_for(vault, "idea", ts) == vault / "00_Inbox" / "mobile_ideas.md"

    def test_paper(self):
        vault = pathlib.Path("/tmp/testvault")
        ts = dt.datetime(2026, 5, 7)
        assert ai.target_for(vault, "paper", ts) == vault / "00_Inbox" / "ai_triage" / "2026-05.md"

    def test_link_triage(self):
        vault = pathlib.Path("/tmp/testvault")
        ts = dt.datetime(2026, 12, 1)
        assert ai.target_for(vault, "link", ts) == vault / "00_Inbox" / "ai_triage" / "2026-12.md"

    def test_unsupported_type_raises(self):
        vault = pathlib.Path("/tmp/testvault")
        ts = dt.datetime(2026, 5, 7)
        with pytest.raises(ValueError, match="Unsupported"):
            ai.target_for(vault, "bogus", ts)


# ---------------------------------------------------------------------------
# validate_target
# ---------------------------------------------------------------------------


class TestValidateTarget:
    def _make_vault(self, tmp_path: pathlib.Path) -> pathlib.Path:
        vault = tmp_path / "vault"
        (vault / "00_Inbox").mkdir(parents=True)
        return vault

    def test_valid_target_passes(self, tmp_path):
        vault = self._make_vault(tmp_path)
        target = vault / "00_Inbox" / "mobile_ideas.md"
        # Should not raise.
        ai.validate_target(vault, target)

    def test_outside_inbox_rejected(self, tmp_path):
        vault = self._make_vault(tmp_path)
        target = vault / "10_Projects" / "bad.md"
        with pytest.raises(SystemExit, match="outside 00_Inbox"):
            ai.validate_target(vault, target)

    def test_non_md_rejected(self, tmp_path):
        vault = self._make_vault(tmp_path)
        target = vault / "00_Inbox" / "evil.sh"
        with pytest.raises(SystemExit, match="non-Markdown"):
            ai.validate_target(vault, target)

    def test_nested_subdir_allowed(self, tmp_path):
        vault = self._make_vault(tmp_path)
        target = vault / "00_Inbox" / "ai_triage" / "2026-05.md"
        ai.validate_target(vault, target)


# ---------------------------------------------------------------------------
# ensure_vault
# ---------------------------------------------------------------------------


class TestEnsureVault:
    def test_creates_structure(self, tmp_path):
        vault = tmp_path / "new_vault"
        vault.mkdir()
        ai.ensure_vault(vault)
        assert (vault / "00_Inbox").is_dir()
        assert (vault / "00_Inbox" / "ai_triage").is_dir()
        assert (vault / "00_Inbox" / "ai_triage" / "processed").is_dir()
        for fname in ["openclaw_inbox.md", "mobile_ideas.md", "tweet_inbox.md", "quick_capture.md"]:
            assert (vault / "00_Inbox" / fname).exists()

    def test_nonexistent_vault_raises(self, tmp_path):
        with pytest.raises(SystemExit, match="does not exist"):
            ai.ensure_vault(tmp_path / "nope")


# ---------------------------------------------------------------------------
# append_entry
# ---------------------------------------------------------------------------


class TestAppendEntry:
    def test_creates_file_and_appends(self, tmp_path):
        target = tmp_path / "sub" / "test.md"
        ai.append_entry(target, "first entry")
        assert target.exists()
        content = target.read_text()
        assert "first entry" in content

    def test_appends_to_existing(self, tmp_path):
        target = tmp_path / "test.md"
        target.write_text("# Header\n\n", encoding="utf-8")
        ai.append_entry(target, "second entry")
        content = target.read_text()
        assert "Header" in content
        assert "second entry" in content

    def test_resolves_symlinks(self, tmp_path):
        real = tmp_path / "real.md"
        real.write_text("# Real\n", encoding="utf-8")
        link = tmp_path / "link.md"
        link.symlink_to(real)
        ai.append_entry(link, "via symlink")
        content = real.read_text()
        assert "via symlink" in content


# ---------------------------------------------------------------------------
# resolve_vault_path
# ---------------------------------------------------------------------------


class TestResolveVaultPath:
    def test_explicit_arg_wins(self, tmp_path):
        result = ai.resolve_vault_path(str(tmp_path))
        assert result == tmp_path.resolve()

    def test_env_var_fallback(self, tmp_path, monkeypatch):
        monkeypatch.setenv("RESEARCH_VAULT", str(tmp_path))
        result = ai.resolve_vault_path(None)
        assert result == tmp_path.resolve()

    def test_neither_raises(self, monkeypatch):
        monkeypatch.delenv("RESEARCH_VAULT", raising=False)
        with pytest.raises(SystemExit, match="not configured"):
            ai.resolve_vault_path(None)

    def test_tilde_expansion(self, monkeypatch):
        monkeypatch.setenv("RESEARCH_VAULT", "~/test_vault")
        result = ai.resolve_vault_path(None)
        assert "~" not in str(result)


# ---------------------------------------------------------------------------
# resolve_default_projects
# ---------------------------------------------------------------------------


class TestResolveDefaultProjects:
    def test_default(self, monkeypatch):
        monkeypatch.delenv(ai.DEFAULT_PROJECTS_ENV, raising=False)
        result = ai.resolve_default_projects()
        assert result == ai.DEFAULT_PROJECTS

    def test_env_override(self, monkeypatch):
        monkeypatch.setenv(ai.DEFAULT_PROJECTS_ENV, "ProjA,ProjB,ProjC")
        result = ai.resolve_default_projects()
        assert result == ["ProjA", "ProjB", "ProjC"]

    def test_env_with_spaces(self, monkeypatch):
        monkeypatch.setenv(ai.DEFAULT_PROJECTS_ENV, " ProjA , ProjB ")
        result = ai.resolve_default_projects()
        assert result == ["ProjA", "ProjB"]

    def test_empty_env_uses_default(self, monkeypatch):
        monkeypatch.setenv(ai.DEFAULT_PROJECTS_ENV, "  ")
        result = ai.resolve_default_projects()
        assert result == ai.DEFAULT_PROJECTS


# ---------------------------------------------------------------------------
# render_entry
# ---------------------------------------------------------------------------


def _make_ns(**kwargs) -> argparse.Namespace:
    """Build a minimal Namespace for render_entry."""
    defaults = {
        "type": "idea",
        "source": "OpenClaw",
        "content": "test content",
        "ai_note": "",
        "title": "",
        "url": "",
        "tags": [],
        "projects": [],
        "claims": [],
        "next_actions": [],
        "decision": None,
        "confidence": None,
    }
    defaults.update(kwargs)
    return argparse.Namespace(**defaults)


class TestRenderEntry:
    def test_idea_entry(self, monkeypatch):
        monkeypatch.delenv(ai.DEFAULT_PROJECTS_ENV, raising=False)
        ts = dt.datetime(2026, 5, 7, 14, 0, 0, tzinfo=dt.timezone.utc)
        ns = _make_ns(type="idea", content="My idea")
        entry = ai.render_entry(ns, ts)
        assert "idea" in entry
        assert "My idea" in entry
        assert "#inbox" in entry
        assert "#idea" in entry

    def test_paper_entry(self, monkeypatch):
        monkeypatch.delenv(ai.DEFAULT_PROJECTS_ENV, raising=False)
        ts = dt.datetime(2026, 5, 7, 14, 0, 0, tzinfo=dt.timezone.utc)
        ns = _make_ns(type="paper", title="Great Paper", url="https://arxiv.org/abs/1234", decision="to-zotero", confidence="high")
        entry = ai.render_entry(ns, ts)
        assert "paper-candidate" in entry
        assert "Great Paper" in entry
        assert "to-zotero" in entry
        assert "high" in entry

    def test_digest_entry(self, monkeypatch):
        monkeypatch.delenv(ai.DEFAULT_PROJECTS_ENV, raising=False)
        ts = dt.datetime(2026, 5, 7)
        ns = _make_ns(type="digest", content="digest content")
        entry = ai.render_entry(ns, ts)
        assert "Daily AI Triage Digest" in entry
        assert "2026-05-07" in entry

    def test_link_entry(self, monkeypatch):
        monkeypatch.delenv(ai.DEFAULT_PROJECTS_ENV, raising=False)
        ts = dt.datetime(2026, 5, 7, 14, 0, 0, tzinfo=dt.timezone.utc)
        ns = _make_ns(type="link", title="Useful Link", url="https://example.com")
        entry = ai.render_entry(ns, ts)
        assert "link-candidate" in entry
        assert "Useful Link" in entry

    def test_default_projects_populated(self, monkeypatch):
        monkeypatch.delenv(ai.DEFAULT_PROJECTS_ENV, raising=False)
        ts = dt.datetime(2026, 5, 7, 14, 0, 0, tzinfo=dt.timezone.utc)
        ns = _make_ns(type="paper", projects=[])
        entry = ai.render_entry(ns, ts)
        assert "Project-Alpha" in entry


# ---------------------------------------------------------------------------
# now_local
# ---------------------------------------------------------------------------


class TestNowLocal:
    def test_no_tz_returns_local(self):
        ts = ai.now_local()
        assert ts.tzinfo is not None

    def test_valid_tz(self):
        ts = ai.now_local("Asia/Shanghai")
        assert ts.tzinfo is not None
        # Should be UTC+8 (or +8 with DST considerations).
        offset = ts.utcoffset()
        assert offset is not None

    def test_invalid_tz_falls_back(self, capsys):
        ts = ai.now_local("Invalid/Timezone")
        assert ts.tzinfo is not None
        captured = capsys.readouterr()
        assert "WARN" in captured.err


# ---------------------------------------------------------------------------
# fallback_write
# ---------------------------------------------------------------------------


class TestFallbackWrite:
    def test_creates_fallback_file(self, tmp_path):
        vault = tmp_path / "vault"
        vault.mkdir()
        path = ai.fallback_write(vault, "test entry", "some error")
        assert path.exists()
        content = path.read_text()
        assert "Failed capture" in content
        assert "some error" in content
        assert "test entry" in content
        assert path.parent == vault / ".openclaw" / "tmp"


# ---------------------------------------------------------------------------
# Integration: dry-run via main()
# ---------------------------------------------------------------------------


class TestDryRun:
    def test_dry_run_idea(self, tmp_path, monkeypatch):
        vault = tmp_path / "vault"
        vault.mkdir()
        (vault / "00_Inbox").mkdir()
        monkeypatch.setattr(sys, "argv", [
            "append_inbox.py",
            "--vault", str(vault),
            "--type", "idea",
            "--content", "dry run test",
            "--dry-run",
        ])
        result = ai.main()
        assert result == 0
