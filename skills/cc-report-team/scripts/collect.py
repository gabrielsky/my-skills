#!/usr/bin/env python3
"""Collect team issue & commit progress for cc-report-team over a given date range.

Default GitLab scope (host git.darcytech.com):
  - Issues:  proj/jx/aikf (issues + work items + resource_label_events + GraphQL hierarchy)
  - Commits: repos/jx/aikf (all active repos incl. subgroups, all-branch deduplicated non-merge commits)

Outputs a single structured JSON containing:
  - part1: full breakdown by category (published / completed / in_progress_code / in_progress_docs)
           with owner attribution, parent-child mapping, edge-case flags, and excluded noise
  - part2: executive three-group view (developing / completed / published) excluding bugfixes,
           excluded owners (default: 俞琳颖, 龚理), docs-only planning items, and QA test checklists,
           rolling up `Part of #NNNN` stories and child tasks, pre-sorted by workload descending

Uses Python standard library only + `glab` CLI.
"""

from __future__ import annotations

import argparse
import concurrent.futures
import datetime as dt
import json
import re
import shutil
import subprocess
import sys
import urllib.parse
from collections import defaultdict
from pathlib import Path
from typing import Any

DEFAULT_HOST = "git.darcytech.com"
DEFAULT_ISSUE_PROJECT = "proj/jx/aikf"
DEFAULT_CODE_GROUP = "repos/jx/aikf"
DEFAULT_DOCS_REPOS = ("aikf-product-docs",)
DEFAULT_EXCLUDE_OWNERS = ("俞琳颖", "龚理")

PUBLISHED_LABEL = "status:已发布"
COMPLETED_LABELS = ("status:开发完成", "status:待测试")
IN_PROGRESS_LABELS = {"status:开发中", "status:迭代中", "status:待开发"}

PART_OF_RE = re.compile(r"(?:^|\n)\s*Part\s+of\s+(?:[A-Za-z0-9_./-]+)?#(\d+)\b", re.IGNORECASE)
RELEASE_MR_TITLE_RE = re.compile(r"^(?:release/|merge\s+.*\brelease/)", re.IGNORECASE)
QA_CHECKLIST_TITLE_RE = re.compile(r"(?:【提测】|测试清单)")


def local_tz() -> dt.tzinfo:
    return dt.datetime.now().astimezone().tzinfo or dt.timezone(dt.timedelta(hours=8))


def parse_iso(ts: str | None) -> dt.datetime | None:
    if not ts or not isinstance(ts, str):
        return None
    s = ts.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    try:
        parsed = dt.datetime.fromisoformat(s)
        if parsed.tzinfo is None:
            parsed = parsed.replace(tzinfo=local_tz())
        return parsed.astimezone(local_tz())
    except ValueError:
        return None


def parse_bound(value: str, is_end: bool) -> dt.datetime:
    tz = local_tz()
    s = value.strip()
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", s):
        d = dt.date.fromisoformat(s)
        t = dt.time(23, 59, 59, 999999) if is_end else dt.time(0, 0, 0)
        return dt.datetime.combine(d, t, tzinfo=tz)
    parsed = parse_iso(s)
    if parsed is None:
        raise ValueError(f"Invalid date format: {value!r} (expected YYYY-MM-DD or ISO-8601)")
    return parsed


def fmt_iso(ts: dt.datetime | None) -> str | None:
    return ts.isoformat(timespec="seconds") if ts else None


def fmt_short(ts: dt.datetime | None) -> str | None:
    return ts.strftime("%m-%d %H:%M") if ts else None


def parse_sp(labels: list[str]) -> float | None:
    for lbl in labels or []:
        m = re.fullmatch(r"SP:(\d+(?:\.\d+)?)", lbl)
        if m:
            return float(m.group(1))
    return None


def is_bugfix(iss: dict[str, Any]) -> bool:
    labels = set(iss.get("labels") or [])
    if "type:Bug" in labels:
        return True
    for lbl in labels:
        if lbl.startswith("BugType:") and lbl != "BugType:不是bug":
            return True
    return False


def is_qa_checklist(iss: dict[str, Any]) -> bool:
    title = iss.get("title") or ""
    return bool(QA_CHECKLIST_TITLE_RE.search(title))


def edit_distance_le_1(a: str, b: str) -> bool:
    """Return True if strings a and b differ by at most 1 edit (insert/delete/substitute)."""
    if a == b:
        return True
    if abs(len(a) - len(b)) > 1:
        return False
    if len(a) == len(b):
        return sum(1 for x, y in zip(a, b) if x != y) == 1
    short, long_ = (a, b) if len(a) < len(b) else (b, a)
    i = j = diffs = 0
    while i < len(short) and j < len(long_):
        if short[i] == long_[j]:
            i += 1
            j += 1
        else:
            diffs += 1
            if diffs > 1:
                return False
            j += 1
    return True


def build_ref_extractor(issue_project_path: str):
    escaped = re.escape(issue_project_path)
    explicit_re = re.compile(
        rf"{escaped}(?:#|/-/(?:issues|work_items)/)(\d+)", re.IGNORECASE
    )
    other_proj_re = re.compile(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_./-]+#\d+")
    url_re = re.compile(r"https?://[^\s)]+/(?:issues|work_items|merge_requests)/\d+")
    bare_re = re.compile(r"(?<![A-Za-z0-9_!])#(\d{4,6})\b")
    branch_re = re.compile(r"\b(?:proj|aikf|issue)[-_](\d{4,6})\b", re.IGNORECASE)

    def extract(text: str) -> set[int]:
        refs: set[int] = set()
        if not text:
            return refs
        for m in explicit_re.finditer(text):
            refs.add(int(m.group(1)))
        cleaned = other_proj_re.sub(" ", text)
        cleaned = url_re.sub(" ", cleaned)
        for m in bare_re.finditer(cleaned):
            refs.add(int(m.group(1)))
        for m in branch_re.finditer(text):
            refs.add(int(m.group(1)))
        return refs

    return extract


def glab_json(host: str, endpoint: str, timeout: int = 45) -> Any:
    cmd = ["glab", "api", "--hostname", host, endpoint]
    proc = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    if proc.returncode != 0:
        err = (proc.stderr or proc.stdout).strip()
        raise RuntimeError(f"glab api failed ({endpoint}): {err}")
    return json.loads(proc.stdout)


