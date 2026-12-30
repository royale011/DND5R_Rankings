"""Checks for the signed 1E entry only. Trial payments never authorize an effect."""

from pathlib import Path
from functools import lru_cache
import json, sys
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.adventure.continuity_edition import opened

HERE = Path(__file__).parent
BOOK = HERE / "gate-rights.json"
ATTACK = {"Magic Missile", "Ray of Frost", "Sacred Flame", "Eldritch Blast"}
HEAL = {"Healing Word", "Cure Wounds"}


def make(edition):
    files = opened(edition)
    packet = json.loads(files["packet.json"])
    spells = json.loads(files["adventure/mountain-binding.json"])["spells"]
    kits = json.loads(files["adventure/rotation.json"])["sheets"]
    table = {}
    for pick, kit in kits.items():
        if kit["cls"] == "Ref":
            table[pick] = dict(issuer=kit["sourceId"], rights={})
            continue
        row = packet["selections"][pick]
        access = row.get("transactionAccess", row["access"])
        require(kit["sourceId"] == row["sourceId"] and row["level"] == 3, "wrong pick")
        source = row["sourceId"]
        rights = {}
        for spell in sorted(kit["cantrip"]):
            parent = packet["selections"][kit["cls"] + ":3:0:0:0:0"]
            require(
                spell in parent["access"]["classCantrips"]
                and spells[spell]["level"] == 0,
                "cantrip",
            )
            rights[spell] = dict(
                route="cantrip",
                base=0,
                print=spells[spell]["sourceRef"],
                rule=parent["sourceId"],
                grant="class-cantrip",
            )
        for g in access["planner"]["grants"]:
            spell = g["resource"]
            spec = row["rules"].get(g["id"])
            if spell not in HEAL | ATTACK or not spec or not spells[spell]["level"]:
                continue
            if not {"free", "slot"}.intersection(spec["families"]):
                continue
            permitted = set(spec["families"]) & {"free", "slot"}
            require(len(permitted) == 1 and spell not in rights, "ambiguous source")
            route = next(iter(permitted))
            plan = access["planner"]
            active = spell in set(plan["profile"]["known"]) | set(
                plan["alwaysPrepared"]
            )
            if not active:
                continue
            require(
                spec["printRef"]["sourceId"].endswith(":" + spells[spell]["sourceRef"]),
                "print",
            )
            rights[spell] = dict(
                route=route,
                base=spells[spell]["level"],
                print=spells[spell]["sourceRef"],
                rule=spec["ruleRef"]["sourceId"],
                grant=g["id"],
                ref=g["sourceRef"]["sourceId"],
            )
        table[pick] = dict(issuer=source, rights=rights)
    return dict(edition=edition.name, picks=table, rankEligible=False)


@lru_cache(1)
def book():
    body = json.loads(BOOK.read_bytes())
    require(digest(body) == BOOK_SHA, "unreviewed gate entitlement")
    return body


def delta(before, after, route, rank, paid, spent=False):
    require(
        all(
            isinstance(v, list) and all(type(n) is int and n >= 0 for n in v)
            for v in (before, after)
        )
        and len(before) == len(after),
        "invalid slot count",
    )
    require(
        type(rank) is int and type(paid) is bool and type(spent) is bool,
        "invalid charge",
    )
    require(
        route in ("slot", "cantrip", "free")
        and (
            (route == "cantrip" and rank == 0)
            or (route == "slot" and 1 <= rank <= len(before))
            or (route == "free" and 1 <= rank <= 9)
        ),
        "unknown route or rank",
    )
    require(spent == (paid and route == "free"), "wrong free-use response")
    require(
        all(
            a - b == int(paid and route == "slot" and i == rank)
            for i, (a, b) in enumerate(zip(before, after, strict=True), 1)
        ),
        "wrong slot delta",
    )


def check(q, r):
    data = book()
    bill = r.get("casting")
    require(
        type(bill) is dict
        and bill.get("authority") == BOOK_SHA
        and len(q["picks"]) == 4,
        "missing payment proof",
    )
    indices = [f"seat{i}" for i in range(4)]
    require(
        len(r["starts"]) == len(r["final"]) == 4
        and q["picks"][q["hero"]].rsplit(":", 5)[0] == q["role"],
        "identity",
    )
    balances = [s[4] for s in r["starts"]]
    index = []
    last_step = -1
    free_spent = set()
    seen = set()
    for entry in bill["entries"]:
        step, actor, target, spell, route, rank, source, previous, current, used, ok = (
            entry
        )
        require(
            type(step) is int
            and step >= 0
            and actor in indices
            and (step, actor, spell) not in seen,
            "duplicate or wrong actor",
        )
        require(step >= last_step, "nonmonotonic payment")
        last_step = step
        seen.add((step, actor, spell))
        pos = indices.index(actor)
        option = data["picks"][q["picks"][pos]]
        proof = option["rights"].get(spell)
        require(
            proof is not None
            and digest([actor, option["issuer"], spell, proof]) == source
            and proof["route"] == route
            and type(rank) is int
            and rank >= proof["base"],
            "wrong entitlement",
        )
        require(previous == balances[pos], "discontinuous balance")
        delta(previous, current, route, rank, ok, used)
        if ok:
            require(
                isinstance(target, str)
                and target
                and ((target in indices) == (spell in HEAL))
                and spell in HEAL | ATTACK,
                "wrong target",
            )
            if route == "free":
                require((actor, source) not in free_spent, "free charge repeated")
                free_spent.add((actor, source))
            index.append([step, actor, spell, target])
        else:
            require(target is None, "unpaid effect")
        balances[pos] = current
    require(index == bill["effects"], "wrong effect order or binding")
    require(balances == [v[4] for v in r["final"]], "unexplained ending balance")
    require(
        digest([q, bill["entries"], bill["effects"], r["payments"], r["journal"]])
        == bill["proof"],
        "unbound payment receipt",
    )
    return bill["entries"]


BOOK_SHA = "97c0ecf962d67943ff32d2b6f2684791fd73b9683d5f61875890cff70fd1a338"
if __name__ == "__main__":
    t = make(Path(sys.argv[1]))
    print(digest(t))
    if BOOK.exists():
        require(book() == t, "changed issuance")
    else:
        BOOK.write_bytes(encode(t) + b"\n")
