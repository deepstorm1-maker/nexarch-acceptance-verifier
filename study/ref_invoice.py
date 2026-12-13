"""Allocate invoice credit and calculate per-line tax in cents."""

import json
import sys


def solve(d):
    lines = d["lines"]
    gross = {key: price * qty for key, price, qty, _, _ in lines}
    eligible = [key for key, _, _, allowed, _ in lines if allowed]
    base = sum(gross[key] for key in eligible)
    applied = min(d["credit"], base)
    shares = dict.fromkeys(gross, 0)

    if applied:
        # All fractions have the same denominator, so compare remainders directly.
        ranking = []
        for key in eligible:
            shares[key], remainder = divmod(applied * gross[key], base)
            ranking.append((-remainder, key))
        extra = applied - sum(shares.values())
        for _, key in sorted(ranking)[:extra]:
            shares[key] += 1

    result = []
    due = 0
    for key, _, _, _, bps in lines:
        net = gross[key] - shares[key]
        tax = (net * bps + 5000) // 10000
        result.append([key, shares[key], tax])
        due += net + tax
    return {"lines": result, "due": due, "unused": d["credit"] - applied}


if __name__ == "__main__":
    json.dump(solve(json.load(sys.stdin)), sys.stdout)
    print()
