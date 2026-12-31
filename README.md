# Home usage

A start page for home: links to your apps, and graphs of your electricity from [UTE](https://www.ute.com.uy/) and your
internet use, in Uruguay. Everything is stored in one SQLite file that you keep, so you can also ask it anything with
SQL.

![The page with invented data](example.png)

It shows:

- Usage per day or month, split into *valle*, *llano* and *punta*
- Every hour of every day, which makes it easy to spot something that runs all day
- Any single day, split into what runs for hours (a pool pump, a fridge) and what comes and goes (cooking, washing)
- When somebody was home, and about when lunch and dinner were cooked. It guesses this from the usage alone
- What stands out, such as how much is used while nobody is home
- What each UTE tariff would have cost for the same usage, month by month
- Your past UTE bills and the next one so far
- Internet use per day, and how much of your monthly limit is gone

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
   - `internet`: which home it belongs to, and the monthly limit.
   - `links`: the apps at the top. One without a `url` is shown as not ready. `icon` is `home`, `camera`, `play`,
     `basket`, `wifi`, `bolt` or `globe`, or the path of a picture, such as `icons/films.png`. Git ignores `icons/`.
3. Save your UTE login in the keychain. The user name is your cédula, or the RUT for a company, without dots or
   dashes. It asks for the password:

   ```sh
   security add-generic-password -U -s home-usage-ute -a <user name> -w
   ```

## Update

```sh
uv run pull_ute.py   # the first time takes several minutes, later ones seconds
python3 graphs.py    # builds usage.html
```

Internet use has no script yet. Add the days yourself, for example from your router's monthly report:

```sh
sqlite3 usage.db "CREATE TABLE IF NOT EXISTS internet (day TEXT PRIMARY KEY, down_gb REAL, up_gb REAL)"
sqlite3 usage.db "INSERT OR REPLACE INTO internet VALUES ('2026-12-31', 12.5, 1.2)"
```

## On a server and your phone

`deploy/` runs it in a small container on a server with [Incus](https://linuxcontainers.org/incus/), and everything
updates by itself: the newest hours from UTE every morning, and new code from GitHub within the hour.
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

3. It ends with the command that asks for the UTE login. The login is saved in the container, only for this job.
4. Open `https://<server>.<tailnet>.ts.net/` in Safari on the phone, then Share → Add to Home Screen.

From then on the server has the newest `usage.db`. Run `install.sh` again after changing `config.json` or `icons/`,
which aren't on GitHub.

If you forked this, change the addresses in `deploy/provision.sh`. Whoever can push to that repo can run code where your
UTE login is.

## Good to know

- `usage.db`, `usage.html` and `config.json` show when you're home, so Git ignores them. Don't put the page on a public
  address.
- UTE publishes hours about a day late. How far back it goes depends on the meter, from months to more than four years.
  What you have saved stays in `usage.db`.
- Prices are in `graphs.py`, from 2025 on. UTE changes them every January. Older usage is shown without a cost.
- The page warns at the top when nothing new has come from UTE for a few days.
- The password is only sent to UTE's own login address. This only reads.
- UTE doesn't document this data and can change or close it without notice. This project is not affiliated with UTE.
