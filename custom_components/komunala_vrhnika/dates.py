"""Read collection dates pasted from the KPV schedule and join them with the bundled ones."""

import re
from collections import Counter
from datetime import date, timedelta

DAYS = ["ponedeljek", "torek", "sreda", "četrtek", "petek", "sobota", "nedelja"]
MONTHS = ["jan", "feb", "mar", "apr", "maj", "jun", "jul", "avg", "sep", "okt", "nov", "dec"]
# "7. jan", "30avg", "2*. nov (torek)", "*7. apr (torek)", "2028 24. jan"
DATE = re.compile(
    rf"(?<!\d)(?:(20\d\d)\s+)?\*?\s*(\d{{1,2}})[*.\s]*({'|'.join(MONTHS)})[a-z]*\.?(?:\s*\((\w+)\))?",
    re.IGNORECASE,
)


def parse_dates(text: str, year: int) -> list[date]:
    """Raise ValueError(translation key, detail) rather than guess: a wrong date is a missed bin."""
    text = " ".join(text.split())  # DATE takes quadratic time on a long run of spaces
    text = re.sub(r"odvoz na 14 dni:?", " ", text, flags=re.IGNORECASE)
    if rest := re.search(r"[^\s,;.*]+", DATE.sub(" ", text)):
        raise ValueError("unreadable", rest[0])

    dates: list[date] = []
    regular: list[date] = []
    for match in DATE.finditer(text):
        year = int(match[1] or year)
        try:
            when = date(year, MONTHS.index(match[3].lower()) + 1, int(match[2]))
        except ValueError:
            raise ValueError("unreadable", match[0].strip()) from None
        if dates and when <= dates[-1]:
            raise ValueError("order", show(when))
        if not match[4]:
            regular.append(when)
        elif DAYS[when.weekday()] != match[4].lower():
            raise ValueError("weekday", show(when))
        dates.append(when)

    # Only holiday shifts, marked with a day in brackets, may fall on another weekday.
    if regular:
        usual = Counter(d.weekday() for d in regular).most_common(1)[0][0]
        if odd := [show(d) for d in regular if d.weekday() != usual]:
            raise ValueError("weekday", ", ".join(odd))
    return dates


def weekly(first: date, last: date) -> list[date]:
    return [first + timedelta(weeks=n) for n in range((last - first).days // 7 + 1)]


def merge(base: list[date], new: list[date]) -> list[date]:
    """Add new dates; in a week that has a new date, the old one no longer counts."""
    weeks = {d.isocalendar()[:2] for d in new}
    return sorted([d for d in base if d.isocalendar()[:2] not in weeks] + new)


def show(day: date) -> str:
    return f"{day.day}. {day.month}. {day.year} ({DAYS[day.weekday()]})"
