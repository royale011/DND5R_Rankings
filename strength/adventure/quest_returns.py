"""Chapter-specific receipt tests. Never infer handover from possession or an opponent's defeat."""

import json
import sys
from dataclasses import dataclass
from fractions import Fraction as F
from itertools import combinations, product
from pathlib import Path

from strength.adventure import mission_registry as goals
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/quest-returns-20261226"
PINS = {
    "salvage": (
        "gos",
        4,
        {
            "7/2/2": "c9818e0f9821d9e88ee7f57a3b568d3c05e6e3cd678d50c594e59756bcc480fd",
            "10": "2d68c17cfdc3599d80d4e10abf91d96096be240f77bd792812fbfade9d3a6f5c",
        },
    ),
    "axe": (
        "kftgv",
        7,
        {
            "4": "72252c5079d71bc4363b9eaae2aa39c63b9cb9615dca1925f910932a7cd99b98",
            "9": "847f0ecbfe82061e658a929d4afc0cfa591fb98c19bcfda3ba8d4dd5a26a096f",
        },
    ),
    "express": (
        "kftgv",
        11,
        {
            "3/4": "508ad3a135705bd7fbba54203db162c23df389f280b85ede8d25fbbad9a7c563",
            "5": "1672d23ecf7fc1a49dc4e38f68a732f38a155ca72ee8f42a5b5bd3d341ee0eab",
            "6": "4f26852ef61cad7ecaa804403cbefc0e612ed1d62017720466565c10673003c9",
            "8/9/6": "3d5a81f39c0aa6f85a4090301ef511ea1c92651fbd31ebc79e76ece3022b881d",
            "9/1": "f907fadc3e02b26b189f96d2782a37645ba5d4b9a53c59a8f9b46b43ef03bb45",
        },
    ),
    "pages": (
        "cm",
        14,
        {
            "5/6": "1ab93f6c381f4bf78381dea4d0b03b108b4ca873f1bd72788cace37d397e76bd",
            "8/8/2": "b1b82f2dcb02a8d4497ac9506d4ee5000e5176e107e52172fb258a5ff59bb33f",
            "9/0": "486c210e576db1d24ab93c5ac50129f92725583f4ceb74c20dc271ffb3d5069a",
        },
    ),
}
PHYSICAL = {
    "salvage": (4, "Aubreck-box", "Aubreck"),
    "axe": (6, "Golden Axe", "Frody"),
    "pages": (12, "stolen-pages", "Avowed"),
}
NAMES = {
    "Karnyros": frozenset(("voice", "expression", "sound")),
    "Errtok": frozenset(("voice",)),
    "Hexalanthe": frozenset(("voice", "gesture", "movement", "sound")),
}


def verify():
    for book, ch, refs in PINS.values():
        for k, h in refs.items():
            require(
                digest(
                    read(
                        f"adventure/adventure-{book}.json",
                        f"/adventureData/0/data/{ch}/entries/"
                        + k.replace("/", "/entries/"),
                    )
                )
                == h,
                "different chapter",
            )
    return {
        "inputs": digest(PINS),
        "code": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
    }


@dataclass(frozen=True)
class Transfer:
    item: str
    sender: str
    recipient: str
    time: int
    verified: bool


def physical(day, first, events, *, intact, closed=False):
    require(
        day in PHYSICAL and type(closed) is type(intact) is bool, "unknown delivery"
    )
    level, what, client = PHYSICAL[day]
    require(type(first) is str and first and first != client, "not an acquisition")
    owner = first
    now = -1
    for event in events:
        require(
            isinstance(event, Transfer)
            and event.item == what
            and event.sender == owner
            and type(event.recipient) is str
            and event.recipient
            and owner != event.recipient
            and type(event.time) is int
            and event.time > now
            and event.verified is True,
            "missing or conflicting handover",
        )
        owner = event.recipient
        now = event.time
    achieved = owner == client and intact
    value = True if achieved else False if closed else None
    return goals.current(level, day).value({"delivery": value})


@dataclass(frozen=True)
class Account:
    whom: str
    moment: int
    receiver: str
    recorded: frozenset[str]
    preserved: bool
    transmitted: int | None


def contract(accounts, *, freed, outside, deadline_closed=False):
    require(
        type(freed) is int
        and type(outside) is int
        and min(freed, outside) >= 0
        and type(deadline_closed) is bool,
        "unproved release",
    )
    evidence = {name: None for name in NAMES}
    used = set()
    for q in accounts:
        require(
            isinstance(q, Account)
            and q.whom in NAMES
            and q.whom not in used
            and type(q.moment) is int
            and max(freed, outside) < q.moment
            and type(q.recorded) is frozenset
            and q.recorded <= NAMES[q.whom]
            and type(q.preserved) is bool
            and (
                q.transmitted is None
                or type(q.transmitted) is int
                and q.transmitted > q.moment
            ),
            "wrong commission or impossible transfer",
        )
        used.add(q.whom)
        # A written description can encode non-verbal parts. No new check
        # is imposed when delivery of the complete account has been verified.
        if (
            q.receiver == "Golden Vault"
            and q.transmitted is not None
            and q.recorded == NAMES[q.whom]
            and q.preserved
        ):
            evidence[q.whom] = True
    if deadline_closed:
        evidence = {k: bool(v) for k, v in evidence.items()}
    return goals.current(9, "express").value(evidence)


def samples():
    goods = []
    for name, (level, subject, client) in PHYSICAL.items():
        for n, ok, closed in product((1, 2, 3), (False, True), (False, True)):
            order = ("first", "carrier", "dispatch", client)
            seq = tuple(
                Transfer(subject, order[i], order[i + 1], (i + 1) * 6, True)
                for i in range(n)
            )
            s = physical(name, "first", seq, intact=ok, closed=closed)
            goods.append(
                {
                    "task": name,
                    "stage": order[n],
                    "complete": ok,
                    "closed": closed,
                    "low": s.low,
                    "high": s.high,
                    "rankEligible": False,
                }
            )
    records = []
    modes = sorted(set().union(*NAMES.values()))
    for n in range(5):
        for flags in combinations(modes, n):
            for issued, ok, closed in product((False, True), repeat=3):
                witness = [
                    Account(
                        k,
                        30,
                        "Golden Vault",
                        frozenset(flags) & v,
                        ok,
                        86430 if issued else None,
                    )
                    for k, v in NAMES.items()
                ]
                s = contract(witness, freed=10, outside=20, deadline_closed=closed)
                require(
                    s.low
                    == F(sum(set(flags) >= u for u in NAMES.values()), 3) * issued * ok,
                    "wrong account",
                )
                records.append(
                    {
                        "evidence": " / ".join(flags),
                        "transmitted": issued,
                        "preserved": ok,
                        "closed": closed,
                        "low": s.low,
                        "high": s.high,
                        "rankEligible": False,
                    }
                )
    return {"goods": goods, "names": records}


def report(out=None):
    record = verify()
    if out is not None:
        require(
            not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
            "external outputs",
        )
        out.mkdir()
        record["tables"] = [save(out, k, v) for k, v in samples().items()]
        (out / "evidence.json").write_bytes(encode(record))
        return
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    refs = m.pop("tables")
    require(m == record, "different source")
    for (f, n, h), (k, t) in zip(refs, samples().items(), strict=True):
        require(
            f == k + ".csv"
            and n == len(t)
            and h == sha((PUBLIC / f).read_bytes())
            and data(PUBLIC / f) == [{z: str(v) for z, v in s.items()} for s in t],
            "different receipt",
        )


if __name__ == "__main__":
    report(Path(sys.argv[1]) if len(sys.argv) > 1 else None)
