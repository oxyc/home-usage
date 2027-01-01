"""Builds usage.html and money.html from usage.db, config.json and the other files. Run it with python3; it needs nothing
else."""

import base64
from datetime import datetime
import json
import mimetypes
import os
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).parent
# On a server the personal files are apart from the code
DATA = Path(os.environ.get("HOME_USAGE_DATA", HERE))
sys.path.insert(0, str(HERE.parent / "ha-ute-usage/custom_components/ute_usage"))
from bands import band  # noqa: E402
import insights  # noqa: E402
import money  # noqa: E402

VAT = 1.22
# Pesos before VAT. "fixed" is per month and has no VAT. The charge for contracted power is left out:
# it is the same on every tariff. Before 2025 UTE's doble and triple prices were only published as pictures.
# 2025: https://portal.ute.com.uy/sites/default/files/docs/Pliego Tarifario Enero 2025.pdf
# 2026: https://www.impo.com.uy/bases/decretos/339-2025
# 2027: https://www.elobservador.com.uy/economia-y-empresas/ute-la-tarifa-consumo-basico-residencial-aumentara-casi-11-enero-n6068605
PRICES = {
    "2025": {
        "TRS": {"steps": [(100, 6.537), (600, 8.194), (float("inf"), 10.217)], "fixed": 315.0},
        "TRD": {"valle": 4.556, "llano": 4.556, "punta": 11.493, "fixed": 466.0},
        "TRT": {"valle": 2.400, "llano": 5.080, "punta": 11.493, "fixed": 466.0},
    },
    "2026": {
        "TRS": {"steps": [(100, 6.744), (600, 8.452), (float("inf"), 10.539)], "fixed": 324.9},
        "TRD": {"valle": 4.771, "llano": 4.771, "punta": 12.034, "fixed": 488.0},
        "TRT": {"valle": 2.443, "llano": 5.172, "punta": 12.034, "fixed": 488.0},
    },
    "2027": {
        "TRS": {"steps": [(100, 7.016), (600, 8.793), (float("inf"), 10.965)], "fixed": 341.5},
        "TRD": {"valle": 5.009, "llano": 5.009, "punta": 12.611, "fixed": 511.4},
        "TRT": {"valle": 2.650, "llano": 5.354, "punta": 12.611, "fixed": 511.4},
    },
}
NAMES = {"TRS": "simple", "TRD": "doble horario", "TRT": "triple horario"}
PEAKS = (17, 18, 19)
# On the newest days, what runs for hours also gets what it would cost now, to tell what it will cost if it goes on
RECENT = 14


def prices(day):
    """Return the prices of a day's year, or the newest known ones. None before the first known year."""
    return PRICES.get(min(day[:4], max(PRICES)))


def simple(kwh, tariff):
    """Return what a month's usage costs on the simple tariff, where it gets dearer in steps, with VAT."""
    pesos, below = 0, 0
    for limit, price in tariff["steps"]:
        pesos += max(0, min(kwh, limit) - below) * price * VAT
        below = limit
    return pesos


def compare(hours):
    """Return what the usage of one month costs on each tariff, with VAT and the fixed charge."""
    tariffs = prices(hours[0][0].isoformat())

    def by_hour(tariff, peak):
        return tariff["fixed"] + sum(kwh * tariff[band(hour, peak)] * VAT for hour, kwh in hours)

    return [
        tariffs["TRS"]["fixed"] + simple(sum(kwh for _, kwh in hours), tariffs["TRS"]),
        min(by_hour(tariffs["TRD"], peak) for peak in PEAKS),
        *(by_hour(tariffs["TRT"], peak) for peak in PEAKS),
    ]


