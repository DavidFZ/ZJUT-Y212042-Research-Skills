#!/usr/bin/env python3
"""
Generate daily code activity reports from Gitee and GitHub without cloning repos.

The report is based on repository discovery, branch heads, compare/list-commit APIs,
and commit metadata/messages only. It does not read diffs or patches.
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Tuple

JsonDict = Dict[str, Any]

_DEFAULT_ENV_FILE = "~/.config/openclaw/code-activity-daily.env"


def _load_env_file(path: str = _DEFAULT_ENV_FILE) -> None:
    """Load KEY=VALUE pairs from an env file into os.environ (without overwriting existing values)."""
    expanded = Path(os.path.expanduser(path))
    if not expanded.is_file():
        return
    for line in expanded.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_env_file()


@dataclass(frozen=True)
class RepoSpec:
    provider: str
    owner: str
    repo: str
    branches: Tuple[str, ...] = ("default",)
    default_branch: Optional[str] = None
    html_url: Optional[str] = None
    is_fork: bool = False
    is_archived: bool = False
    size: int = 0

    @property
    def full_name(self) -> str:
        return f"{self.owner}/{self.repo}"


@dataclass
class CommitInfo:
    sha: str
    message: str
    author_name: str = ""
    author_email: str = ""
    authored_at: str = ""
    committer_name: str = ""
    committed_at: str = ""
    url: str = ""

    @property
    def short_sha(self) -> str:
        return self.sha[:8]

    @property
    def subject(self) -> str:
        return self.message.strip().splitlines()[0] if self.message.strip() else "(no commit message)"


@dataclass
class BranchActivity:
    repo: RepoSpec
    branch: str
    previous_head: Optional[str]
    current_head: Optional[str]
    commits: List[CommitInfo] = field(default_factory=list)
    source: str = ""
    error: Optional[str] = None

    @property
    def changed(self) -> bool:
        return bool(self.commits) or (self.previous_head and self.current_head and self.previous_head != self.current_head)


class ApiError(RuntimeError):
    pass


def expand_path(value: str) -> Path:
    return Path(os.path.expandvars(os.path.expanduser(value))).resolve()


def load_json_file(path: Path) -> JsonDict:
    with path.open("r", encoding="utf-8") as f:
        return json.load(f)


def save_json_file(path: Path, data: JsonDict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with tmp.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2, sort_keys=True)
        f.write("\n")
    tmp.replace(path)


def parse_tz_offset(offset: str) -> dt.timezone:
    m = re.fullmatch(r"([+-])(\d{2}):(\d{2})", offset.strip())
    if not m:
        raise ValueError(f"Invalid timezone_offset: {offset!r}; expected '+08:00' format")
    sign = 1 if m.group(1) == "+" else -1
    hours = int(m.group(2))
    minutes = int(m.group(3))
    return dt.timezone(sign * dt.timedelta(hours=hours, minutes=minutes))


def parse_datetime(value: str) -> dt.datetime:
    normalized = value.replace("Z", "+00:00")
    parsed = dt.datetime.fromisoformat(normalized)
    if parsed.tzinfo is None:
        raise ValueError(f"Datetime must include timezone offset: {value}")
    return parsed


def date_window(date_keyword: str, tz: dt.timezone) -> Tuple[dt.datetime, dt.datetime, str]:
    now = dt.datetime.now(tz)
    if date_keyword == "today":
        target = now.date()
    elif date_keyword == "yesterday":
        target = now.date() - dt.timedelta(days=1)
    else:
        target = dt.date.fromisoformat(date_keyword)
    start = dt.datetime.combine(target, dt.time.min, tzinfo=tz)
    end = start + dt.timedelta(days=1)
    return start, end, target.isoformat()


def isoformat_z(d: dt.datetime) -> str:
    return d.astimezone(dt.timezone.utc).isoformat().replace("+00:00", "Z")


def normalize_message(message: str, max_chars: int) -> str:
    msg = (message or "").replace("\r\n", "\n").strip()
    if len(msg) > max_chars:
        return msg[: max_chars - 20].rstrip() + "\n…(truncated)"
    return msg


def state_key(provider: str, owner: str, repo: str, branch: str) -> str:
    return f"{provider}:{owner}/{repo}:{branch}"


class BaseClient:
    provider = "base"

    def __init__(self, api_base: str, token: Optional[str], timeout: int = 30, retries: int = 2):
        self.api_base = api_base.rstrip("/")
        self.token = token
        self.timeout = timeout
        self.retries = retries

    def _headers(self) -> Dict[str, str]:
        return {
            "Accept": "application/json",
            "User-Agent": "code-activity-daily/0.1.0",
        }

    def _auth_params(self) -> Dict[str, str]:
        return {}

    def _build_url(self, path: str, params: Optional[JsonDict] = None) -> str:
        query: Dict[str, Any] = {}
        if params:
            query.update({k: v for k, v in params.items() if v is not None})
        query.update(self._auth_params())
        encoded = urllib.parse.urlencode(query, doseq=True)
        return f"{self.api_base}{path}" + (f"?{encoded}" if encoded else "")

    def _request_json(self, path: str, params: Optional[JsonDict] = None) -> Any:
        url = self._build_url(path, params)
        last_error: Optional[BaseException] = None
        for attempt in range(self.retries + 1):
            try:
                req = urllib.request.Request(url, headers=self._headers())
                with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                    data = resp.read().decode("utf-8")
                if not data:
                    return None
                return json.loads(data)
            except urllib.error.HTTPError as e:
                body = e.read().decode("utf-8", errors="replace")
                raise ApiError(f"{self.provider} API HTTP {e.code} for {path}: {body[:500]}") from e
            except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
                last_error = e
                if attempt < self.retries:
                    time.sleep(0.8 * (attempt + 1))
                    continue
                raise ApiError(f"{self.provider} API request failed for {path}: {e}") from e
        raise ApiError(f"{self.provider} API request failed for {path}: {last_error}")

    def paginate(self, path: str, params: Optional[JsonDict] = None, max_pages: int = 20) -> List[Any]:
        page = 1
        items: List[Any] = []
        while page <= max_pages:
            page_params = dict(params or {})
            page_params.setdefault("per_page", 100)
            page_params["page"] = page
            data = self._request_json(path, page_params)
            if isinstance(data, list):
                items.extend(data)
                if len(data) < int(page_params.get("per_page", 100)):
                    break
            elif isinstance(data, dict):
                # Some APIs wrap lists in keys; keep common fallbacks.
                found = None
                for key in ("items", "data", "repos", "commits"):
                    if isinstance(data.get(key), list):
                        found = data[key]
                        break
                if found is None:
                    break
                items.extend(found)
                if len(found) < int(page_params.get("per_page", 100)):
                    break
            else:
                break
            page += 1
        return items

    def discover_repos(self, discover_cfg: JsonDict, default_branches: Tuple[str, ...]) -> List[RepoSpec]:
        raise NotImplementedError

    def get_branch_head(self, repo: RepoSpec, branch: str) -> Optional[str]:
        raise NotImplementedError

    def compare_commits(self, repo: RepoSpec, base: str, head: str, max_commits: int) -> List[CommitInfo]:
        raise NotImplementedError

    def list_branches(self, repo: RepoSpec) -> List[str]:
        """Return all branch names for a repo. Default implementation uses the branches API."""
        raise NotImplementedError

    def list_commits(self, repo: RepoSpec, branch: str, start: dt.datetime, end: dt.datetime, max_commits: int) -> List[CommitInfo]:
        raise NotImplementedError


class GitHubClient(BaseClient):
    provider = "github"

    def _headers(self) -> Dict[str, str]:
        h = super()._headers()
        h["Accept"] = "application/vnd.github+json"
        h["X-GitHub-Api-Version"] = "2022-11-28"
        if self.token:
            h["Authorization"] = f"Bearer {self.token}"
        return h

    def discover_repos(self, discover_cfg: JsonDict, default_branches: Tuple[str, ...]) -> List[RepoSpec]:
        kind = discover_cfg.get("kind", "authenticated_user")
        branches = tuple(discover_cfg.get("branches") or default_branches)
        if kind == "authenticated_user":
            params = {
                "visibility": discover_cfg.get("visibility", "all"),
                "affiliation": discover_cfg.get("affiliation", "owner,collaborator,organization_member"),
                "sort": discover_cfg.get("sort", "updated"),
                "direction": "desc",
            }
            raw = self.paginate("/user/repos", params=params)
        elif kind == "user":
            username = discover_cfg["username"]
            raw = self.paginate(f"/users/{urllib.parse.quote(username)}/repos", params={"sort": "updated", "direction": "desc"})
        elif kind == "org":
            org = discover_cfg["org"]
            raw = self.paginate(f"/orgs/{urllib.parse.quote(org)}/repos", params={"type": discover_cfg.get("type", "all"), "sort": "updated", "direction": "desc"})
        else:
            raise ValueError(f"Unsupported github discover kind: {kind}")
        return [self._repo_from_json(r, branches) for r in raw if isinstance(r, dict)]

    def _repo_from_json(self, r: JsonDict, branches: Tuple[str, ...]) -> RepoSpec:
        owner = (r.get("owner") or {}).get("login") or r.get("namespace", {}).get("path") or ""
        return RepoSpec(
            provider="github",
            owner=owner,
            repo=r.get("name") or r.get("path") or "",
            branches=branches,
            default_branch=r.get("default_branch"),
            html_url=r.get("html_url"),
            is_fork=bool(r.get("fork")),
            is_archived=bool(r.get("archived")),
            size=int(r.get("size") or 0),
        )

    def get_branch_head(self, repo: RepoSpec, branch: str) -> Optional[str]:
        enc_branch = urllib.parse.quote(branch, safe="")
        data = self._request_json(f"/repos/{repo.owner}/{repo.repo}/branches/{enc_branch}")
        commit = data.get("commit") if isinstance(data, dict) else None
        if isinstance(commit, dict):
            return commit.get("sha")
        return None

    def list_branches(self, repo: RepoSpec) -> List[str]:
        raw = self.paginate(f"/repos/{repo.owner}/{repo.repo}/branches", params={"per_page": 100})
        return [b["name"] for b in raw if isinstance(b, dict) and "name" in b]

    def compare_commits(self, repo: RepoSpec, base: str, head: str, max_commits: int) -> List[CommitInfo]:
        path = f"/repos/{repo.owner}/{repo.repo}/compare/{urllib.parse.quote(base, safe='')}...{urllib.parse.quote(head, safe='')}"
        data = self._request_json(path, params={"per_page": min(max_commits, 100)})
        commits = data.get("commits", []) if isinstance(data, dict) else []
        return [self._commit_from_json(c) for c in commits[:max_commits] if isinstance(c, dict)]

    def list_commits(self, repo: RepoSpec, branch: str, start: dt.datetime, end: dt.datetime, max_commits: int) -> List[CommitInfo]:
        params = {
            "sha": branch,
            "since": isoformat_z(start),
            "until": isoformat_z(end),
            "per_page": min(max_commits, 100),
        }
        raw = self.paginate(f"/repos/{repo.owner}/{repo.repo}/commits", params=params, max_pages=max(1, (max_commits + 99) // 100))
        return [self._commit_from_json(c) for c in raw[:max_commits] if isinstance(c, dict)]

    def _commit_from_json(self, c: JsonDict) -> CommitInfo:
        commit = c.get("commit") or {}
        author = commit.get("author") or {}
        committer = commit.get("committer") or {}
        return CommitInfo(
            sha=c.get("sha", ""),
            message=commit.get("message") or c.get("message") or "",
            author_name=author.get("name") or ((c.get("author") or {}).get("login") if isinstance(c.get("author"), dict) else "") or "",
            author_email=author.get("email") or "",
            authored_at=author.get("date") or "",
            committer_name=committer.get("name") or "",
            committed_at=committer.get("date") or "",
            url=c.get("html_url") or c.get("url") or "",
        )


class GiteeClient(BaseClient):
    provider = "gitee"

    def _auth_params(self) -> Dict[str, str]:
        return {"access_token": self.token} if self.token else {}

    def discover_repos(self, discover_cfg: JsonDict, default_branches: Tuple[str, ...]) -> List[RepoSpec]:
        kind = discover_cfg.get("kind", "current_user")
        branches = tuple(discover_cfg.get("branches") or default_branches)
        if kind == "current_user":
            raw = self.paginate("/user/repos", params={"sort": discover_cfg.get("sort", "updated")})
        elif kind == "user":
            username = discover_cfg["username"]
            raw = self.paginate(f"/users/{urllib.parse.quote(username)}/repos", params={"sort": discover_cfg.get("sort", "updated")})
        elif kind == "org":
            org = discover_cfg["org"]
            raw = self.paginate(f"/orgs/{urllib.parse.quote(org)}/repos", params={"type": discover_cfg.get("type", "all")})
        else:
            raise ValueError(f"Unsupported gitee discover kind: {kind}")
        return [self._repo_from_json(r, branches) for r in raw if isinstance(r, dict)]

    def _repo_from_json(self, r: JsonDict, branches: Tuple[str, ...]) -> RepoSpec:
        namespace = r.get("namespace") or {}
        owner_obj = r.get("owner") or {}
        path_with_namespace = r.get("path_with_namespace") or r.get("full_name") or ""
        owner = (
            namespace.get("path")
            or namespace.get("name")
            or owner_obj.get("login")
            or owner_obj.get("name")
            or (path_with_namespace.split("/")[0] if "/" in path_with_namespace else "")
        )
        repo = r.get("path") or r.get("name") or (path_with_namespace.split("/")[-1] if path_with_namespace else "")
        return RepoSpec(
            provider="gitee",
            owner=owner,
            repo=repo,
            branches=branches,
            default_branch=r.get("default_branch") or r.get("default_branch_name"),
            html_url=r.get("html_url") or r.get("url"),
            is_fork=bool(r.get("fork") or r.get("forks_count", 0) and r.get("parent")),
            is_archived=bool(r.get("archived")),
            size=int(r.get("size") or 0),
        )

    def get_branch_head(self, repo: RepoSpec, branch: str) -> Optional[str]:
        enc_branch = urllib.parse.quote(branch, safe="")
        data = self._request_json(f"/repos/{repo.owner}/{repo.repo}/branches/{enc_branch}")
        if not isinstance(data, dict):
            return None
        commit = data.get("commit") or {}
        if isinstance(commit, dict):
            return commit.get("sha") or commit.get("id")
        return data.get("commit_sha") or data.get("sha")

    def list_branches(self, repo: RepoSpec) -> List[str]:
        raw = self.paginate(f"/repos/{repo.owner}/{repo.repo}/branches", params={"per_page": 100})
        return [b["name"] for b in raw if isinstance(b, dict) and "name" in b]

    def compare_commits(self, repo: RepoSpec, base: str, head: str, max_commits: int) -> List[CommitInfo]:
        path = f"/repos/{repo.owner}/{repo.repo}/compare/{urllib.parse.quote(base, safe='')}...{urllib.parse.quote(head, safe='')}"
        data = self._request_json(path, params={"per_page": min(max_commits, 100)})
        commits = data.get("commits", []) if isinstance(data, dict) else []
        return [self._commit_from_json(c) for c in commits[:max_commits] if isinstance(c, dict)]

    def list_commits(self, repo: RepoSpec, branch: str, start: dt.datetime, end: dt.datetime, max_commits: int) -> List[CommitInfo]:
        # Gitee accepts ISO timestamps for since/until. Keep the local offset rather than converting to Z.
        params = {
            "sha": branch,
            "since": start.isoformat(),
            "until": end.isoformat(),
            "per_page": min(max_commits, 100),
        }
        raw = self.paginate(f"/repos/{repo.owner}/{repo.repo}/commits", params=params, max_pages=max(1, (max_commits + 99) // 100))
        return [self._commit_from_json(c) for c in raw[:max_commits] if isinstance(c, dict)]

    def _commit_from_json(self, c: JsonDict) -> CommitInfo:
        commit = c.get("commit") or c
        author = commit.get("author") or c.get("author") or {}
        committer = commit.get("committer") or c.get("committer") or {}
        return CommitInfo(
            sha=c.get("sha") or c.get("id") or "",
            message=commit.get("message") or c.get("message") or "",
            author_name=author.get("name") or author.get("login") or "",
            author_email=author.get("email") or "",
            authored_at=author.get("date") or author.get("created_at") or "",
            committer_name=committer.get("name") or committer.get("login") or "",
            committed_at=committer.get("date") or c.get("created_at") or "",
            url=c.get("html_url") or c.get("url") or "",
        )


def build_client(provider: str, provider_cfg: JsonDict) -> BaseClient:
    token_env = provider_cfg.get("token_env")
    token = os.environ.get(token_env, "") if token_env else ""
    api_base = provider_cfg.get("api_base")
    if provider == "github":
        return GitHubClient(api_base or "https://api.github.com", token)
    if provider == "gitee":
        return GiteeClient(api_base or "https://gitee.com/api/v5", token)
    raise ValueError(f"Unsupported provider: {provider}")


def static_repos(provider: str, provider_cfg: JsonDict, default_branches: Tuple[str, ...]) -> List[RepoSpec]:
    out: List[RepoSpec] = []
    for r in provider_cfg.get("repos", []) or []:
        if not r.get("owner") or not r.get("repo"):
            continue
        out.append(
            RepoSpec(
                provider=provider,
                owner=r["owner"],
                repo=r["repo"],
                branches=tuple(r.get("branches") or default_branches),
                default_branch=r.get("default_branch"),
                html_url=r.get("html_url"),
            )
        )
    return out


def filter_repos(repos: Iterable[RepoSpec], tracking_cfg: JsonDict) -> List[RepoSpec]:
    include_forks = bool(tracking_cfg.get("include_forks", False))
    include_archived = bool(tracking_cfg.get("include_archived", False))
    exclude_patterns = [re.compile(p) for p in tracking_cfg.get("exclude_repo_regex", [])]
    include_patterns = [re.compile(p) for p in tracking_cfg.get("include_repo_regex", [])]
    dedup: Dict[Tuple[str, str, str], RepoSpec] = {}
    for r in repos:
        if not r.owner or not r.repo:
            continue
        if r.is_fork and not include_forks:
            continue
        if r.is_archived and not include_archived:
            continue
        # Skip empty repos (no default branch, or size is 0 and no explicit branches specified).
        if not r.default_branch and r.branches == ("default",):
            continue
        if r.size == 0 and r.branches == ("default",):
            continue
        label = f"{r.provider}:{r.full_name}"
        if exclude_patterns and any(p.search(label) for p in exclude_patterns):
            continue
        if include_patterns and not any(p.search(label) for p in include_patterns):
            continue
        dedup[(r.provider, r.owner, r.repo)] = r
    return sorted(dedup.values(), key=lambda x: (x.provider, x.owner.lower(), x.repo.lower()))


def collect_repos(config: JsonDict) -> Tuple[List[RepoSpec], List[str]]:
    tracking_cfg = config.get("tracking", {})
    default_branches = tuple(tracking_cfg.get("branches") or ["default"])
    discover_all_branches = bool(tracking_cfg.get("discover_all_branches", False))
    errors: List[str] = []
    repos: List[RepoSpec] = []
    provider_clients: Dict[str, BaseClient] = {}
    for provider, provider_cfg in (config.get("providers") or {}).items():
        if not provider_cfg.get("enabled", False):
            continue
        try:
            client = build_client(provider, provider_cfg)
            provider_clients[provider] = client
            repos.extend(static_repos(provider, provider_cfg, default_branches))
            for discover_cfg in provider_cfg.get("discover", []) or []:
                try:
                    repos.extend(client.discover_repos(discover_cfg, default_branches))
                except Exception as e:
                    errors.append(f"{provider} discovery failed for {discover_cfg}: {e}")
        except Exception as e:
            errors.append(f"{provider} setup failed: {e}")
    filtered = filter_repos(repos, tracking_cfg)
    if discover_all_branches:
        filtered = _expand_branches(filtered, provider_clients, errors)
    return filtered, errors


def _expand_branches(repos: List[RepoSpec], provider_clients: Dict[str, BaseClient], errors: List[str]) -> List[RepoSpec]:
    """For all repos, fetch all branches from the API and merge with configured branches.

    This ensures that new branches are discovered even for repos with explicit
    branch lists in the config. Configured branches are always included, and
    API-discovered branches are added on top (deduplicated).
    """
    expanded: List[RepoSpec] = []
    for repo in repos:
        client = provider_clients.get(repo.provider)
        if not client:
            expanded.append(repo)
            continue
        try:
            api_branches = client.list_branches(repo)
            if api_branches:
                # Merge configured branches with API-discovered branches (configured first, deduplicated)
                configured = set(repo.branches) if repo.branches != ("default",) else set()
                if configured:
                    # Keep configured branches in order, append new API branches
                    seen = set(configured)
                    merged = list(repo.branches)
                    for b in api_branches:
                        if b not in seen:
                            seen.add(b)
                            merged.append(b)
                    merged_tuple = tuple(merged)
                else:
                    merged_tuple = tuple(api_branches)
                expanded.append(RepoSpec(
                    provider=repo.provider,
                    owner=repo.owner,
                    repo=repo.repo,
                    branches=merged_tuple,
                    default_branch=repo.default_branch,
                    html_url=repo.html_url,
                    is_fork=repo.is_fork,
                    is_archived=repo.is_archived,
                    size=repo.size,
                ))
            else:
                expanded.append(repo)
        except Exception as e:
            errors.append(f"{repo.provider}:{repo.full_name} list_branches failed: {e}")
            expanded.append(repo)
    return expanded


def resolve_branches(repo: RepoSpec) -> List[str]:
    out: List[str] = []
    for b in repo.branches:
        if b == "default":
            if repo.default_branch:
                out.append(repo.default_branch)
            else:
                # Try common defaults. The first existing branch will succeed during collection.
                out.extend(["main", "master"])
        else:
            out.append(b)
    # preserve order, dedupe
    seen = set()
    deduped = []
    for b in out:
        if b not in seen:
            seen.add(b)
            deduped.append(b)
    return deduped


def collect_activity(config: JsonDict, repos: List[RepoSpec], state: JsonDict, start: dt.datetime, end: dt.datetime) -> List[BranchActivity]:
    report_cfg = config.get("report", {})
    max_commits = int(report_cfg.get("max_commits_per_branch", 100))
    provider_clients: Dict[str, BaseClient] = {}
    activities: List[BranchActivity] = []
    provider_cfgs = config.get("providers") or {}
    for repo in repos:
        provider_cfg = provider_cfgs.get(repo.provider, {})
        if repo.provider not in provider_clients:
            provider_clients[repo.provider] = build_client(repo.provider, provider_cfg)
        client = provider_clients[repo.provider]
        for branch in resolve_branches(repo):
            key = state_key(repo.provider, repo.owner, repo.repo, branch)
            previous = ((state.get("branches") or {}).get(key) or {}).get("head")
            activity = BranchActivity(repo=repo, branch=branch, previous_head=previous, current_head=None)
            try:
                current = client.get_branch_head(repo, branch)
                activity.current_head = current
                if not current:
                    activity.error = "Could not determine current branch head"
                elif previous and previous != current:
                    try:
                        activity.commits = client.compare_commits(repo, previous, current, max_commits)
                        activity.source = "compare_previous_head_to_current_head"
                    except Exception as compare_error:
                        activity.commits = client.list_commits(repo, branch, start, end, max_commits)
                        activity.source = f"date_window_fallback_after_compare_error: {compare_error}"
                elif not previous:
                    activity.commits = client.list_commits(repo, branch, start, end, max_commits)
                    activity.source = "date_window_initial_baseline"
                else:
                    # Head unchanged — still check date window for commits in this report period.
                    window_commits = client.list_commits(repo, branch, start, end, max_commits)
                    if window_commits:
                        activity.commits = window_commits
                        activity.source = "date_window_despite_unchanged_head"
                    else:
                        activity.source = "unchanged_head"
            except Exception as e:
                activity.error = str(e)
            # Only keep activities with commits; silently drop error-only entries.
            if activity.commits:
                activities.append(activity)
            # If default branch fallback tries main then master, avoid duplicate errors when main worked.
            # Only break when the repo uses the generic "default" fallback, not when explicit branches are configured.
            if repo.default_branch is None and branch == "main" and activity.current_head and repo.branches == ("default",):
                break
    return activities


def update_state(state: JsonDict, activities: List[BranchActivity], generated_at: dt.datetime) -> JsonDict:
    state.setdefault("branches", {})
    state["generated_at"] = generated_at.isoformat()
    for a in activities:
        if a.current_head:
            key = state_key(a.repo.provider, a.repo.owner, a.repo.repo, a.branch)
            state["branches"][key] = {
                "head": a.current_head,
                "updated_at": generated_at.isoformat(),
                "repo_url": a.repo.html_url,
            }
    return state


def provider_label(p: str) -> str:
    return {"gitee": "Gitee", "github": "GitHub"}.get(p, p)


def summarize_subjects(commits: List[CommitInfo]) -> Dict[str, int]:
    buckets = {"feat": 0, "fix": 0, "docs": 0, "refactor": 0, "test": 0, "chore": 0, "perf": 0, "other": 0}
    for c in commits:
        first = c.subject.lower()
        m = re.match(r"^(feat|fix|docs|refactor|test|chore|perf)(\(.+?\))?:", first)
        if m:
            buckets[m.group(1)] += 1
        else:
            buckets["other"] += 1
    return {k: v for k, v in buckets.items() if v}


def render_report(config: JsonDict, activities: List[BranchActivity], discovery_errors: List[str], start: dt.datetime, end: dt.datetime, report_date: str, dry_run: bool) -> str:
    report_cfg = config.get("report", {})
    title = config.get("report_title", "Code Activity Daily")
    max_chars = int(report_cfg.get("max_commit_message_chars", 1600))
    include_body = bool(report_cfg.get("include_commit_body", True))
    commits_all = [c for a in activities for c in a.commits]
    bucket_summary = summarize_subjects(commits_all)

    # Per-platform stats
    gitee_repos_with_commits = {a.repo.full_name for a in activities if a.repo.provider == "gitee" and a.commits}
    github_repos_with_commits = {a.repo.full_name for a in activities if a.repo.provider == "github" and a.commits}
    gitee_commit_count = sum(1 for a in activities if a.repo.provider == "gitee" for _ in a.commits)
    github_commit_count = sum(1 for a in activities if a.repo.provider == "github" for _ in a.commits)

    # Group activities by repo (only repos with commits)
    repos_with_commits: Dict[str, List[BranchActivity]] = {}
    for a in activities:
        if a.commits:
            repos_with_commits.setdefault(f"{a.repo.provider}:{a.repo.full_name}", []).append(a)

    lines: List[str] = []
    lines.append(f"# {title} - {report_date}")
    lines.append("")
    lines.append("本日报基于 Gitee/GitHub API 的仓库元数据、分支 head、compare/list commits 结果和 commit message 生成；未 clone 仓库，也未读取代码 diff/patch。")
    if dry_run:
        lines.append("")
        lines.append("> Dry run: state file was not updated.")
    lines.append("")
    lines.append("## Window")
    lines.append("")
    lines.append(f"- Start: `{start.isoformat()}`")
    lines.append(f"- End: `{end.isoformat()}`")
    lines.append("")
    lines.append("## Summary")
    lines.append("")
    lines.append(f"- Repositories with commits: **{len(repos_with_commits)}**")
    lines.append(f"- Total commits: **{len(commits_all)}**")
    if gitee_repos_with_commits or gitee_commit_count:
        lines.append(f"  - Gitee: **{len(gitee_repos_with_commits)}** repos, **{gitee_commit_count}** commits")
    if github_repos_with_commits or github_commit_count:
        lines.append(f"  - GitHub: **{len(github_repos_with_commits)}** repos, **{github_commit_count}** commits")
    if bucket_summary:
        parts = ", ".join(f"{k}: {v}" for k, v in bucket_summary.items())
        lines.append(f"- Commit subject buckets: {parts}")
    if discovery_errors:
        lines.append(f"- Discovery/API warnings: **{len(discovery_errors)}**")
    lines.append("")

    if repos_with_commits:
        lines.append("## Changed repositories")
        lines.append("")
        for label, acts in sorted(repos_with_commits.items()):
            provider, full_name = label.split(":", 1)
            repo_url = next((a.repo.html_url for a in acts if a.repo.html_url), "")
            heading = f"### {provider_label(provider)} / {full_name}"
            if repo_url:
                heading += f"\n\n- Repo: {repo_url}"
            lines.append(heading)
            lines.append("")
            for a in acts:
                lines.append(f"#### Branch `{a.branch}`")
                lines.append("")
                lines.append(f"- Previous head: `{a.previous_head[:12] if a.previous_head else 'none'}`")
                lines.append(f"- Current head: `{a.current_head[:12] if a.current_head else 'unknown'}`")
                lines.append(f"- Collection source: `{a.source or 'unknown'}`")
                if a.error:
                    lines.append(f"- Error: `{a.error}`")
                if a.commits:
                    lines.append("")
                    for idx, c in enumerate(a.commits, 1):
                        subject = c.subject
                        lines.append(f"{idx}. **{subject}**")
                        lines.append(f"   - SHA: `{c.short_sha}`")
                        if c.author_name:
                            lines.append(f"   - Author: {c.author_name}")
                        if c.committed_at or c.authored_at:
                            lines.append(f"   - Time: `{c.committed_at or c.authored_at}`")
                        if c.url:
                            lines.append(f"   - URL: {c.url}")
                        if include_body:
                            msg = normalize_message(c.message, max_chars)
                            if "\n" in msg:
                                lines.append("   - Message:")
                                for line in msg.splitlines():
                                    safe = line if line.strip() else " "
                                    lines.append(f"     > {safe}")
                        lines.append("")
                else:
                    lines.append("")
                    lines.append("No commits collected for this branch in this run.")
                    lines.append("")
    else:
        lines.append("## Changed repositories")
        lines.append("")
        lines.append("No commits detected in this run.")
        lines.append("")

    if discovery_errors:
        lines.append("## Warnings")
        lines.append("")
        for e in discovery_errors:
            lines.append(f"- {e}")
        lines.append("")

    lines.append("## Notes")
    lines.append("")
    lines.append("- Push detection is based on branch-head changes and compare/list-commit APIs, not webhooks.")
    lines.append("- Force-push/rebase may require fallback logic and can produce warnings.")
    lines.append("- Because diff/patch content is intentionally not read, this is an activity report rather than code review.")
    lines.append("")
    return "\n".join(lines)


def output_dir_for_config(config: JsonDict) -> Path:
    obsidian = config.get("obsidian") or {}
    if obsidian.get("enabled"):
        env_name = obsidian.get("vault_dir_env", "RESEARCH_VAULT")
        vault = os.environ.get(env_name)
        if not vault:
            raise ValueError(f"obsidian.enabled=true but ${env_name} is not set")
        return expand_path(str(Path(vault) / obsidian.get("relative_dir", "Inbox/Code Activity")))
    return expand_path(config.get("output_dir", "~/reports/code-activity-daily"))


def write_report(config: JsonDict, report_date: str, content: str) -> Path:
    out_dir = output_dir_for_config(config)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{report_date}-code-activity.md"
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(content, encoding="utf-8")
    tmp.replace(path)
    return path


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Generate Gitee/GitHub daily code activity report without cloning repos.")
    parser.add_argument("--config", required=True, help="Path to config JSON")
    parser.add_argument("--date", default="today", help="today, yesterday, or YYYY-MM-DD; ignored when --start/--end are set")
    parser.add_argument("--start", help="Inclusive ISO datetime with timezone, e.g. 2026-05-13T00:00:00+08:00")
    parser.add_argument("--end", help="Exclusive ISO datetime with timezone, e.g. 2026-05-14T00:00:00+08:00")
    parser.add_argument("--dry-run", action="store_true", help="Generate report but do not update state")
    parser.add_argument("--print-repos", action="store_true", help="Print discovered repos and exit")
    args = parser.parse_args(argv)

    config_path = expand_path(args.config)
    config = load_json_file(config_path)
    tz = parse_tz_offset(config.get("timezone_offset", "+08:00"))
    if args.start or args.end:
        if not (args.start and args.end):
            raise SystemExit("--start and --end must be provided together")
        start = parse_datetime(args.start)
        end = parse_datetime(args.end)
        report_date = start.astimezone(tz).date().isoformat()
    else:
        start, end, report_date = date_window(args.date, tz)

    repos, discovery_errors = collect_repos(config)
    if args.print_repos:
        for r in repos:
            print(f"{r.provider}\t{r.full_name}\tdefault={r.default_branch or '-'}\tbranches={','.join(r.branches)}")
        if discovery_errors:
            print("Warnings:", file=sys.stderr)
            for e in discovery_errors:
                print(f"- {e}", file=sys.stderr)
        return 0

    state_file = expand_path(config.get("state_file", "~/.openclaw/code-activity-daily/state.json"))
    state = load_json_file(state_file) if state_file.exists() else {"branches": {}}
    activities = collect_activity(config, repos, state, start, end)
    report = render_report(config, activities, discovery_errors, start, end, report_date, args.dry_run)
    report_path = write_report(config, report_date, report)
    if not args.dry_run:
        update_state(state, activities, dt.datetime.now(tz))
        save_json_file(state_file, state)
    print(str(report_path))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
