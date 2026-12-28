"""Draws the profile's GitHub stats and top-languages cards as SVGs in assets/stats/.

Runs daily from .github/workflows/stats.yml, because the public github-readme-stats
service these cards came from stopped serving (2026-12). Only the GitHub REST API is
used; with the workflow's GITHUB_TOKEN it sees public repositories and contributions.
Set a STATS_TOKEN secret (a personal token) to count private ones too.
"""
import html
import json
import os
import sys
import urllib.request

USER = os.environ.get("STATS_USER", "Kanze89")
TOKEN = os.environ.get("GITHUB_TOKEN", "")
OUT = os.path.join(os.path.dirname(__file__), "..", "..", "assets", "stats")

# tokyonight, as the old cards were
BG, TITLE, TEXT, ICON, RING = "#1a1b27", "#70a5fd", "#38bdae", "#bf91f3", "#bf91f3"
FONT = "'Segoe UI', Ubuntu, 'Helvetica Neue', Sans-Serif"
LANG_COLORS = {
    "Python": "#3572A5", "JavaScript": "#f1e05a", "TypeScript": "#3178c6", "HTML": "#e34c26",
    "CSS": "#663399", "Shell": "#89e051", "C#": "#178600", "C++": "#f34b7d", "C": "#555555",
    "GLSL": "#5686a5", "PowerShell": "#012456", "Jupyter Notebook": "#DA5B0B", "Vue": "#41b883",
    "SCSS": "#c6538c", "Java": "#b07219", "Go": "#00ADD8", "Rust": "#dea584", "Batchfile": "#C1F12E",
    "Dockerfile": "#384d54", "Arduino": "#bd79d1", "Processing": "#0096D8", "PHP": "#4F5D95",
}


def get(path, accept="application/vnd.github+json"):
    req = urllib.request.Request("https://api.github.com" + path, headers={
        "Accept": accept, "User-Agent": "profile-stats-cards", "X-GitHub-Api-Version": "2022-11-28",
        **({"Authorization": "Bearer " + TOKEN} if TOKEN else {})})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def repos():
    out, page = [], 1
    path = "/user/repos?affiliation=owner&visibility=all" if os.environ.get("STATS_PRIVATE") == "1" else f"/users/{USER}/repos?type=owner"
    while True:
        batch = get(f"{path}&per_page=100&page={page}")
        out += batch
        if len(batch) < 100:
            return out
        page += 1


def count(q):
    return get(f"/search/issues?q={q}&per_page=1")["total_count"]


def fmt(n):
    return f"{n / 1000:.1f}k" if n >= 1000 else str(n)


def stats_card(s):
    rows = [("Total stars", s["stars"]), ("Total commits", s["commits"]), ("Total PRs", s["prs"]),
            ("Total issues", s["issues"]), ("Repositories", s["repos"])]
    body = "".join(
        f'<g transform="translate(25,{74 + i * 25})"><circle cx="6" cy="-4" r="4" fill="{ICON}"/>'
        f'<text x="20" y="0" fill="{TEXT}" font-size="14" font-weight="600" font-family="{FONT}">{label}:</text>'
        f'<text x="170" y="0" fill="{TEXT}" font-size="14" font-weight="700" font-family="{FONT}">{fmt(v)}</text></g>'
        for i, (label, v) in enumerate(rows))
    total = s["commits"] + s["prs"] + s["issues"]
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="467" height="195" viewBox="0 0 467 195" role="img" aria-label="GitHub stats">
<title>{USER}'s GitHub stats</title>
<rect x="0.5" y="0.5" rx="4.5" width="466" height="194" fill="{BG}"/>
<text x="25" y="38" fill="{TITLE}" font-size="18" font-weight="600" font-family="{FONT}">{html.escape(USER)}'s GitHub stats</text>
{body}
<g transform="translate(390,108)">
<circle r="42" fill="none" stroke="{RING}" stroke-width="6"/>
<text y="2" text-anchor="middle" fill="{TITLE}" font-size="22" font-weight="800" font-family="{FONT}">{fmt(total)}</text>
<text y="22" text-anchor="middle" fill="{TEXT}" font-size="11" font-family="{FONT}">contributions</text>
</g>
</svg>
'''


def langs_card(langs):
    top = sorted(langs.items(), key=lambda kv: -kv[1])[:8]
    total = sum(v for _, v in top) or 1
    x, bar = 25.0, ""
    for name, v in top:
        w = 250 * v / total
        bar += f'<rect x="{x:.2f}" y="0" width="{w:.2f}" height="8" fill="{LANG_COLORS.get(name, "#858585")}"/>'
        x += w
    rows = (len(top) + 1) // 2
    legend = "".join(
        f'<g transform="translate({25 + (i % 2) * 130},{82 + (i // 2) * 24})"><circle cx="5" cy="-4" r="5" fill="{LANG_COLORS.get(n, "#858585")}"/>'
        f'<text x="15" y="0" fill="{TEXT}" font-size="11" font-family="{FONT}">{html.escape(n)} {100 * v / total:.1f}%</text></g>'
        for i, (n, v) in enumerate(top))
    h = 90 + rows * 24
    return f'''<svg xmlns="http://www.w3.org/2000/svg" width="300" height="{h}" viewBox="0 0 300 {h}" role="img" aria-label="Most used languages">
<title>Most used languages</title>
<rect x="0.5" y="0.5" rx="4.5" width="299" height="{h - 1}" fill="{BG}"/>
<text x="25" y="38" fill="{TITLE}" font-size="18" font-weight="600" font-family="{FONT}">Most used languages</text>
<clipPath id="r"><rect x="25" y="0" width="250" height="8" rx="5"/></clipPath>
<g transform="translate(0,55)" clip-path="url(#r)">{bar}</g>
{legend}
</svg>
'''


def main():
    rs = [r for r in repos() if not r.get("fork")]
    langs = {}
    for r in rs:
        for name, size in get(f"/repos/{r['owner']['login']}/{r['name']}/languages").items():
            langs[name] = langs.get(name, 0) + size
    s = {
        "stars": sum(r["stargazers_count"] for r in rs),
        "repos": len(rs),
        "commits": get(f"/search/commits?q=author:{USER}&per_page=1")["total_count"],
        "prs": count(f"author:{USER}+type:pr"),
        "issues": count(f"author:{USER}+type:issue"),
    }
    os.makedirs(OUT, exist_ok=True)
    for name, svg in (("stats.svg", stats_card(s)), ("top-langs.svg", langs_card(langs))):
        with open(os.path.join(OUT, name), "w", encoding="utf-8", newline="\n") as f:
            f.write(svg)
    print(json.dumps(s), "languages:", len(langs), file=sys.stderr)


if __name__ == "__main__":
    main()
