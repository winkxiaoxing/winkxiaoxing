"""Render three small cards from GitHub's public profile and repository data."""

import argparse
from collections import Counter
from datetime import date
from html import escape
from html.parser import HTMLParser
import json
import os
from pathlib import Path
import re
from urllib.parse import quote
from urllib.request import Request, urlopen


USERNAME = "winkxiaoxing"
API = "https://api.github.com"
FONT = "system-ui,-apple-system,BlinkMacSystemFont,'Segoe UI',sans-serif"


class Contributions(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}
        self.summary = []
        self.in_summary = False

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "h2" and attrs.get("id") == "js-contribution-activity-description":
            self.in_summary = True
        if "data-date" in attrs and "data-level" in attrs:
            self.days[date.fromisoformat(attrs["data-date"])] = int(attrs["data-level"])

    def handle_endtag(self, tag):
        if tag == "h2":
            self.in_summary = False

    def handle_data(self, data):
        if self.in_summary:
            self.summary.append(data)

    @property
    def total(self):
        match = re.search(r"([\d,]+|No)\s+contributions?", " ".join(self.summary))
        if not self.days or not match:
            raise ValueError("GitHub's public contribution calendar could not be read")
        return int(match[1].replace(",", "")) if match[1] != "No" else 0


def request(url):
    req = Request(url, headers={"User-Agent": f"{USERNAME}-profile"})
    token = os.environ.get("GITHUB_TOKEN")
    if token and url.startswith(f"{API}/"):
        req.add_unredirected_header("Authorization", f"Bearer {token}")
    with urlopen(req, timeout=15) as response:
        return response.read().decode()


def text(x, y, value, css="", size=13):
    return f'<text x="{x}" y="{y}" class="{css}" font-size="{size}">{escape(str(value))}</text>'


