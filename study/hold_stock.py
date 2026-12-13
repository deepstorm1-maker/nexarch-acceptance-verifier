"""Independent warehouse allocation regressions."""

from copy import deepcopy


NAMES = (
    "Treat partial orders as all-or-nothing",
    "Reuse reserved stock across orders",
    "List remaining lots by expiry",
    "Report only the stock deficit on atomic rejection",
)

WITNESSES = [
    {"lots": [["A", 5, 2]], "orders": [["X", 1, 3, True]]},
    {"lots": [["A", 5, 2]], "orders": [["X", 1, 2, False], ["Y", 2, 1, False]]},
    {"lots": [["B", 3, 2], ["A", 6, 1]], "orders": [["X", 1, 1, True]]},
    {"lots": [["A", 5, 2]], "orders": [["X", 1, 3, False]]},
]


def faulty(index, d, solve):
    data = deepcopy(d)
    if index == 0:
        for order in data["orders"]:
            order[3] = False
        return solve(data)

    if index == 1:
        # Each order checks the opening balance. Deduct reservations at the end.
        left = {lot: qty for lot, _, qty in data["lots"]}
        rows = []
        for order in data["orders"]:
            row = solve({"lots": deepcopy(data["lots"]), "orders": [order]})["orders"][0]
            rows.append(row)
            for lot, units in row[1]:
                left[lot] -= units
        return {"orders": rows, "left": [[k, v] for k, v in sorted(left.items()) if v > 0]}

    result = deepcopy(solve(deepcopy(data)))
    if index == 2:
        expiry = {lot: day for lot, day, _ in data["lots"]}
        result["left"].sort(key=lambda row: expiry[row[0]])
        return result

    if index == 3:
        for i, row in enumerate(result["orders"]):
            if row[2] and not data["orders"][i][3]:
                # Measure the deficit before rolling back this order's picks.
                probe = deepcopy(data)
                probe["orders"][i][3] = True
                row[2] = solve(probe)["orders"][i][2]
        return result

    raise IndexError(index)
