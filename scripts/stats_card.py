#!/usr/bin/env python3
"""Generate a self-hosted GitHub stats card (SVG) with no third-party service.

Usage:  GITHUB_TOKEN=... python3 scripts/stats_card.py <username> <output.svg>
Only the Python standard library is used.
"""
import datetime as dt
import html
import json
import os
import sys
import urllib.request

API = "https://api.github.com/graphql"

# ---------------------------------------------------------------- theme
THEME = {
    "bg": "#1f1f2e",
    "border": "#3b3b52",
    "title": "#c9a4f5",
    "text": "#d9dbf1",
    "muted": "#a9adc9",
    "icon": "#8fb0f2",
    "ring": "#ec8fa8",
    "ring_track": "#34344a",
    "grade": "#8fb0f2",
}

ICONS = {  # GitHub Octicons (MIT), 16x16
    "star": "M8 .25a.75.75 0 0 1 .673.418l1.882 3.815 4.21.612a.75.75 0 0 1 .416 1.279l-3.046 2.97.719 4.192a.751.751 0 0 1-1.088.791L8 12.347l-3.766 1.98a.75.75 0 0 1-1.088-.79l.72-4.194L.818 6.374a.75.75 0 0 1 .416-1.28l4.21-.611L7.327.668A.75.75 0 0 1 8 .25Z",
    "commit": "M11.93 8.5a4.002 4.002 0 0 1-7.86 0H.75a.75.75 0 0 1 0-1.5h3.32a4.002 4.002 0 0 1 7.86 0h3.32a.75.75 0 0 1 0 1.5Zm-1.43-.75a2.5 2.5 0 1 0-5 0 2.5 2.5 0 0 0 5 0Z",
    "pr": "M1.5 3.25a2.25 2.25 0 1 1 3 2.122v5.256a2.251 2.251 0 1 1-1.5 0V5.372A2.25 2.25 0 0 1 1.5 3.25Zm5.677-.177L9.573.677A.25.25 0 0 1 10 .854V2.5h1A2.5 2.5 0 0 1 13.5 5v5.628a2.251 2.251 0 1 1-1.5 0V5a1 1 0 0 0-1-1h-1v1.646a.25.25 0 0 1-.427.177L7.177 3.427a.25.25 0 0 1 0-.354ZM3.75 2.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm0 9.5a.75.75 0 1 0 0 1.5.75.75 0 0 0 0-1.5Zm8.25.75a.75.75 0 1 0 1.5 0 .75.75 0 0 0-1.5 0Z",
    "issue": "M8 0a8 8 0 1 1 0 16A8 8 0 0 1 8 0ZM1.5 8a6.5 6.5 0 1 0 13 0 6.5 6.5 0 0 0-13 0Zm7.25-3.25v3.5a.75.75 0 0 1-1.5 0v-3.5a.75.75 0 0 1 1.5 0ZM9 11a1 1 0 1 1-2 0 1 1 0 0 1 2 0Z",
    "fork": "M5 5.372v.878c0 .414.336.75.75.75h4.5a.75.75 0 0 0 .75-.75v-.878a2.25 2.25 0 1 1 1.5 0v.878a2.25 2.25 0 0 1-2.25 2.25h-1.5v2.128a2.251 2.251 0 1 1-1.5 0V8.5h-1.5A2.25 2.25 0 0 1 3.5 6.25v-.878a2.25 2.25 0 1 1 1.5 0ZM5 3.25a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Zm6.75.75a.75.75 0 1 0 0-1.5.75.75 0 0 0 0 1.5Zm-3 8.75a.75.75 0 1 0-1.5 0 .75.75 0 0 0 1.5 0Z",
    "calendar": "M4.75 0a.75.75 0 0 1 .75.75V2h5V.75a.75.75 0 0 1 1.5 0V2h1.25c.966 0 1.75.784 1.75 1.75v10.5A1.75 1.75 0 0 1 13.25 16H2.75A1.75 1.75 0 0 1 1 14.25V3.75C1 2.784 1.784 2 2.75 2H4V.75A.75.75 0 0 1 4.75 0ZM2.5 7.5v6.75c0 .138.112.25.25.25h10.5a.25.25 0 0 0 .25-.25V7.5Zm10.75-4H2.75a.25.25 0 0 0-.25.25V6h11V3.75a.25.25 0 0 0-.25-.25Z",
    "flame": "M9.533.753V.752c.217 2.385 1.463 3.626 2.653 4.81C13.37 6.74 14.498 7.863 14.498 10c0 3.5-3 6-6.5 6S1.5 13.512 1.5 10c0-1.298.536-2.56 1.425-3.286.376-.308.862 0 1.035.454C4.46 8.487 5.441 9.15 6.497 9.15c.274 0 .499-.218.49-.492-.032-1.034-.191-2.036-.483-2.99C5.958 3.894 6.637 1.858 8.53.276c.395-.33.942-.02 1.003.477Z",
}


