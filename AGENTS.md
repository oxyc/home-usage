# Notes for agents

README.md says how to set up and update. Questions about usage are best answered with SQL on `usage.db`:

| Table | Columns |
|---|---|
| `hours` | `place`, `start` (local time, `YYYY-MM-DDTHH:MM`), `kwh` |
| `bills` | `place`, `due` (day), `pesos` |
| `ute_status` | `place`, `read_at`, `tariff` (TRS simple, TRD doble, TRT triple), `peak_start`, `bill_since`, `bill_kwh`, `bill_pesos` |
| `ute_complete` | `place`, once its whole history has been read |
| `internet` | `day`, `down_gb`, `up_gb` (decimal GB) |

```sh
sqlite3 usage.db "SELECT place, substr(start,1,10) day, round(sum(kwh),1) FROM hours GROUP BY place, day ORDER BY day DESC LIMIT 14"
```

- This repo is public. Never commit `config.json`, `usage.db` or `usage.html`, or put home names, addresses, account or
  ID numbers, or real usage in code, commits or screenshots. `example.png` has invented data.
- Don't delete `usage.db`: UTE doesn't keep old hours forever. It answers dates before its history with status 422.
- `insights.py` guesses who was home and when they cooked. Call these guesses when you answer from them. Hourly values
  can't tell a washing machine from a water heater, or a pump that stopped from something else that started.
- `pull_ute.py` can be run as often as you like. It reads the last 7 days again and everything newer.
- Omada shows internet use in 1024-based GB. The table has decimal GB, like Antel's limit. Omada counts everything through
  the router, so Antel's own count can differ.