def day_cost(day, kwh, month_kwh, tariff, peak, known):
    """Return the price band of each hour, and the pesos of each band with VAT (None if the prices aren't known)."""
    if tariff == "TRS":
        # The steps count the whole month, so each kWh gets the month's average price
        average = known and month_kwh and simple(month_kwh, known["TRS"]) / month_kwh
        return ["simple"] * 24, known and {"simple": sum(v or 0 for v in kwh) * average}
    bands = [band(datetime.fromisoformat(f"{day}T{h:02}:00"), peak) for h in range(24)]
    if not known:
        return bands, None
    cost = {name: 0 for name in ("valle", "llano", "punta")}
    for name, used in zip(bands, kwh):
        cost[name] += (used or 0) * known[tariff][name] * VAT
    return bands, cost


def read_hours(db, place):
    """Return {day: 24 kWh values, None where one is missing}."""
    usage = {}
    for start, kwh in db.execute("SELECT start, kwh FROM hours WHERE place = ? ORDER BY start", (place,)):
        usage.setdefault(start[:10], [None] * 24)[int(start[11:13])] = round(kwh, 3)
    return usage


def home(db, place, usage, lived, tariff_before):
    status = db.execute(
        "SELECT read_at, tariff, peak_start, bill_since, bill_kwh, bill_pesos FROM ute_status WHERE place = ? ORDER BY read_at",
        (place,),
    ).fetchall()
    tariff, peak_now = status[-1][1] if status[-1][1] in NAMES else "TRT", status[-1][2] or 17
    months = {}
    for day, kwh in usage.items():
        hours = [(datetime.fromisoformat(f"{day}T{h:02}:00"), v) for h, v in enumerate(kwh) if v is not None]
        months.setdefault(day[:7], []).extend(hours)
    days, today = {}, datetime.now().date().isoformat()
    for day, kwh in usage.items():
        # The tariff and the peak hours can change. UTE only tells the ones of now, so days from before the first
        # reading get the first known ones, unless config.json knows better.
        then = next((s[1:3] for s in reversed(status) if s[0][:10] <= day), (tariff_before or status[0][1], status[0][2]))
        month = sum(used for _, used in months[day[:7]])
        bands, cost = day_cost(day, kwh, month, then[0] if then[0] in NAMES else tariff, then[1] or 17, prices(day))
        days[day] = {
            "kwh": kwh,
            "bands": "".join(name[0] for name in bands),
            "cost": cost and {name: round(pesos, 1) for name, pesos in cost.items()},
            "steady": insights.steady(kwh),
            "home": insights.is_home(kwh),
            "lunch": insights.meal(kwh, insights.LUNCH, insights.AROUND_LUNCH),
            "dinner": insights.meal(kwh, insights.DINNER, insights.AROUND_DINNER),
        }
    for day in list(days)[-RECENT:]:
        month = sum(used for _, used in months[day[:7]])
        _, cost = day_cost(day, days[day]["steady"], month, tariff, peak_now, prices(today))
        days[day]["now"] = round(sum(cost.values()), 1)

    def is_lived_in(day):
        return any(first <= day and (last is None or day <= last) for first, last in lived)

    return {
        "days": days,
        "tariff": NAMES[tariff],
        "peak": peak_now,
        "lived": lived,
        # A list of the visits for when it was a holiday home, and of the times away for when people lived there
        "stays": [stay for stay in insights.stays(usage) if not is_lived_in(stay["first"])],
        "empty": [run for run in insights.runs(usage, False) if run["first"] != run["last"] and is_lived_in(run["last"])],
        "months": {month: compare(hours) for month, hours in months.items() if prices(month)},
        "bills": db.execute("SELECT due, pesos FROM bills WHERE place = ? ORDER BY due", (place,)).fetchall(),
        "next": dict(zip(("since", "kwh", "pesos"), status[-1][3:])),
    }


def has_table(db, name):
    return bool(db.execute("SELECT 1 FROM sqlite_master WHERE name = ?", (name,)).fetchone())