# ---------------------------------------------------------------- data
def gql(token, query, variables):
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "User-Agent": "stats-card"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        raise SystemExit(f"GraphQL error: {body['errors']}")
    return body["data"]


def fetch(token, login):
    base = gql(token, """
    query($login: String!) {
      user(login: $login) {
        name login createdAt
        followers { totalCount }
        pullRequests { totalCount }
        issues { totalCount }
        repositoriesContributedTo(includeUserRepositories: false,
          contributionTypes: [COMMIT, PULL_REQUEST, ISSUE, REPOSITORY]) { totalCount }
      }
    }""", {"login": login})["user"]

    # Stars and top repo, paging through owned non-fork repositories.
    stars, top, cursor = 0, None, None
    while True:
        page = gql(token, """
        query($login: String!, $after: String) {
          user(login: $login) {
            repositories(first: 100, after: $after, ownerAffiliations: OWNER, isFork: false) {
              nodes { nameWithOwner stargazerCount }
              pageInfo { hasNextPage endCursor }
            }
          }
        }""", {"login": login, "after": cursor})["user"]["repositories"]
        for repo in page["nodes"]:
            stars += repo["stargazerCount"]
            if top is None or repo["stargazerCount"] > top["stargazerCount"]:
                top = repo
        if not page["pageInfo"]["hasNextPage"]:
            break
        cursor = page["pageInfo"]["endCursor"]

    # Commits and reviews: contributionsCollection is capped at one year per call.
    created = dt.datetime.fromisoformat(base["createdAt"].replace("Z", "+00:00"))
    now = dt.datetime.now(dt.timezone.utc)
    commits = reviews = 0
    start = created
    while start < now:
        end = min(start + dt.timedelta(days=365), now)
        cc = gql(token, """
        query($login: String!, $from: DateTime!, $to: DateTime!) {
          user(login: $login) {
            contributionsCollection(from: $from, to: $to) {
              totalCommitContributions
              totalPullRequestReviewContributions
              restrictedContributionsCount
            }
          }
        }""", {"login": login, "from": start.isoformat(), "to": end.isoformat()})
        c = cc["user"]["contributionsCollection"]
        commits += c["totalCommitContributions"]
        if os.environ.get("INCLUDE_PRIVATE") == "1":
            commits += c["restrictedContributionsCount"]
        reviews += c["totalPullRequestReviewContributions"]
        start = end

    years = (now - created).days // 365
    return {
        "name": base["name"] or base["login"],
        "stars": stars,
        "top": top,
        "commits": commits,
        "prs": base["pullRequests"]["totalCount"],
        "issues": base["issues"]["totalCount"],
        "contributed": base["repositoriesContributedTo"]["totalCount"],
        "reviews": reviews,
        "followers": base["followers"]["totalCount"],
        "years": years,
    }


# ---------------------------------------------------------------- grade
def grade(s):
    """Rank formula from github-readme-stats: lower percentile is better."""
    exp_cdf = lambda x: 1 - 2 ** -x
    log_cdf = lambda x: x / (1 + x)
    parts = [  # (weight, score)
        (2, exp_cdf(s["commits"] / 250)),
        (3, exp_cdf(s["prs"] / 50)),
        (1, exp_cdf(s["issues"] / 25)),
        (1, exp_cdf(s["reviews"] / 2)),
        (4, log_cdf(s["stars"] / 50)),
        (1, log_cdf(s["followers"] / 10)),
    ]
    total = sum(w for w, _ in parts)
    percentile = (1 - sum(w * v for w, v in parts) / total) * 100
    for limit, level in zip([1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5, 100],
                            ["S", "A+", "A", "A-", "B+", "B", "B-", "C+", "C"]):
        if percentile <= limit:
            return level, percentile
    return "C", percentile


# ---------------------------------------------------------------- render
def icon(name, x, y, color):
    return (f'<svg x="{x}" y="{y}" width="16" height="16" viewBox="0 0 16 16">'
            f'<path fill="{color}" d="{ICONS[name]}"/></svg>')


