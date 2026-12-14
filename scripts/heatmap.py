"""Draw the contribution heatmap SVG for the profile README.

Reads every year of contributions since the account was created from the
GitHub GraphQL API and writes one SVG with a grid per year, newest on top,
in the profile's terminal style. Needs GITHUB_TOKEN and USER_LOGIN in env.
Usage: python heatmap.py OUT.svg
"""
import json
import os
import sys
import urllib.request
from datetime import date

API = "https://api.github.com/graphql"
YEAR_Q = """
query($login: String!, $from: DateTime!, $to: DateTime!) {
  user(login: $login) {
    createdAt
    contributionsCollection(from: $from, to: $to) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount weekday } }
      }
    }
  }
}
"""


def gql(token, query, variables):
    req = urllib.request.Request(
        API,
        data=json.dumps({"query": query, "variables": variables}).encode(),
        headers={"Authorization": f"bearer {token}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        raise SystemExit(f"GraphQL error: {data['errors']}")
    return data["data"]["user"]


def fetch_years(login, token):
    today = date.today()
    first = gql(token, YEAR_Q, {"login": login, "from": f"{today.year}-01-01T00:00:00Z",
                                "to": f"{today.year}-12-31T23:59:59Z"})
    start = int(first["createdAt"][:4])
    years = []
    for y in range(today.year, start - 1, -1):
        u = first if y == today.year else gql(token, YEAR_Q, {
            "login": login, "from": f"{y}-01-01T00:00:00Z", "to": f"{y}-12-31T23:59:59Z"})
        years.append((y, u["contributionsCollection"]["contributionCalendar"]))
    return years


def level(n, top):
    if n == 0:
        return 0
    if top <= 4:
        return min(n, 4)
    q = n / top
    return 1 if q <= .25 else 2 if q <= .5 else 3 if q <= .75 else 4


def longest_streak(days):
    best = cur = 0
    for d in days:
        cur = cur + 1 if d["contributionCount"] else 0
        best = max(best, cur)
    return best


def render(years):
    PAL = ["#161b22", "#4a1524", "#8a1f3a", "#c92a4c", "#ff5c7a"]
    cell, gap = 11, 3
    step = cell + gap
    left = 46
    head = 82
    block = 7 * step + 40  # one year: month labels + 7 rows + spacing
    all_days = [d for _, cal in years for w in cal["weeks"] for d in w["contributionDays"]]
    top = max((d["contributionCount"] for d in all_days), default=0)
    total = sum(cal["totalContributions"] for _, cal in years)
    active = sum(1 for d in all_days if d["contributionCount"])
    best = longest_streak(sorted(all_days, key=lambda d: d["date"]))
    W = left + 54 * step + 70
    H = head + len(years) * block + 40
    s = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" '
        'font-family="ui-monospace,SFMono-Regular,Menlo,Consolas,monospace">',
        "<style>@keyframes pop{from{opacity:0;transform:scale(.4)}to{opacity:1;transform:none}}"
        ".c{transform-box:fill-box;transform-origin:center;animation:pop .35s ease-out both}"
        "@media(prefers-reduced-motion:reduce){.c{animation:none}}</style>",
        f'<rect x=".5" y=".5" width="{W-1}" height="{H-1}" rx="14" fill="#0d1117" stroke="#30363d"/>',
        '<circle cx="24" cy="26" r="6" fill="#f85149"/><circle cx="44" cy="26" r="6" fill="#d29922"/>'
        '<circle cx="64" cy="26" r="6" fill="#3fb950"/>',
        f'<text x="{W-26}" y="31" text-anchor="end" font-size="12.5" fill="#6e7681">~ git log --all-years</text>',
        f'<text x="26" y="62" font-size="15" xml:space="preserve"><tspan fill="#ef3b5d" font-weight="700">{total}</tspan>'
        f'<tspan fill="#c9d1d9"> contributions</tspan><tspan fill="#6e7681">  ·  </tspan>'
        f'<tspan fill="#c9d1d9">{active} active days</tspan><tspan fill="#6e7681">  ·  </tspan>'
        f'<tspan fill="#c9d1d9">longest streak {best}</tspan></text>',
    ]
    for bi, (year, cal) in enumerate(years):
        y0 = head + bi * block + 24
        s.append(f'<text x="{left + 54*step + 8}" y="{y0 + 3*step + 9}" font-size="12" fill="#c9d1d9" font-weight="700">{year}</text>')
        s.append(f'<text x="{left + 54*step + 8}" y="{y0 + 3*step + 25}" font-size="10" fill="#6e7681">{cal["totalContributions"]}</text>')
        last = None
        for wi, w in enumerate(cal["weeks"]):
            m = date.fromisoformat(w["contributionDays"][-1]["date"]).strftime("%b")
            if m != last and wi < len(cal["weeks"]) - 2:
                s.append(f'<text x="{left + wi*step}" y="{y0-7}" font-size="10" fill="#6e7681">{m}</text>')
                last = m
        for i, lab in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
            s.append(f'<text x="{left-8}" y="{y0 + i*step + 9}" text-anchor="end" font-size="10" fill="#6e7681">{lab}</text>')
        for wi, w in enumerate(cal["weeks"]):
            for d in w["contributionDays"]:
                x, y = left + wi * step, y0 + d["weekday"] * step
                lv = level(d["contributionCount"], top)
                s.append(f'<rect class="c" style="animation-delay:{bi*0.25 + wi*0.01:.2f}s" x="{x}" y="{y}" width="{cell}" '
                         f'height="{cell}" rx="2.5" fill="{PAL[lv]}"><title>{d["date"]}: {d["contributionCount"]}</title></rect>')
    ly = H - 30
    lx = W - 26 - 5 * step - 70
    s.append(f'<text x="{lx}" y="{ly+9}" font-size="11" fill="#6e7681">less</text>')
    for i, c in enumerate(PAL):
        s.append(f'<rect x="{lx + 32 + i*step}" y="{ly}" width="{cell}" height="{cell}" rx="2.5" fill="{c}"/>')
    s.append(f'<text x="{lx + 32 + 5*step + 4}" y="{ly+9}" font-size="11" fill="#6e7681">more</text>')
    s.append("</svg>")
    return "\n".join(s)


if __name__ == "__main__":
    login = os.environ["USER_LOGIN"]
    years = fetch_years(login, os.environ["GITHUB_TOKEN"])
    out = sys.argv[1]
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
    with open(out, "w", encoding="utf-8") as f:
        f.write(render(years))
    print(out, ", ".join(f"{y}: {c['totalContributions']}" for y, c in years))
