"""
dates.py - dates: the date tools for tenders, and the dates written in a tender or an answer.

Copied from project 4 (Understand Your Health Insurance, commit d3f3114) and changed 2026-12-04: the
waiting-period tool is replaced by the tools a tender needs; find_dates() also reads "14-Mar-2026".

The model never works out a date, as it never works out an amount (calculator.py). Code calls these
tools, and every result carries its working in words, so the app can show how each date was found:

    financial_years("2026-12-04", 3)    the last 3 financial years (1 April to 31 March) ending on
                                        31 March of the financial year before the one the date is in:
                                        2023-24, 2024-25, 2025-26 ("the last three years, ending on 31st
                                        March of the previous financial year")
    window_back("2026-11-30", years=7)  the 7 years ending on 30 November 2026: 1 December 2019 to
                                        30 November 2026, both days included ("during the last 7 years")
    end_of_previous_month("2026-12-04") 30 November 2026 ("ending last day of the month previous to the
                                        one in which the bid is invited")
    days_after("2026-12-20", 90)        20 December 2026 plus 90 days: 20 March 2027 (bid validity of
                                        "90 (Days)" from the bid end date, the day after it as day 1)
    days_left("2026-12-20", on="2026-12-04")   16 days from 4 December to 20 December 2026

How a tender counts a period is decided by its own words (from the bid end date or the bid opening
date, with or without that day); the tool counts as its working says, and the app shows that working
with the tender's clause beside it.

find_dates() reads the dates written in a text ("28 February 2027", "February 28, 2027", "28/02/2027",
"2027-02-28", "28-Feb-2027"; a date written with slashes, dots or hyphens is read day first, as in
India), so that checks can test that each date of an answer is in the tender, the profile or a result
of these tools.
"""
import calendar
import datetime
import re
from dataclasses import dataclass

FILES_VERSION = "2026-12-04a"

MAX_YEARS = 25             # no tender asks for more years of turnover or experience than this
MAX_DAYS = 3660

_MONTHS = {m.lower(): i for i, m in enumerate(calendar.month_name) if m}
_MONTHS.update({m.lower(): i for i, m in enumerate(calendar.month_abbr) if m})
_MONTHS["sept"] = 9
_MONTH_ALT = "|".join(sorted(_MONTHS, key=len, reverse=True))
_DAY = r"(?P<d>\d{1,2})(?:st|nd|rd|th)?"
_PATTERNS = [
    re.compile(rf"(?<![\w/.-]){_DAY}\s+(?:of\s+)?(?P<m>{_MONTH_ALT})\.?,?\s+(?P<y>\d{{4}})(?!\d)", re.I),
    re.compile(rf"(?<![\w/.-])(?P<m>{_MONTH_ALT})\.?\s+{_DAY},?\s+(?P<y>\d{{4}})(?!\d)", re.I),
    re.compile(r"(?<![\w/.-])(?P<y>\d{4})-(?P<mn>\d{1,2})-(?P<d>\d{1,2})(?![\w/-])"),
    re.compile(r"(?<![\w/.-])(?P<d>\d{1,2})[/.\-](?P<mn>\d{1,2})[/.\-](?P<y>\d{4})(?![\w/.-]|\.\d)"),
    # "14-Mar-2026", "14-March-2026", "14 Mar 2026" is the first pattern
    re.compile(rf"(?<![\w/.-]){_DAY}-(?P<m>{_MONTH_ALT})-(?P<y>\d{{4}})(?![\w/-])", re.I),
]


class DateError(ValueError):
    """An input the date tool does not accept; the message is written for the model."""


@dataclass
class FoundDate:
    start: int
    end: int
    text: str
    value: datetime.date


def _make(y, m, d):
    try:
        return datetime.date(int(y), int(m), int(d))
    except (TypeError, ValueError):
        return None


def find_dates(text: str) -> list:
    """Every whole date (day, month and year) in text, in order, without overlaps."""
    found = []
    for pat in _PATTERNS:
        for m in pat.finditer(text or ""):
            g = m.groupdict()
            month = _MONTHS.get(g["m"].lower().rstrip(".")) if g.get("m") else g.get("mn")
            value = _make(g["y"], month, g["d"])
            if value and not any(f.start < m.end() and m.start() < f.end for f in found):
                found.append(FoundDate(m.start(), m.end(), m.group(0), value))
    return sorted(found, key=lambda f: f.start)


def parse_date(text: str):
    """A date written alone ('1 March 2025', '01/03/2025', '2025-03-01'), or None."""
    text = (text or "").strip()
    ds = find_dates(text)
    return ds[0].value if len(ds) == 1 and ds[0].start == 0 and ds[0].end == len(text.rstrip(".")) else None


def format_date(d: datetime.date) -> str:
    return f"{d.day} {calendar.month_name[d.month]} {d.year}"


def add_months(d: datetime.date, months: int) -> datetime.date:
    """d plus whole months; the 31st of a month with fewer days becomes its last day."""
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return datetime.date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _whole(value, name: str, most: int) -> int:
    try:
        f = float(str(value).strip())
    except ValueError:
        raise DateError(f"{name} must be a whole number (got {value!r}).") from None
    if f != int(f) or f < 0:
        raise DateError(f"{name} must be a whole number of 0 or more (got {value!r}).")
    if f > most:
        raise DateError(f"{name}: more than {most} is not accepted (got {value!r}).")
    return int(f)


