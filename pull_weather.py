"""Saves the weather and the sea of now and the next days in weather.json. Run it with python3; it needs nothing else.

It comes from https://open-meteo.com/, which is free for non-commercial use and needs no account. They only get the
coordinates in config.json, so round those.
"""

import json
import os
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import urlopen

# On a server the personal files are apart from the code
DATA = Path(os.environ.get("HOME_USAGE_DATA", Path(__file__).parent))
DAYS = 3


def ask(url, place, now, daily):
    """Return Open-Meteo's answer for a place, given as [latitude, longitude]."""
    query = {"latitude": place[0], "longitude": place[1], "current": now, "daily": daily}
    with urlopen(f"{url}?{urlencode(query)}&timezone=America/Montevideo&forecast_days={DAYS}", timeout=20) as answer:
        return json.load(answer)


def weather(place):
    air = ask(
        "https://api.open-meteo.com/v1/forecast", place, "temperature_2m,weather_code,wind_speed_10m",
        "weather_code,temperature_2m_min,temperature_2m_max,precipitation_probability_max,wind_gusts_10m_max,uv_index_max",
    )
    # Away from the coast every value is null
    sea = ask("https://marine-api.open-meteo.com/v1/marine", place, "sea_surface_temperature,wave_height", "wave_height_max")
    now, sea_now = air["current"], sea["current"]
    return {
        "at": now["time"],
        "now": {"code": now["weather_code"], "degrees": now["temperature_2m"], "wind": now["wind_speed_10m"]},
        "sea": {"degrees": sea_now["sea_surface_temperature"], "waves": sea_now["wave_height"]},
        "days": [
            dict(zip(("day", "code", "min", "max", "rain", "gusts", "uv"), values))
            for values in zip(*(air["daily"][key] for key in (
                "time", "weather_code", "temperature_2m_min", "temperature_2m_max", "precipitation_probability_max",
                "wind_gusts_10m_max", "uv_index_max",
            )))
        ],
    }


places = json.loads((DATA / "config.json").read_text()).get("weather", {})
(DATA / "weather.json").write_text(json.dumps({home: weather(place) for home, place in places.items()}))
