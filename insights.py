"""Works out from the hourly usage when somebody was home, and when they probably cooked.

A pool pump or a fridge runs for hours. People don't: a day with somebody home has at least one hour far above the
day's middle one, and not only because of something that runs for hours. All of this is a good guess, not a fact.

Everything here takes days as {day: 24 kWh values, None where one is missing}.
"""

from datetime import date, timedelta
from statistics import median

# kWh that the highest hour of a day must be above the middle one for somebody to be home
SOMEBODY = 0.5
# kWh in an hour, apart from what runs for hours, that somebody must have caused
ACTIVE = 0.3
# kWh that a meal must stand out from the hours around it
MEAL = 0.25
# kWh above the quietest hour that still counts as nobody doing anything
QUIET = 0.15
LUNCH, AROUND_LUNCH = range(12, 15), range(10, 18)
DINNER, AROUND_DINNER = range(19, 22), range(17, 24)


def steady(kwh):
    """Return the part of each hour that lasts three hours or more, such as a pool pump or a fridge."""
    kwh = [v or 0 for v in kwh]
    low = [min(kwh[max(0, h - 1):h + 2]) for h in range(24)]
    return [max(low[max(0, h - 1):h + 2]) for h in range(24)]


def rest(kwh):
    """Return the part of each hour that comes and goes."""
    return [(v or 0) - s for v, s in zip(kwh, steady(kwh))]


def is_home(kwh):
    """Return whether somebody was home on a day, or None if too many hours are missing."""
    known = [v for v in kwh if v is not None]
    if len(known) < 20:
        return None
    return max(known) - median(known) >= SOMEBODY and max(rest(kwh)) >= ACTIVE


def meal(kwh, hours, around):
    """Return the hour that somebody probably cooked in, if one stands out."""
    if any(kwh[h] is None for h in around):
        return None
    best = max(hours, key=lambda h: kwh[h])
    return best if kwh[best] - median(kwh[h] for h in around) >= MEAL else None


def runs(days, home):
    """Return the first and last day of each run of days with somebody home (or, with False, nobody)."""
    found = []
    for day in sorted(days):
        if is_home(days[day]) is not home:
            continue
        if found and found[-1]["last"] == _shift(day, -1):
            found[-1]["last"] = day
        else:
            found.append({"first": day, "last": day})
    return found


def stays(days):
    """Return the runs of days with somebody home, with about when they came and left."""
    found = runs(days, True)
    for stay in found:
        stay["came"] = _came(days[stay["first"]])
        stay["last"], stay["left"] = _left(days, stay["last"])
    return found


def _shift(day, by):
    return (date.fromisoformat(day) + timedelta(days=by)).isoformat()


def _came(kwh):
    """Return the first hour that somebody must have caused."""
    return next(h for h, v in enumerate(rest(kwh)) if v >= ACTIVE)


def _left(days, day):
    """Return the day and hour of the first two quiet daytime hours after the last day's highest one."""
    known = [v for v in days[day] if v is not None]
    limit, start = min(known) + QUIET, days[day].index(max(known)) + 1
    for d, first in ((day, max(start, 7)), (_shift(day, 1), 7)):
        kwh = days.get(d, [None] * 24)
        for h in range(first, 21):
            if None not in kwh[h:h + 2] and max(kwh[h:h + 2]) <= limit:
                return d, h
    return day, None
