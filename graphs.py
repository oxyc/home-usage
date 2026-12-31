"""Builds usage.html from usage.db and config.json. Run it with python3; it needs nothing else."""

from datetime import datetime
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "ha-ute-usage/custom_components/ute_usage"))
from bands import band  # noqa: E402

VAT = 1.22
# Pesos before VAT. "fixed" is per month and has no VAT. The charge for contracted power is left out:
# it is the same on every tariff.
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
NAMES = {"TRD": "doble horario", "TRT": "triple horario"}
PEAKS = (17, 18, 19)


def prices(day):
    """Return the prices of a day's year, or of the nearest year with known ones."""
    return PRICES[min(max(day[:4], min(PRICES)), max(PRICES))]


def compare(hours):
    """Return what the usage of one month costs on each tariff, with VAT and the fixed charge."""
    tariffs = prices(hours[0][0].isoformat())
    simple, below, left = tariffs["TRS"]["fixed"], 0, sum(kwh for _, kwh in hours)
    for limit, price in tariffs["TRS"]["steps"]:
        simple += min(left, limit - below) * price * VAT
        left, below = max(0, left - (limit - below)), limit

    def by_hour(tariff, peak):
        return tariff["fixed"] + sum(kwh * tariff[band(hour, peak)] * VAT for hour, kwh in hours)

    return [
        simple,
        min(by_hour(tariffs["TRD"], peak) for peak in PEAKS),
        *(by_hour(tariffs["TRT"], peak) for peak in PEAKS),
    ]


def home(db, place):
    status = db.execute(
        "SELECT read_at, tariff, peak_start, bill_since, bill_kwh, bill_pesos FROM ute_status WHERE place = ? ORDER BY read_at",
        (place,),
    ).fetchall()
    tariff = status[-1][1] if status[-1][1] in NAMES else "TRT"
    days, months = {}, {}
    for start, kwh in db.execute("SELECT start, kwh FROM hours WHERE place = ? ORDER BY start", (place,)):
        # The peak hours can change. Hours from before the first reading get the first known ones.
        peak = next((s[2] for s in reversed(status) if s[0][:10] <= start[:10]), status[0][2]) or 17
        hour = datetime.fromisoformat(start)
        day = days.setdefault(start[:10], {"kwh": [None] * 24, "band": [None] * 24, "cost": 0})
        day["kwh"][hour.hour] = round(kwh, 3)
        day["band"][hour.hour] = band(hour, peak)
        day["cost"] += kwh * prices(start)[tariff][band(hour, peak)] * VAT
        months.setdefault(start[:7], []).append((hour, kwh))
    return {
        "days": days,
        "tariff": NAMES[tariff],
        "months": {month: compare(hours) for month, hours in months.items()},
        "bills": db.execute("SELECT due, pesos FROM bills WHERE place = ? ORDER BY due", (place,)).fetchall(),
        "next": dict(zip(("since", "kwh", "pesos"), status[-1][3:])),
    }


def main():
    config = json.loads((HERE / "config.json").read_text())
    db = sqlite3.connect(HERE / "usage.db")
    saved = {place for (place,) in db.execute("SELECT DISTINCT place FROM hours")}
    data = {
        "made": datetime.now().strftime("%-d %b %Y, %H:%M"),
        "links": config["links"],
        "homes": {place: home(db, place) for place in config["homes"].values() if place in saved},
        "internet": {
            "home": config["internet"]["home"],
            "limit": config["internet"]["limit_gb"],
            "days": {
                day: {"down": down, "up": up}
                for day, down, up in db.execute("SELECT day, down_gb, up_gb FROM internet ORDER BY day")
            },
        },
    }
    page = (HERE / "page.html").read_text()
    text = json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    (HERE / "usage.html").write_text(page.replace("/*DATA*/null", text))
    print(HERE / "usage.html")


main()
