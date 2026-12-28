"""Draws this README's cards in img/ from the real numbers next door (asadnexus.github.io), which it only reads.

Every card has two shapes: `wide` for a computer, `narrow` for a phone.
Both are drawn at the size they are shown in, so no letter is smaller than 11 pixels.
"""
import base64
import json
import re
from datetime import date, timedelta
from html import escape
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL = HERE.parent / "asadnexus.github.io"
# GitHub's own dark surface and greens: the calendar leads, everything else follows it.
CARD, LINE, TEXT, MUTED, TRACK = "#0d1117", "#30363d", "#e6edf3", "#9198a1", "#161b22"
GREENS = ["#161b22", "#0e4429", "#006d32", "#26a641", "#39d353"]
# The current streak alone keeps the colours of the first card.
FIRE, GOLD, ICE = "#fe428e", "#f8d847", "#a9fef7"
FLAME = "M13.5.67s.74 2.65.74 4.8c0 2.06-1.35 3.73-3.41 3.73-2.07 0-3.63-1.67-3.63-3.73l.03-.36C5.21 7.51 4 10.62 4 14c0 4.42 3.58 8 8 8s8-3.58 8-8C20 8.61 17.41 3.8 13.5.67zM11.71 19c-1.78 0-3.22-1.4-3.22-3.14 0-1.62 1.05-2.76 2.81-3.12 1.77-.36 3.6-1.21 4.62-2.58.39 1.29.59 2.65.59 4.04 0 2.65-2.15 4.8-4.8 4.8z"


def card(name, width, height, label, body, below=0, beside=0):
    """`below`, `beside`: empty space under the card and to its right. GitHub takes margins away, so it is a part of the picture."""
    svg = f"""<svg xmlns="http://www.w3.org/2000/svg" width="{width + beside}" height="{height + below}" viewBox="0 0 {width + beside} {height + below}" role="img" aria-label="{escape(label)}">
<rect x=".5" y=".5" width="{width - 1}" height="{height - 1}" rx="10" fill="{CARD}" stroke="{LINE}"/>
<g font-family="-apple-system,'Segoe UI',Ubuntu,Helvetica,Arial,sans-serif" font-size="13" fill="{TEXT}">{body}</g>
</svg>
"""
    (HERE / "img" / f"{name}.svg").write_text(svg, "utf-8")


def text(x, y, words, size=13, color=TEXT, anchor="start", weight=400):
    return f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}">{escape(str(words))}</text>'


STACK = [
    ("Languages", ["Python", "Rust", "TypeScript"]),
    ("AI", ["LLMs", "Retrieval (RAG)", "NLP", "Agent infrastructure"]),
    ("Data and automation", ["PostgreSQL", "Supabase", "n8n", "Docker"]),
    ("Every day", ["Claude Code", "Claude", "ChatGPT", "Muse"]),
]


