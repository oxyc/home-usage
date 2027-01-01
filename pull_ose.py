"""Saves what OSE, the water company, has in usage.db. Run it with python3; it needs nothing else.

Without an argument it gets the water cuts near home, which are public. With --account it also gets the use of each
month and the bills. Those need the login of OSE's site for customers, which --login asks for and saves. It goes only to
OSE, and this only reads.
"""

from contextlib import closing
from datetime import datetime
from getpass import getpass
import html
from html.parser import HTMLParser
from http.cookiejar import CookieJar
import json
import os
from pathlib import Path
import re
import sqlite3
import sys
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, build_opener, urlopen
from zoneinfo import ZoneInfo

# On a server the personal files are apart from the code
DATA = Path(os.environ.get("HOME_USAGE_DATA", Path(__file__).parent))
# The user name and the password, a line each. deploy/provision.sh makes the folder.
LOGIN = Path("/etc/home-usage/ose-login")
CUTS = "https://www.ose.com.uy/interrupciones"
ACCOUNT = "https://facturas.ose.com.uy/SGCv10WebClient"

SCHEMA = """
-- From one reading of the meter to the next, about a month. real is 0 if OSE estimated it.
CREATE TABLE IF NOT EXISTS water (place TEXT, since TEXT, until TEXT, m3 REAL, real INTEGER);
CREATE TABLE IF NOT EXISTS water_bills (place TEXT, issued TEXT, due TEXT, pesos REAL, paid INTEGER);
CREATE TABLE IF NOT EXISTS water_cuts (
    place TEXT, notice TEXT, planned INTEGER, since TEXT, until TEXT, area TEXT, why TEXT, PRIMARY KEY (place, notice)
) WITHOUT ROWID;
"""


def cuts(page):
    """Yield the towns, the path, the start, the end, the area and the reason of each water cut on a page."""
    def text(part, notice):
        found = re.search(rf'field-{part}">.*?field-content">(.*?)</div>', notice, re.S)
        return " ".join(html.unescape(re.sub("<[^>]*>", " ", found[1])).split()) if found else ""

    def time(before, notice):
        found = re.search(rf'{before}\s*<time datetime="([^"]+)"', notice)
        return found and datetime.fromisoformat(found[1]).astimezone(ZoneInfo("America/Montevideo")).strftime("%Y-%m-%dT%H:%M")

    for notice in page.split("views-field-title")[1:]:
        # There can be several, and some have a zone behind the name: PIRIAPOLIS (ZB)
        towns = html.unescape(re.search(r"Localidad:</span>([^<]*)", notice)[1])
        towns = re.sub(r" \([^)]*\)", "", towns).strip().split(", ")
        path = re.search(r'href="/interrupciones/([^"]+)"', notice)[1]
        # A few have no start. Those were published when the water was already off.
        since = time("Desde:</span>", notice) or time('publicación: </span><span class="field-content">', notice)
        until = time("Hasta:</span>", notice)
        if since and until:
            yield towns, path, since, until, text("zonaafectada", notice), text("motivo", notice)


def pull_cuts(db, home, department, town):
    """Save the newest water cuts of a town."""
    for kind in ("imprevistos", "programados"):
        query = urlencode({"field_avisodepartamentonombre_value": department})
        with urlopen(f"{CUTS}/{kind}?{query}", timeout=30) as answer:
            found = list(cuts(answer.read().decode()))
        if not found:
            raise SystemExit(f"No water cuts at all in {department}. OSE may have changed its page, {CUTS}/{kind}.")
        mine = [(home, path, kind == "programados", *rest) for towns, path, *rest in found if town in towns]
        with db:
            db.executemany("INSERT OR REPLACE INTO water_cuts VALUES (?, ?, ?, ?, ?, ?, ?)", mine)


class Rows(HTMLParser):
    """The text in the cells of each row of each table. Of tables in tables, only the inner rows are right."""

    def __init__(self, page):
        super().__init__()
        self.rows, self.cells = [], []
        self.feed(page)

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.cells = []
        elif tag == "td":
            self.cells.append("")

    def handle_data(self, data):
        if self.cells:
            self.cells[-1] = f"{self.cells[-1]} {data}".strip()

    def handle_endtag(self, tag):
        if tag == "tr":
            self.rows.append(self.cells)
            self.cells = []


