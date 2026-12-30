"""Paired safety counts at one explicit checkpoint, independent of task scores."""

from collections import Counter, defaultdict

from .chain_catalog import require
from .secure_people import Status, rate, transition

GROUPS = ("self", "others", "party", "together")


def four(fate):
    fate.check(15)
    return Status(int(fate.safe == 15), int(bool(fate.dead)), int(not fate.dead and fate.open != 0)).check(1)


def parts(status, subject):
    require(type(subject) is int and 0 <= subject <= 3, "invalid subject")
    status.check(15)
    bit = 1 << subject
    return status.part(bit), status.part(15 - bit), status, four(status)


def add(acc, left, right, subject):
    for name, x, y in zip(GROUPS, parts(left, subject), parts(right, subject), strict=True):
        cell = acc[name]
        cell["cases"] += 1
        cell["n"] += x.roster.bit_count()
        cell.update(transition(x, y))


def results(cell):
    n = cell["n"]
    g = {x + y: cell[x + y] for x in "SDU" for y in "SDU"}
    left = {x: sum(g[x + y] for y in "SDU") for x in "SDU"}
    ref = {x: sum(g[y + x] for y in "SDU") for x in "SDU"}
    require(
        n == sum(g.values()) > 0
        and left["S"] - ref["S"] == cell["observed"]
        and cell["low"] == left["S"] + ref["D"] - n
        and cell["high"] == n - left["D"] - ref["S"],
        "invalid paired denominator",
    )
    return {
        "cases": cell["cases"],
        "people": n,
        "safe": left["S"],
        "dead": left["D"],
        "pending": left["U"],
        "refSafe": ref["S"],
        "refDead": ref["D"],
        "refPending": ref["U"],
        "more": g["SD"] + g["SU"],
        "fewer": g["DS"] + g["US"],
        "net": cell["observed"],
        "percent": rate(left["S"], n),
        "refPercent": rate(ref["S"], n),
        "netPP": rate(cell["observed"], n),
        "floorPP": rate(cell["low"], n),
        "ceilingPP": rate(cell["high"], n),
        **g,
    }


def facts(code, alphabet):
    require(len(code) == 4 and all(c in alphabet for c in code), "unrecognized status")
    return Status(
        *(sum(1 << i for i, c in enumerate(code) if alphabet[c] == label) for label in "SDU")
    ).check(15)


def groups():
    return defaultdict(Counter)
