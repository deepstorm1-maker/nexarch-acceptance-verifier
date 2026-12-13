from ledger import run


def compare(cash, book):
    if sum(cash.values()) == sum(book.values()):
        return []
    return [{"receipt": key, "cash": cash[key], "book": book[key]}
            for key in sorted(cash) if cash[key] != book[key]]


if __name__ == "__main__":
    raise SystemExit(run(compare))