def glab_paginated(host: str, endpoint: str, max_pages: int = 50) -> list[Any]:
    sep = "&" if "?" in endpoint else "?"
    items: list[Any] = []
    for page in range(1, max_pages + 1):
        data = glab_json(host, f"{endpoint}{sep}per_page=100&page={page}")
        if not isinstance(data, list) or not data:
            break
        items.extend(data)
        if len(data) < 100:
            break
    return items


def fetch_hierarchy_graphql(
    host: str, project_path: str, iids: list[int], warnings: list[str]
) -> dict[int, dict[str, Any]]:
    hierarchy: dict[int, dict[str, Any]] = {}
    for i in range(0, len(iids), 40):
        batch = iids[i : i + 40]
        iids_literal = ", ".join(f'"{x}"' for x in batch)
        query = f"""
        {{
          project(fullPath: "{project_path}") {{
            workItems(iids: [{iids_literal}], first: 100) {{
              nodes {{
                iid
                title
                state
                workItemType {{ name }}
                widgets {{
                  type
                  ... on WorkItemWidgetHierarchy {{
                    parent {{
                      iid
                      title
                      state
                      workItemType {{ name }}
                    }}
                    children(first: 50) {{
                      nodes {{
                        iid
                        title
                        state
                        workItemType {{ name }}
                      }}
                    }}
                  }}
                }}
              }}
            }}
          }}
        }}
        """
        cmd = ["glab", "api", "graphql", "--hostname", host, "-f", f"query={query}"]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=45)
            if proc.returncode != 0:
                warnings.append(
                    f"GraphQL hierarchy batch failed: {(proc.stderr or proc.stdout).strip()}"
                )
                continue
            resp = json.loads(proc.stdout)
            if resp.get("errors"):
                warnings.append(f"GraphQL hierarchy errors: {resp['errors']}")
                continue
            nodes = (
                ((resp.get("data") or {}).get("project") or {}).get("workItems") or {}
            ).get("nodes") or []
            for n in nodes:
                iid = int(n["iid"])
                parent = None
                children = []
                for w in n.get("widgets") or []:
                    if w.get("type") == "HIERARCHY":
                        parent = w.get("parent")
                        children = (w.get("children") or {}).get("nodes") or []
                hierarchy[iid] = {
                    "iid": iid,
                    "type": (n.get("workItemType") or {}).get("name"),
                    "parent": parent,
                    "children": children,
                }
        except Exception as exc:
            warnings.append(f"GraphQL hierarchy exception: {exc}")
    return hierarchy


def owner_excluded(owner_text: str, exclude_tokens: tuple[str, ...]) -> bool:
    if not owner_text:
        return False
    parts = [p.strip() for p in owner_text.split("/") if p.strip()]
    if not parts:
        return False
    return all(any(tok in p for tok in exclude_tokens) for p in parts)


