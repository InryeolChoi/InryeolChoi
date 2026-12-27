"""Render the date and activity level of each cell in GitHub's public calendar."""

import argparse
from calendar import month_abbr
from datetime import date, datetime, timedelta, timezone
from html.parser import HTMLParser
from pathlib import Path
from urllib.request import urlopen

CALENDAR_URL = "https://github.com/users/InryeolChoi/contributions"
THEMES = {
    "light": ("#57606a", ("#ebedf0", "#9be9a8", "#40c463", "#30a14e", "#216e39")),
    "dark": ("#9198a1", ("#161b22", "#0e4429", "#006d32", "#26a641", "#39d353")),
}
CELL = 10
STEP = 13


class ContributionCalendar(HTMLParser):
    def __init__(self):
        super().__init__()
        self.days = {}

    def handle_starttag(self, tag, attrs):
        attributes = dict(attrs)
        if tag != "td" or "ContributionCalendar-day" not in attributes.get("class", "").split():
            return

        day = date.fromisoformat(attributes["data-date"])
        level = int(attributes["data-level"])
        if day in self.days or not 0 <= level <= 4:
            raise ValueError(f"Unexpected GitHub calendar cell for {day}")
        self.days[day] = level


def read_calendar(source):
    calendar = ContributionCalendar()
    calendar.feed(source)
    days = sorted(calendar.days.items())
    if len(days) not in {365, 366}:
        raise ValueError(f"Expected one year of GitHub calendar data, got {len(days)} days")

    if (days[-1][0] - days[0][0]).days != len(days) - 1:
        raise ValueError("GitHub calendar has missing dates")
    today = datetime.now(timezone.utc).date()
    if not today - timedelta(days=1) <= days[-1][0] <= today:
        raise ValueError(f"GitHub calendar ends on an unexpected date: {days[-1][0]}")
    return days


def render_svg(days, text_color, palette):
    first_day = days[0][0]
    week_start = first_day - timedelta(days=first_day.isoweekday() % 7)
    columns = (days[-1][0] - week_start).days // 7 + 1
    width = columns * STEP - (STEP - CELL) + 2
    grid_top = 23
    legend_y = grid_top + 7 * STEP + 7
    height = legend_y + 16
    lines = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}" role="img" aria-labelledby="title">',
        f'  <title id="title">GitHub contributions from {first_day} to {days[-1][0]}</title>',
        '  <!-- Generated from GitHub’s public contribution calendar. -->',
        f'  <g fill="{text_color}" font-family="system-ui, sans-serif" font-size="12">',
    ]

    last_label_x = -40
    for day, _ in days:
        if day != first_day and day.day != 1:
            continue
        x = 1 + ((day - week_start).days // 7) * STEP
        if x - last_label_x >= 40 and x <= width - 24:
            lines.append(f'    <text x="{x}" y="14">{month_abbr[day.month]}</text>')
            last_label_x = x

    lines.extend([
        f'    <text x="{width - 132}" y="{legend_y + 9}">Less</text>',
        f'    <text x="{width - 28}" y="{legend_y + 9}">More</text>',
        "  </g>",
    ])
    for level, color in enumerate(palette):
        lines.append(
            f'  <rect x="{width - 101 + level * STEP}" y="{legend_y}" '
            f'width="{CELL}" height="{CELL}" rx="2" fill="{color}"/>'
        )

    for day, level in days:
        week, weekday = divmod((day - week_start).days, 7)
        x = 1 + week * STEP
        y = grid_top + weekday * STEP
        lines.append(
            f'  <rect x="{x}" y="{y}" width="{CELL}" height="{CELL}" rx="2" '
            f'fill="{palette[level]}"/>'
        )

    lines.append("</svg>")
    return "\n".join(lines) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, help="Use a saved GitHub calendar response")
    parser.add_argument("--output", type=Path, default=Path("assets"))
    args = parser.parse_args()

    if args.input:
        source = args.input.read_text(encoding="utf-8")
    else:
        with urlopen(CALENDAR_URL, timeout=30) as response:
            source = response.read().decode("utf-8")

    days = read_calendar(source)
    args.output.mkdir(parents=True, exist_ok=True)
    for theme, (text_color, palette) in THEMES.items():
        (args.output / f"contributions-{theme}.svg").write_text(
            render_svg(days, text_color, palette), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
