"""Works out what the money page shows from card purchases, bills and fixed costs, all in pesos.

Everything on the card is known up to the closing day of the newest statement. Later days only have the bills and
purchases that came by email, so they are never compared with anything.
"""

from calendar import monthrange
from collections import defaultdict
from datetime import date, timedelta
from itertools import combinations
import re
from statistics import median

# These groups come back every month by themselves. Instalments do too, whatever their group is.
MONTHLY = ("bills", "subscriptions")
INSTALMENTS = ", instalments"
# A single purchase above this part of a normal month is shown apart, because it says nothing about the other months
BIG = 0.1
# Fewer full months than this can't tell what is normal
ENOUGH = 3
# A bill that didn't come for longer than this has probably ended. Some bills skip a month, and subscriptions don't.
ENDED = {"bills": 62, "subscriptions": 45}
# How many of the newest months say what is usual. Subscriptions change their price for good.
NEWEST = {"bills": 6, "subscriptions": 3}
# A shop that sells less than this part of the groceries can't be compared with the others
WIDE = 0.25
# Two shops are only enough together if they sell this part of them
ENOUGH_SHOPS = 0.9
# A trip has purchases in another currency on this many days or more, and never more than this many days between two
TRIP, PAUSE = 5, 4
# Travel that is paid up to this many days before a trip is a part of it
BOOKED = 120
# A subscription has another price if it changed by more than this part, and by more than these pesos. The rate of its
# currency moves it a little too.
CHANGED, CHANGE = 0.15, 50


def shift(day, days):
    return (date.fromisoformat(day) + timedelta(days)).isoformat()


def month_end(month):
    return f"{month}-{monthrange(int(month[:4]), int(month[5:]))[1]:02}"


def arrives(day, workdays):
    """Return the day money paid on this day arrives: a payment due on a weekend goes out on the Monday after it, and it
    takes this many weekdays."""
    paid = date.fromisoformat(day)
    paid += timedelta(7 - paid.weekday() if paid.weekday() >= 5 else 0)
    for _ in range(workdays):
        paid += timedelta(3 if paid.weekday() == 4 else 1)
    return paid.isoformat()


def next_month(month):
    return shift(month_end(month), 1)[:7]


def month_ahead(day):
    """Return the same day of the next month, so that what comes every month is in between exactly once."""
    month = next_month(day[:7])
    return min(month + day[7:], month_end(month))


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
        lines.append(line | {key: spend[key] for key in ("part", "usd", "eur", "account") if spend.get(key)})
    return sorted(lines + bills, key=lambda line: line["day"])


def split_receipts(lines, receipts, groups):
    """Return the lines with what the receipts have of some groups, like pets, in those groups.

    A receipt belongs to the purchase with the same pesos on its day or up to four days later.
    """
    parts = {}
    for receipt in receipts:
        found = defaultdict(float)
        for group, _, pesos in receipt["lines"]:
            if group in groups:
                found[group] += pesos
        n = next((n for n, line in enumerate(lines) if n not in parts and line["group"] != "bills" and "instalment" not in line
                  and abs(line["pesos"] - receipt["pesos"]) < .01 and receipt["day"] <= line["day"] <= shift(receipt["day"], 4)), None)
        if found and n is not None:
            parts[n] = found
    split = []
    for n, line in enumerate(lines):
        mine = parts.get(n, {})
        split.append(line | {"pesos": round(line["pesos"] - sum(mine.values()), 2)} if mine else line)
        # The same visit to the shop, so it isn't one more
        split += [line | {"pesos": round(pesos, 2), "group": group, "split": True} for group, pesos in mine.items()]
    return split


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


