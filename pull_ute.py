# /// script
# requires-python = "==3.12.*"
# dependencies = ["aiohttp", "certifi"]
# ///
"""Saves UTE's hourly usage in usage.db. The first run takes minutes, later ones only fetch what is new.

The login comes from the Mac's keychain, or on a server from a file that --login asks for and saves (see README.md).
It goes only to UTE.
"""

import asyncio
from contextlib import asynccontextmanager, closing
from datetime import date, datetime, timedelta
from getpass import getpass
import json
import os
from pathlib import Path
import re
import sqlite3
import ssl
import subprocess
import sys

import aiohttp
import certifi

sys.path.insert(0, str(Path(__file__).parent.parent / "ha-ute-usage/custom_components/ute_usage"))
import api  # noqa: E402

# On a server the personal files are apart from the code
DATA = Path(os.environ.get("HOME_USAGE_DATA", Path(__file__).parent))
DB = DATA / "usage.db"
# Only on a server: the user name and the password, a line each. deploy/provision.sh makes the folder.
LOGIN = Path("/etc/home-usage/ute-login")

# UTE can fill in or correct hours later, so the last days are always read again
REREAD = timedelta(days=7)
# UTE needs up to a second for each day, so a request for many days could time out
STEP = timedelta(days=10)
# So many steps in a row without any usage mean that the meter's history starts later
EMPTY_STEPS = 6
# As many as the app asks for: three years
BILLS = 36

SCHEMA = """
CREATE TABLE IF NOT EXISTS hours (
    place TEXT, start TEXT, kwh REAL, PRIMARY KEY (place, start)
) WITHOUT ROWID;
CREATE TABLE IF NOT EXISTS ute_status (
    place TEXT, read_at TEXT, tariff TEXT, peak_start INTEGER, bill_since TEXT, bill_kwh REAL, bill_pesos REAL,
    PRIMARY KEY (place, read_at)
) WITHOUT ROWID;
-- By the day a bill is due. UTE doesn't say which month it is for.
CREATE TABLE IF NOT EXISTS bills (place TEXT, due TEXT, pesos REAL, PRIMARY KEY (place, due)) WITHOUT ROWID;
-- The places whose whole history has been read
CREATE TABLE IF NOT EXISTS ute_complete (place TEXT PRIMARY KEY) WITHOUT ROWID;
"""


def place_of(address):
    """Return the name that config.json gives a meter. The address itself is never saved."""
    homes = json.loads((DATA / "config.json").read_text())["homes"]
    for part, place in homes.items():
        if part.upper() in address.upper():
            return place
    raise SystemExit('A meter matches nothing in "homes" in config.json.')


@asynccontextmanager
async def signed_in(username, password):
    """Give a UTE client that is signed in."""
    connector = aiohttp.TCPConnector(ssl=ssl.create_default_context(cafile=certifi.where()))
    async with aiohttp.ClientSession(connector=connector) as session:
        client = api.UteClient(session, username, password)
        await client.login()
        yield client


async def pull(username, password, db_file=DB, say=print):
    """Add everything new to the database."""
    async with signed_in(username, password) as client:
        with closing(sqlite3.connect(db_file)) as db:
            db.executescript(SCHEMA)
            with api._ute_errors():
                addresses = {a["accountId"]: a["address"] for a in await client._request("GET", "accounts")}
            seen = set()
            for account in await client.accounts():
                with api._ute_errors():
                    services = await client._request("GET", f"accounts/{account.id}/services")
                service = next(s for s in services if s["amiPresent"])
                place = place_of(f"{addresses[account.id]} {service['address']}")
                if place in seen:
                    raise SystemExit(f'Two meters count as {place}. Tell them apart in "homes" in config.json.')
                seen.add(place)
                meter = account.meters[0]
                peak = meter.peak_start if service["tariff"] in ("TRD", "TRT") else None
                with api._ute_errors():
                    bills = await client._request("GET", f"invoices/{account.id}/{BILLS}") or []
                    bills = [(place, bill["expirationDate"][:10], bill["monthCharges"]) for bill in bills]
                with db:
                    db.executemany("INSERT OR REPLACE INTO bills VALUES (?, ?, ?)", bills)
                    db.execute(
                        "INSERT OR REPLACE INTO ute_status VALUES (?, ?, ?, ?, ?, ?, ?)",
                        (place, datetime.now().isoformat(timespec="seconds"), service["tariff"], peak,
                         account.since, account.kwh, account.cost),
                    )
                await _update(client, meter, db, place, say)
                first, last, count = db.execute(
                    "SELECT min(start), max(start), count(*) FROM hours WHERE place = ?", (place,)
                ).fetchone()
                say(f"{place}: {count} hours, from {first} to {last}.")


