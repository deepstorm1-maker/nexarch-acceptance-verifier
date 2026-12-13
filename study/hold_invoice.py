"""Alternative invoice calculations, one regression at a time."""

NAMES = (
    "Extra cents by gross instead of remainder",
    "Total tax rounded by rate",
    "Case-insensitive allocation ties",
    "Tax rounded per unit",
)

WITNESSES = [
    {"credit": 2, "lines": [["A", 5, 1, True, 0], ["B", 3, 1, True, 0]]},
    {"credit": 0, "lines": [["A", 5, 1, True, 1000], ["B", 5, 1, True, 1000]]},
    {"credit": 1, "lines": [["B", 2, 1, True, 0], ["a", 2, 1, True, 0]]},
    {"credit": 2, "lines": [["A", 4, 2, True, 1500]]},
]


def _tax(base, rate):
    return (base * rate + 5000) // 10000


def faulty(index, d, solve):
    rows = d["lines"]
    if index == 2:
        ids = sorted((row[0] for row in rows), key=str.lower)
        ranks = {key: f"{i:02d}" for i, key in enumerate(ids)}
        renamed = [[ranks[key], *rest] for key, *rest in rows]
        result = solve({**d, "lines": renamed})
        for row, line in zip(rows, result["lines"]):
            line[0] = row[0]
        return result

    result = solve(d)
    lines = result["lines"]
    if index == 0:
        weights = {key: p * q for key, p, q, eligible, _ in rows if eligible and p}
        total = sum(weights.values())
        applied = min(total, d["credit"])
        shares = {key: w * applied // total for key, w in weights.items()}
        order = sorted(weights, key=lambda key: (-weights[key], key))
        for key in order[:applied - sum(shares.values())]:
            shares[key] += 1
        for (key, p, q, _, rate), line in zip(rows, lines):
            line[1] = shares.get(key, 0)
            line[2] = _tax(p * q - line[1], rate)
        result["due"] = sum(p * q for _, p, q, _, _ in rows) - applied + sum(
            line[2] for line in lines
        )
    elif index == 1:
        bases = {}
        for (_, p, q, _, rate), (_, share, tax) in zip(rows, lines):
            bases[rate] = bases.get(rate, 0) + p * q - share
            result["due"] -= tax
        result["due"] += sum(_tax(base, rate) for rate, base in bases.items())
    elif index == 3:
        for (_, p, q, _, rate), line in zip(rows, lines):
            unit, extra = divmod(p * q - line[1], q)
            tax = (q - extra) * _tax(unit, rate) + extra * _tax(unit + 1, rate)
            result["due"] += tax - line[2]
            line[2] = tax
    else:
        raise IndexError(index)
    return result
