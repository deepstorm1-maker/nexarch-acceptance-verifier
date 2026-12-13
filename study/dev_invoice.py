import json
import sys


def solve(d):
    lines = d["lines"]
    gross = [price * qty for _, price, qty, _, _ in lines]
    eligible = [i for i, line in enumerate(lines) if line[3]]
    total = sum(gross[i] for i in eligible)
    applied = min(d["credit"], total)
    shares = [0] * len(lines)

    if applied:
        ranking = []
        for i in eligible:
            shares[i], remainder = divmod(applied * gross[i], total)
            ranking.append((-remainder, lines[i][0], i))
        remaining = applied - sum(shares)
        for _, _, i in sorted(ranking)[:remaining]:
            shares[i] += 1

    result = []
    due = 0
    for (line_id, _, _, _, bps), amount, share in zip(lines, gross, shares):
        net = amount - share
        tax = (net * bps + 5000) // 10000
        result.append([line_id, share, tax])
        due += net + tax
    return {"lines": result, "due": due, "unused": d["credit"] - applied}


if __name__ == "__main__":
    json.dump(solve(json.load(sys.stdin)), sys.stdout)
