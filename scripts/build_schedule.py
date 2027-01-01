"""Turn the yearly KPV Vrhnika PDF into schedule.json. Needs `pdftotext` (poppler).

    python3 scripts/build_schedule.py 2027_URNIK_VRHNIKA.pdf

Every date is checked against its route's weekday and interval, so a typo in
the PDF or a changed layout stops the build instead of shipping wrong dates.
"""

import json
import re
import subprocess
import sys
from datetime import date, timedelta
from pathlib import Path

OUT = Path(__file__).parent.parent / "custom_components/komunala_vrhnika/schedule.json"

# Update these every year. The PDF lists only the exceptions for bio; the regular
# weeks are text on https://www.kpv.si/mDejavnosti/rzo/rzoUrnik.html
YEAR = 2027
BIO_FORTNIGHTLY_WEEKS = [date(2027, 1, 4), date(2027, 1, 18), date(2027, 2, 1), date(2027, 2, 15)]
BIO_WEEKLY_FROM, BIO_WEEKLY_TO = date(2027, 3, 1), date(2027, 11, 29)  # Mondays, inclusive

DAYS = ["ponedeljek", "torek", "sreda", "četrtek", "petek", "sobota", "nedelja"]
MONTHS = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "avg", "sep", "okt", "nov", "dec"]
SECTIONS = {
    "MEŠANIH KOMUNALNIH": "mixed",
    "ORGANSKIH": "bio",
    "EMBALAŽE": "packaging",
}
HEADER = re.compile(rf"^([A-Z]\d?e?|[a-e]) *[-–] *({'|'.join(DAYS)})$")
DATE = re.compile(
    rf"(?:\b(20\d\d)\s+)?\b(\d{{1,2}})[*.\s]*({'|'.join(MONTHS)})\b\.?(?:\s*\((\w+)\))?"
)


def monday(day):
    return day - timedelta(days=day.weekday())


def parse(text):
    """Return {waste type: {route: {"day", "area", "dates"}}}."""
    schedule = {"mixed": {}, "bio": {}, "packaging": {}}
    kind = route = None
    small_truck = False
    bodies = {}
    for line in map(str.strip, text.splitlines()):
        if line.startswith("Urnik odvoza"):
            kind = next(v for k, v in SECTIONS.items() if k in line)
            route, small_truck = None, False
        elif "SMETARSKO VOZILO" in line:
            route, small_truck = None, line.startswith("MAJHNO")
        elif match := HEADER.match(line):
            name = match[1] + (" (malo vozilo)" if small_truck else "")
            route = (kind, name, match[2])
            # The PDF repeats all routes without dates at the end; keep the first copy.
            if (kind, name) in {key[:2] for key in bodies}:
                route = None
            else:
                bodies[route] = []
        elif route:
            bodies[route].append(line)

    for (kind, name, day), lines in bodies.items():
        body = " ".join(lines)
        matches = list(DATE.finditer(body))
        if not matches:
            raise ValueError(f"{kind} {name}: no dates found")
        area = re.sub(r"\s+", " ", body[: matches[0].start()]).strip()
        year, dates = YEAR, []
        for match in matches:
            year = int(match[1] or year)
            when = date(year, MONTHS.index(match[3]) + 1, int(match[2]))
            expected = match[4] or day
            if DAYS[when.weekday()] != expected:
                raise ValueError(f"{kind} {name}: {when} is not {expected}")
            dates.append(when)
        if kind == "bio":
            dates = add_regular_bio(dates, DAYS.index(day))
        check_intervals(kind, name, dates)
        schedule[kind][name] = {
            "day": day,
            "area": area,
            "dates": [d.isoformat() for d in dates],
        }
    return schedule


def add_regular_bio(listed, weekday):
    """Add the regular weeks; a date listed in the PDF replaces that week's regular one."""
    weeks = list(BIO_FORTNIGHTLY_WEEKS)
    week = BIO_WEEKLY_FROM
    while week <= BIO_WEEKLY_TO:
        weeks.append(week)
        week += timedelta(weeks=1)
    taken = {monday(d) for d in listed}
    return sorted(listed + [w + timedelta(days=weekday) for w in weeks if w not in taken])


def check_intervals(kind, name, dates):
    allowed = {"mixed": {4}, "packaging": {2}, "bio": {1, 2}}[kind]
    for a, b in zip(dates, dates[1:]):
        if (monday(b) - monday(a)).days // 7 not in allowed:
            raise ValueError(f"{kind} {name}: unexpected gap {a} -> {b}")


if __name__ == "__main__":
    pdf = subprocess.run(
        ["pdftotext", "-layout", sys.argv[1], "-"], capture_output=True, text=True, check=True
    )
    result = parse(pdf.stdout)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    for kind, routes in result.items():
        for name, route in routes.items():
            print(f"{kind:10}{name:18}{len(route['dates'])} dates, {route['dates'][0]} - {route['dates'][-1]}")
