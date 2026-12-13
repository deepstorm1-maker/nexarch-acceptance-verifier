"""Independent semantic variants for occupancy windows."""

NAMES = (
    "Numeric ordering of digit IDs",
    "Peak counts arrivals before departures",
    "Person-minutes only during overload",
    "Window-relative span endpoints",
)

WITNESSES = [
    dict(start=0, end=4, limit=1, events=[["2", 1, 3, 1], ["10", 1, 3, 1]]),
    dict(start=0, end=5, limit=1, events=[["A", 0, 2, 2], ["B", 2, 4, 3]]),
    dict(start=0, end=5, limit=2, events=[["A", 0, 4, 1], ["B", 1, 3, 3]]),
    dict(start=2, end=6, limit=2, events=[["A", 3, 5, 4]]),
]


def _id_key(label):
    if label.isdigit():
        digits = label.lstrip("0")
        return (0, len(digits), digits, label)
    return (1, label)


def faulty(index, d, solve):
    result = dict(solve(d))
    spans = result["spans"]
    if index == 0:
        result["spans"] = [[a, b, sorted(ids, key=_id_key)] for a, b, ids in spans]
    elif index == 1:
        changes = []
        for _, a, b, people in d["events"]:
            a, b = max(a, d["start"]), min(b, d["end"])
            if a < b:
                changes.extend([(a, people), (b, -people)])
        active = peak = 0
        for _, delta in sorted(changes, key=lambda x: (x[0], -x[1])):
            active += delta
            peak = max(peak, active)
        result["peak"] = peak
    elif index == 2:
        result["minutes"] = sum(
            people * max(0, min(b, finish) - max(a, begin))
            for a, b, _ in spans
            for _, begin, finish, people in d["events"]
        )
    elif index == 3:
        offset = d["start"]
        result["spans"] = [[a - offset, b - offset, ids] for a, b, ids in spans]
    else:
        raise IndexError(index)
    return result