def render(s):
    t = THEME
    esc = lambda v: html.escape(str(v))
    level, percentile = grade(s)

    rows = [
        ("star", "Total Stars", s["stars"]),
        ("commit", "Total Commits", s["commits"]),
        ("pr", "Total PRs", s["prs"]),
        ("issue", "Total Issues", s["issues"]),
        ("fork", "Contributed To", s["contributed"]),
        ("calendar", "Account Age", f'{s["years"]} yrs'),
    ]

    top = s["top"]
    top_line = ""
    y0 = 98
    if top:
        name = top["nameWithOwner"]
        if len(name) > 26:
            name = name[:25] + "…"
        top_line = (
            f'<g class="fade" style="animation-delay:150ms">'
            f'{icon("flame", 30, 55, t["muted"])}'
            f'<text x="54" y="68" class="sub">Top repo: {esc(name)} ({top["stargazerCount"]}★)</text></g>'
        )
    else:
        y0 = 62

    body = []
    for i, (ic, label, value) in enumerate(rows):
        y = y0 + i * 30
        body.append(
            f'<g class="fade" style="animation-delay:{300 + i * 120}ms">'
            f'{icon(ic, 30, y - 13, t["icon"])}'
            f'<text x="58" y="{y}" class="label">{label}</text>'
            f'<text x="300" y="{y}" class="value" text-anchor="end">{esc(value)}</text></g>'
        )

    height = y0 + len(rows) * 30 + 8
    r, cx, cy = 52, 400, (y0 - 20 + height) / 2 + 4
    circ = 2 * 3.141592653589793 * r
    progress = max(0.0, min(100.0, 100 - percentile))
    offset = circ * (1 - progress / 100)

    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="495" height="{height}" viewBox="0 0 495 {height}" role="img" aria-label="{esc(s["name"])}'s GitHub Stats">
<title>{esc(s["name"])}'s GitHub Stats</title>
<style>
  text {{ font-family: -apple-system, 'Segoe UI', Ubuntu, 'Helvetica Neue', sans-serif; }}
  .title {{ font-size: 20px; font-weight: 700; fill: {t["title"]}; }}
  .sub {{ font-size: 13px; fill: {t["muted"]}; }}
  .label {{ font-size: 15px; fill: {t["text"]}; }}
  .value {{ font-size: 15px; font-weight: 700; fill: {t["text"]}; }}
  .grade {{ font-size: 34px; font-weight: 800; fill: {t["grade"]}; }}
  .fade {{ opacity: 0; animation: fadeIn .5s ease-out forwards; }}
  .ring {{ stroke-dasharray: {circ:.2f}; stroke-dashoffset: {circ:.2f};
           animation: fill 1.2s ease-out .4s forwards; }}
  @keyframes fadeIn {{ to {{ opacity: 1; }} }}
  @keyframes fill {{ to {{ stroke-dashoffset: {offset:.2f}; }} }}
  @media (prefers-reduced-motion: reduce) {{
    .fade {{ animation: none; opacity: 1; }}
    .ring {{ animation: none; stroke-dashoffset: {offset:.2f}; }}
  }}
</style>
<rect x="0.5" y="0.5" width="494" height="{height - 1}" rx="10" fill="{t["bg"]}" stroke="{t["border"]}"/>
<text x="30" y="38" class="title">{esc(s["name"])}'s GitHub Stats</text>
{top_line}
{"".join(body)}
<circle cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["ring_track"]}" stroke-width="7"/>
<circle class="ring" cx="{cx}" cy="{cy}" r="{r}" fill="none" stroke="{t["ring"]}" stroke-width="7"
        stroke-linecap="round" transform="rotate(-90 {cx} {cy})"/>
<text x="{cx}" y="{cy}" class="grade fade" style="animation-delay:800ms" text-anchor="middle" dominant-baseline="central">{level}</text>
</svg>
'''


def main():
    if len(sys.argv) != 3:
        raise SystemExit("usage: stats_card.py <username> <output.svg>")
    token = os.environ.get("GITHUB_TOKEN")
    if not token:
        raise SystemExit("GITHUB_TOKEN is not set")
    login, out = sys.argv[1], sys.argv[2]
    stats = fetch(token, login)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(stats))
    print(json.dumps({k: v for k, v in stats.items() if k != "top"}, indent=2))


if __name__ == "__main__":
    main()
