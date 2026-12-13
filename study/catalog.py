"""Frozen business rules, stress cases and single-rule regression operators."""
from fractions import Fraction
from random import Random

def idkey(name):
    return (0, int(name), name) if name.isdigit() else (1, 0, name)


TASKS = ("invoice", "calendar", "stock")
FAULTS = {
    "invoice": ("ignore quantities", "ignore eligibility", "reverse remainder ties",
                "truncate tax", "tax before credit", "sort output", "lose unused credit",
                "round exact halves to even", "drop zero-price eligible lines",
                "sort remainder ties numerically for digit IDs", "lose credit on all-ineligible invoice",
                "truncate tax on remainder recipients only"),
    "calendar": ("count inclusive finishes", "drop overlapping left edge", "replace repeated IDs",
                 "treat limit as overload", "split on changes of contributors", "retain first IDs only",
                 "count events instead of people", "drop right-clipped events",
                 "deduplicate concurrent IDs", "count the excluded right edge in peak",
                 "exclude IDs ending at start plus one from span labels", "split touching disjoint crews"),
    "stock": ("expiry exclusive", "input order for same-day orders", "reverse lot ties",
              "partial fills always", "hide expired remainders", "sort output by day",
              "one lot per order", "input order instead of earliest expiry",
              "lose stock on failed atomic pick", "sort digit lot ties numerically",
              "discard expired lots when no orders are filled", "reject exact atomic fits"),
}


def invoice(d, fault=0):
    items = d["lines"]
    gross = [p * (1 if fault == 1 else n) for _, p, n, _, _ in items]
    eligible = [g if r[3] or fault == 2 else 0 for g, r in zip(gross, items)]
    total = sum(eligible)
    spent = min(total, d["credit"])
    raw = [Fraction(g * spent, total or 1) for g in eligible]
    take = list(map(int, raw))
    priority = sorted(range(len(items)), key=lambda i: idkey(items[i][0]) if fault == 10 else items[i][0], reverse=fault == 3)
    priority.sort(key=lambda i: raw[i] - take[i], reverse=True)
    for i in priority[:spent - sum(take)]:
        take[i] += 1
    lines = []
    for i, (name, _, _, _, rate) in enumerate(items):
        t = Fraction((gross[i] - (0 if fault == 5 else take[i])) * rate, 10000)
        tax = int(t) if fault == 4 else round(t) if fault == 8 else int(t + Fraction(1, 2))
        if fault == 9 and items[i][3] and not gross[i]:
            continue
        if fault == 12 and take[i] > int(raw[i]):
            tax = int(t)
        lines.append([name, take[i], tax])
    return {"lines": sorted(lines) if fault == 6 else lines,
            "due": sum(gross) - spent + sum(r[2] for r in lines),
            "unused": 0 if fault == 7 or (fault == 11 and not any(r[3] for r in items)) else d["credit"] - spent}


def calendar(d, fault=0):
    start, end = d["start"], d["end"]
    events = d["events"]
    if fault == 3:
        events = list({r[0]:r for r in events}.values())
    spans, peak, minutes = [], 0, 0
    prev = None
    for t in range(start, end):
        active = [(name, n) for name, a, b, n in events
                  if a <= t < b + (fault == 1)
                  and not (fault == 2 and a < start) and not (fault == 8 and b > end)]
        if fault == 9:
            active = list(dict(active).items())
        count = len(active) if fault == 7 else sum(n for _, n in active)
        peak = max(peak, count)
        minutes += count
        if count > d["limit"] or (fault == 4 and count == d["limit"]):
            ids = sorted({r[0] for r in active})
            if fault == 11:
                ids = sorted({k for k,a,b,n in events if a <= t < b and b != start+1})
            touch = prev and set(ids).isdisjoint({r[0] for r in prev})
            if (spans and spans[-1][1] == t and (fault != 5 or active == prev)
                    and not (fault == 12 and touch)):
                spans[-1][1] = t + 1
                if fault != 6:
                    spans[-1][2] = sorted(set(spans[-1][2] + ids))
            else:
                spans.append([t, t+1, ids])
        prev = active
    if fault == 10:
        peak = max(peak, sum(n for _,a,b,n in events if a <= end < b))
    return {"peak": peak, "minutes": minutes, "spans": spans}


def stock(d, fault=0):
    expiry = {key:day for key,day,_ in d["lots"]}
    units = {key:qty for key,_,qty in d["lots"]}
    names = sorted(units, key=idkey if fault == 10 else None, reverse=fault == 3)
    names.sort(key=expiry.get)
    if fault == 8:
        names = list(units)
    orders = sorted(d["orders"], key=lambda r:(r[1], "" if fault == 2 else r[0]))
    out = {}
    for key, day, qty, partial in orders:
        usable = [k for k in names if units[k] and expiry[k] >= day + (fault == 1)]
        picks = []
        available = sum(units[k] for k in usable)
        if fault == 9 and not partial and available < qty:
            for k in usable:
                units[k] = 0
        if partial or fault == 4 or available >= qty + (fault == 12):
            for k in usable:
                take = min(units[k], qty)
                units[k] -= take
                qty -= take
                picks.append([k, take])
                if not qty or fault == 7:
                    break
        out[key] = [key, picks, qty]
    final_day = max((r[1] for r in orders), default=0)
    if fault == 11 and not any(r[1] for r in out.values()):
        fault = 5
    return {"orders":[out[r[0]] for r in (orders if fault == 6 else d["orders"])],
            "left":[[k, q] for k,q in sorted(units.items()) if q and (fault != 5 or expiry[k]>=final_day)]}


def expected(task, entry, fault=0):
    return {"invoice":invoice, "calendar":calendar, "stock":stock}[task](entry, fault)


def inputs(task):
    """Fixed stress distribution. Each task has 128 independent input objects."""
    rng = Random(66201 + TASKS.index(task))
    ids = ["Z", "01", "10", "2", "A", "a", "C", "B", "9", "0", "b", "11"]
    pick = rng.choice
    def names(minimum=0):
        return rng.sample(ids, rng.randint(minimum, 12))
    samples = []
    for _ in range(128):
        if task == "invoice":
            lines = [[k, pick([0,1,1,2,5,10,101,9999]), pick([1,1,2,3]),
                      pick([True, True, False]),pick([0,500,1250,2500,5000,7500,10000])]
                     for k in names(1)]
            samples.append({"credit":pick([0,1,1,2,3,7,13,99,10000]),"lines":lines})
        elif task == "calendar":
            events = []
            for _ in range(rng.randint(0, 20)):
                a = rng.randrange(16)
                events.append([pick(ids[:5]), a, a+rng.randint(1,7), rng.randint(1,4)])
            samples.append({"start":rng.randint(0,6),"end":rng.randint(9,18),
                            "limit":rng.randint(0,9),"events":events})
        else:
            samples.append({"lots":[[k,rng.randrange(6),rng.randint(1,6)] for k in names()],
                            "orders":[[k,rng.randrange(6),rng.randint(1,10),pick([True,False])]
                                      for k in names()]})
    if task == "invoice":
        samples[0] = {"credit":1, "lines":[["2",3,1,True,5000],["10",3,1,True,5000]]}
    return samples