def day(text):
    """Return a date such as 31/12/2026 as 2026-12-31, or None if it isn't one."""
    try:
        return datetime.strptime(text, "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None


def number(text):
    return float(text.replace(",", ""))


def water(page):
    """Return the start, the end, the m³ and whether the meter was really read, for each month on the page."""
    rows = [cells for cells in Rows(page).rows if len(cells) == 6 and day(cells[0]) and cells[3] == "Volumen Agua"]
    return sorted((day(since), day(until), number(m3), how == "Real") for since, until, _, _, m3, how in rows)


def bills(page):
    """Return the day it was sent, the day it is due, the pesos and whether it is paid, for each bill on the page."""
    rows = [cells[-4:] for cells in Rows(page).rows if len(cells) == 8 and day(cells[-1])]
    return sorted((day(issued), day(due), number(pesos), state == "Paga") for pesos, state, issued, due in rows)


def account(username, password):
    """Sign in, and return the months and the bills."""
    browser = build_opener(HTTPCookieProcessor(CookieJar()))

    def read(path, form=None):
        with browser.open(f"{ACCOUNT}/{path}.faces", form and urlencode(form, encoding="iso-8859-1").encode(), 60) as answer:
            return answer.read().decode("iso-8859-1")

    start = read("MenuServiciosAlCliente")
    read("MenuServiciosAlCliente", {
        "formLogin": "formLogin", "formLogin:id_usuario": username, "formLogin:id_clave": password,
        "formLogin:entrar.x": 1, "formLogin:entrar.y": 1,
        "javax.faces.ViewState": re.search(r'name="javax.faces.ViewState"[^>]*value="([^"]*)"', start)[1],
    })
    # OSE answers a wrong password with its normal page, but then it doesn't open this one
    try:
        months = water(read("HistoricoDeConsumo"))
    except HTTPError:
        months = []
    if not months:
        raise SystemExit("OSE doesn't accept the login, or has changed its site.")
    return months, bills(read("FacturasNoPagas"))


def pull_account(db, home):
    """Save the use and the bills. What OSE shows replaces what was saved for the same time, because it can correct it."""
    months, sent = account(*LOGIN.read_text().splitlines())
    with db:
        db.execute("DELETE FROM water WHERE place = ? AND until > ?", (home, months[0][0]))
        db.executemany("INSERT INTO water VALUES (?, ?, ?, ?, ?)", [(home, *month) for month in months])
        if sent:
            db.execute("DELETE FROM water_bills WHERE place = ? AND issued >= ?", (home, sent[0][0]))
            db.executemany("INSERT INTO water_bills VALUES (?, ?, ?, ?, ?)", [(home, *bill) for bill in sent])
    print(f"{home}: {len(months)} months of water, up to {months[-1][1]}, and {len(sent)} bills.")


def ask_login():
    """Ask for the login, try it, and save it on the server if OSE accepts it."""
    username = input("OSE user name: ").strip()
    password = getpass("OSE password (nothing shows while you type): ")
    months, _ = account(username, password)
    LOGIN.write_text(f"{username}\n{password}\n")
    LOGIN.chmod(0o640)
    print(f"OSE accepts it, and has {len(months)} months of water. Saved.")


def main():
    if "--login" in sys.argv:
        return ask_login()
    ose = json.loads((DATA / "config.json").read_text()).get("ose")
    if not ose:
        return None
    with closing(sqlite3.connect(DATA / "usage.db")) as db:
        db.executescript(SCHEMA)
        if "--account" in sys.argv:
            if LOGIN.exists():
                pull_account(db, ose["home"])
            else:
                print("The OSE login isn't saved yet. Run pull_ose.py --login.")
        pull_cuts(db, ose["home"], ose["department"], ose["town"])


if __name__ == "__main__":
    main()