def _date(value, name: str) -> datetime.date:
    if isinstance(value, datetime.date):
        return value
    d = parse_date(str(value or ""))
    if d is None:
        raise DateError(f"{name} must be one date, as YYYY-MM-DD (got {value!r}).")
    return d


def fy_label(year_starting: int) -> str:
    """The financial year that starts on 1 April of year_starting: 2025 -> '2025-26'."""
    return f"{year_starting}-{(year_starting + 1) % 100:02d}"


def financial_year_of(d: datetime.date) -> int:
    """The year in which d's financial year (1 April to 31 March) starts: 4 December 2026 -> 2026."""
    return d.year if d.month >= 4 else d.year - 1


def financial_years(on, count) -> dict:
    """The last `count` financial years ending on 31 March of the financial year before the one `on` is in."""
    try:
        d = _date(on, "on")
        n = _whole(count, "count", MAX_YEARS)
        if n < 1:
            raise DateError("count must be 1 or more.")
    except DateError as e:
        return {"error": str(e)}
    last = financial_year_of(d) - 1
    years = [fy_label(y) for y in range(last - n + 1, last + 1)]
    first_day, last_day = datetime.date(last - n + 1, 4, 1), datetime.date(last + 1, 3, 31)
    return {"on": format_date(d), "years": years, "from": format_date(first_day), "to": format_date(last_day),
            "working": f"{format_date(d)} is in financial year {fy_label(last + 1)}; the {n} financial "
                       f"year{'s' if n != 1 else ''} before it, ending on {format_date(last_day)}: "
                       f"{', '.join(years)} ({format_date(first_day)} to {format_date(last_day)})"}


def end_of_previous_month(on) -> dict:
    """The last day of the month before the month `on` is in."""
    try:
        d = _date(on, "on")
    except DateError as e:
        return {"error": str(e)}
    end = d.replace(day=1) - datetime.timedelta(days=1)
    return {"on": format_date(d), "date": format_date(end), "iso": end.isoformat(),
            "working": f"the month before {calendar.month_name[d.month]} {d.year} ends on {format_date(end)}"}


def window_back(end, years=0, months=0) -> dict:
    """The period of whole years or months that ends on `end`, both days included:
    7 years ending on 30 November 2026 run from 1 December 2019."""
    try:
        e = _date(end, "end")
        y, m = _whole(years or 0, "years", MAX_YEARS), _whole(months or 0, "months", 12 * MAX_YEARS)
        if bool(y) == bool(m):
            raise DateError("Give the period in one unit only, exactly as the tender gives it: years or months.")
    except DateError as err:
        return {"error": str(err)}
    total = m or 12 * y
    # the day after `end`, moved back by the period: 30 Nov 2026 -> 1 Dec 2026 -> 1 Dec 2019. Where the
    # month reached has no such day (1 month ending 30 March: 31 March -> "31 February"), the period starts
    # on the first day of the next month (1 March), so it is never longer than the period.
    after = e + datetime.timedelta(days=1)
    yy, mm = divmod(after.month - 1 - total, 12)
    year, month = after.year + yy, mm + 1
    if after.day <= calendar.monthrange(year, month)[1]:
        start = datetime.date(year, month, after.day)
    else:
        start = datetime.date(year + (month == 12), month % 12 + 1, 1)
    period = f"{m} month{'s' if m != 1 else ''}" if m else f"{y} year{'s' if y != 1 else ''}"
    return {"from": format_date(start), "to": format_date(e), "from_iso": start.isoformat(),
            "to_iso": e.isoformat(), "period": period,
            "working": f"the {period} ending on {format_date(e)} run{'s' if (m or y) == 1 else ''} from {format_date(start)} to "
                       f"{format_date(e)}, both days included"}


def within(day, start, end) -> dict:
    """Whether `day` falls in the period from `start` to `end`, both days included."""
    try:
        d, s, e = _date(day, "day"), _date(start, "start"), _date(end, "end")
        if s > e:
            raise DateError("start must not be after end.")
    except DateError as err:
        return {"error": str(err)}
    inside = s <= d <= e
    return {"day": format_date(d), "inside": inside,
            "working": f"{format_date(d)} is {'within' if inside else 'outside'} {format_date(s)} to "
                       f"{format_date(e)}"}


def days_after(start, days) -> dict:
    """`start` plus `days` days, the day after `start` counted as day 1."""
    try:
        s = _date(start, "start")
        n = _whole(days, "days", MAX_DAYS)
    except DateError as e:
        return {"error": str(e)}
    d = s + datetime.timedelta(days=n)
    return {"start": format_date(s), "days": n, "date": format_date(d), "iso": d.isoformat(),
            "working": f"{n} day{'s' if n != 1 else ''} after {format_date(s)} (the day after it as day 1) "
                       f"is {format_date(d)}"}


def days_left(deadline, on=None, today: datetime.date | None = None) -> dict:
    """Whole days from `on` (today if not given) to `deadline`; negative once the deadline has passed."""
    try:
        dl = _date(deadline, "deadline")
        o = _date(on, "on") if on else (today or datetime.date.today())
    except DateError as e:
        return {"error": str(e)}
    n = (dl - o).days
    if n > 0:
        text = f"{n} day{'s' if n != 1 else ''} from {format_date(o)} to {format_date(dl)}"
    elif n == 0:
        text = f"the deadline {format_date(dl)} is today ({format_date(o)})"
    else:
        text = f"the deadline {format_date(dl)} passed {-n} day{'s' if n != -1 else ''} before {format_date(o)}"
    return {"deadline": format_date(dl), "on": format_date(o), "days": n, "passed": n < 0, "working": text}