def svg(width, height, title, styles, contents):
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" role="img" aria-label="{escape(title)}">
<title>{escape(title)}</title>
<style>{styles}</style>
{contents}
</svg>
'''


def card(title, contents):
    styles = f"""
    text {{font-family:{FONT};fill:#24292f}} .title {{font-weight:650}}
    .label {{fill:#59636e}} .value {{font-weight:650}}
    .surface {{fill:#fff;stroke:#d1d9e0}}
    @media (prefers-color-scheme: dark) {{
      text {{fill:#f0f6fc}} .label {{fill:#a9b3bf}} .surface {{fill:#0d1117;stroke:#3d444d}}
    }}
    """
    frame = '<rect class="surface" x=".5" y=".5" width="309" height="112" rx="8"/>'
    return svg(310, 113, title, styles, frame + text(15, 24, title, "title", 14) + contents)


def stats_card(calendar, repos):
    activity_days = sum(level > 0 for level in calendar.days.values())
    stars = sum(repo["stargazers_count"] for repo in repos)
    contents = ""
    for x, label, value in [(15, "近一年贡献", calendar.total), (113, "活跃天数", activity_days), (218, "仓库获星", stars)]:
        contents += text(x, 60, f"{value:,}", "value", 23) + text(x, 85, label, "label", 12)
    return card("贡献统计", contents)


def languages_card(repo_languages):
    totals = Counter()
    for languages in repo_languages.values():
        totals.update(languages)
    used = [(name, size) for name, size in totals.most_common() if size > 0]
    if not used:
        return card("常用语言", text(15, 62, "公开仓库暂无语言数据", "label"))
    items = used[:3]
    total = sum(size for _, size in used)
    other = total - sum(size for _, size in items)
    if other:
        items.append(("其他", other))
    colors = ["#648069", "#6e899e", "#a68053", "#9a979f"]
    x = 15
    contents = ""
    for index, ((name, size), color) in enumerate(zip(items, colors)):
        width = 280 * size / total
        contents += f'<rect x="{x:.2f}" y="41" width="{width:.2f}" height="7" fill="{color}"/>'
        x += width
        label_x = 15 + 148 * (index % 2)
        label_y = 71 + 22 * (index // 2)
        contents += f'<circle cx="{label_x + 3}" cy="{label_y - 4}" r="3" fill="{color}"/>'
        contents += text(label_x + 11, label_y, f"{name} {size / total:.0%}", "label", 11)
    return card("常用语言", contents)


def snake_image(calendar):
    start = min(calendar.days)
    offset = (start.weekday() + 1) % 7
    columns = ((max(calendar.days) - start).days + offset) // 7 + 1
    cell = 13
    margin = 5
    points = [
        (col, row)
        for col in range(columns)
        for row in (range(7) if col % 2 == 0 else range(6, -1, -1))
    ]
    path = "M" + " L".join(
        f"{margin + col * cell + 5},{margin + row * cell + 5}" for col, row in points
    )
    steps = {point: index for index, point in enumerate(points)}
    length = (len(points) - 1) * cell
    levels = {}
    for day, level in calendar.days.items():
        day_index = (day - start).days + offset
        levels[divmod(day_index, 7)] = level
    shapes = []
    for col, row in points:
        level = levels.get((col, row), 0)
        x, y = margin + col * cell, margin + row * cell
        rect = f'<rect class="c{level}" x="{x}" y="{y}" width="10" height="10" rx="2"'
        if level:
            time = min(0.998, max(0.001, (steps[col, row] + 0.2) / len(points)))
            shapes.append(f'<g class="animated-cell">{rect}><animate attributeName="opacity" values="1;0.16;1" keyTimes="0;{time:.5f};1" calcMode="discrete" dur="24s" repeatCount="indefinite"/></rect></g>')
            shapes.append(f'<g class="still">{rect}/></g>')
        else:
            shapes.append(rect + "/>")
    shapes.append(f'''
      <g class="moving">
      <path d="{path}" fill="none" stroke="#507d61" stroke-width="7" stroke-linecap="round" stroke-dasharray="25 {length + 25}">
        <animate attributeName="stroke-dashoffset" from="25" to="{-length}" dur="24s" repeatCount="indefinite"/>
      </path>
      <circle r="4" fill="#28553a"><animateMotion path="{path}" dur="24s" repeatCount="indefinite"/></circle>
      </g>''')
    styles = """
    .c0{fill:#e9edf0}.c1{fill:#bed6c0}.c2{fill:#8fb697}.c3{fill:#638d70}.c4{fill:#3b664b}
    .still{display:none}
    @media(prefers-color-scheme:dark){.c0{fill:#222933}.c1{fill:#355140}.c2{fill:#4b7355}.c3{fill:#70a37d}.c4{fill:#9cca9e}}
    @media(prefers-reduced-motion:reduce){.moving,.animated-cell{display:none}.still{display:inline}}
    """
    return svg(columns * cell + 2 * margin - 3, 7 * cell + 2 * margin - 3,
               "GitHub 贡献日历贪吃蛇", styles, "".join(shapes))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=Path, help="Use a local snapshot of public GitHub responses")
    parser.add_argument("--output", type=Path, default=Path("."))
    args = parser.parse_args()
    calendar = Contributions()
    if args.snapshot:
        calendar.feed((args.snapshot / "contributions.html").read_text())
        all_repos = json.loads((args.snapshot / "repos.json").read_text())
    else:
        calendar.feed(request(f"https://github.com/users/{USERNAME}/contributions"))
        all_repos = []
        for page in range(1, 100):
            items = json.loads(request(f"{API}/users/{USERNAME}/repos?type=owner&per_page=100&page={page}"))
            all_repos.extend(items)
            if len(items) < 100:
                break
    repos = [r for r in all_repos if not r["private"] and not r["fork"] and r["name"] != USERNAME]
    if args.snapshot:
        languages = json.loads((args.snapshot / "languages.json").read_text())
    else:
        languages = {
            r["name"]: json.loads(request(f"{API}/repos/{USERNAME}/{quote(r['name'], safe='')}/languages"))
            for r in repos
        }
    outputs = {
        "profile-stats.svg": stats_card(calendar, repos),
        "profile-languages.svg": languages_card(languages),
        "profile-snake.svg": snake_image(calendar),
    }
    args.output.mkdir(parents=True, exist_ok=True)
    for name, content in outputs.items():
        (args.output / name).write_text(content, encoding="utf-8")


if __name__ == "__main__":
    main()
