import json
import sys


def solve(d):
    lots = sorted(d["lots"], key=lambda lot: (lot[1], lot[0]))
    stock = {lot_id: qty for lot_id, _, qty in lots}
    orders = d["orders"]
    results = [None] * len(orders)

    for i in sorted(range(len(orders)), key=lambda i: (orders[i][1], orders[i][0])):
        order_id, day, needed, partial = orders[i]
        usable = [lot_id for lot_id, expiry, _ in lots if expiry >= day and stock[lot_id]]
        picks = []
        if partial or sum(stock[lot_id] for lot_id in usable) >= needed:
            for lot_id in usable:
                units = min(stock[lot_id], needed)
                picks.append([lot_id, units])
                stock[lot_id] -= units
                needed -= units
                if needed == 0:
                    break
        results[i] = [order_id, picks, needed]

    left = [[lot_id, qty] for lot_id, qty in sorted(stock.items()) if qty]
    return {"orders": results, "left": left}


if __name__ == "__main__":
    json.dump(solve(json.load(sys.stdin)), sys.stdout)