def usual_bills(lines, until, read):
    """Return what comes back every month, in three months or more, each with its usual amount.

    read is the day until which the purchases from another account are known.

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
        known = read if "account" in mine[-1] else until
        if len(months) >= ENOUGH and mine[-1]["day"] >= shift(known, -ENDED[group]):
            pesos = round(median(list(months.values())[-NEWEST[group]:]), 2)
            bills.append({"group": group, "what": what, "pesos": pesos, "n": len(mine), "since": mine[0]["day"]})
    return sorted(bills, key=lambda bill: -bill["pesos"])


def read_subscriptions(lines, bills, until, read, today):
    """Return each subscription with its price a month: when it is paid next and what it was before, or that it ended.

    What was paid only once can be for a year. Nothing says so, so it's only marked.
    """
    now = {bill["what"]: bill["pesos"] for bill in bills if bill["group"] == "subscriptions"}
    found = defaultdict(list)
    for line in lines:
        if line["group"] == "subscriptions" and line["pesos"] > 0:
            found[line["what"]].append(line)
    rows = []
    for what, mine in found.items():
        months = defaultdict(float)
        for line in mine:
            months[line["day"][:7]] += line["pesos"]
        last, each = mine[-1]["day"], list(months.values())
        row = {"what": what, "last": last, "pesos": round(now.get(what, median(each[-NEWEST["subscriptions"]:])), 2)}
        if what in now:
            days = {int(line["day"][8:]) for line in mine if line["day"] > shift(last, -28)}
            month, ahead = max(last, today)[:7], []
            for month in (month, next_month(month)):
                ahead += [f"{month}-{min(day, int(month_end(month)[8:])):02}" for day in days]
            row["next"] = min(day for day in ahead if day > last and day >= today)
            older = each[:-NEWEST["subscriptions"]]
            if older and abs(row["pesos"] - median(older)) > max(CHANGED * median(older), CHANGE):
                row["before"] = round(median(older), 2)
        elif last < shift(read if "account" in mine[-1] else until, -ENDED["subscriptions"]) and len(months) > 1:
            row["ended"] = True
        elif len(months) == 1:
            row["once"] = True
        rows.append(row)
    return sorted(rows, key=lambda row: -row["pesos"])


def read_trips(lines, named, today):
    """Mark what was bought on each trip, and return the trips. Travel that is paid for a trip to come is the last one.

    named says what a trip is called, by a day or a month of it: {"from": day, "name": name}.
    """
    # Shops at home take dollars too, so only those from another account say anything
    abroad = [line for line in lines if ("eur" in line or "usd" in line and "account" in line) and "instalment" not in line and line["group"] not in MONTHLY]
    trips = []
    # Something from a shop on the internet doesn't say where anybody was
    for day in sorted({line["day"] for line in abroad if line["group"] not in ("online", "travel")}):
        if trips and day <= shift(trips[-1][-1], PAUSE + 1):
            trips[-1].append(day)
        else:
            trips.append([day])
    trips = [{"from": days[0], "until": days[-1]} for days in trips if len(days) >= TRIP]
    for trip in trips:
        trip |= {"name": one["name"] for one in named if trip["from"][:len(one["from"])] <= one["from"] <= trip["until"]}
    for line in lines:
        booked = line["group"] == "travel" and "instalment" not in line
        for n, trip in enumerate(trips):
            first = shift(trip["from"], -BOOKED) if booked else trip["from"]
            if "trip" not in line and first <= line["day"] <= trip["until"] and (booked or line in abroad):
                line["trip"] = n
    ahead = [line for line in lines if line["group"] == "travel" and "trip" not in line and "instalment" not in line and (not trips or line["day"] > trips[-1]["until"])]
    for line in ahead:
        line["trip"] = len(trips)
    if sum(line["pesos"] for line in ahead) <= 0:
        return trips
    coming = min((one for one in named if one["from"] >= today[:len(one["from"])]), key=lambda one: one["from"], default=None)
    return trips + [{"from": None} | ({"name": coming["name"], "month": coming["from"][:7]} if coming else {})]


def apart(first, last):
    """Return how many months there are from one month to another."""
    return 12 * (int(last[:4]) - int(first[:4])) + int(last[5:7]) - int(first[5:7])


def instalments(lines, until, bought):
    """Return the plans on the newest statement, and what is left of them on each of the next ones.

    bought are plans that aren't on a statement yet. Once their first month is there, the statement has them.
    """
    plans = [line for line in lines if "instalment" in line and shift(until, -25) < line["day"] <= until]
    left = [(line["pesos"], line["part"][1] - line["part"][0]) for line in plans if "part" in line]
    ahead = [sum(pesos for pesos, n in left if n > k) for k in range(max((n for _, n in left), default=0))]
    newer = [plan for plan in bought if plan["first"] > until[:7]]
    for plan in newer:
        first = apart(until, plan["first"]) - 1
        ahead += [0] * (first + plan["of"] - len(ahead))
        for k in range(first, first + plan["of"]):
            ahead[k] += plan["pesos"]
    return {
        "n": len(plans), "newer": len(newer), "pesos": round(sum(line["pesos"] for line in plans), 2),
        # Without the number of an instalment nobody knows when it ends
        "known": len(left) == len(plans),
        "ahead": [round(pesos, 2) for pesos in ahead],
    }


def own_costs(fixed, rate):
    """Return the monthly costs of config.json in pesos, or without pesos if there is no rate for the dollar."""
    return [
        {"what": cost["name"], "pesos": cost["pesos"] if "pesos" in cost else rate and round(cost["usd"] * rate, 2)}
        | {key: cost[key] for key in ("usd", "day", "workdays", "until", "months") if key in cost}
        | ({"workdays": sum(step["workdays"] for step in cost["way"])} if "way" in cost else {})
        for cost in fixed
    ]


def settled(bills, payments):
    """Return the bills that left a bank account, each as (name, due day): the day it was paid.

    The same amount can come every month, so each payment settles one bill, the oldest one that it fits.
    """
    open_bills, found = sorted(bills, key=lambda bill: bill["day"]), {}
    for paid in sorted((paid for paid in payments if "pesos" in paid), key=lambda paid: paid["day"]):
        for bill in open_bills:
            key = bill["what"], bill["day"]
            if (key not in found and paid["what"] == bill["what"] and abs(paid["pesos"] - bill["pesos"]) < 1
                    and shift(bill["day"], -25) <= paid["day"] <= shift(bill["day"], 20)):
                found[key] = paid["day"]
                break
    return found


def payments(accounts):
    return accounts.get("paid", []) + accounts.get("company", {}).get("costs", [])


def unpaid(lines, is_paid, today):
    return [
        {"day": line["day"], "what": line["what"], "pesos": line["pesos"], "kind": "bill"}
        for line in lines if line["group"] == "bills" and today <= line["day"] <= month_ahead(today) and not is_paid(line)
    ]


def was_paid(cost, day, payments):
    """Tell if a fixed cost of a day left a bank account around that day. Some go out a few days early."""
    return any(paid["what"] == cost["what"] and shift(day, -10) <= paid["day"] <= shift(day, 10) for paid in payments)


def read_company(name, bills, accounts, expected, is_paid, today):
    """Return what a company of the people here pays. It has its own money, so it never counts as their spending.

    Without its bank account only its bills are known, by the day they are due.
    """
    account = accounts.get("company", {})
    until = accounts.get("until", today) if account else today
    costs = account.get("costs") or [{key: bill[key] for key in ("day", "what", "pesos")} for bill in bills if bill["day"] <= today]
    if not costs and not bills:
        return None
    names = [costs[0]["day"][:7]] if costs else []
    while names and names[-1] < until[:7]:
        names.append(next_month(names[-1]))
    months = [{"month": month, "whole": month_end(month) <= until, "pesos": round(total(costs, month), 2)} for month in names]
    # Nothing yet in a month that has just begun says nothing
    if months and not months[-1]["whole"] and not months[-1]["pesos"]:
        months.pop()
    # Some months have two payments to the same and the next one none, so here the average says more than the middle one
    full = [month["pesos"] for month in months if month["whole"]][-6:]
    found = defaultdict(list)
    for cost in costs:
        found[cost["what"]].append(cost)
    return {
        "name": name, "until": until, "costs": costs, "months": months, "normal": round(sum(full) / len(full), 2) if len(full) >= ENOUGH else None,
        "kinds": sorted(({"what": what, "pesos": median(cost["pesos"] for cost in mine[-6:]), "n": len(mine), "last": mine[-1]["day"]}
                         for what, mine in found.items() if mine[-1]["day"] > shift(until, -365)), key=lambda kind: -kind["pesos"]),
        "exchanges": account.get("exchanges", []), "coming": unpaid(bills, is_paid, today), "balance": account.get("balance"),
        "expected": [cost for cost in expected if today <= cost["day"] <= shift(today, 365)],
    }


def read_forecast(lines, bills, months, plans, costs, dates, accounts, paid, left_on, plan, rate, until, today):
    """Return the cash after every known income and cost of the next 12 months. It needs a balance and the card.

    It has no purchases that nobody planned, so its lowest point is what is free for them.
    """
    balance = accounts.get("balance")
    if not plan or not balance or not rate or not months:
        return None
    start, left, events = balance["day"], payments(accounts), []
    cash = balance.get("pesos", 0) + balance.get("usd", 0) * rate
    names, ahead = [start[:7]], [today[:7]]
    while len(ahead) < 12:
        ahead.append(next_month(ahead[-1]))
    while names[-1] < ahead[-1]:
        names.append(next_month(names[-1]))
    on = lambda month, day: min(f"{month}-{day:02}", month_end(month))

    # Bills as they came, and the newest prices where none came yet, on the day that they are usually paid. A bill that
    # wasn't paid before the balance is still to pay.
    for bill in bills:
        if bill["group"] != "bills":
            continue
        mine = [line for line in lines if line["what"] == bill["what"]]
        early = [(date.fromisoformat(due) - date.fromisoformat(day)).days for (what, due), day in left_on.items() if what == bill["what"]]
        new = sorted((one for one in plan.get("bills", []) if one["name"] == bill["what"]), key=lambda one: one["first"])
        for month in (*names, next_month(names[-1])):
            # A bill that is known to change has its new price until real bills from then on come
            changed = next((one for one in reversed(new) if one["first"] <= month), None)
            recent = [line["pesos"] for line in mine if not changed or line["day"][:7] >= changed["first"]][-3:]
            known = [line for line in mine if line["day"][:7] == month] or [{
                "day": on(month, round(median(int(line["day"][8:]) for line in mine[-6:]))),
                "pesos": median(recent) if recent else changed["pesos"],
            }]
            for line in known:
                day = shift(line["day"], -round(median(early))) if early else line["day"]
                day = day if day > start else max(line["day"], shift(start, 1))
                if (bill["what"], line["day"]) not in paid and day <= month_end(names[-1]):
                    events.append((day, bill["what"], -line["pesos"], {"kind": "bill" if "group" in line else "expected", "due": line["day"]}))
    for sign, rows in ((-1, costs), (-1, own_costs(plan.get("transfers", []), rate)), (1, own_costs(plan.get("income", []), rate))):
        for cost in rows:
            # Without a day it is something small that comes every week
            days = [cost["day"]] if "day" in cost else [7, 14, 21, 28]
            for month in names:
                other = cost.get("months", {}).get(month)
                pesos = cost["pesos"] if other is None else other * (rate if "usd" in cost else 1)
                for day in (on(month, day) for day in days):
                    day = arrives(day, cost["workdays"]) if "workdays" in cost else day
                    if day > start and month <= cost.get("until", month) and not was_paid(cost, day, left):
                        events.append((day, cost["what"], sign * pesos / len(days), {"kind": "fixed", "weekly": len(days) > 1}))
    events += [(item["due"], item["name"], -item["pesos"], {"kind": "date"}) for item in dates if item["due"] > start and item.get("pesos")]

    # The card: the newest statement as it is, and after it the instalments, the subscriptions and the usual groceries
    daily, full = plan.get("groups", []), [month for month in months if month["whole"]][-6:]
    # Only the newest months: one that was spent away from home would make the groceries too cheap
    usual = sum(median(month["groups"].get(group, (0,))[0] for month in full[-3:]) for group in daily) if full else 0
    monthly = sum(bill["pesos"] for bill in bills if bill["group"] == "subscriptions")
    card, newest = [line for line in lines if line["group"] != "bills"], until[:7]
    closed = max((line["day"] for line in card if "instalment" in line and line["day"] < until), default=shift(until, -30))
    for month in names:
        day, parts = on(month, plan.get("card_day", 25)), []
        back = apart(newest, month) - 1
        if month == newest:
            parts = [("Card", sum(line["pesos"] for line in card if closed < line["day"] <= until))]
        elif month > newest:
            new = [line for line in card if line["day"] > until and not back]
            bought = sum(line["pesos"] for line in new if line["group"] in daily)
            parts = [
                ("Instalments", plans["ahead"][back] if back < len(plans["ahead"]) else 0),
                ("Groceries", max(usual, bought)), ("Subscriptions", monthly),
                ("Bought by card already", sum(line["pesos"] for line in new if line["group"] not in (*daily, *MONTHLY))),
            ]
        if day > start:
            events += [(day, what, -pesos, {"kind": "card"}) for what, pesos in parts if pesos]

    points = []
    for day in sorted({day for day, *_ in events}):
        items = [(what, round(pesos)) for when, what, pesos, _ in events if when == day]
        cash += sum(pesos for when, _, pesos, _ in events if when == day)
        points.append([day, round(cash), items])
    before = [point for point in points if point[0] <= today]
    now = before[-1][1] if before else round(balance.get("pesos", 0) + balance.get("usd", 0) * rate)
    after = [point for point in points if point[0] > today]
    lowest = lambda rows: min(rows, key=lambda row: row[1])[:2]
    other = [sum(line["pesos"] for line in lines if month["first"] <= line["day"] <= month["last"] and not line.get("kind") and line["group"] not in daily) for month in full]
    return {
        "from": start, "now": now, "points": after, "end": month_end(names[-1]), "low": lowest([[today, now], *after]),
        "lows": [lowest(rows) for month in ahead if (rows := [point for point in after if point[0][:7] == month])],
        "without": [item["name"] for item in dates if today <= item["due"] <= month_end(names[-1]) and not item.get("pesos")],
        "other": round(median(other)) if len(other) >= ENOUGH else None, "soon": read_soon(events, today),
    }


def read_soon(events, today):
    """Return what the forecast takes off in the month ahead. What goes out every week is one item, and so is the card."""
    found = {}
    for day, what, pesos, more in sorted(events, key=lambda event: event[0]):
        shown = more.get("due", day)
        if pesos >= 0 or day <= today or shown > month_ahead(today):
            continue
        card, weekly = more["kind"] == "card", more.get("weekly", False)
        item = found.setdefault(("card", day) if card else (what, weekly or day), {
            "day": shown, "what": "Card" if card else what, "pesos": 0, "kind": more["kind"], "weekly": weekly, "parts": [],
        })
        item["pesos"] = round(item["pesos"] - pesos, 2)
        if card:
            item["parts"].append([what, round(-pesos)])
    return list(found.values())


def read_coming(lines, is_paid, costs, dates, plans, payments, until, today):
    """Return what is known to be paid in the month ahead. Nothing here is a guess."""
    last = month_ahead(today)
    coming = unpaid(lines, is_paid, today)
    for cost in costs:
        for month in (today[:7], next_month(today[:7])) if "day" in cost else ():
            day = min(f"{month}-{cost['day']:02}", month_end(month))
            if today <= day <= last and month <= cost.get("until", month) and not was_paid(cost, day, payments):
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


def read_way(plan, money, today):
    """Return the next income that has its way in config.json, with the day of each step, and the newest one's way
    through the bank account of money.json, with its times: it came in, was changed and went on."""
    cost = next((cost for cost in (plan or {}).get("income", []) if "way" in cost), None)
    if not cost:
        return None
    paid, total = lambda month: min(f"{month}-{cost['day']:02}", month_end(month)), sum(step["workdays"] for step in cost["way"])
    month = today[:7] if arrives(paid(today[:7]), total) >= today else next_month(today[:7])
    way, done = [], 0
    for step in cost["way"]:
        done += step["workdays"]
        way.append({"day": arrives(paid(month), done), "what": step["name"], "note": step.get("note", "")})
    last = []
    changed = max((one for one in money.get("exchanges", []) if "at" in one), key=lambda one: one["at"], default=None)
    if changed:
        moves = [move for move in money.get("moves", []) if "at" in move]
        # The euros that came in the week before, and the dollars that went on in the day after
        came = max((move for move in moves if "eur" in move and move["kind"] == "in" and shift(changed["day"], -7) <= move["day"] and move["at"] <= changed["at"]), key=lambda move: move["eur"], default=None)
        went = min((move for move in moves if "usd" in move and move["kind"] == "out" and changed["at"] <= move["at"] <= shift(changed["day"], 2)), key=lambda move: move["at"], default=None)
        last = [move | {"what": what} for move, what in ((came, "in"), (changed, "changed"), (went, "out")) if move]
    return {"name": cost["name"], "way": way, "last": last}


def in_dollars(plan, exchanges):
    """Return the plan of the forecast with its income in euros as dollars: at the rate of the newest exchange, less the
    fees on the way. Without an exchange nothing says what the euros become, so that income is left out."""
    newest = max(exchanges, key=lambda one: one["day"], default=None)
    if not plan or not any("eur" in cost for cost in plan.get("income", [])):
        return plan
    income = []
    for cost in plan["income"]:
        if "eur" not in cost:
            income.append(cost)
        elif newest:
            usd = lambda eur: round(eur * newest["usd"] / newest["eur"] - cost.get("fees_usd", 0), 2)
            mine = {key: value for key, value in cost.items() if key not in ("eur", "fees_usd", "months")}
            income.append(mine | {"usd": usd(cost["eur"])} | ({"months": {month: usd(eur) for month, eur in cost["months"].items()}} if "months" in cost else {}))
    return plan | {"income": income}


def read_account(account, lines, rate):
    """Return another account with what it has in pesos, and whether that is less than what it paid in the last 30 days.

    Euros count at the rate that its newest purchases had. Without a rate for what it has, nothing says if it is low.
    """
    mine = [line for line in lines if line.get("account") == account["name"]]
    euros = [line["pesos"] / line["eur"] for line in mine if line.get("eur")][-5:]
    rates = {"EUR": median(euros) if euros else None, "USD": rate, "UYU": 1}
    has = {currency: amount for currency, amount in account["balances"].items() if amount}
    spent = round(sum(line["pesos"] for line in mine if line["day"] > shift(account["day"], -30)))
    pesos = round(sum(amount * rates[currency] for currency, amount in has.items())) if all(rates.get(currency) for currency in has) else None
    return account | {"pesos": pesos, "spent": spent, "low": pesos is not None and pesos < spent}


def build(money, electricity, water, accounts, config, rate, today, receipts=()):
    """Return what the money page shows. water is (home, due day, pesos, paid)."""
    spends = money.get("spends", [])
    until = money.get("until") or today
    company, everything = config.get("company", {}), merge(spends, electricity, [row[:3] for row in water])
    theirs = [line for line in everything if line["what"] in company.get("bills", [])]
    lines = [line for line in everything if line["what"] not in company.get("bills", [])]
    # What was paid from another account never leaves the balance that the forecast starts from. These are copies,
    # because a purchase can be big for a normal month of the card alone.
    own = [dict(line) for line in lines if "account" not in line]
    own_months = read_months(own, until)[0] if spends else []
    # Only the spending: the forecast takes the usual groceries with everything that is bought along
    lines = split_receipts(lines, receipts, config.get("apart", []))
    months, normal = read_months(lines, until) if spends else ([], None)
    plans = instalments(lines, until, config.get("forecast", {}).get("card", []))
    costs = own_costs(config.get("fixed", []), rate)
    left, dates, read = payments(accounts), config.get("dates", []), money.get("account", {}).get("day", until)
    bills = usual_bills(lines, until, read)
    left_on = settled([line for line in everything if line["group"] == "bills"], left)
    paid = {(f"OSE {home}", due) for home, due, _, done in water if done} | set(left_on)
    expected = [cost | {"day": item["due"]} for item in company.get("expected", []) for cost in own_costs([item], rate)]

    def is_paid(bill):
        return (bill["what"], bill["day"]) in paid

    plan = in_dollars(config.get("forecast"), money.get("exchanges", []))
    forecast = read_forecast(own, usual_bills(own, until, read), own_months, plans, costs, dates, accounts, paid, left_on, plan, rate, until, today)
    coming = read_coming(lines, is_paid, costs, dates, plans, left, until, today)
    if forecast:
        # The forecast has more: what normally comes, and the card on the day it is paid. What it takes as paid stays until
        # its bank account says so.
        soon = forecast.pop("soon")
        has = {(item["what"], item["day"]) for item in soon}
        coming = sorted(soon + [item for item in coming if item["kind"] in ("bill", "date") and (item["what"], item["day"]) not in has], key=lambda item: item["day"])

    return {
        "until": until, "today": today, "lines": lines, "months": months, "normal": normal and round(normal, 2),
        "bills": bills, "instalments": plans, "subscriptions": read_subscriptions(lines, bills, until, read, today),
        "trips": read_trips(lines, config.get("trips", []), today),
        "costs": [cost for cost in costs if today[:7] <= cost.get("until", today[:7])],
        "coming": coming, "forecast": forecast, "way": read_way(plan, money, today), "apart": sorted({line["group"] for line in lines if "split" in line}),
        "company": read_company(company.get("name", "Company"), theirs, accounts, expected, is_paid, today) if company else None,
        "account": read_account(money["account"], everything, rate) if "account" in money else None,
    }


def split(lines, month):
    """Return what came by itself, what was bought day to day, and the big single purchases of a month."""
    mine = [line for line in lines if month["first"] <= line["day"] <= month["last"]]
    return [round(sum(line["pesos"] for line in mine if line.get("kind") == kind), 2) for kind in ("monthly", None, "big")]


def groceries(receipts, today):
    """Return the last 30 days of receipts, next to the 30 days before: by week and by kind of food, without products."""
    def kinds(after, until):
        found = defaultdict(float)
        for receipt in receipts:
            if after < receipt["day"] <= until:
                for group, _, pesos in receipt["lines"]:
                    found[group or "other"] += pesos
        return found

    if not receipts:
        return None
    start, before = shift(today, -30), shift(today, -60)
    now, old = kinds(start, today), kinds(before, start) if receipts[0]["day"] <= before else None
    monday = shift(today, -date.fromisoformat(today).weekday())
    weeks = [shift(monday, -7 * back) for back in range(11, -1, -1)]
    spent = lambda after, until: round(sum(receipt["pesos"] for receipt in receipts if after < receipt["day"] <= until))
    return {
        "n": sum(start < receipt["day"] <= today for receipt in receipts), "pesos": spent(start, today), "last": receipts[-1]["day"],
        "before": spent(before, start) if old is not None else None,
        "weeks": [[week, spent(shift(week, -1), shift(week, 6))] for week in weeks],
        "kinds": [[group, round(pesos), round(old[group]) if old is not None else None] for group, pesos in sorted(now.items(), key=lambda row: -row[1])[:6]],
    }


def elsewhere(basket):
    """Return what the groceries on the receipts cost a month in the shops of another place.

    Each shop is next to what was paid for the same products. The pair is the two shops that are cheapest together and
    sell nearly everything, with what neither of them sells from the cheapest other one.
    """
    if not basket or not basket["items"]:
        return None
    items, paid = basket["items"], lambda rows: sum(item["pesos"] for item in rows)
    shops = []
    for shop in sorted({shop for item in items for shop in item["shops"]}):
        mine = [item for item in items if shop in item["shops"]]
        if paid(mine) >= WIDE * paid(items):
            shops.append({"shop": shop, "n": len(mine), "paid": paid(mine), "pesos": sum(item["shops"][shop] for item in mine)})
    cost = lambda item, pair: min([item["shops"][shop] for shop in pair if shop in item["shops"]] or item["shops"].values())
    pairs = []
    for pair in combinations([shop["shop"] for shop in shops], 2):
        others = [item for item in items if not set(pair) & set(item["shops"])]
        if paid(others) <= (1 - ENOUGH_SHOPS) * paid(items):
            pairs.append({"shops": pair, "pesos": sum(cost(item, pair) for item in items), "others": len(others)})
    cheapest = [(item, min(item["shops"], key=item["shops"].get)) for item in items]
    return {
        "where": basket["where"], "since": basket["since"], "priced": basket["priced_since"],
        "paid": paid(items), "unknown": max(0, basket["pesos"] - paid(items)),
        "shops": sorted(shops, key=lambda shop: shop["pesos"] / shop["paid"]),
        "pair": min(pairs, key=lambda pair: pair["pesos"], default=None),
        "items": [{"name": item["name"], "pesos": item["pesos"], "shop": shop, "there": item["shops"][shop]} for item, shop in cheapest],
    }


def summary(money, receipts, today):
    """Return the numbers of the front page, which has no single purchases."""
    month = money["months"][-1] if money["months"] else None
    groups = sorted(((group, *row) for group, row in month["groups"].items() if group != "vat"), key=lambda row: -row[1]) if month else []
    return {
        "month": month and {key: month[key] for key in ("first", "last", "whole", "pesos", "normal")},
        "months": [{"month": one["month"], "whole": one["whole"], "parts": split(money["lines"], one)} for one in money["months"][-12:]],
        "normal": money["normal"], "groups": groups[:5],
        "change": month and change(month), "coming": money["coming"],
        "company": money["company"]["coming"] if money["company"] else [],
        "groceries": groceries(receipts, today), "low": money["forecast"] and money["forecast"]["low"],
        "account": money["account"] and {key: money["account"][key] for key in ("name", "day", "until", "pesos", "spent", "low")},
    }
