"""Keep predeclared sheets, grant ownership and the live use ledger separate."""

import json
import os
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened
from strength.adventure.local_mix import published
from strength.adventure.mission_registry import current
from strength.adventure.validation import digest, encode

root = Path(os.environ["LC"])
bound = root / "bound"
pin = json.loads((bound / "20.json").read_bytes())["version"]
cards = json.loads(opened(bound / pin)["packet.json"])["selections"]
source = json.loads((root / "divine.json").read_bytes())
acting = os.environ["LKEY"]
measure = json.loads((root / "full-queue.json").read_bytes())


def chapter(book, ptr):
    return read(f"adventure/adventure-{book}.json", "/adventureData/0/data/" + ptr)


def primary():
    classes = {
        i: read("class/class-cleric.json", f"/classFeature/{i}") for i in (39, 45)
    }
    require(
        [(v["name"], v["source"], v["level"]) for v in classes.values()]
        == [
            ("Divine Intervention", "XPHB", 10),
            ("Greater Divine Intervention", "XPHB", 20),
        ],
        "ability identity",
    )
    require(
        "2d4" in str(classes[45]) and "Long Rest" in str(classes[39]),
        "cooldown recheck",
    )
    chapters = {}
    for book, ptr, term in [
        ("veor", "10/entries/2/entries/2", "gain a level"),
        ("veor", "11/entries/2", "return to the sanctum in Sigil to rest"),
        ("icc", "4/entries/5", "advance each character to level 20"),
        ("icc", "5/entries/1", "Level 20"),
        ("wdmm", "22/entries/5/entries/5", "Fresco"),
        ("wdmm", "23/entries/1", "17th level or higher"),
    ]:
        item = chapter(book, ptr)
        require(term in str(item), "chapter premise")
        chapters[f"{book}/{ptr}"] = digest(item)
    return dict(abilities={k: digest(v) for k, v in classes.items()}, chapters=chapters)


def group(name):
    weights = Counter()
    rows = defaultdict(list)
    decl = dict(measure["cohort"][name][-1])
    for key, sel in cards.items():
        if sel["identity"] != name:
            continue
        x = sel["profile"]
        sha = digest(x)
        phase = (x["readyDI"], x["greater"])
        phase = {
            (False, False): "cooling",
            (True, False): "ordinary",
            (True, True): "grand",
        }[phase]
        family = digest({k: v for k, v in x.items() if k not in ("readyDI", "greater")})
        cost = published(sel["familyWeight"])
        require(
            F(decl.pop(sha)) == cost and cost > 0 and x["level"] == 20,
            "mismatched registered hand",
        )
        weights[phase] += cost
        rows[family].append((sel["family"], phase, cost, sha, sel["sourceId"]))
    require(
        not decl
        and len(rows) == 6
        and weights == {"cooling": F(2, 5), "ordinary": F(1, 2), "grand": F(1, 10)},
        "missing a branch",
    )
    ledger = []
    for family, reps in sorted(rows.items()):
        total = sum(v for _, _, v, _, _ in reps)
        require(
            len(reps) == 3 and {k: q / total for _, k, q, _, _ in reps} == weights,
            "phase weights changed",
        )
        ledger.append(
            dict(
                physical=family,
                portion=str(total),
                branches=[
                    [i, k, str(q), h, grant] for i, k, q, h, grant in sorted(reps)
                ],
            )
        )
    return ledger


def gate(*, level, history, scenario, archive=False):
    require(level in (19, 20) and scenario in ("4D", "4E", "throne"), "different case")
    if archive:
        return "restore-signed-observation"
    if history is None:
        # The two cases are tests without a mixing probability. A scenario with
        # later long rests enumerates compatible remaining counts via conditions().
        return ("grand-or-ordinary" if level == 20 else "ordinary", "cooling")
    require(
        type(history) == dict
        and type(history.get("rests")) is int
        and history["rests"] >= 0
        and history.get("key")
        and history.get("uses") in ("none", "ordinary", "grand"),
        "no history",
    )
    if history["uses"] == "none":
        require(
            history.get("proof") == "first-at-20"
            and level == 20
            and history.get("priorDailyReady") is True,
            "old activation or unverified cooldown",
        )
        return "grand-or-ordinary"
    if history["uses"] == "grand":
        require(
            history.get("usedAt") == 20 == level
            and history.get("faces")
            and len(history["faces"]) == 2
            and all(type(i) is int and 1 <= i <= 4 for i in history["faces"]),
            "invalid use",
        )
        need = sum(history["faces"])
    else:
        require(10 <= history.get("usedAt", 0) <= level, "not acquired")
        need = 1
    if history["rests"] < need:
        return "cooling"
    return "grand-or-ordinary" if level == 20 else "ordinary"


def check():
    require(
        source["edition"]
        == json.loads((root / "amended.json").read_bytes())["amended"],
        "wrong payment version",
    )
    records = Counter()
    for key, old, greater, w, rest, low, high, left in source["rows"]:
        role, level = key.split(":")[:2]
        require(role in (acting, "Cleric"), "unbound class")
        require(
            low == (rest == 0) and high == (rest == 0 and int(level) == 20),
            "ownership mismatch",
        )
        if rest:
            require(left == rest, "unpaid use")
        elif high:
            require(2 <= left <= 8, "wrong 2d4")
        else:
            require(left == 1, "ordinary cooldown")
        records[role, level, rest] += published(w)
    require(
        len(source["rows"]) == 132
        and len(records) == 10
        and all(x == 1 for x in records.values()),
        "missing use",
    )
    require(
        gate(level=20, scenario="4D", history=None) == ("grand-or-ordinary", "cooling"),
        "silently reset",
    )
    for scene in ("4E", "throne"):
        require(
            gate(
                level=20,
                scenario=scene,
                history=dict(
                    key="new",
                    rests=0,
                    uses="none",
                    proof="first-at-20",
                    priorDailyReady=True,
                ),
            )
            == "grand-or-ordinary",
            "not available",
        )
        require(
            gate(
                level=20,
                scenario=scene,
                history=dict(key="predecessor", rests=0, uses="ordinary", usedAt=19),
            )
            == "cooling",
            "level change refilled use",
        )
        require(
            gate(
                level=20,
                scenario=scene,
                history=dict(key="continued", rests=1, uses="ordinary", usedAt=19),
            )
            == "grand-or-ordinary",
            "ordinary recovery lost",
        )
    for u in range(1, 5):
        for v in range(1, 5):
            for rest in (*range(9), 12, 100):
                result = gate(
                    level=20,
                    scenario="4D",
                    history=dict(
                        key="history", rests=rest, uses="grand", usedAt=20, faces=[u, v]
                    ),
                )
                require(
                    result == ("cooling" if rest < u + v else "grand-or-ordinary"),
                    "long-rest accounting",
                )
    proof = primary()
    proof.update(
        readings=digest(source),
        subject=group(acting),
        base=group("Cleric"),
        eligibility=False,
        pin=pin,
        output={day: current(20, day).signature for day in ("4E", "4D", "throne")},
    )
    print([r["portion"] for r in proof["subject"]], len(source["rows"]), digest(proof))
    (root / "cooldowns.json").write_bytes(encode(proof))


if __name__ == "__main__":
    check()
