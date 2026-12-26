"""US federal holidays, worked out from the statute. No saved page on this machine lists the 2026 dates.

5 U.S.C. 6103(a) names the holidays, either by date or as the nth weekday of a month.
5 U.S.C. 6103(b)(1): a holiday on a Saturday is taken on the Friday before. For a Sunday, Executive Order 11582,
section 3, moves it to the next workday. No 2026 holiday falls on a Sunday, so that shift changes nothing in 2026.
Inauguration Day, 5 U.S.C. 6103(c), is left out: it covers the Washington area only and there is none in 2026.
One-time closures by executive order are not holidays under section 6103 and are left out too.
"""
from datetime import date, timedelta
from functools import lru_cache

MON, THU = 0, 3
FIXED = [("New Year's Day", 1, 1), ("Juneteenth National Independence Day", 6, 19), ("Independence Day", 7, 4),
         ("Veterans Day", 11, 11), ("Christmas Day", 12, 25)]
# (name, month, weekday, which one). -1 is the last one in the month.
FLOATING = [("Birthday of Martin Luther King, Jr.", 1, MON, 3), ("Washington's Birthday", 2, MON, 3), ("Memorial Day", 5, MON, -1),
            ("Labor Day", 9, MON, 1), ("Columbus Day", 10, MON, 2), ("Thanksgiving Day", 11, THU, 4)]


def nth_weekday(year, month, weekday, n):
    if n > 0:
        first = date(year, month, 1)
        return first + timedelta((weekday - first.weekday()) % 7 + 7 * (n - 1))
    last = date(year + month // 12, month % 12 + 1, 1) - timedelta(1)
    return last - timedelta((last.weekday() - weekday) % 7)


def observed(day):
    return day + timedelta({5: -1, 6: 1}.get(day.weekday(), 0))


@lru_cache(None)
def federal_holidays(year):
    """{name: (legal date, observed date)} for the holidays of one year."""
    days = [(n, date(year, m, d)) for n, m, d in FIXED] + [(n, nth_weekday(year, *rule)) for n, *rule in FLOATING]
    return {n: (d, observed(d)) for n, d in sorted(days, key=lambda x: x[1])}


def is_business_day(day):
    """Not a weekend and not an observed federal holiday. January 1 of the next year can be observed on December 31."""
    if day.weekday() >= 5:
        return False
    return day not in {o for y in (day.year, day.year + 1) for _, o in federal_holidays(y).values()}


def business_days_before(given, service):
    """Business days from day `given` up to, but not including, day `service` (day numbers).

    "No later than 1 business day before" the service means this count is at least 1. An estimate handed over on a
    Sunday or a holiday for care the next morning therefore counts as late.
    """
    return sum(is_business_day(date.fromordinal(d)) for d in range(given, service))