def water(db, home):
    """Return the months, the bills and the newest water cuts from OSE, all with the oldest first."""
    def rows(query):
        return db.execute(query, (home,)).fetchall()

    return {
        "home": home,
        "months": rows("SELECT since, until, m3, real FROM water WHERE place = ? ORDER BY until"),
        "bills": rows("SELECT issued, due, pesos, paid FROM water_bills WHERE place = ? ORDER BY issued, due"),
        "cuts": rows("SELECT since, until, area, why FROM water_cuts WHERE place = ? ORDER BY since DESC LIMIT 8")[::-1],
    }


def picture(link):
    """Return a link with its picture inside, if it has one, so that the page stays one file."""
    path = DATA / link.get("icon", "")
    if not path.is_file():
        return link
    kind = mimetypes.guess_type(path)[0]
    return {**link, "icon": f"data:{kind};base64,{base64.b64encode(path.read_bytes()).decode()}"}


def read(name, otherwise):
    """Return what is in a file that can be missing."""
    path = DATA / name
    return json.loads(path.read_text()) if path.exists() else otherwise


def write(template, name, data):
    """Save a page as one file, with its data and what both pages need inside."""
    page = (HERE / template).read_text()
    for shared in ("shared.css", "shared.js"):
        page = page.replace("/*SHARED*/", (HERE / shared).read_text().strip(), 1)
    text = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    (DATA / name).write_text(page.replace("/*DATA*/null", text))
    print(DATA / name)


def main():
    config = json.loads((DATA / "config.json").read_text())
    db = sqlite3.connect(DATA / "usage.db")
    saved = {place for (place,) in db.execute("SELECT DISTINCT place FROM hours")}
    before = config.get("tariff_before", {})
    usage = {place: read_hours(db, place) for place in config["homes"].values() if place in saved}
    lived = insights.lived_in(usage)
    dollar, receipts, today = read("dollar.json", None), read("groceries.json", []), datetime.now().date().isoformat()
    # pull_ose.py makes the tables of the water
    has_water = "ose" in config and has_table(db, "water")
    accounts, card = read("accounts.json", {}), read("money.json", {})
    if dollar:
        dollar["offers"] = card.get("offers", [])
    spent = money.build(
        card, db.execute("SELECT place, due, pesos FROM bills").fetchall(),
        db.execute("SELECT place, due, pesos, paid FROM water_bills").fetchall() if has_water else [],
        accounts, config, dollar and dollar["pesos"], today, receipts,
    )
    made = datetime.now().strftime("%-d %b %Y, %H:%M")
    data = {
        "made": made,
        "links": [picture(link) for link in config["links"]],
        "dates": config.get("dates", []),
        "weather": read("weather.json", {}),
        "money": money.summary(spent, receipts, today),
        # The front page only needs the rate of today
        "dollar": dollar and {key: value for key, value in dollar.items() if key != "days"},
        "water": water(db, config["ose"]["home"]) if has_water else None,
        "homes": {
            place: {
                **home(db, place, usage[place], lived[place], before.get(place)),
                # The due days of the bills that left a bank account already
                "settled": sorted(due for _, due in money.settled([
                    {"what": f"UTE {place}", "day": due, "pesos": pesos}
                    for due, pesos in db.execute("SELECT due, pesos FROM bills WHERE place = ?", (place,))
                ], money.payments(accounts))),
                "drawing": config.get("drawings", {}).get(place, "house"),
            }
            for place in usage
        },
        "internet": {
            "home": config["internet"]["home"],
            "limit": config["internet"]["limit_gb"],
            "days": {
                day: {"down": down, "up": up}
                for day, down, up in db.execute("SELECT day, down_gb, up_gb FROM internet ORDER BY day")
            },
        },
    }
    write("page.html", "usage.html", data)
    links = [{"name": link["name"], "url": link["url"]} for link in config["links"] if "url" in link]
    write("page-money.html", "money.html", {"made": made, "links": links, "money": spent, "receipts": receipts, "elsewhere": money.elsewhere(read("elsewhere.json", None)), "dollar": dollar, "prices": read("prices.json", None)})


main()