def collect_team_report(
    host: str,
    issue_project_path: str,
    code_group_path: str,
    start_dt: dt.datetime,
    end_dt: dt.datetime,
    docs_repos: set[str],
    exclude_owners: tuple[str, ...],
) -> dict[str, Any]:
    warnings: list[str] = []
    if not shutil.which("glab"):
        return {"status": "unavailable", "warnings": ["glab CLI not found in PATH"]}

    def in_range(ts: dt.datetime | None) -> bool:
        return ts is not None and start_dt <= ts <= end_dt

    extract_refs = build_ref_extractor(issue_project_path)

    # 1. Resolve issue project & list code group projects in parallel
    enc_proj = urllib.parse.quote(issue_project_path, safe="")
    enc_group = urllib.parse.quote(code_group_path, safe="")
    try:
        with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
            f_proj = pool.submit(glab_json, host, f"projects/{enc_proj}")
            f_repos = pool.submit(
                glab_paginated,
                host,
                f"groups/{enc_group}/projects?include_subgroups=true&archived=false",
            )
            issue_proj = f_proj.result()
            all_repos = f_repos.result()
    except Exception as exc:
        return {"status": "unavailable", "warnings": [f"GitLab API init failed: {exc}"]}

    issue_project_id = int(issue_proj["id"])
    issue_updated_after = urllib.parse.quote(
        (start_dt - dt.timedelta(days=1)).isoformat(timespec="seconds"), safe=""
    )
    repo_since = urllib.parse.quote(
        (start_dt - dt.timedelta(days=2)).isoformat(timespec="seconds"), safe=""
    )
    repo_until = urllib.parse.quote(
        (end_dt + dt.timedelta(days=2)).isoformat(timespec="seconds"), safe=""
    )

    active_repos = [
        r
        for r in all_repos
        if parse_iso(r.get("last_activity_at")) is None
        or parse_iso(r.get("last_activity_at")) >= (start_dt - dt.timedelta(days=2))
    ]

    # 2. Fetch candidate issues & repo commits concurrently
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        f_issues = pool.submit(
            glab_paginated,
            host,
            f"projects/{issue_project_id}/issues?state=all&updated_after={issue_updated_after}",
        )
        repo_futs = {
            pool.submit(
                glab_paginated,
                host,
                f"projects/{r['id']}/repository/commits?all=true&since={repo_since}&until={repo_until}",
            ): r
            for r in active_repos
        }
        issues_raw = f_issues.result()
        issues_by_iid: dict[int, dict[str, Any]] = {int(i["iid"]): i for i in issues_raw}

        # Fetch label events for all candidate issues while commits finish
        le_futs = {
            pool.submit(
                glab_paginated,
                host,
                f"projects/{issue_project_id}/issues/{iid}/resource_label_events",
            ): iid
            for iid in issues_by_iid
        }

        raw_commits_by_repo: dict[str, tuple[dict[str, Any], list[dict[str, Any]]]] = {}
        for fut, r in repo_futs.items():
            try:
                raw_commits_by_repo[r["name"]] = (r, fut.result())
            except Exception as exc:
                warnings.append(f"Failed to fetch commits for {r['name']}: {exc}")

        label_events: dict[int, list[dict[str, Any]]] = {}
        for fut, iid in le_futs.items():
            try:
                label_events[iid] = fut.result()
            except Exception as exc:
                warnings.append(f"Failed to fetch label events for #{iid}: {exc}")
                label_events[iid] = []

    # 3. Parse commits across active repos (strict commit-message references, non-merge only)
    commits_c: dict[int, list[dict[str, Any]]] = defaultdict(list)
    commits_a: dict[int, list[dict[str, Any]]] = defaultdict(list)
    referenced_iids: set[int] = set()
    active_repo_names = sorted(raw_commits_by_repo.keys())
    total_non_merge_commits = 0

    for rname, (rproj, clist) in raw_commits_by_repo.items():
        pid = int(rproj["id"])
        seen_shas: set[str] = set()
        for c in clist:
            sha = c.get("id") or ""
            if not sha or sha in seen_shas:
                continue
            seen_shas.add(sha)

            parent_ids = c.get("parent_ids") or []
            title = (c.get("title") or "").strip()
            msg = c.get("message") or title
            is_merge = len(parent_ids) > 1 or title.startswith(
                (
                    "Merge branch ",
                    "Merge remote-tracking branch ",
                    "Merge pull request ",
                    "Merge tag ",
                )
            )
            if is_merge:
                continue

            c_dt = parse_iso(c.get("committed_date"))
            a_dt = parse_iso(c.get("authored_date"))
            c_in = in_range(c_dt)
            a_in = in_range(a_dt)
            if not c_in and not a_in:
                continue
            if c_in:
                total_non_merge_commits += 1

            refs = extract_refs(msg)
            if not refs:
                continue
            referenced_iids.update(refs)
            rec = {
                "project_id": pid,
                "repo": rname,
                "sha": sha,
                "short_id": c.get("short_id") or sha[:8],
                "title": title,
                "author": (c.get("author_name") or "").strip(),
                "authored_at": fmt_iso(a_dt),
                "committed_at": fmt_iso(c_dt),
                "c_in": c_in,
                "a_in": a_in,
                "web_url": c.get("web_url") or "",
                "all_refs": sorted(refs),
            }
            for iid in refs:
                if c_in:
                    commits_c[iid].append(rec)
                if a_in:
                    commits_a[iid].append(rec)

    # 4. Fetch any commit-referenced IIDs missing from initial issues list
    missing_refs = sorted(iid for iid in referenced_iids if iid not in issues_by_iid)
    if missing_refs:
        with concurrent.futures.ThreadPoolExecutor(max_workers=10) as pool:
            futs = {
                pool.submit(glab_json, host, f"projects/{issue_project_id}/issues/{iid}"): iid
                for iid in missing_refs
            }
            fetched_new: list[int] = []
            for fut, iid in futs.items():
                try:
                    issues_by_iid[iid] = fut.result()
                    fetched_new.append(iid)
                except Exception:
                    # 404 (e.g. CI job id #766407) -> silently ignore
                    pass
            if fetched_new:
                le_new = {
                    pool.submit(
                        glab_paginated,
                        host,
                        f"projects/{issue_project_id}/issues/{iid}/resource_label_events",
                    ): iid
                    for iid in fetched_new
                }
                for fut, iid in le_new.items():
                    try:
                        label_events[iid] = fut.result()
                    except Exception:
                        label_events[iid] = []

    # 5. Fetch GraphQL workItem hierarchy for all loaded issues
    all_loaded_iids = sorted(issues_by_iid.keys())
    hierarchy = fetch_hierarchy_graphql(host, issue_project_path, all_loaded_iids, warnings)

    # Fetch any missing parent issues referenced by hierarchy
    missing_parents = sorted(
        {
            int(h["parent"]["iid"])
            for h in hierarchy.values()
            if h.get("parent") and int(h["parent"]["iid"]) not in issues_by_iid
        }
    )
    if missing_parents:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futs = {
                pool.submit(glab_json, host, f"projects/{issue_project_id}/issues/{iid}"): iid
                for iid in missing_parents
            }
            for fut, iid in futs.items():
                try:
                    issues_by_iid[iid] = fut.result()
                except Exception:
                    pass

    def get_parent_iid(iid: int) -> int | None:
        h = hierarchy.get(iid) or {}
        p = h.get("parent")
        return int(p["iid"]) if p else None

    def get_children_iids(iid: int) -> list[int]:
        h = hierarchy.get(iid) or {}
        return sorted(int(c["iid"]) for c in (h.get("children") or []))

    # Detect `Part of #NNNN` story-to-requirement links in issue descriptions
    part_of_map: dict[int, int] = {}
    stories_of_map: dict[int, list[int]] = defaultdict(list)
    for iid, iss in issues_by_iid.items():
        if iss.get("issue_type") != "issue":
            continue
        desc = iss.get("description") or ""
        m = PART_OF_RE.search(desc[:400])
        if m:
            target = int(m.group(1))
            if target != iid and target in issues_by_iid:
                part_of_map[iid] = target
                stories_of_map[target].append(iid)

    # 6. Classify Cat 1 (published) and Cat 2 (completed) strictly from resource_label_events
    cat1_events: dict[int, list[dict[str, Any]]] = {}
    cat2_events: dict[int, list[dict[str, Any]]] = {}
    post_range_done_events: dict[int, list[dict[str, Any]]] = {}
    cat2_reverted_info: dict[int, dict[str, Any]] = {}
    pub_before_range: dict[int, dt.datetime] = {}

    for iid, iss in sorted(issues_by_iid.items()):
        cur_labels = set(iss.get("labels") or [])
        evs = sorted(label_events.get(iid, []), key=lambda e: e.get("created_at") or "")

        pub_adds = [
            (parse_iso(e.get("created_at")), (e.get("user") or {}).get("username") or "")
            for e in evs
            if e.get("action") == "add"
            and (e.get("label") or {}).get("name") == PUBLISHED_LABEL
        ]
        done_adds = [
            (
                parse_iso(e.get("created_at")),
                (e.get("label") or {}).get("name") or "",
                (e.get("user") or {}).get("username") or "",
            )
            for e in evs
            if e.get("action") == "add"
            and (e.get("label") or {}).get("name") in COMPLETED_LABELS
        ]

        pub_in = [(ts, u) for ts, u in pub_adds if in_range(ts)]
        done_in = [(ts, lbl, u) for ts, lbl, u in done_adds if in_range(ts)]
        done_post = [(ts, lbl, u) for ts, lbl, u in done_adds if ts and ts > end_dt]

        if done_post:
            post_range_done_events[iid] = [
                {"at": fmt_iso(ts), "short_at": fmt_short(ts), "label": lbl, "by": u}
                for ts, lbl, u in done_post
            ]

        if PUBLISHED_LABEL in cur_labels:
            if pub_in:
                cat1_events[iid] = [
                    {"at": fmt_iso(ts), "short_at": fmt_short(ts), "by": u}
                    for ts, u in pub_in
                ]
            else:
                earlier_pubs = [ts for ts, _ in pub_adds if ts and ts < start_dt]
                if earlier_pubs:
                    pub_before_range[iid] = max(earlier_pubs)
        elif done_in:
            cat2_events[iid] = [
                {"at": fmt_iso(ts), "short_at": fmt_short(ts), "label": lbl, "by": u}
                for ts, lbl, u in done_in
            ]
            # Check if later reverted back to in-progress (e.g. status:开发中)
            cur_status_set = {l for l in cur_labels if l.startswith("status:")}
            if cur_status_set and cur_status_set.issubset(IN_PROGRESS_LABELS):
                last_done_ts = max(ts for ts, _, _ in done_in if ts)
                revert_evs = [
                    (parse_iso(e.get("created_at")), (e.get("label") or {}).get("name"))
                    for e in evs
                    if e.get("action") == "add"
                    and (e.get("label") or {}).get("name") in IN_PROGRESS_LABELS
                    and parse_iso(e.get("created_at"))
                    and parse_iso(e.get("created_at")) > last_done_ts
                ]
                if revert_evs:
                    rts, rlbl = revert_evs[-1]
                    cat2_reverted_info[iid] = {
                        "reverted_to": rlbl,
                        "reverted_at": fmt_iso(rts),
                        "reverted_short_at": fmt_short(rts),
                    }

    # 7. Partition Cat 2 child tasks:
    #    - attached to Cat 2 parent
    #    - released_with_parent (parent in Cat 1, and child done <= parent pub or same release wave)
    #    - standalone completed child tasks (parent in progress, OR child completed AFTER parent published)
    cat2_top_iids: list[int] = []
    cat2_children_of_cat2: dict[int, list[int]] = defaultdict(list)
    cat2_standalone_tasks: list[tuple[int, int | None, str]] = []
    cat2_released_with_parent: list[dict[str, Any]] = []

    for iid in sorted(cat2_events.keys(), reverse=True):
        iss = issues_by_iid[iid]
        if iss.get("issue_type") == "issue":
            cat2_top_iids.append(iid)
            continue
        p_iid = get_parent_iid(iid)
        if p_iid in cat2_events:
            cat2_children_of_cat2[p_iid].append(iid)
        elif p_iid in cat1_events:
            p_pub = max(parse_iso(e["at"]) for e in cat1_events[p_iid])
            c_done = max(parse_iso(e["at"]) for e in cat2_events[iid])
            # If child has code commits in range AND finished strictly after parent published, keep as post-release task!
            child_code_commits = [
                c for c in (commits_c.get(iid) or commits_a.get(iid) or [])
                if c["repo"] not in docs_repos
            ]
            if c_done and p_pub and c_done > p_pub and child_code_commits:
                cat2_standalone_tasks.append(
                    (
                        iid,
                        p_iid,
                        f"父单 #{p_iid} 已于 {p_pub.strftime('%m-%d')} 发布，本子任务于 {c_done.strftime('%m-%d')} 后续完成",
                    )
                )
            else:
                cat2_released_with_parent.append(
                    {
                        "iid": iid,
                        "title": iss["title"],
                        "parent_iid": p_iid,
                        "parent_pub_at": fmt_short(p_pub),
                        "task_done_at": fmt_short(c_done),
                    }
                )
        else:
            note = f"父单 #{p_iid} 进行中" if p_iid else "无父单子任务"
            cat2_standalone_tasks.append((iid, p_iid, note))

    # 8. Build Cat 3 (in progress): commits in range (committed_date or authored_date), excl Cat 1 & Cat 2
    excluded_noise: list[dict[str, Any]] = []
    cat3_raw_iids = sorted(
        (set(commits_c.keys()) | set(commits_a.keys()))
        - set(cat1_events.keys())
        - set(cat2_events.keys()),
        reverse=True,
    )

    cat3_valid_iids: list[int] = []
    for iid in cat3_raw_iids:
        if iid not in issues_by_iid:
            continue
        iss = issues_by_iid[iid]
        clist = commits_c.get(iid) or commits_a.get(iid) or []

        # Noise check 1: already published strictly before date_range
        if iid in pub_before_range:
            excluded_noise.append(
                {
                    "iid": iid,
                    "title": iss["title"],
                    "web_url": iss.get("web_url"),
                    "reason": f"已于区间前（{pub_before_range[iid].strftime('%Y-%m-%d')}）发布，区间内仅为归档/补充引用",
                    "repos": sorted({c["repo"] for c in clist}),
                }
            )
            continue

        # Noise check 2: likely typo ref (issue closed >180d before start AND every referencing commit also mentions an edit-distance-1 valid issue)
        closed_at = parse_iso(iss.get("closed_at"))
        if closed_at and closed_at < (start_dt - dt.timedelta(days=180)):
            all_have_neighbor = True
            neighbors: set[int] = set()
            for c in clist:
                others = [
                    o
                    for o in c["all_refs"]
                    if o != iid and o in issues_by_iid and edit_distance_le_1(str(iid), str(o))
                ]
                if others:
                    neighbors.update(others)
                else:
                    all_have_neighbor = False
                    break
            if all_have_neighbor and neighbors:
                excluded_noise.append(
                    {
                        "iid": iid,
                        "title": iss["title"],
                        "web_url": iss.get("web_url"),
                        "reason": f"疑似提交号误拼（老单关闭于 {closed_at.strftime('%Y-%m-%d')}，同条提交已引用 {', '.join('#'+str(x) for x in sorted(neighbors))}）",
                        "repos": sorted({c["repo"] for c in clist}),
                    }
                )
                continue

        cat3_valid_iids.append(iid)

    # Promote parent issues of active Cat 3 child tasks if the parent itself is NOT in Cat 1 / Cat 2 / Cat 3
    # (e.g. #11065 whose child tasks #11155/#11156/#11185 have commits while commits only tagged child IIDs)
    cat3_promoted_parents: set[int] = set()
    cat3_child_tasks_attached_to_cat12: list[dict[str, Any]] = []
    cat3_child_tasks_under_cat3: dict[int, list[int]] = defaultdict(list)

    for iid in list(cat3_valid_iids):
        iss = issues_by_iid[iid]
        if iss.get("issue_type") != "task":
            continue
        p_iid = get_parent_iid(iid)
        if not p_iid or p_iid not in issues_by_iid:
            continue
        if p_iid in cat1_events:
            cat3_child_tasks_attached_to_cat12.append(
                {"iid": iid, "parent_iid": p_iid, "parent_group": "已发布", "title": iss["title"]}
            )
        elif p_iid in cat2_events:
            cat3_child_tasks_attached_to_cat12.append(
                {"iid": iid, "parent_iid": p_iid, "parent_group": "已完成", "title": iss["title"]}
            )
        else:
            if p_iid not in cat3_valid_iids:
                cat3_promoted_parents.add(p_iid)
            cat3_child_tasks_under_cat3[p_iid].append(iid)

    cat3_top_iids = sorted(
        {
            iid
            for iid in cat3_valid_iids
            if issues_by_iid[iid].get("issue_type") == "issue"
        }
        | cat3_promoted_parents,
        reverse=True,
    )

    # Helper: gather commits for an issue (own + children)
    def issue_commits(iid: int, include_children: bool = False) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        targets = [iid]
        if include_children:
            targets.extend(get_children_iids(iid))
            for st in stories_of_map.get(iid, []):
                targets.append(st)
                targets.extend(get_children_iids(st))
        seen_c: dict[str, dict[str, Any]] = {}
        seen_a: dict[str, dict[str, Any]] = {}
        for t in targets:
            for c in commits_c.get(t, []):
                seen_c[c["sha"]] = c
            for c in commits_a.get(t, []):
                seen_a[c["sha"]] = c
        return list(seen_c.values()), list(seen_a.values())

    def get_owner(iid: int) -> tuple[str, str, list[str]]:
        iss = issues_by_iid[iid]
        assignees = [a["name"] for a in (iss.get("assignees") or []) if a.get("name")]
        dev_labels = [
            l.removeprefix("dev:")
            for l in (iss.get("labels") or [])
            if l.startswith("dev:")
        ]
        if assignees:
            return " / ".join(assignees), "assignee", dev_labels
        p_iid = get_parent_iid(iid)
        if p_iid and p_iid in issues_by_iid:
            p_ass = [
                a["name"]
                for a in (issues_by_iid[p_iid].get("assignees") or [])
                if a.get("name")
            ]
            if p_ass:
                return " / ".join(p_ass), f"parent:#{p_iid}", dev_labels
        c_list, a_list = issue_commits(iid, include_children=True)
        pool_commits = c_list or a_list
        code_auths = sorted(
            {c["author"] for c in pool_commits if c["repo"] not in docs_repos and c["author"]}
        )
        if code_auths:
            return " / ".join(code_auths), "commit_author", dev_labels
        creator = (iss.get("author") or {}).get("name")
        if creator:
            return creator, "creator", dev_labels
        doc_auths = sorted({c["author"] for c in pool_commits if c["author"]})
        if doc_auths:
            return " / ".join(doc_auths), "doc_author", dev_labels
        return "未指派", "none", dev_labels

    def cur_status_str(iid: int) -> str:
        lbls = [
            l.removeprefix("status:")
            for l in (issues_by_iid[iid].get("labels") or [])
            if l.startswith("status:")
        ]
        return " / ".join(lbls) if lbls else "无状态标签"

    def type_str(iid: int) -> str:
        lbls = [
            l.removeprefix("type:")
            for l in (issues_by_iid[iid].get("labels") or [])
            if l.startswith("type:")
        ]
        return lbls[0] if lbls else (issues_by_iid[iid].get("issue_type") or "issue")

    # Separate Cat 3 top-level into code vs docs-only
    cat3_code_iids: list[int] = []
    cat3_docs_iids: list[int] = []
    for iid in cat3_top_iids:
        c_list, a_list = issue_commits(iid, include_children=True)
        all_c = c_list or a_list
        has_code = any(c["repo"] not in docs_repos for c in all_c)
        if has_code:
            cat3_code_iids.append(iid)
        else:
            cat3_docs_iids.append(iid)

    # 9. Fetch MR & diff workload stats for Part 2 candidates
    part2_developing_iids = [
        iid
        for iid in cat3_code_iids
        if not is_bugfix(issues_by_iid[iid])
        and not owner_excluded(get_owner(iid)[0], exclude_owners)
    ]
    # Cat 2 Part 2: top-level non-bug, non-QA-checklist, non-PM, non-`Part of` sub-stories (rolled into parent!)
    # Plus post-release standalone tasks (whose parent is in Cat 1)
    part2_completed_top = [
        iid
        for iid in cat2_top_iids
        if not is_bugfix(issues_by_iid[iid])
        and not is_qa_checklist(issues_by_iid[iid])
        and not owner_excluded(get_owner(iid)[0], exclude_owners)
        and not (iid in part_of_map and part_of_map[iid] in cat2_events)
    ]
    part2_completed_post_release_tasks = [
        iid
        for iid, p_iid, _ in cat2_standalone_tasks
        if p_iid in cat1_events
        and not is_bugfix(issues_by_iid[iid])
        and not owner_excluded(get_owner(iid)[0], exclude_owners)
    ]
    part2_completed_iids = part2_completed_top + part2_completed_post_release_tasks

    part2_published_iids = [
        iid
        for iid in sorted(cat1_events.keys(), reverse=True)
        if issues_by_iid[iid].get("issue_type") == "issue"
        and not is_bugfix(issues_by_iid[iid])
        and not owner_excluded(get_owner(iid)[0], exclude_owners)
    ]

    part2_all_roots = sorted(
        set(part2_developing_iids + part2_completed_iids + part2_published_iids)
    )

    # Gather every IID (roots + children + Part-of stories + their children) to query related MRs
    expanded_children: dict[int, list[int]] = {}
    mr_query_iids: set[int] = set(part2_all_roots)
    for root in part2_all_roots:
        chs = list(get_children_iids(root))
        for st in stories_of_map.get(root, []):
            chs.append(st)
            chs.extend(get_children_iids(st))
        # Exclude post-release child task from published parent's workload if it's tracked separately in Part 2 completed
        if root in part2_published_iids:
            chs = [c for c in chs if c not in part2_completed_post_release_tasks]
        chs = sorted(set(chs))
        expanded_children[root] = chs
        mr_query_iids.update(chs)

    # Fetch missing child issues for SP checks + related_merge_requests concurrently
    missing_ch = sorted(x for x in mr_query_iids if x not in issues_by_iid)
    related_mrs: dict[int, list[dict[str, Any]]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        mr_futs = {
            pool.submit(
                glab_json,
                host,
                f"projects/{issue_project_id}/issues/{iid}/related_merge_requests",
            ): iid
            for iid in mr_query_iids
        }
        ch_futs = {
            pool.submit(
                glab_json, host, f"projects/{issue_project_id}/issues/{iid}"
            ): iid
            for iid in missing_ch
        }
        for fut, iid in ch_futs.items():
            try:
                issues_by_iid[iid] = fut.result()
            except Exception:
                pass
        for fut, iid in mr_futs.items():
            try:
                related_mrs[iid] = fut.result()
            except Exception:
                related_mrs[iid] = []

    # Assign each MR cleanly: avoid crediting an MR to an issue if MR title/source_branch belongs exclusively to a DIFFERENT root
    mr_owner_roots: dict[tuple[int, int], set[int]] = defaultdict(set)
    unique_mrs: dict[tuple[int, int], dict[str, Any]] = {}
    root_mr_candidates: dict[int, set[tuple[int, int]]] = defaultdict(set)

    for root in part2_all_roots:
        scope_iids = {root} | set(expanded_children[root])
        for target in scope_iids:
            for mr in related_mrs.get(target, []):
                if mr.get("state") not in ("merged", "opened"):
                    continue
                mtitle = mr.get("title") or ""
                sbranch = mr.get("source_branch") or ""
                if (
                    RELEASE_MR_TITLE_RE.search(mtitle)
                    or "release/" in sbranch.lower()
                    or QA_CHECKLIST_TITLE_RE.search(mtitle)
                ):
                    continue
                k = (int(mr["project_id"]), int(mr["iid"]))
                unique_mrs[k] = mr
                root_mr_candidates[root].add(k)
                # Check if MR title or source_branch directly references this root's scope
                direct_refs = extract_refs(f"{mtitle} {sbranch}")
                if direct_refs & scope_iids:
                    mr_owner_roots[k].add(root)

    root_mrs: dict[int, list[tuple[int, int]]] = {}
    for root in part2_all_roots:
        kept: list[tuple[int, int]] = []
        for k in sorted(root_mr_candidates[root]):
            owners = mr_owner_roots.get(k)
            # Keep if this root directly owns the MR, OR no other root claims direct ownership
            if not owners or root in owners:
                kept.append(k)
        root_mrs[root] = kept

    # Fetch MR details for changes_count
    needed_mr_keys = sorted({k for ks in root_mrs.values() for k in ks})
    mr_details: dict[tuple[int, int], dict[str, Any]] = {}
    with concurrent.futures.ThreadPoolExecutor(max_workers=12) as pool:
        futs = {
            pool.submit(glab_json, host, f"projects/{pid}/merge_requests/{miid}"): (pid, miid)
            for pid, miid in needed_mr_keys
        }
        for fut, k in futs.items():
            try:
                mr_details[k] = fut.result()
            except Exception:
                mr_details[k] = {}

    # For any Part 2 root with 0 MRs but code commits, fetch commit stats (lines changed) as fallback
    zero_mr_roots = [r for r in part2_all_roots if not root_mrs.get(r)]
    commit_lines_by_root: dict[int, int] = {}
    if zero_mr_roots:
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            futs = {}
            for r in zero_mr_roots:
                c_list, a_list = issue_commits(r, include_children=True)
                code_cs = [c for c in (c_list or a_list) if c["repo"] not in docs_repos]
                for c in code_cs[:5]:
                    futs[
                        pool.submit(
                            glab_json,
                            host,
                            f"projects/{c['project_id']}/repository/commits/{c['sha']}",
                        )
                    ] = r
            for fut, r in futs.items():
                try:
                    cd = fut.result()
                    st = cd.get("stats") or {}
                    commit_lines_by_root[r] = commit_lines_by_root.get(r, 0) + int(
                        st.get("total") or 0
                    )
                except Exception:
                    pass

    def build_workload(root: int) -> dict[str, Any]:
        iss = issues_by_iid[root]
        sp = parse_sp(iss.get("labels") or [])
        stories = sorted(stories_of_map.get(root, []))
        story_sp_sum = (
            sum(parse_sp(issues_by_iid[s].get("labels") or []) or 0.0 for s in stories)
            if stories
            else 0.0
        )
        effective_sp = sp if sp is not None else (story_sp_sum if story_sp_sum > 0 else None)

        # Count leaf tasks (children of root, or children of rolled-up stories)
        if stories:
            leaf_tasks = sorted({c for s in stories for c in get_children_iids(s)})
        else:
            leaf_tasks = expanded_children.get(root, [])

        mr_keys = root_mrs.get(root, [])
        total_files = 0
        for k in mr_keys:
            cc = (mr_details.get(k) or {}).get("changes_count")
            if cc:
                try:
                    total_files += int(str(cc).replace("+", ""))
                except ValueError:
                    pass

        c_list, a_list = issue_commits(root, include_children=True)
        code_c_cnt = len([c for c in (c_list or a_list) if c["repo"] not in docs_repos])
        fallback_lines = commit_lines_by_root.get(root, 0)

        # Estimate comparable workload score for descending sort:
        # 1 SP ~= 1.0 unit; when SP absent, estimate from child count / MR files / fallback lines
        if effective_sp is not None:
            est_sp = effective_sp
        elif len(leaf_tasks) >= 5:
            est_sp = min(3.5, 1.0 + len(leaf_tasks) * 0.32)
        elif len(leaf_tasks) >= 2:
            est_sp = 1.0 + len(leaf_tasks) * 0.35
        elif total_files >= 100:
            est_sp = 1.4 + min(0.5, (total_files - 100) / 400.0)
        elif total_files >= 40:
            est_sp = 0.85 + (total_files - 40) / 150.0
        elif total_files >= 15:
            est_sp = 0.45 + (total_files - 15) / 80.0
        elif total_files > 0:
            est_sp = 0.15 + total_files / 50.0
        elif fallback_lines > 0:
            est_sp = min(0.6, 0.15 + fallback_lines / 2000.0)
        else:
            est_sp = 0.1

        return {
            "sp": sp,
            "rolled_up_stories": stories,
            "rolled_up_story_sp": story_sp_sum if stories else None,
            "effective_sp": effective_sp,
            "children_count": len(leaf_tasks),
            "mr_count": len(mr_keys),
            "changed_files": total_files,
            "in_range_code_commits": code_c_cnt,
            "fallback_diff_lines": fallback_lines if not mr_keys else None,
            "sort_score": round(est_sp, 3),
        }

    def format_owner_display(iid: int) -> tuple[str, str]:
        owner, src, devs = get_owner(iid)
        # Append dev:* co-owner if different from primary owner
        parts = [p.strip() for p in owner.split("/") if p.strip()]
        for d in devs:
            if d not in parts:
                parts.append(d)
        return " / ".join(parts), src

    def serialize_base(iid: int, include_children_commits: bool = False) -> dict[str, Any]:
        iss = issues_by_iid[iid]
        owner, src, devs = get_owner(iid)
        c_list, a_list = issue_commits(iid, include_children=include_children_commits)
        all_c = c_list or a_list
        repos = sorted({c["repo"] for c in all_c})
        latest_c = max((c["committed_at"] for c in c_list if c["committed_at"]), default=None)
        latest_a = max((c["authored_at"] for c in a_list if c["authored_at"]), default=None)
        return {
            "iid": iid,
            "issue_type": iss.get("issue_type"),
            "type_label": type_str(iid),
            "is_bugfix": is_bugfix(iss),
            "title": iss["title"],
            "state": iss.get("state"),
            "current_status": cur_status_str(iid),
            "sp": parse_sp(iss.get("labels") or []),
            "owner": owner,
            "owner_source": src,
            "dev_labels": devs,
            "owner_with_dev": format_owner_display(iid)[0],
            "parent_iid": get_parent_iid(iid),
            "children_iids": get_children_iids(iid),
            "web_url": iss.get("web_url"),
            "in_range_commits_committed": len(c_list),
            "in_range_commits_authored": len(a_list),
            "authored_only_in_range": bool(a_list and not c_list),
            "repos": repos,
            "latest_committed_at": latest_c,
            "latest_authored_at": latest_a,
        }

    # Assemble Part 1 payload
    part1_published = []
    for iid in sorted(cat1_events.keys(), reverse=True):
        item = serialize_base(iid)
        item["published_events"] = cat1_events[iid]
        part1_published.append(item)

    part1_completed_top = []
    for iid in cat2_top_iids:
        item = serialize_base(iid)
        item["completed_events"] = cat2_events[iid]
        item["completed_children_iids"] = sorted(cat2_children_of_cat2.get(iid, []))
        if iid in cat2_reverted_info:
            item["reverted_warning"] = cat2_reverted_info[iid]
        part1_completed_top.append(item)

    part1_completed_standalone_tasks = []
    for iid, p_iid, note in cat2_standalone_tasks:
        item = serialize_base(iid)
        item["completed_events"] = cat2_events[iid]
        item["standalone_note"] = note
        part1_completed_standalone_tasks.append(item)

    part1_in_progress_code = []
    for iid in cat3_code_iids:
        item = serialize_base(iid, include_children_commits=True)
        item["active_children_iids"] = sorted(cat3_child_tasks_under_cat3.get(iid, []))
        item["promoted_from_children"] = iid in cat3_promoted_parents
        if iid in post_range_done_events:
            item["post_range_done_events"] = post_range_done_events[iid]
        part1_in_progress_code.append(item)

    part1_in_progress_docs = []
    for iid in cat3_docs_iids:
        item = serialize_base(iid, include_children_commits=True)
        part1_in_progress_docs.append(item)

    # Assemble Part 2 payload (pre-sorted by workload descending)
    def build_part2_entry(iid: int, group_kind: str) -> dict[str, Any]:
        base = serialize_base(iid, include_children_commits=True)
        wl = build_workload(iid)
        entry = {
            "iid": iid,
            "issue_type": base["issue_type"],
            "type_label": base["type_label"],
            "title": base["title"],
            "owner": base["owner_with_dev"],
            "owner_source": base["owner_source"],
            "current_status": base["current_status"],
            "state": base["state"],
            "web_url": base["web_url"],
            "workload": wl,
        }
        if group_kind == "published":
            entry["published_events"] = cat1_events[iid]
            # Include any child tasks that were independently tagged published in Cat 1 (e.g. #11139 under #10803)
            pub_children = [
                c for c in get_children_iids(iid) if c in cat1_events
            ]
            if pub_children:
                entry["published_child_iids"] = pub_children
        elif group_kind == "completed":
            entry["completed_events"] = cat2_events[iid]
            if iid in cat2_reverted_info:
                entry["reverted_warning"] = cat2_reverted_info[iid]
            if iid in part2_completed_post_release_tasks:
                entry["post_release_child_of"] = get_parent_iid(iid)
        elif group_kind == "developing":
            entry["active_children_iids"] = sorted(cat3_child_tasks_under_cat3.get(iid, []))
            entry["completed_children_iids"] = sorted(
                c for c in get_children_iids(iid) if c in cat2_events
            )
            entry["authored_only_in_range"] = base["authored_only_in_range"]
            if iid in post_range_done_events:
                entry["post_range_done_events"] = post_range_done_events[iid]
        return entry

    def sort_part2(items: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return sorted(
            items,
            key=lambda x: (
                x["workload"]["sort_score"],
                x["workload"]["children_count"],
                x["workload"]["changed_files"],
                x["workload"]["mr_count"],
                x["workload"]["in_range_code_commits"],
                -x["iid"],
            ),
            reverse=True,
        )

    part2_developing = sort_part2(
        [build_part2_entry(iid, "developing") for iid in part2_developing_iids]
    )
    part2_completed = sort_part2(
        [build_part2_entry(iid, "completed") for iid in part2_completed_iids]
    )
    part2_published = sort_part2(
        [build_part2_entry(iid, "published") for iid in part2_published_iids]
    )

    # Record exactly what Part 2 filtered out for transparent summary
    part2_excluded_bugfixes = sorted(
        {
            iid
            for iid in (
                list(cat1_events.keys())
                + cat2_top_iids
                + [x[0] for x in cat2_standalone_tasks]
                + cat3_code_iids
            )
            if is_bugfix(issues_by_iid[iid])
        },
        reverse=True,
    )
    part2_excluded_qa = sorted(
        {iid for iid in cat2_top_iids if is_qa_checklist(issues_by_iid[iid])},
        reverse=True,
    )
    part2_excluded_docs_or_pm = sorted(
        {
            iid
            for iid in (cat3_docs_iids + cat3_code_iids + cat2_top_iids + list(cat1_events.keys()))
            if iid in cat3_docs_iids or owner_excluded(get_owner(iid)[0], exclude_owners)
        },
        reverse=True,
    )

    return {
        "status": "ok" if not warnings else "partial",
        "meta": {
            "host": host,
            "issue_project": issue_project_path,
            "issue_project_id": issue_project_id,
            "code_group": code_group_path,
            "date_range": {
                "start": start_dt.date().isoformat(),
                "end": end_dt.date().isoformat(),
                "start_iso": fmt_iso(start_dt),
                "end_iso": fmt_iso(end_dt),
            },
            "active_repos": active_repo_names,
            "docs_repos": sorted(docs_repos),
            "exclude_owners_part2": list(exclude_owners),
            "candidate_issues_scanned": len(issues_by_iid),
            "in_range_non_merge_commits": total_non_merge_commits,
        },
        "warnings": warnings,
        "part1": {
            "published": part1_published,
            "completed_top": part1_completed_top,
            "completed_standalone_tasks": part1_completed_standalone_tasks,
            "completed_excluded_released_with_parent": cat2_released_with_parent,
            "in_progress_code": part1_in_progress_code,
            "in_progress_docs": part1_in_progress_docs,
            "in_progress_children_under_cat12": cat3_child_tasks_attached_to_cat12,
            "excluded_noise": excluded_noise,
        },
        "part2": {
            "developing": part2_developing,
            "completed": part2_completed,
            "published": part2_published,
            "merged_stories": {
                str(parent): sorted(stories)
                for parent, stories in sorted(stories_of_map.items())
                if parent in part2_all_roots
            },
            "excluded_summary": {
                "bugfixes": part2_excluded_bugfixes,
                "qa_checklists": part2_excluded_qa,
                "docs_only_or_excluded_owners": part2_excluded_docs_or_pm,
            },
        },
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect team GitLab report data for cc-report-team.")
    parser.add_argument("--start", required=True, help="Start date (YYYY-MM-DD or ISO-8601)")
    parser.add_argument("--end", required=True, help="End date (YYYY-MM-DD or ISO-8601)")
    parser.add_argument("--out", required=True, help="Output JSON file path")
    parser.add_argument("--host", default=DEFAULT_HOST, help=f"GitLab hostname (default: {DEFAULT_HOST})")
    parser.add_argument(
        "--issue-project",
        default=DEFAULT_ISSUE_PROJECT,
        help=f"GitLab issue project path (default: {DEFAULT_ISSUE_PROJECT})",
    )
    parser.add_argument(
        "--code-group",
        default=DEFAULT_CODE_GROUP,
        help=f"GitLab code repo group path (default: {DEFAULT_CODE_GROUP})",
    )
    parser.add_argument(
        "--docs-repos",
        default=",".join(DEFAULT_DOCS_REPOS),
        help="Comma-separated repo names treated as product-docs repos",
    )
    parser.add_argument(
        "--exclude-owners",
        default=",".join(DEFAULT_EXCLUDE_OWNERS),
        help="Comma-separated owner names excluded from Part 2",
    )
    args = parser.parse_args()

    start_dt = parse_bound(args.start, is_end=False)
    end_dt = parse_bound(args.end, is_end=True)
    if start_dt > end_dt:
        raise SystemExit(f"Error: --start ({args.start}) is after --end ({args.end})")

    docs_repos = {x.strip() for x in args.docs_repos.split(",") if x.strip()}
    exclude_owners = tuple(x.strip() for x in args.exclude_owners.split(",") if x.strip())

    data = collect_team_report(
        host=args.host,
        issue_project_path=args.issue_project,
        code_group_path=args.code_group,
        start_dt=start_dt,
        end_dt=end_dt,
        docs_repos=docs_repos,
        exclude_owners=exclude_owners,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    # Compact status summary to stdout
    p1 = data.get("part1") or {}
    p2 = data.get("part2") or {}
    summary = {
        "status": data.get("status"),
        "out": str(out_path),
        "warnings": len(data.get("warnings") or []),
        "part1_counts": {
            "published": len(p1.get("published") or []),
            "completed_top": len(p1.get("completed_top") or []),
            "completed_standalone_tasks": len(p1.get("completed_standalone_tasks") or []),
            "in_progress_code": len(p1.get("in_progress_code") or []),
            "in_progress_docs": len(p1.get("in_progress_docs") or []),
            "excluded_noise": len(p1.get("excluded_noise") or []),
        },
        "part2_counts": {
            "developing": len(p2.get("developing") or []),
            "completed": len(p2.get("completed") or []),
            "published": len(p2.get("published") or []),
        },
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
