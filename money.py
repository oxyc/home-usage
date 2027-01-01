"""Works out what the money page shows from card purchases, bills and fixed costs, all in pesos.

Everything on the card is known up to the closing day of the newest statement. Later days only have the bills and
purchases that came by email, so they are never compared with anything.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
import re
from statistics import median

# These groups come back every month by themselves. Instalments do too, whatever their group is.
MONTHLY = ("bills", "subscriptions")
INSTALMENTS = ", instalments"
# A single purchase above this part of a normal month is shown apart, because it says nothing about the other months
BIG = 0.1
# Fewer full months than this can't tell what is normal
ENOUGH = 3
# A bill that didn't come for longer than this has probably ended
ENDED = 62
AHEAD = 30


def shift(day, days):
    return (date.fromisoformat(day) + timedelta(days)).isoformat()


def month_end(month):
    return f"{month}-{monthrange(int(month[:4]), int(month[5:]))[1]:02}"


def next_month(month):
    return shift(month_end(month), 1)[:7]


def clean(name):
    """Return a name from a card statement without the payment service in front and the reference behind."""
    name = re.sub(r"^\w+\*", "", name).replace("*", " ")
    name = re.sub(r"(\.com\b|\().*$", "", name, flags=re.I)
    name = re.sub(r"\b(\w+) \1\b", r"\1", re.sub(r"\s+\d+$", "", name)).replace("'S", "'s").strip()
    return name if re.search(r"[^\W\d]", name) else "No name on the statement"


def merge(spends, electricity, water):
    """Return every purchase and bill once, the oldest first. Bills are (home, due day, pesos).

    The bills of UTE and OSE come from usage.db, which has them all. The ones in spends are left out if they are there.
    """
    first = spends[0]["day"] if spends else ""
    bills = [
        {"day": due, "pesos": pesos, "group": "bills", "what": f"{company} {home}", "kind": "monthly"}
        for company, rows in (("UTE", electricity), ("OSE", water)) for home, due, pesos in rows if pesos > 0 and due >= first
    ]

    def is_known(spend):
        return spend["group"] == "bills" and any(
            bill["what"].lower() == spend["what"].lower() and shift(bill["day"], -10) <= spend["day"] <= shift(bill["day"], 10)
            for bill in bills
        )

    lines = []
    for spend in spends:
        if is_known(spend):
            continue
        name, group = clean(spend["what"].removesuffix(INSTALMENTS)), spend["group"] or "other"
        # The card gives a part of the VAT back, by law. That isn't a shop.
        if re.match(r"reduc.*\biva\b", name, re.I):
            name, group = "VAT given back", "vat"
        line = {"day": spend["day"], "pesos": spend["pesos"], "group": group, "what": name}
        if spend["what"].endswith(INSTALMENTS):
            line["instalment"] = True
        if "instalment" in line or group in MONTHLY:
            line["kind"] = "monthly"
        lines.append(line | {key: spend[key] for key in ("part", "usd") if spend.get(key)})
    return sorted(lines + bills, key=lambda line: line["day"])


def total(lines, month, last=31):
    return sum(line["pesos"] for line in lines if line["day"][:7] == month and int(line["day"][8:]) <= last)


def read_months(lines, until):
    """Return the months up to the newest statement, and mark each line that is big for a normal month."""
    if not lines or lines[0]["day"] > until:
        return [], None
    names = [lines[0]["day"][:7]]
    while names[-1] < until[:7]:
        names.append(next_month(names[-1]))
    # The card's first statement starts somewhere in the first month
    full = [month for month in names[1:] if month_end(month) <= until]
    known = len(full) >= ENOUGH
    normal = median(total(lines, month) for month in full) if known else None
    for line in lines:
        if known and "kind" not in line and line["pesos"] > BIG * normal:
            line["kind"] = "big"
    groups = sorted({line["group"] for line in lines})
    months = []
    for month in names:
        whole, last = month_end(month) <= until, min(month_end(month), until)
        mine = [line for line in lines if line["day"][:7] == month and line["day"] <= last]
        # An unfinished month is compared with the same days of the full ones
        day = 31 if whole else int(last[8:])
        compare = known and month != names[0]
        rows = {}
        for group in groups:
            own = [line for line in lines if line["group"] == group]
            pesos = sum(line["pesos"] for line in mine if line["group"] == group)
            usual = median(total(own, other, day) for other in full) if compare else None
            if pesos or usual:
                rows[group] = [round(pesos, 2), usual and round(usual, 2)]
        months.append({
            "month": month, "first": mine[0]["day"] if month == names[0] else f"{month}-01", "last": last,
            "whole": whole and month != names[0], "pesos": round(sum(line["pesos"] for line in mine), 2),
            "normal": round(median(total(lines, other, day) for other in full), 2) if compare else None, "groups": rows,
        })
    return months, normal


def change(month):
    """Return the group that is furthest from a normal month."""
    rows = [(group, pesos - usual) for group, (pesos, usual) in month["groups"].items() if usual is not None]
    group, pesos = max(rows, key=lambda row: abs(row[1]), default=(None, 0))
    return {"group": group, "pesos": round(pesos, 2)} if pesos else None


def usual_bills(lines, until):
    """Return what comes back every month, in three months or more, each with its usual amount.

    Some months are missing for some bills, so their amounts are not the sum of a month.
    """
    found = defaultdict(list)
    for line in lines:
        if line["group"] in MONTHLY and "instalment" not in line:
            found[line["group"], line["what"]].append(line)
    bills = []
    for (group, what), mine in found.items():
        months = defaultdict(float)
        for line in mine:
            months[line["day"][:7]] += line["pesos"]
        if len(months) >= ENOUGH and mine[-1]["day"] >= shift(until, -ENDED):
            pesos = round(median(list(months.values())[-6:]), 2)
            bills.append({"group": group, "what": what, "pesos": pesos, "n": len(mine), "since": mine[0]["day"]})
    return sorted(bills, key=lambda bill: -bill["pesos"])


def instalments(lines, until):
    """Return the plans on the newest statement, and what is left of them on each of the next ones."""
    plans = [line for line in lines if "instalment" in line and shift(until, -25) < line["day"] <= until]
    left = [(line["pesos"], line["part"][1] - line["part"][0]) for line in plans if "part" in line]
    return {
        "n": len(plans), "pesos": round(sum(line["pesos"] for line in plans), 2),
        # Without the number of an instalment nobody knows when it ends
        "known": len(left) == len(plans),
        "ahead": [round(sum(pesos for pesos, n in left if n > k), 2) for k in range(max((n for _, n in left), default=0))],
    }


def own_costs(fixed, rate):
    """Return the monthly costs of config.json in pesos, or without pesos if there is no rate for the dollar."""
    return [
        {"what": cost["name"], "pesos": cost["pesos"] if "pesos" in cost else rate and round(cost["usd"] * rate, 2)}
        | {key: cost[key] for key in ("usd", "day", "until") if key in cost}
        for cost in fixed
    ]


def read_coming(lines, paid, costs, dates, plans, until, today):
    """Return what is known to be paid in the next days. Nothing here is a guess."""
    last = shift(today, AHEAD)
    coming = [
        {"day": line["day"], "what": line["what"], "pesos": line["pesos"], "kind": "bill"}
        for line in lines if line["group"] == "bills" and today <= line["day"] <= last and (line["what"], line["day"]) not in paid
    ]
    for cost in costs:
        for month in (today[:7], next_month(today[:7])) if "day" in cost else ():
            day = min(f"{month}-{cost['day']:02}", month_end(month))
            if today <= day <= last and month <= cost.get("until", month):
                coming.append({**cost, "day": day, "kind": "fixed"})
    coming += [
        {"day": item["due"], "what": item["name"], "pesos": item.get("pesos"), "kind": "date"}
        for item in dates if today <= item["due"] <= last
    ]
    # Statements close about a month apart. Only the next one counts, also if the last one is late.
    month = until[:7]
    for pesos in plans["ahead"]:
        month = next_month(month)
        day = min(month + until[7:], month_end(month))
        if day >= today:
            if day <= last:
                coming.append({"day": day, "what": "Instalments", "pesos": pesos, "kind": "instalments"})
            break
    return sorted(coming, key=lambda item: item["day"])


def build(money, electricity, water, config, rate, today):
    """Return what the money page shows. water is (home, due day, pesos, paid)."""
    spends = money.get("spends", [])
    until = money.get("until") or today
    lines = merge(spends, electricity, [row[:3] for row in water])
    months, normal = read_months(lines, until) if spends else ([], None)
    plans = instalments(lines, until)
    costs = own_costs(config.get("fixed", []), rate)
    paid = {(f"OSE {home}", due) for home, due, _, is_paid in water if is_paid}
    return {
        "until": until, "today": today, "lines": lines, "months": months, "normal": normal and round(normal, 2),
        "bills": usual_bills(lines, until), "instalments": plans,
        "costs": [cost for cost in costs if today[:7] <= cost.get("until", today[:7])],
        "coming": read_coming(lines, paid, costs, config.get("dates", []), plans, until, today),
    }


def summary(money, receipts):
    """Return the few numbers of the front page, which has no single purchases."""
    month = money["months"][-1] if money["months"] else None
    return {
        "month": month and {key: month[key] for key in ("first", "last", "whole", "pesos", "normal")},
        "change": month and change(month), "coming": money["coming"], "receipts": bool(receipts),
    }
