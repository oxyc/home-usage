# Home usage

A start page for home: links to your apps, and graphs of your electricity from [UTE](https://www.ute.com.uy/), your water
from [OSE](https://www.ose.com.uy/) and your internet use, in Uruguay. Everything is stored in one SQLite file that you
keep, so you can also ask it anything with SQL.

![The page with invented data](example.png)

It has one page per home, with a switch between them, and opens on the one you used last. It shows:

- What is worth a look: a bill that is due, a next bill that is much higher, an empty home that uses more than before,
  strong wind, or a date of your own, such as a tax with a discount
- The weather and the sea now, and the next seven days with gusts and UV. Tap a day for its hours.
- What you spent, and what is to pay soon, in a few lines that open the page about money
- A week, a month, a year or everything: usage, cost, and how it compares with the one before
- Every hour of every day, which makes it easy to spot something that runs all day
- What runs for hours (a pool pump, a fridge) and what comes and goes (cooking, washing), or *valle*, *llano* and *punta*
- Any single day, hour by hour
- When somebody was home, and about when lunch and dinner were cooked. It guesses this from the usage alone
- What lunch, dinner and the whole day used over time, in kWh and pesos
- What each UTE tariff would have cost for the same usage, month by month
- Your past UTE bills and the next one so far
- Water by month, whether the bill is paid, and OSE's water cuts in your town, also the planned ones
- Internet use per day, how much of your monthly limit is gone, and how many days until it starts over

The page about money is for everything that you pay, in both homes together. It shows:

- **Now**: the cash of the next 12 months if you buy nothing that wasn't planned. Its lowest point is what is free to spend.
  Then what is to pay until the same day of the next month: the bills that came, and with a forecast also those that normally come
- **Spending**: each month against a normal one, also day by day, and where it went, by group, by shop and down to every
  purchase. What is fixed every month, what is left of your instalments, what subscriptions cost a year and which changed
  their price, and what each trip cost
- **Groceries**: what food cost each month with delivery and eating out, what was on your receipts, what has probably run
  out, what of it is on offer today, what got dearer, and what the same would cost in the shops of another place
- **Company**, if you have one: what it pays, and the euros it exchanged for pesos. It is never a part of your own spending

![The page about money with invented data](example-money.png)

Money is in pesos, or in US dollars at today's rate if you pick **USD**. Both pages remember it.

## Set up

You need a smart meter (UTE's app shows hourly bars under **Mi consumo**), a Mac and [uv](https://docs.astral.sh/uv/).

1. Clone this next to [ha-ute-usage](https://github.com/oxyc/ha-ute-usage), which has the code that reads from UTE:

   ```sh
   git clone https://github.com/oxyc/ha-ute-usage
   git clone https://github.com/oxyc/home-usage
   cd home-usage
   ```

2. Copy `config.example.json` to `config.json` and fill it in:
   - `homes`: a part of the address that UTE has for the meter, such as the department, and the name you want to see.
     `""` matches every meter that nothing before it matched.
   - `drawings`: `flat` for a home that isn't a house.
   - `tariff_before`: only if a home changed tariff before you started. UTE only tells the one of now. For example
     `{"Beach house": "TRS"}`, with `TRS` for simple, `TRD` for doble and `TRT` for triple. Later changes are noticed.
   - `internet`: which home it belongs to, and the monthly limit.
   - `ose`: which home has water from OSE, and the department and the town as OSE writes them in its list of
     [water cuts](https://www.ose.com.uy/interrupciones/imprevistos). Leave it out if you don't want the water.
   - `weather`: latitude and longitude of each home. They go to [Open-Meteo](https://open-meteo.com/), so round them to
     one decimal. Leave it out if you don't want the weather.
   - `dates`: shown from 30 days before `due` until you tap Done. Done is remembered per phone or computer. `pesos` is
     optional, and counts in what is to pay soon.
   - `fixed`: what you pay every month without a bill or a card, such as a school or a club. Each has a `name`, and
     `pesos` or `usd` for a month. With a `day` of the month it is also in what is to pay soon. `until` is its last month,
     such as `"2027-11"`. These are your own numbers, so they never count as money that was spent. Leave out what is on
     the card or in `money.json`, or it counts twice.
   - `company`: the `name` of a company of yours, and the `bills` that it pays for you, named as on the page, such as
     `UTE Flat`. They are left out of your own spending. `expected` is what it pays once in a while, each with a `name`,
     a `due` day, and `pesos` or `usd`. Leave it all out if you have no company.
   - `dollar`: where you change dollars, to use that rate instead of the middle one. `house` is its name on
     [Cambio Uruguay](https://api.cambio-uruguay.com/), `name` is for the page. `cut` is for when you always pay less than
     what it publishes: 0.005 is half a percent. When it publishes less than you normally pay, the front page says so.
     Offers that it only sends by e-mail aren't in there, but can be in `money.json`. Optional.
   - `forecast`: for the cash of the next 12 months, which starts from the balance in `accounts.json`. `income` and
     `transfers` come back every month, each with a `name`, a `day`, and `pesos` or `usd`. `months` has the months with
     another amount. Income can be in `eur` instead, `months` too: it becomes dollars at the rate of the newest of the
     `exchanges` in `money.json`, less `fees_usd` for the way there. With `workdays` the `day` is when it is paid, and
     it arrives that many weekdays later; a weekend day is paid on the Monday after it. One income can have its `way`
     there instead, step by step, each with a `name`, its `workdays` after the one before, and a `note`: the page shows
     the next one's way, and the times of the newest one at the bank. `card_day` is when you pay the card. `groups` are the groups of `money.json` that you can't do
     without, such as groceries: they count with their usual amount. `bills` are bills that will change: the `name` on
     the page, the new `pesos` and the `first` month it is due. That counts until a bill of that month or later comes.
     `card` are instalments that aren't on a statement yet: `pesos` a month, `of` how many, and the `first` month.
   - `apart`: groups of `groceries.json` that aren't groceries for you, such as `["pets"]`. A receipt with the same pesos as a
     purchase moves them to their own group in the spending. Optional.
   - `links`: the apps at the top, after which the page adds one for the money page. One without a `url` is shown as not ready. `icon` is `home`, `camera`, `play`,
     `basket`, `wifi`, `bolt` or `globe`, or the path of a picture, such as `icons/films.png`. Git ignores `icons/`.
3. Save your UTE login in the keychain. The user name is your cédula, or the RUT for a company, without dots or
   dashes. It asks for the password:

   ```sh
   security add-generic-password -U -s home-usage-ute -a <user name> -w
   ```

## Update

```sh
uv run pull_ute.py       # the first time takes several minutes, later ones seconds
python3 pull_ose.py      # the newest water cuts
python3 pull_weather.py  # the page hides weather that is more than six hours old
python3 graphs.py        # builds usage.html and money.html
```

Internet use has no script yet. Add the days yourself, for example from your router's monthly report:

```sh
sqlite3 usage.db "CREATE TABLE IF NOT EXISTS internet (day TEXT PRIMARY KEY, down_gb REAL, up_gb REAL)"
sqlite3 usage.db "INSERT OR REPLACE INTO internet VALUES ('2026-12-31', 12.5, 1.2)"
```

Groceries come from `groceries.json`, a list of receipts with the oldest first. Without the file the pages don't show
them. Each line has a group, a product and its pesos. The group can be any words, `fees` for delivery, or `null`:

```json
[{"day": "2026-12-31", "pesos": 350, "lines": [["dairy", "Milk", 200], ["fees", "Delivery", 150]]}]
```

If you are about to move, `elsewhere.json` has what the same groceries cost there. All pesos are a month: first of every
receipt since `since`, then for each product what you paid and what it costs in each shop that sells it. Use usual prices,
because a shop can have everything cheaper for a day. `priced_since` is their first day. Leave out what has no price there.
Optional:

```json
{"where": "Beach town", "since": "2026-09-09", "priced_since": "2026-12-01", "pesos": 12000,
 "items": [{"name": "Milk", "times": 9, "pesos": 800, "shops": {"Corner shop": 860, "Big shop": 720}}]}
```

`prices.json` has which of your usual groceries are at their lowest price in a month, and what got dearer. `per` is the
unit if it isn't for one piece, and `buy` how many you have to take for that price. `off` are shops with nearly everything
cheaper than usual, as a part of their usual prices. In `dearer`, `n` products that are `part` of what you buy cost `ratio`
times what they did at `since`, and `same` of them cost the same. `without` is the ratio without the product in `most`,
which moved it most. The products have their price then and now. Everything in `dearer` is from `shop` in `place`, and
the offers are from `area`. Optional, and so are `dearer`, `buy` and an empty `offers`:

```json
{"day": "2026-12-31", "area": "Beach town", "shop": "Big shop", "place": "Big city",
 "offers": [{"what": "Tomatoes", "shop": "Corner shop", "pesos": 95, "usual": 148.5, "per": "kg"},
            {"what": "Coffee 250 g", "shop": "Big shop", "pesos": 210, "usual": 265, "per": null, "buy": 2}],
 "off": [["Corner shop", 0.9]],
 "dearer": {"since": "2026-07-04", "n": 64, "part": 0.48, "ratio": 1.04, "same": 31, "most": "Coffee 250 g", "without": 1.01,
            "products": [["Coffee 250 g", 210, 265], ["Olive oil 900 ml", 560, 520]]}}
```

Spending comes from `money.json`: card purchases and bills, oldest first, each in pesos with a group of your own, or
`null`. `until` is the closing day of the newest statement. Up to that day the pages take the card as complete, and after
it they only say what is known so far. Without the file they don't show spending:

```json
{"until": "2026-12-11", "spends": [
  {"day": "2026-12-10", "pesos": 120, "group": "snacks", "what": "Kiosk"},
  {"day": "2026-12-10", "pesos": 820, "group": "online", "what": "Lamp shop", "usd": 20.4},
  {"day": "2026-12-11", "pesos": 3240, "group": "home", "what": "Washing machine, instalments", "part": [9, 12]}
]}
```

What left your bank accounts comes from `accounts.json`, up to and including the day in `until`. `paid` are your own
bills and fixed costs: one with the same name and pesos isn't shown as still to pay. It never adds to your spending.
`balance` is what your accounts had together at the end of `day`, in pesos and in dollars. `company` has what the
company paid, the euros it exchanged and the pesos that it has left. `eur` and the balances are optional. Without the
file only the company's bills are known, and there is no forecast:

```json
{"until": "2026-12-31", "balance": {"day": "2026-12-31", "pesos": 41000, "usd": 900},
 "paid": [{"day": "2026-12-28", "what": "UTE Beach house", "pesos": 3100}],
 "company": {"costs": [{"day": "2026-12-07", "what": "Social security", "pesos": 9800}],
             "exchanges": [{"day": "2026-12-22", "pesos": 21500, "eur": 500}], "balance": 12400}}
```

- `bills` and `subscriptions` are the groups that come back every month. So does anything that ends in `, instalments`.
- `part` is which instalment it is, and of how many. Without it the page can't tell what is left to pay.
- `usd` or `eur` is what a purchase cost in dollars or euros. `part`, `usd` and `eur` are optional.
- `account` is the name of another account that paid for it, like `"Travel bank"`. It counts as spending, but not in the
  forecast, which starts from the balance in `accounts.json`. Optional.
- `account`, next to `until`, is how that account is:
  `{"name": "Travel bank", "day": "2026-12-30", "until": "2027-06-30", "balances": {"EUR": 120, "USD": 1}}`. `day` is
  when it was last read, and `until` is when the bank wants a new approval for that. The front page says so two weeks
  before, or when nothing new has come for three days. Both pages say so when it has less than it paid in the last 30 days.
  Optional.
- `offers`, next to `until`, has the days on which the place where you change dollars buys and sells them at one price:
  `[{"from": "2026-12-21", "to": "2026-12-22"}]`. Optional.
- `exchanges`, next to `until`, has the euros that were changed to dollars, and what they became:
  `[{"day": "2026-12-23", "eur": 10000, "usd": 10670}]`. Income in euros in the forecast needs it. Optional. `moves` has
  the money that came `in` to that account and went `out`: `[{"day": "2026-12-23", "kind": "in", "eur": 10000}]`. Both
  can have the time, in `at`: `"2026-12-23T05:18"`. Optional too.
- A trip is found by itself: purchases in euros, or in dollars from another account, on five days or more with never more
  than four days between two. Travel that was paid up to four months before is a part of it. To give it a name, put
  `"trips": [{"from": "2026-02-14", "name": "Carnival"}]` with one of its days, or its month, in
  `config.json`. That also works for a trip to come, once something is paid for it.
- Bills of UTE and OSE come from `usage.db`. Ones called `UTE <home>` or `OSE <home>` here are the same bills, and count
  once.

## On a server and your phone

`deploy/` runs it in a small container on a server with [Incus](https://linuxcontainers.org/incus/), and everything
updates by itself: the newest hours from UTE and the water every morning, the weather and water cuts every hour, and new
code from GitHub within the hour.
[Tailscale](https://tailscale.com/) shows the page to your own devices only.

1. Make an empty Debian 13 container called `home-usage`, and serve the folder that the page ends up in.
   [homelab](https://github.com/oxyc/homelab) does both with Ansible (`incus_apps` and `ts_serve_folder`). By hand, on
   the server:

   ```sh
   incus launch images:debian/13 home-usage
   install -d -m 0700 /srv/home-usage
   tailscale serve --bg --https=443 /srv/home-usage
   ```

2. On the Mac, with your `config.json` and `usage.db` in this folder:

   ```sh
   deploy/install.sh root@<server>
   ```

3. It ends with the commands that ask for the UTE login and for the one of
   [OSE's site for customers](https://facturas.ose.com.uy/SGCv10WebClient/MenuServiciosAlCliente.faces), which has your
   water use and bills. They are saved in the container, only for this job.
4. Open `https://<server>.<tailnet>.ts.net/` in Safari on the phone, then Share → Add to Home Screen.

From then on the server has the newest `usage.db`. Run `install.sh` again after changing `config.json` or `icons/`,
which aren't on GitHub.

If you forked this, change the addresses in `deploy/provision.sh`. Whoever can push to that repo can run code where your
logins are.

## Good to know

- `usage.db`, `usage.html`, `money.html` and `config.json` show when you're home and what you pay, so Git ignores them.
  Don't put the pages on a public address.
- A normal month is the middle one of all full months, so one big purchase doesn't change it. A month that isn't over on
  the card is compared with the same days of the others. It takes three full months to tell what is normal.
- A big purchase is one that costs more than a tenth of a normal month.
- UTE publishes hours about a day late. How far back it goes depends on the meter, from months to more than four years.
  What you have saved stays in `usage.db`.
- Prices are in `graphs.py`, from 2025 on. UTE changes them every January. Older usage is shown without a cost.
- A home counts as lived in once somebody is home on 9 of the last 14 days. It stays so, also over a holiday, until you
  live in another home. There you see normal days and times away, and in a holiday home the visits. So when you move, the
  page changes by itself after about a week, and compares the new home with the one you lived in before.
- Costs are for the electricity with VAT. The fixed charge and the contracted power come on top.
- The page warns at the top when nothing new has come from UTE for a few days.
- OSE reads the meter once a month and counts whole m³, so there is nothing per day. Water use and bills need a server,
  because that is where the OSE login is saved.
- The passwords are only sent to UTE's and OSE's own login addresses. This only reads.
- UTE and OSE don't document this data and can change or close it without notice. This project is not affiliated with
  them.