async def patient_pull(username, password, waits=(30, 300, 1800)):
    """Pull, and try again a few times, because home internet drops out now and then."""
    for wait in waits:
        try:
            return await pull(username, password)
        except api.InvalidLogin:
            raise  # Trying a wrong password again and again could lock the account
        except api.UteError as err:
            print(f"{err}. Trying again in {wait} seconds.", flush=True)
            await asyncio.sleep(wait)
    await pull(username, password)


async def _update(client, meter, db, place, say):
    """Add what is new, then go back in time until UTE has nothing older.

    Every step is saved and touches the one before, so a run that stopped continues without a gap.
    """
    day, today = timedelta(days=1), date.today()

    async def read(start, end):
        found = await client.hourly_usage(meter, start, end)
        with db:
            db.executemany(
                "INSERT OR REPLACE INTO hours VALUES (?, ?, ?)",
                [(place, hour.isoformat()[:16], kwh) for hour, kwh in found.items()],
            )
        return found

    oldest, newest = db.execute(
        "SELECT min(start), max(start) FROM hours WHERE place = ?", (place,)
    ).fetchone()
    if newest:
        start = date.fromisoformat(newest[:10]) - REREAD
        while start <= today:
            await read(start, min(start + STEP - day, today))
            start += STEP

    if db.execute("SELECT 1 FROM ute_complete WHERE place = ?", (place,)).fetchone():
        return
    end, empty = date.fromisoformat(oldest[:10]) if oldest else today, 0
    while empty < EMPTY_STEPS:
        try:
            found = await read(end - STEP + day, end)
        except api.UteError as err:
            if end == today or getattr(err.__cause__, "status", None) != 422:
                raise
            say(f"{place}: UTE refuses dates around {end}, so its history ends there.")
            break
        empty = 0 if found else empty + 1
        end -= STEP
    with db:
        db.execute("INSERT INTO ute_complete VALUES (?)", (place,))


async def ask_login():
    """Ask for the login, try it, and save it on the server if UTE accepts it."""
    username = input("UTE user name: ").strip()
    password = getpass("UTE password (nothing shows while you type): ")
    async with signed_in(username, password):
        LOGIN.write_text(f"{username}\n{password}\n")
        LOGIN.chmod(0o640)
    print("UTE accepts it. Saved.")


def saved_login():
    """Return the user name and password that the user saved."""
    if LOGIN.parent.is_dir():
        if not LOGIN.exists():
            raise SystemExit("The UTE login isn't saved yet. Run pull_ute.py --login.")
        return LOGIN.read_text().splitlines()
    item = ["security", "find-generic-password", "-s", "home-usage-ute"]
    details = subprocess.run(item, capture_output=True, text=True)
    if details.returncode:
        raise SystemExit("The UTE login isn't in the keychain yet. README.md says how to add it.")
    username = re.search(r'"acct"<blob>="(.*)"', details.stdout)[1]
    password = subprocess.run([*item, "-w"], capture_output=True, text=True, check=True).stdout
    return username, password.removesuffix("\n")


if __name__ == "__main__":
    try:
        asyncio.run(ask_login() if "--login" in sys.argv else patient_pull(*saved_login()))
    except api.UteError as err:
        raise SystemExit(f"Stopped: {err}")
