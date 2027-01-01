"""Saves the weather and the sea of now and the next days in weather.json, and what a US dollar costs in pesos in
dollar.json. Run it with python3; it needs nothing else.

The weather comes from https://open-meteo.com/, which is free for non-commercial use and needs no account. They only get
the coordinates in config.json, so round those. The dollar comes from https://github.com/fawazahmed0/exchange-api, free
and without an account too. If it can't be had, the one from before stays.
"""

import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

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


def dollar():
    with urlopen("https://cdn.jsdelivr.net/npm/@fawazahmed0/currency-api@latest/v1/currencies/usd.json", timeout=20) as answer:
        rates = json.load(answer)
    return {"day": rates["date"], "pesos": rates["usd"]["uyu"]}


places = json.loads((DATA / "config.json").read_text()).get("weather", {})
(DATA / "weather.json").write_text(json.dumps({home: weather(place) for home, place in places.items()}))
try:
    (DATA / "dollar.json").write_text(json.dumps(dollar()))
except (OSError, ValueError, KeyError) as error:
    print(f"No new dollar: {error}")
