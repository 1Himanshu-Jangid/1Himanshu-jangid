#!/usr/bin/env python3
"""Generate dark-themed GitHub Stats and Top Languages SVGs matching profile assets."""

from __future__ import annotations

import html
import json
import os
import sys
import urllib.request
from datetime import date
from pathlib import Path

USERNAME = os.environ.get("GITHUB_ACTOR") or os.environ.get("GH_USER") or "1Himanshu-Jangid"
TOKEN = os.environ.get("STATS_TOKEN") or os.environ.get("GITHUB_TOKEN")
OUT_DIR = Path(__file__).resolve().parent.parent / "assets"

GRAPHQL_QUERY = """
query($login: String!) {
  user(login: $login) {
    name
    login
    followers { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, isFork: false, orderBy: {field: PUSHED_AT, direction: DESC}) {
      totalCount
      nodes {
        name
        isPrivate
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges {
            size
            node {
              name
              color
            }
          }
        }
      }
    }
    pullRequests(first: 1) { totalCount }
    issues(first: 1) { totalCount }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      restrictedContributionsCount
      contributionCalendar {
        totalContributions
        weeks {
          contributionDays {
            date
            contributionCount
          }
        }
      }
    }
  }
}
"""


def fetch_stats() -> dict:
    if not TOKEN:
        raise SystemExit("Error: GITHUB_TOKEN or STATS_TOKEN environment variable is required.")

    payload = json.dumps({"query": GRAPHQL_QUERY, "variables": {"login": USERNAME}}).encode("utf-8")
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=payload,
        headers={
            "Authorization": f"bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "profile-stats-generator",
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        data = json.loads(resp.read().decode("utf-8"))

    if "errors" in data:
        raise SystemExit(f"GraphQL error: {json.dumps(data['errors'], indent=2)}")
    return data["data"]["user"]


def rest_get_paginated(url: str) -> list:
    items: list = []
    page = 1
    while True:
        sep = "&" if "?" in url else "?"
        req = urllib.request.Request(
            f"{url}{sep}per_page=100&page={page}",
            headers={
                "Authorization": f"bearer {TOKEN}",
                "Accept": "application/vnd.github+json",
                "User-Agent": "profile-stats-generator",
            },
        )
        try:
            with urllib.request.urlopen(req, timeout=30) as resp:
                batch = json.loads(resp.read().decode("utf-8"))
        except Exception:
            break
        if not batch or not isinstance(batch, list):
            break
        items.extend(batch)
        if len(batch) < 100:
            break
        page += 1
    return items


def fetch_merged_days_and_commits(user: dict) -> tuple[dict[str, int], int]:
    """Merge contributionCalendar days with commit dates across all accessible repos."""
    by_day: dict[str, int] = {}
    for week in user["contributionsCollection"]["contributionCalendar"].get("weeks", []):
        for day in week.get("contributionDays", []):
            if day["contributionCount"] > 0:
                by_day[day["date"]] = int(day["contributionCount"])

    commit_by_day: dict[str, int] = {}
    total_commits = 0
    for repo in user["repositories"]["nodes"]:
        repo_name = repo["name"]
        commits = rest_get_paginated(f"https://api.github.com/repos/{USERNAME}/{repo_name}/commits")
        for c in commits:
            commit_obj = c.get("commit") or {}
            author = commit_obj.get("author") or {}
            if author.get("name") == "github-actions[bot]":
                continue
            ds = (author.get("date") or "")[:10]
            if ds:
                commit_by_day[ds] = commit_by_day.get(ds, 0) + 1
                total_commits += 1

    all_dates = sorted(set(by_day) | set(commit_by_day))
    merged = {d: max(by_day.get(d, 0), commit_by_day.get(d, 0)) for d in all_dates}
    return merged, total_commits


def render_stats_svg(user: dict, merged_total: int, total_commits: int) -> str:
    repos = user["repositories"]["nodes"]
    total_repos = user["repositories"]["totalCount"]
    total_stars = sum(r.get("stargazerCount", 0) for r in repos)
    total_prs = user["pullRequests"]["totalCount"]
    followers = user["followers"]["totalCount"]

    rows = [
        ("Total Contributions", f"{merged_total:,}", "#38BDF8"),
        ("Commits (incl. private)", f"{total_commits:,}", "#4ADE80"),
        ("Repositories", f"{total_repos:,}", "#A5B4FC"),
        ("Stars Earned", f"{total_stars:,}", "#FBBF24"),
        ("Pull Requests", f"{total_prs:,}", "#F472B6"),
        ("Followers", f"{followers:,}", "#38BDF8"),
    ]

    row_svg = []
    start_y = 66
    step_y = 22
    for idx, (label, value, dot_color) in enumerate(rows):
        y = start_y + idx * step_y
        row_svg.append(
            f'  <circle cx="24" cy="{y - 4}" r="3.2" fill="{dot_color}" />'
            f'  <text x="36" y="{y}" fill="#C9D1D9" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" font-size="12.5" font-weight="500">{html.escape(label)}</text>'
            f'  <text x="386" y="{y}" text-anchor="end" fill="#F0F6FC" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="12.5" font-weight="700">{html.escape(value)}</text>'
        )

    return f"""<svg width="410" height="205" viewBox="0 0 410 205" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="0.75" y="0.75" width="408.5" height="203.5" rx="12" fill="#0D1117" stroke="#30363D" stroke-width="1.3"/>
  <text x="20" y="31" fill="#38BDF8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="15.5" font-weight="700">GitHub Stats</text>
  <rect x="308" y="15" width="82" height="21" rx="10.5" fill="#0EA5E9" fill-opacity="0.14" stroke="#38BDF8" stroke-opacity="0.4" stroke-width="1"/>
  <text x="349" y="29" text-anchor="middle" fill="#38BDF8" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="9.5" font-weight="700">AUTO-SYNC</text>
  <line x1="20" y1="44" x2="390" y2="44" stroke="#21262D" stroke-width="1"/>
{chr(10).join(row_svg)}
</svg>
"""


def render_top_langs_svg(user: dict) -> str:
    lang_totals: dict[str, dict] = {}
    for repo in user["repositories"]["nodes"]:
        for edge in repo["languages"]["edges"]:
            size = edge["size"]
            name = edge["node"]["name"]
            color = edge["node"].get("color") or "#8B949E"
            if name not in lang_totals:
                lang_totals[name] = {"size": 0, "color": color}
            lang_totals[name]["size"] += size

    sorted_langs = sorted(lang_totals.items(), key=lambda kv: kv[1]["size"], reverse=True)[:6]
    total_size = sum(v["size"] for _, v in sorted_langs) or 1

    # Proportional stacked progress bar
    bar_x = 20
    bar_y = 58
    bar_w = 370
    bar_h = 10
    cur_x = bar_x
    bar_segments = []
    for idx, (name, info) in enumerate(sorted_langs):
        seg_w = (info["size"] / total_size) * bar_w
        if idx == len(sorted_langs) - 1:
            seg_w = (bar_x + bar_w) - cur_x
        bar_segments.append(
            f'    <rect x="{cur_x:.2f}" y="{bar_y}" width="{max(seg_w, 0):.2f}" height="{bar_h}" fill="{info["color"]}" />'
        )
        cur_x += seg_w

    # 2-column legend
    legend_items = []
    col_x = [20, 212]
    row_start_y = 94
    row_step_y = 32
    for idx, (name, info) in enumerate(sorted_langs):
        col = idx % 2
        row = idx // 2
        x = col_x[col]
        y = row_start_y + row * row_step_y
        pct = (info["size"] / total_size) * 100
        legend_items.append(
            f'  <circle cx="{x + 5}" cy="{y - 4}" r="4.5" fill="{info["color"]}" />'
            f'  <text x="{x + 16}" y="{y}" fill="#C9D1D9" font-family="-apple-system, BlinkMacSystemFont, \'Segoe UI\', Helvetica, Arial, sans-serif" font-size="12.5" font-weight="600">{html.escape(name)}</text>'
            f'  <text x="{x + 174}" y="{y}" text-anchor="end" fill="#8B949E" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11.5">{pct:.1f}%</text>'
        )

    return f"""<svg width="410" height="205" viewBox="0 0 410 205" fill="none" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <clipPath id="lang-bar-clip">
      <rect x="{bar_x}" y="{bar_y}" width="{bar_w}" height="{bar_h}" rx="5" />
    </clipPath>
  </defs>
  <rect x="0.75" y="0.75" width="408.5" height="203.5" rx="12" fill="#0D1117" stroke="#30363D" stroke-width="1.3"/>
  <text x="20" y="31" fill="#38BDF8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="15.5" font-weight="700">Top Languages</text>
  <text x="390" y="30" text-anchor="end" fill="#6E7681" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="10">BY CODE SIZE</text>
  <line x1="20" y1="44" x2="390" y2="44" stroke="#21262D" stroke-width="1"/>
  <g clip-path="url(#lang-bar-clip)">
{chr(10).join(bar_segments)}
  </g>
{chr(10).join(legend_items)}
</svg>
"""


def fmt_short_date(iso_date: str) -> str:
    d = date.fromisoformat(iso_date)
    return d.strftime("%b ") + str(d.day)


def compute_streak(merged_days: dict[str, int]) -> dict:
    total = sum(merged_days.values())
    active_dates = sorted(d for d, c in merged_days.items() if c > 0)
    if not active_dates:
        today_iso = date.today().isoformat()
        return {
            "total": 0,
            "total_range": today_iso,
            "current": 0,
            "current_range": fmt_short_date(today_iso),
            "longest": 0,
            "longest_range": "—",
        }

    first_active = active_dates[0]
    last_active = active_dates[-1]

    # Longest streak across consecutive calendar dates
    longest = 0
    longest_start = ""
    longest_end = ""
    cur = 0
    cur_start = ""
    prev_date: date | None = None
    for ds in active_dates:
        dt = date.fromisoformat(ds)
        if prev_date is not None and (dt - prev_date).days == 1:
            cur += 1
        else:
            cur = 1
            cur_start = ds
        if cur > longest:
            longest = cur
            longest_start = cur_start
            longest_end = ds
        prev_date = dt

    # Current streak (walk back from latest active date if it is today or yesterday)
    today = date.today()
    last_dt = date.fromisoformat(last_active)
    current = 0
    current_start = ""
    current_end = ""
    if (today - last_dt).days <= 1:
        current = cur
        current_start = cur_start
        current_end = last_active

    return {
        "total": total,
        "total_range": f"{fmt_short_date(first_active)} - Present",
        "current": current,
        "current_range": (
            f"{fmt_short_date(current_start)} - {fmt_short_date(current_end)}"
            if current > 1
            else fmt_short_date(current_end if current == 1 else today.isoformat())
        ),
        "longest": longest,
        "longest_range": (
            f"{fmt_short_date(longest_start)} - {fmt_short_date(longest_end)}"
            if longest > 1
            else fmt_short_date(longest_start)
        ),
    }


def render_streak_svg(merged_days: dict[str, int]) -> str:
    s = compute_streak(merged_days)
    return f"""<svg width="495" height="195" viewBox="0 0 495 195" fill="none" xmlns="http://www.w3.org/2000/svg">
  <rect x="0.75" y="0.75" width="493.5" height="193.5" rx="12" fill="#0D1117" stroke="#30363D" stroke-width="1.3"/>
  <!-- Dividers -->
  <line x1="165" y1="30" x2="165" y2="165" stroke="#21262D" stroke-width="1.2"/>
  <line x1="330" y1="30" x2="330" y2="165" stroke="#21262D" stroke-width="1.2"/>

  <!-- Total Contributions -->
  <text x="82.5" y="84" text-anchor="middle" fill="#38BDF8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="30" font-weight="800">{s["total"]:,}</text>
  <text x="82.5" y="116" text-anchor="middle" fill="#C9D1D9" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="13.5" font-weight="600">Total Contributions</text>
  <text x="82.5" y="140" text-anchor="middle" fill="#8B949E" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11.5">{html.escape(s["total_range"])}</text>

  <!-- Current Streak Ring & Flame -->
  <circle cx="247.5" cy="70" r="39" fill="none" stroke="#38BDF8" stroke-width="4.5" stroke-dasharray="224 22" stroke-dashoffset="11" transform="rotate(-90 247.5 70)"/>
  <g transform="translate(237.5, 19)">
    <path d="M10 0C10 0 16.5 6.2 16.5 11.4C16.5 15.1 13.6 18 10 18C6.4 18 3.5 15.1 3.5 11.4C3.5 8.9 5.1 6.7 6.2 5.7C6.1 7.6 7.4 8.7 7.4 8.7C7.4 8.7 7.8 4.4 10 0Z" fill="#38BDF8" stroke="#0D1117" stroke-width="2" stroke-linejoin="round"/>
  </g>
  <text x="247.5" y="80" text-anchor="middle" fill="#F0F6FC" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="30" font-weight="800">{s["current"]:,}</text>
  <text x="247.5" y="132" text-anchor="middle" fill="#38BDF8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="13.5" font-weight="700">Current Streak</text>
  <text x="247.5" y="156" text-anchor="middle" fill="#8B949E" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11.5">{html.escape(s["current_range"])}</text>

  <!-- Longest Streak -->
  <text x="412.5" y="84" text-anchor="middle" fill="#38BDF8" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="30" font-weight="800">{s["longest"]:,}</text>
  <text x="412.5" y="116" text-anchor="middle" fill="#C9D1D9" font-family="-apple-system, BlinkMacSystemFont, 'Segoe UI', Helvetica, Arial, sans-serif" font-size="13.5" font-weight="600">Longest Streak</text>
  <text x="412.5" y="140" text-anchor="middle" fill="#8B949E" font-family="ui-monospace, SFMono-Regular, Menlo, Consolas, monospace" font-size="11.5">{html.escape(s["longest_range"])}</text>
</svg>
"""


def main() -> int:
    # In GitHub Actions without STATS_TOKEN, default GITHUB_TOKEN cannot read private repos.
    # Avoid overwriting accurate private+public SVGs with lower public-only counts.
    if os.environ.get("GITHUB_ACTIONS") == "true" and not os.environ.get("STATS_TOKEN"):
        if (OUT_DIR / "streak-stats.svg").exists() and (OUT_DIR / "github-stats.svg").exists():
            print("STATS_TOKEN secret not set; skipping overwrite so private repo stats are preserved.")
            return 0

    user = fetch_stats()
    merged_days, total_commits = fetch_merged_days_and_commits(user)
    merged_total = sum(merged_days.values())
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "github-stats.svg").write_text(
        render_stats_svg(user, merged_total, total_commits), encoding="utf-8"
    )
    (OUT_DIR / "top-langs.svg").write_text(render_top_langs_svg(user), encoding="utf-8")
    (OUT_DIR / "streak-stats.svg").write_text(render_streak_svg(merged_days), encoding="utf-8")
    print(f"Generated github-stats.svg, top-langs.svg, and streak-stats.svg for {USERNAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
