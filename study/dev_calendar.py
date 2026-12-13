import json
import sys
from itertools import pairwise


def solve(d):
    start, end = d["start"], d["end"]
    events = []
    boundaries = {start, end}
    for name, begin, finish, people in d["events"]:
        left, right = max(begin, start), min(finish, end)
        if left < right:
            events.append((name, left, right, people))
            boundaries.update((left, right))

    peak = minutes = 0
    spans = []
    for left, right in pairwise(sorted(boundaries)):
        # Occupancy is constant until the next boundary.
        count = 0
        active = set()
        for name, begin, finish, people in events:
            if begin <= left < finish:
                count += people
                active.add(name)
        peak = max(peak, count)
        minutes += count * (right - left)
        if count > d["limit"]:
            if spans and spans[-1][1] == left:
                spans[-1][1] = right
                spans[-1][2].update(active)
            else:
                spans.append([left, right, active])

    return {
        "peak": peak,
        "minutes": minutes,
        "spans": [[a, b, sorted(ids)] for a, b, ids in spans],
    }


if __name__ == "__main__":
    json.dump(solve(json.load(sys.stdin)), sys.stdout)
