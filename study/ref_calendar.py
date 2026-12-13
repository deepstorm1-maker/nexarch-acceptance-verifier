"""Compute occupancy on consecutive intervals of constant attendance."""

import json
import sys
from itertools import pairwise


def solve(d):
    start, end = d["start"], d["end"]
    boundaries = {start, end}
    events = []
    for name, begin, finish, people in d["events"]:
        begin, finish = max(start, begin), min(end, finish)
        if begin < finish:
            boundaries.update((begin, finish))
            events.append((name, begin, finish, people))

    peak = minutes = 0
    spans = []
    span_start = None
    contributors = set()
    for left, right in pairwise(sorted(boundaries)):
        # No event starts or ends inside this interval.
        active = [(name, people) for name, begin, finish, people in events
                  if begin <= left < finish]
        count = sum(people for name, people in active)
        peak = max(peak, count)
        minutes += count * (right - left)

        if count > d["limit"]:
            if span_start is None:
                span_start = left
            contributors.update(name for name, people in active)
        elif span_start is not None:
            spans.append([span_start, left, sorted(contributors)])
            span_start = None
            contributors.clear()

    if span_start is not None:
        spans.append([span_start, end, sorted(contributors)])
    return {"peak": peak, "minutes": minutes, "spans": spans}


if __name__ == "__main__":
    print(json.dumps(solve(json.load(sys.stdin))))
