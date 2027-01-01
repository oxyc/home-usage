"""Saves the weather and the sea of now and the next days in weather.json, and what a US dollar costs in pesos in
dollar.json. Run it with python3; it needs nothing else.

The weather comes from https://open-meteo.com/, which is free for non-commercial use and needs no account. They only get
the coordinates in config.json, so round those. The dollar is the middle rate of https://github.com/fawazahmed0/exchange-api,
or what the exchange house in config.json gives, from https://cambio-uruguay.com/. Both are free and without an account
too. If it can't be had, the one from before stays.
"""

import json
import os
from datetime import date, timedelta
from pathlib import Path
from statistics import median
from urllib.parse import urlencode
from urllib.request import Request, urlopen

# On a server the personal files are apart from the code
DATA = Path(os.environ.get("HOME_USAGE_DATA", Path(__file__).parent))

# Our names for Open-Meteo's fields
HOURS = {
    "code": "weather_code", "degrees": "temperature_2m", "rain": "precipitation_probability", "wind": "wind_speed_10m",
    "uv": "uv_index", "light": "is_day",
}
DAYS = {
    "code": "weather_code", "min": "temperature_2m_min", "max": "temperature_2m_max",
    "rain": "precipitation_probability_max", "gusts": "wind_gusts_10m_max", "uv": "uv_index_max",
}


def ask(url, place, **fields):
    """Return Open-Meteo's answer for a place, given as [latitude, longitude]."""
    query = {"latitude": place[0], "longitude": place[1], "timezone": "America/Montevideo", "forecast_days": 7}
    query |= {part: ",".join(names) for part, names in fields.items()}
    with urlopen(f"{url}?{urlencode(query)}", timeout=20) as answer:
        return json.load(answer)


def rows(table, time, names):
    """Return a dictionary per hour or day, from Open-Meteo's list per field."""
    columns = [table["time"], *(table[name] for name in names.values())]
    return [dict(zip((time, *names), values)) for values in zip(*columns)]


def weather(place):
    air = ask(
        "https://api.open-meteo.com/v1/forecast", place,
        current=("temperature_2m", "weather_code", "wind_speed_10m"), hourly=HOURS.values(), daily=DAYS.values(),
    )
    # Away from the coast every value is null
    sea = ask("https://marine-api.open-meteo.com/v1/marine", place, current=("sea_surface_temperature", "wave_height"))
    now, sea_now = air["current"], sea["current"]
    return {
        "at": now["time"],
        "now": {"code": now["weather_code"], "degrees": now["temperature_2m"], "wind": now["wind_speed_10m"]},
        "sea": {"degrees": sea_now["sea_surface_temperature"], "waves": sea_now["wave_height"]},
        "hours": rows(air["hourly"], "hour", HOURS),
        "days": rows(air["daily"], "day", DAYS),
    }


def middle_rate():
    with urlopen("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json", timeout=20) as answer:
        rates = json.load(answer)
    return {"day": rates["date"], "pesos": rates["usd"]["uyu"]}


def house_rate(name, house, cut):
    """Return what an exchange house gives for a dollar on each day of half a year, and how much it takes.

    Half of the gap between its two prices is what it takes from the middle rate. cut is for who always pays less than
    that, as a part of the rate. On some days the gap is smaller for everyone.
    """
    # Their public API is for programs, but it wants one that says what it is
    url = f"https://api.cambio-uruguay.com/evolution/{house}/USD?period=6"
    with urlopen(Request(url, headers={"User-Agent": "exchange-rate-reader/1.0"}), timeout=20) as answer:
        found = [row for row in json.load(answer)["evolution"] if row.get("buy") and row.get("sell", 0) >= row["buy"]]
    days = []
    for row in found:
        middle = (row["buy"] + row["sell"]) / 2
        takes = (row["sell"] - row["buy"]) / 2 / middle
        days.append([row["date"][:10], round(middle * (1 - min(takes, cut or takes)), 2), round(takes, 4)])
    if not days or days[-1][0] < (date.today() - timedelta(days=3)).isoformat():
        raise ValueError(f"{name} has no new rate")
    day, pesos, takes = days[-1]
    # Who always pays less than what is published only has a better day when it goes below that
    usual = min(median(row[2] for row in days), cut or 1)
    return {"day": day, "pesos": pesos, "from": name, "takes": takes, "usual": usual, "days": days}


def dollar(config):
    if not config:
        return middle_rate()
    try:
        return house_rate(config["name"], config["house"], config.get("cut"))
    except (OSError, ValueError, KeyError) as error:
        print(f"No rate of {config['name']}, so the middle one: {error}")
        rate = middle_rate()
        return rate | {"pesos": round(rate["pesos"] * (1 - config.get("cut", 0)), 2)}


settings = json.loads((DATA / "config.json").read_text())
places = settings.get("weather", {})
(DATA / "weather.json").write_text(json.dumps({home: weather(place) for home, place in places.items()}))
try:
    (DATA / "dollar.json").write_text(json.dumps(dollar(settings.get("dollar"))))
except (OSError, ValueError, KeyError) as error:
    print(f"No new dollar: {error}")
