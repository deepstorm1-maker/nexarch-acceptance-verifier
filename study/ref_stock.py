"""Allocate lots by expiry, committing each order only when permitted."""

import json
import sys


def solve(d):
    lots = sorted(d["lots"], key=lambda lot: (lot[1], lot[0]))
    remaining = {name: qty for name, _, qty in lots}
    orders = d["orders"]
    results = [None] * len(orders)

    for index in sorted(range(len(orders)), key=lambda i: (orders[i][1], orders[i][0])):
        order_id, day, qty, allow_partial = orders[index]
        need = qty
        picks = []
        for lot_id, expiry, _ in lots:
            if expiry < day or remaining[lot_id] == 0:
                continue
            units = min(need, remaining[lot_id])
            picks.append([lot_id, units])
            need -= units
            if need == 0:
                break

        if need and not allow_partial:
            picks = []
            need = qty
        for lot_id, units in picks:
            remaining[lot_id] -= units
        results[index] = [order_id, picks, need]

    left = [[name, qty] for name, qty in sorted(remaining.items()) if qty]
    return {"orders": results, "left": left}


if __name__ == "__main__":
    json.dump(solve(json.load(sys.stdin)), sys.stdout)
    print()
