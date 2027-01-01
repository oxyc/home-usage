# Notes for agents

README.md says how to set up and update. Questions about usage are best answered with SQL on `usage.db`:

| Table | Columns |
|---|---|
| `hours` | `place`, `start` (local time, `YYYY-MM-DDTHH:MM`), `kwh` |
| `bills` | `place`, `due` (day), `pesos` |
| `ute_status` | `place`, `read_at`, `tariff` (TRS simple, TRD doble, TRT triple), `peak_start`, `bill_since`, `bill_kwh`, `bill_pesos` |
| `ute_complete` | `place`, once its whole history has been read |
| `internet` | `day`, `down_gb`, `up_gb` (decimal GB) |
| `water` | `place`, `since`, `until` (days the meter was read), `m3` (whole m³), `real` (0 if OSE estimated it) |
| `water_bills` | `place`, `issued`, `due`, `pesos`, `paid` |
| `water_cuts` | `place`, `notice` (the end of its address on ose.com.uy), `planned`, `since`, `until` (local time), `area`, `why` |

```sh
sqlite3 usage.db "SELECT place, substr(start,1,10) day, round(sum(kwh),1) FROM hours GROUP BY place, day ORDER BY day DESC LIMIT 14"
```

Once it runs on a server, `usage.db` there is the newest one and the Mac's is an old copy. Ask the server:

```sh
ssh root@<server> 'incus exec home-usage -T -- sqlite3 -readonly /var/lib/home-usage/usage.db "SELECT max(start) FROM hours"'
ssh root@<server> incus exec home-usage -- journalctl -u home-usage -n 30 --no-pager   # how the last updates went
ssh root@<server> incus exec home-usage -- systemctl start home-usage                  # update now
```

- What is pushed to `main`, here or in ha-ute-usage, runs on the server within the hour, with the logins of UTE and OSE.
  Test before pushing. For a change now: `systemctl start home-usage-code` in the container.
- `config.json` and `icons/` only reach the server with `deploy/install.sh`, from the Mac.
- This repo is public. Never commit `config.json`, `usage.db`, `weather.json`, `groceries.json`, `elsewhere.json`, `prices.json`, `money.json`, `accounts.json`, `dollar.json`, `usage.html` or `money.html`, or put
  home names, addresses, account or ID numbers, receipts, shops or real usage in code, commits or screenshots.
  `example.png` and `example-money.png` have invented data.
- `graphs.py` builds two pages, each as one file: `page.html` becomes `usage.html` and `page-money.html` becomes
  `money.html`. `shared.css` and `shared.js` go into both, so each page has to define `drawAll()` and `route()`.
  A chart needs the width of its card, so the money page only draws the tab that is shown: put a new card's function in `TABS`.
- `money.py` does all the arithmetic about money, for both pages. Totals have to add up to `money.json` plus the bills in
  `usage.db`, each bill once. What is in `fixed` in `config.json` was never seen as a payment, so keep it out of them.
- What a company pays (`company` in `config.json` and `accounts.json`) is its own money. Keep it out of every total of the
  people who live here, on both pages.
- `accounts.json` is made on the Mac from the bank's exports, once a month, and copied to the server. Only what the page
  needs goes there, so no account numbers and no list of movements.
- Lines with `account` in `money.json` were paid from an account whose balance isn't in `accounts.json`. They are spending,
  but never part of the forecast.
- The forecast only has what is known or comes back every month. Don't add a buffer or a guess for other purchases.
- On the server, the host replaces `groceries.json`, `elsewhere.json` and `money.json` each morning before 06:30, and `money.json` also at
  15:15 and 18:15, because offers for changing dollars come by e-mail in the afternoon (roles
  `start_page_groceries`, which reads the receipts in Gondola, and `start_page_money` in https://github.com/oxyc/homelab).
  `prices.json` comes at 06:20 and again at 13:40, because Gondola needs hours to read the prices of the day.
- Don't delete `usage.db`: UTE doesn't keep old hours forever. It answers dates before its history with status 422.
- `insights.py` guesses who was home and when they cooked. Call these guesses when you answer from them. Hourly values
  can't tell a washing machine from a water heater, or a pump that stopped from something else that started.
- `pull_ute.py` can be run as often as you like. It reads the last 7 days again and everything newer.
- OSE has one number per month, in whole m³, and no more than the last 12 months and 5 bills. `pull_ose.py` needs its login
  only with `--account`, and tries it once per run, because a wrong password again and again could lock the account.
- Omada shows internet use in 1024-based GB. The table has decimal GB, like Antel's limit. Omada counts everything through
  the router, so Antel's own count can differ.
