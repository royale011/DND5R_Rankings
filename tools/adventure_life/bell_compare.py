"""Compare the same physical starts, without crediting conditional approach as a full day."""

from collections import Counter, defaultdict
from fractions import Fraction as F

from episode_pairs import bits, data, root, rows, visit

from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode


def read_moves(row):
    b = row["window"]
    seq = row["seen"]
    charges = Counter()
    for a in b["turns"]:
        if a[2] == "recovery-cast":
            charges[a[1]] += 1
    rest = [z for z in seq if z["kind"] == "personal-short-rest"]
    return dict(
        **visit(row),
        paladinCure=charges["Paladin"],
        wizardRecovery=charges["Wizard"],
        alteredPlan=bool(charges["Wizard"] and row["report"]["q"]["forecast"]),
        dayHD=sum(len(s["choices"]) for s in rest),
        restoredByRest=sum(s["after"][0] - s["was"][0] for s in rest),
        atRiskAfterRest=any(
            r["after"][0] * 2 <= row["roster"][i][2] for i, r in enumerate(rest)
        ),
        usedHour=bool(rest),
        unusedHour=bool(rest and all(z["was"] == z["after"] for z in rest)),
        single=bool(b.get("window", {}).get("single")),
        ejectedStable=bool(b.get("stableReturn")),
        close=any(y["kind"] == "expended" and y["claim"] == "chime-use" for y in seq),
    )


def done():
    labels = ("chapter-window", "chapter-care", "chapter-self")
    docs = {key: data(key + "-audit.json") for key in labels}
    weights = {
        ("Ref" if c["name"] == "Ref" else c["id"]): (c["name"], F(c["portion"]))
        for c in data("permissions.json")["cards"]
    }
    trial = defaultdict(Counter)
    record = defaultdict(list)
    effect = Counter()
    anchors = {}
    shares = defaultdict(list)
    for j in range(144):
        cases = [rows(key, j) for key in labels]
        present = defaultdict(Counter)
        for cells in zip(*cases, strict=True):
            old, g, h = cells
            name = old["id"]
            person, weight = weights[name]
            gap = old["tags"]["behind"]
            require(
                all(
                    v["id"] == name
                    and v["tags"] == old["tags"]
                    and v["report"]["q"] == old["report"]["q"]
                    for v in cells
                ),
                "not the same case",
            )
            old_turns = old["window"]["turns"]
            new_turns = g["window"]["turns"]
            require(
                old["window"]["first"] == g["window"]["first"]
                and g["window"]["first"] == h["window"]["first"],
                "unexplained prehistory",
            )
            if old_turns != new_turns:
                # The first tactical difference in the balcony itself must be a
                # newly bound treatment by a real actor, not another random seed.
                first = next((b for a, b in zip(old_turns, new_turns) if a != b), None)
                if first is None:
                    first = new_turns[len(old_turns)]
                require(
                    first[2] == "spell"
                    and first[3] in ("Cure Wounds", "Heal")
                    and first[1] in ("Paladin", "Wizard"),
                    "unrelated first difference",
                )
                effect["newAid"] += 1
            if h["window"]["turns"] != new_turns:
                require(
                    h["window"].get("window", {}).get("single"),
                    "unexplained earlier turn",
                )
                change = next(
                    (b for a, b in zip(new_turns, h["window"]["turns"]) if a != b), None
                )
                require(
                    change and change[2:4] == ["spell", "Power Word Stun"],
                    "premature split",
                )
                effect["newStun"] += 1
            elif not h["window"].get("stableReturn"):
                require(h == g, "reader observed a spurious change")
            else:
                effect["ejectedStable"] += 1
            for k, (label, item) in enumerate(zip(labels, cells, strict=True)):
                record[label].append([j, (person, gap, name), digest(item)])
                t = read_moves(item)
                require(
                    t["close"] == t["ended"]
                    and t["entered"] <= bool(item["window"]["obtained"]),
                    "missing chime",
                )
                require(
                    sum(
                        t[field]
                        for field in (
                            "ended",
                            "notCleared",
                            "horizon",
                            "noParty",
                            "ejectedStable",
                        )
                    )
                    == 1,
                    "unknown stop",
                )
                per = present[label, person, gap]
                per["n"] += weight
                for field, value in t.items():
                    per[field] += value * weight
                if k:
                    before = cells[k - 1]["report"]["won"]
                    after = item["report"]["won"]
                    per["wonOnlyNow"] += int(after and not before) * weight
                    per["wonOnlyBefore"] += int(before and not after) * weight
                if person == "Ref" and j == 28:
                    anchors[label] = dict(
                        onward=item["report"]["entered"],
                        hits=item["report"]["hits"],
                        won=item["report"]["won"],
                        stop=item["report"]["stop"],
                        hp=[
                            (s["id"], s["was"][0], s["after"][0], len(s["choices"]))
                            for s in item["seen"]
                            if s["kind"] == "personal-short-rest"
                        ],
                    )
        for key, counts in present.items():
            require(counts["n"] == 1, "lost team")
            for wave in ("all", 1 + j // 72):
                trial[key + (wave,)].update(counts)
        for label in labels:
            for phase in (0, 1):
                subject = present[label, "Cleric/Life Domain/XPHB", phase]
                for opponent, d in (
                    ("Cleric", phase),
                    ("Ref", 0),
                    ("Cleric/Life Domain/XPHB", 1),
                ):
                    if opponent.startswith("Cleric/") and phase:
                        continue
                    alt = present[label, opponent, d]
                    for field in ("balconyKO", "entered", "ended", "everKO"):
                        delta = subject[field] - alt[field]
                        shares[label, phase, opponent, field].append(delta)
    for label in labels:
        require(digest(record[label]) == docs[label]["trace"], "unverified source")
    result = dict(
        eligible=False,
        proof={k: v["trace"] for k, v in docs.items()},
        raw=effect,
        example=anchors,
        cases=[[*k, bits(c)] for k, c in trial.items()],
        paired=[
            [
                *k,
                len(m),
                sum(bool(t) for t in m),
                str(sum(t for t in m if t > 0)),
                str(sum(-t for t in m if t < 0)),
                str(sum(m)),
            ]
            for k, m in shares.items()
        ],
    )
    (root / "ritual-rested.json").write_bytes(encode(result))
    for k, v in trial.items():
        if k[-1] == "all":
            print(
                k,
                [
                    round(float(v[c]), 3)
                    for c in (
                        "entered",
                        "ended",
                        "wonOnlyNow",
                        "wonOnlyBefore",
                        "greater",
                        "held",
                        "single",
                        "unusedHour",
                    )
                ],
            )
    print(dict(effect), digest(result))


if __name__ == "__main__":
    done()
