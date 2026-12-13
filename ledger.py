"""Shared input and CLI contract for the two synthetic candidate builds."""
import csv
import json
import re
import sys


def load(path):
    with open(path, newline="", encoding="utf-8") as source:
        rows = csv.reader(source, strict=True)
        if next(rows, None) != ["shift", "receipt", "cents"]:
            raise ValueError("unexpected columns")
        amounts = {}
        for shift, receipt, cents in rows:
            if (shift != "S01" or not receipt or receipt in amounts
                    or not re.fullmatch(r"[0-9]+", cents)):
                raise ValueError("invalid receipt")
            amounts[receipt] = int(cents)
        if not amounts:
            raise ValueError("empty export")
        return amounts


def run(compare):
    try:
        if len(sys.argv) != 3:
            raise ValueError("two CSV paths required")
        cash, book = map(load, sys.argv[1:])
        if cash.keys() != book.keys():
            raise ValueError("different receipt sets")
        differences = compare(cash, book)
        result = {"status": "discrepancy" if differences else "match",
                  "differences": differences}
        code = int(bool(differences))
    except (OSError, ValueError, csv.Error):
        result, code = {"status": "input_error"}, 2
    print(json.dumps(result, sort_keys=True))
    return code
