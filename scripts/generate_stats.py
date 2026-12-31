#!/usr/bin/env python3
"""Generate dark-themed GitHub Stats and Top Languages SVGs matching profile assets."""

from __future__ import annotations

import html
import json
import os
import sys
import urllib.request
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


def render_stats_svg(user: dict) -> str:
    repos = user["repositories"]["nodes"]
    total_repos = user["repositories"]["totalCount"]
    total_stars = sum(r.get("stargazerCount", 0) for r in repos)
    contrib = user["contributionsCollection"]
    total_contributions = contrib["contributionCalendar"]["totalContributions"]
    total_commits = contrib["totalCommitContributions"] + contrib.get("restrictedContributionsCount", 0)
    total_prs = user["pullRequests"]["totalCount"]
    followers = user["followers"]["totalCount"]

    rows = [
        ("Total Contributions", f"{total_contributions:,}", "#38BDF8"),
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


def main() -> int:
    user = fetch_stats()
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "github-stats.svg").write_text(render_stats_svg(user), encoding="utf-8")
    (OUT_DIR / "top-langs.svg").write_text(render_top_langs_svg(user), encoding="utf-8")
    print(f"Generated github-stats.svg and top-langs.svg for {USERNAME}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
