"""Writes data/profile.js from GitHub's own numbers: cards.py draws them here, the portfolio page reads them.

Counts every repository of the owner and of ORGS, private ones too; only totals are kept, never a
repository's name. Forks are left out: their code is somebody else's.

It runs on GitHub (cards.yml). Contributions are read as a visitor of the profile sees them, with the
Action's own token: private ones are in it while the owner shows them there ("Private contributions").
The two STATS_TOKENs read the names and languages of private repositories, no code. How many private
commits and pull requests there are nobody shows: data/base.json holds the full count of one day, and
what came to the main branches since is added to it.
"""
import json
import os
import urllib.request
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

DATA = Path(__file__).resolve().parent / "data/profile.js"
ORGS = ["Nexa-Cowork"]
BASE = DATA.parent / "base.json"
VISITOR = os.environ["GITHUB_TOKEN"]
MINE = os.environ["STATS_TOKEN"]
THEIRS = os.environ["STATS_TOKEN_ORG"]
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
REPOS = """repositories(first: 100, after: $after, %s) {
  pageInfo { hasNextPage endCursor }
  nodes { nameWithOwner isFork languages(first: 100) { edges { size node { name color } } } } }"""


def ask(token, query, **variables):
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": query, "variables": variables}).encode(),
        {"Authorization": f"Bearer {token}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(request, timeout=60) as answer:
        body = json.load(answer)
    # A half answer would be wrong numbers: the ones of before stay instead.
    if body.get("errors"):
        raise SystemExit(f"GitHub refused: {body['errors'][0]['message']}")
    return body["data"]


def on_main(token, repo, login):
    """The person's commits on the repository's main branch."""
    request = urllib.request.Request(
        f"https://api.github.com/repos/{repo}/contributors?per_page=100",
        headers={"Authorization": f"Bearer {token}", "User-Agent": "profile-cards"},
    )
    with urllib.request.urlopen(request, timeout=60) as answer:
        # An empty repository answers with nothing at all.
        people = json.loads(answer.read() or b"[]")
    return sum(p["contributions"] for p in people if p.get("login") == login)


def repos(token, owner, query, **variables):
    after = None
    while True:
        page = ask(token, query, after=after, **variables)[owner]["repositories"]
        yield from (r for r in page["nodes"] if not r["isFork"])
        if not page["pageInfo"]["hasNextPage"]:
            return
        after = page["pageInfo"]["endCursor"]


def shares(sizes, top=8):
    """The largest languages with their share in percent; the rest together as Other."""
    total = sum(sizes.values()) or 1
    rows = [(name, 100 * size / total) for name, size in sizes.most_common()]
    rest = sum(share for _, share in rows[top:])
    return rows[:top] + ([("Other", rest)] if rest else [])


def streaks(days, today):
    """The longest run of days with a contribution and the one going on: (length, first, last)."""
    longest = run = (0, None, None)
    for day, count, _ in days:
        run = (run[0] + 1, run[1] or day, day) if count else (0, None, None)
        longest = max(longest, run, key=lambda r: r[0])
        # Today is not over: without a contribution yet it ends no run.
        if day == today - timedelta(days=1):
            before = run
    return longest, run if run[0] else before


def say(first, last, today):
    if not first:
        return f"{today:%b} {today.day}"
    text = lambda d: f"{d:%b} {d.day}" + (f", {d.year}" if d.year != today.year else "")
    return text(first) if first == last else f"{text(first)} - {text(last)}"


def contributions(token, login, joined):
    """What the token counts: every day, each year, commits and pull requests."""
    now, days, years, commits, pulls = datetime.now(timezone.utc), [], {}, 0, 0
    for year in range(joined.year, now.year + 1):
        part = ask(
            token,
            """query($login: String!, $from: DateTime!, $to: DateTime!) { user(login: $login) { contributionsCollection(from: $from, to: $to) {
              totalCommitContributions totalPullRequestContributions
              contributionCalendar { totalContributions weeks { contributionDays {
                date contributionCount contributionLevel } } } } } }""",
            login=login,
            **{"from": f"{year}-01-01T00:00:00Z", "to": f"{year}-12-31T23:59:59Z"},
        )["user"]["contributionsCollection"]
        calendar = part["contributionCalendar"]
        years[str(year)] = calendar["totalContributions"]
        commits += part["totalCommitContributions"]
        pulls += part["totalPullRequestContributions"]
        days += [
            (date.fromisoformat(d["date"]), d["contributionCount"], LEVELS.index(d["contributionLevel"]))
            for week in calendar["weeks"]
            for d in week["contributionDays"]
        ]
    # The person's day may be one ahead of UTC's.
    today = max(now.date(), max((d[0] for d in days if d[1]), default=now.date()))
    days = [d for d in days if joined <= d[0] <= today]
    longest, current = streaks(days, today)
    # The first day of the calendar on the profile. Its ready-made total is hours old: the days are not.
    year = ask(
        token,
        """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
          weeks { firstDay } } } } }""",
        login=login,
    )["user"]["contributionsCollection"]["contributionCalendar"]
    begin = year["weeks"][0]["firstDay"]
    return {
        "lastYear": {"total": sum(d[1] for d in days if d[0].isoformat() >= begin), "from": begin},
        "numbers": [
            (sum(years.values()), "Total Contributions", f"{joined:%b} {joined.day}, {joined.year} - Present"),
            (current[0], "Current Streak", say(*current[1:], today)),
            (longest[0], "Longest Streak", say(*longest[1:], today)),
        ],
        "years": years,
        "first": days[0][0].isoformat(),
        "counts": [d[1] for d in days],
        "levels": "".join(str(d[2]) for d in days),
        "commits": commits,
        "pulls": pulls,
    }


def merged(old, new):
    """`new` over `old`, unless private work is hidden from it. A few fewer are GitHub's own recount."""
    if old and new["numbers"][0][0] < 0.95 * old["numbers"][0][0]:
        return old
    return new


def main():
    me = ask(MINE, "{ viewer { login createdAt } }")["viewer"]
    mine = list(repos(MINE, "viewer", "query($after: String) { viewer { %s } }" % (REPOS % "ownerAffiliations: OWNER")))
    for org in ORGS:
        query = "query($after: String, $org: String!) { organization(login: $org) { %s } }" % (REPOS % "isFork: false")
        mine += repos(THEIRS, "organization", query, org=org)
    base = json.loads(BASE.read_text("utf-8"))
    main_now = sum(on_main(THEIRS if r["nameWithOwner"].split("/")[0] in ORGS else MINE, r["nameWithOwner"], me["login"]) for r in mine)
    sizes, colors = Counter(), {}
    for edge in (e for r in mine for e in r["languages"]["edges"]):
        sizes[edge["node"]["name"]] += edge["size"]
        colors[edge["node"]["name"]] = edge["node"]["color"]

    old = json.loads(DATA.read_text("utf-8").removeprefix("window.PROFILE = ").rstrip().rstrip(";")) if DATA.exists() else {}
    seen = contributions(VISITOR, me["login"], date.fromisoformat(me["createdAt"][:10]))
    page = {
        **merged(old, seen),
        "commits": base["commits"] + max(0, main_now - base["main"]),
        "pulls": base["pulls"] + max(0, seen["pulls"] - base["pulls_seen"]),
        "updated": f"{datetime.now(timezone.utc):%d %b %Y}",
        "languages": [(name, round(share, 1), colors.get(name) or "#8b949e") for name, share in shares(sizes)],
    }
    DATA.parent.mkdir(exist_ok=True)
    DATA.write_text(f"window.PROFILE = {json.dumps(page, ensure_ascii=False)};\n", "utf-8")
    # The log of a public repository is public: totals only.
    print("repositories", len(mine), "| contributions seen", seen["numbers"][0][0], "shown", page["numbers"][0][0], "| commits on main", main_now, "shown", page["commits"], "| pull requests", page["pulls"])


if __name__ == "__main__":
    assert shares(Counter(a=3, b=1), top=1) == [("a", 75.0), ("Other", 25.0)]
    d = [date(2026, 1, n) for n in range(1, 7)]
    runs = [(d[0], 1, 1), (d[1], 2, 1), (d[2], 0, 0), (d[3], 1, 1), (d[4], 1, 1), (d[5], 0, 0)]
    assert streaks(runs, d[5]) == ((2, d[0], d[1]), (2, d[3], d[4]))
    few, many, nearly = ({"numbers": [(n,)]} for n in (97, 1220, 1218))
    assert merged(many, few) == many and merged(many, nearly) == nearly and merged({}, few) == few
    main()