def stack():
    marks = json.loads((HERE / "marks.json").read_text("utf-8"))
    label = "Stack. " + ". ".join(f"{group}: {', '.join(names)}" for group, names in STACK)
    for shape, width, columns in (("wide", 846, 4), ("narrow", 340, 2)):
        cell, body = (width - 24) // columns, text(16, 30, "What I work with", 15, weight=600)
        for i, (group, names) in enumerate(STACK):
            x, y = 16 + cell * (i % columns), 62 + 148 * (i // columns)
            body += text(x, y, group, 12, MUTED)
            for n, name in enumerate(names):
                line = y + 27 + 26 * n
                if name in marks:
                    color, path = marks[name]
                    body += f'<path transform="translate({x} {line - 13}) scale(.67)" fill="{color}" d="{path}"/>'
                body += text(x + (25 if name in marks else 0), line, name, 14)
        card(f"stack-{shape}", width, 62 + 148 * (4 // columns) - 14, label, body, below=16)


# From github.com/asadnexus?tab=achievements. A new one is added here by hand: GitHub has no list to ask.
BADGES = [
    ("pull-shark", "Pull Shark x2", "Opened pull requests that were merged"),
    ("yolo", "YOLO", "Merged a pull request without a review"),
]


def achievements():
    label = "GitHub achievements. " + ". ".join(f"{name}: {why}" for _, name, why in BADGES)
    for shape, width, columns in (("wide", 846, 2), ("narrow", 340, 1)):
        cell, body = (width - 32) // columns, text(16, 30, "GitHub achievements", 15, weight=600)
        for i, (file, name, why) in enumerate(BADGES):
            x, y = 16 + cell * (i % columns), 46 + 72 * (i // columns)
            picture = base64.b64encode((HERE / f"badges/{file}.webp").read_bytes()).decode()
            body += f'<image x="{x}" y="{y}" width="60" height="60" href="data:image/webp;base64,{picture}"/>'
            body += text(x + 76, y + 26, name, 14, weight=600) + text(x + 76, y + 46, why, 12.5, MUTED)
        card(f"achievements-{shape}", width, 46 + 72 * -(-len(BADGES) // columns) + 2, label, body, below=16)


def languages(data):
    known = data["languages"]
    rows = [r for r in known if r[0] != "Other"][:5]
    rows.append(["Other", round(100 - sum(r[1] for r in rows), 1), "#8b949e"])
    label = "Most used languages: " + ", ".join(f"{n} {s}%" for n, s, _ in rows)
    for shape, width in (("wide", 321), ("narrow", 340)):
        bar, body = width - 32 - 84 - 48, text(16, 30, "Most used languages", 15, weight=600)
        for i, (name, share, color) in enumerate(rows):
            y = 57 + 20 * i
            body += (
                text(16, y, name)
                + f'<rect x="100" y="{y - 7}" width="{bar}" height="6" rx="3" fill="{TRACK}"/>'
                + f'<rect x="100" y="{y - 7}" width="{max(6, bar * share / rows[0][1]):.1f}" height="6" rx="3" fill="{color}"/>'
                + text(width - 16, y, f"{share}%", color=MUTED, anchor="end")
            )
        card(f"languages-{shape}", width, 174, label, body, below=16)


def calendar(data):
    first = date.fromisoformat(data["first"])
    days = [(first + timedelta(days=i), n, int(l)) for i, (n, l) in enumerate(zip(data["counts"], data["levels"]))]
    last = days[-1][0]
    for shape, width, back, words, step, left in (
        ("wide", 515, 365, "in the last year", 8.6, 42),
        ("narrow", 340, 181, "in the last 6 months", 10.6, 46),
    ):
        shown = [d for d in days if d[0] >= last - timedelta(days=back)]
        start = shown[0][0] - timedelta(days=(shown[0][0].weekday() + 1) % 7)
        total, size = sum(d[1] for d in shown), step - 1.8
        body = text(16, 30, f"{total:,} contributions {words}", 15, weight=600)
        for row, name in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
            body += text(16, 70 + step * row + size - 1, name, 11, MUTED)
        squares = [""] * 5
        for day, _, level in shown:
            week, row = divmod((day - start).days, 7)
            x, y = left + step * week, 70 + step * row
            squares[level] += f"M{x + .7:.1f} {y + .7:.1f}h{size - 1.4:.1f}v{size - 1.4:.1f}h-{size - 1.4:.1f}z"
            if day.day == 1 and (last - day).days > 14:
                body += text(f"{x:.1f}", 61, f"{day:%b}", 11, MUTED)
        # One path for each green: a sixth of the size of 366 squares. The stroke rounds the corners.
        body += "".join(f'<path fill="{c}" stroke="{c}" stroke-width="1.4" stroke-linejoin="round" d="{d}"/>' for c, d in zip(GREENS, squares) if d)
        bottom = 70 + step * 7 + 18
        body += text(width - 90, bottom, "Less", 11, MUTED, "end") + text(width - 16, bottom, "More", 11, MUTED, "end")
        body += "".join(f'<rect x="{width - 84 + 8 * i}" y="{bottom - 7}" width="7" height="7" rx="1.5" fill="{c}"/>' for i, c in enumerate(GREENS))
        card(f"contributions-{shape}", width, 174 if shape == "wide" else round(bottom + 14), f"{total:,} contributions {words}", body, below=16, beside=8 if shape == "wide" else 0)


def stats(data):
    # The page's data has no commits and pull requests; the real card says them in its label.
    said = re.search(r'aria-label="([^"]*)"', (REAL / "cards/stats.svg").read_text("utf-8"))[1]
    number = lambda name: int(re.search(rf"{name}: ([\d,]+)", said)[1].replace(",", ""))
    (total, _, since), (now, _, now_on), (longest, _, when) = data["numbers"]
    joined = date.fromisoformat(data["first"])
    sides = [
        (number("Commits"), "Commits", "private included"),
        (total, "Contributions", f"since {joined:%b %Y}"),
        (longest, "Longest streak", when),
        (number("Pull Requests"), "Pull requests", "private included"),
    ]
    label = ", ".join(f"{n}: {v:,}" for v, n, _ in [*sides[:2], (now, "Current streak", ""), *sides[2:]])

    def figure(x, y, value, name, note):
        return text(x, y, f"{value:,}", 26, anchor="middle", weight=600) + text(x, y + 26, name, anchor="middle") + text(x, y + 45, note, 11, MUTED, "middle")

    def ring(x, y):
        return (
            f'<circle cx="{x}" cy="{y}" r="32" fill="none" stroke="{FIRE}" stroke-width="4"/><ellipse cx="{x}" cy="{y - 31}" rx="11" ry="13" fill="{CARD}"/>'
            f'<path transform="translate({x - 10} {y - 45}) scale(.84)" fill="{FIRE}" d="{FLAME}"/>'
            + text(x, y + 9, now, 26, GOLD, anchor="middle", weight=600)
            + text(x, y + 54, "Current streak", color=GOLD, anchor="middle", weight=600)
            + text(x, y + 73, now_on, 11, ICE, "middle")
        )

    line = lambda d: f'<path d="{d}" stroke="{LINE}"/>'
    body = "".join(line(f"M{168 * i + 3} 28V130") for i in range(1, 5))
    body += "".join(figure(87 + 168 * i, 72, *side) for i, side in zip((0, 1, 3, 4), sides)) + ring(423, 62)
    card("stats-wide", 846, 154, label, body, below=16)
    body = line("M170 20V102") + line("M170 276V358") + line("M16 118H324") + line("M16 260H324") + ring(170, 172)
    body += "".join(figure(x, y, *side) for (x, y), side in zip(((85, 50), (255, 50), (85, 306), (255, 306)), sides))
    card("stats-narrow", 340, 376, label, body, below=16)


data = json.loads((REAL / "data/profile.js").read_text("utf-8").removeprefix("window.PROFILE = ").rstrip().rstrip(";"))
stack()
achievements()
languages(data)
calendar(data)
stats(data)
# What a card's other shape leaves where it is not shown.
(HERE / "img/none.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="0" height="0"/>\n', "utf-8")
