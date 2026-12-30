"""Replay and audit the conditional 4D action without importing unobserved outcomes."""

import csv
import io
import lzma
import sys
from copy import deepcopy
from pathlib import Path

from strength.adventure import shelter_score
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode

if __package__:
    from .workshop_precision import ARMS, PIN, PLANS, batch
else:
    from workshop_precision import ARMS, PIN, PLANS, batch
# 4D has a separate stop, withdrawal and body outcome.
WEIGHT = (425, 425, 150)


def readout(mask):
    require(len(mask) == 3 and set(mask) <= {"Y", "-", "?"}, "invalid delivery")
    return [
        sum(w for w, mark in zip(WEIGHT, mask, strict=True) if mark == "Y"),
        sum(w for w, mark in zip(WEIGHT, mask, strict=True) if mark != "-"),
    ]


def inspect(row, mode):
    available, stock, priority = ARMS.get(mode, (False, 0, "free"))
    spent = free = converted = effective = surges = naturalOnes = 0
    seen = set()
    recap = []
    records = [r for r in row["effects"] if r.get("type") == "smash"]
    used = set()
    for r in records:
        require(
            r["id"] == "cleric"
            and r["hand"] == "cleric-4"
            and r["mod"] == 5
            and r["prof"] == 6,
            "different attack",
        )
        surges += int(r["burst"])
        for h in r["hits"]:
            point = h["natural"]
            require(h["faces"] == [point] and 1 <= point <= 20, "natural attack")
            m = h["precision"]
            naturalOnes += int(point == 1)
            turn = m["round"]
            action = turn, h["index"]
            require(
                action not in seen
                and (3 <= h["index"] < 6 if r["burst"] else 0 <= h["index"] < 3),
                "duplicated attack",
            )
            seen.add(action)
            payable = available and point != 1 and point + 11 < 17
            size = 0
            if payable:
                if priority == "paid" and stock > spent:
                    size = 10
                elif turn not in used:
                    size = 8
                elif priority != "free" and stock > spent:
                    size = 10
            if size == 8:
                used.add(turn)
                free += 1
            if size == 10:
                spent += 1
            require(
                m["size"] == size
                and m["balance"] == stock - spent
                and m["freeUsed"] == (turn in used),
                "payment or extra action",
            )
            add = m["add"]
            require(
                (1 <= add <= size if size else add == 0)
                and h["total"] == point + 11 + add,
                "incorrect bonus",
            )
            hit = point != 1 and point + 11 + add >= 17
            faces = h["base"]
            cap = 6 if r["weapon"] == "Scimitar" else 8
            require(
                r["weapon"] in ("Scimitar", "Rapier")
                and len(faces) == int(hit) * (1 + int(point == 20))
                and all(1 <= v <= cap for v in faces),
                "not weapon damage",
            )
            damage = sum(faces) + 5 if hit else 0
            loss = min(h["prior"], damage) if damage >= 10 else 0
            require(
                hit == h["hit"]
                and damage == h["damage"]
                and h["prior"] - h["after"] == loss,
                "threshold or doubled roll",
            )
            if size and hit:
                converted += 1
                effective += int(loss > 0)
            recap.append(
                [
                    turn,
                    h["index"],
                    point,
                    size,
                    add,
                    stock - spent,
                    damage,
                    h["prior"],
                    h["after"],
                ]
            )
    require(len(used) == free and spent <= stock, "unavailable charge")
    return {
        "free": free,
        "paid": spent,
        "remaining": stock - spent,
        "converted": converted,
        "damageConversions": effective,
        "naturalOnes": naturalOnes,
        "surges": surges,
        "attacks": recap,
    }


def essential(row):
    # The new actuator adds transaction evidence and a bundle address. All
    # pre-existing readouts, actions, costs, times and rolls must still match.
    copy = deepcopy(row)
    copy.pop("tape")
    for e in copy["effects"]:
        if e.get("type") == "smash":
            for hit in e["hits"]:
                hit.pop("precision", None)
    return copy


def measure(row, name, mode):
    masks, proof, alternative = shelter_score.report(row)
    require(not alternative and not row["rankEligible"], "unexecuted withdrawal")
    summary = (
        inspect(row, mode)
        if mode != "base"
        else {
            "surges": sum(
                int(r["burst"]) for r in row["effects"] if r.get("type") == "smash"
            )
        }
    )
    end = row["end"]
    return dict(
        label=name,
        mode=mode,
        seed=row["q"]["seed"],
        grid=row["q"]["grid"],
        proof=proof,
        masks=masks,
        points=readout(masks["observed"]),
        broken=not row["pillars"][0]["hp"],
        hp=row["pillars"][0]["hp"],
        deaths=sum(int(p[3]) for p in end),
        standing=sum(int(p[2] > 0 and not p[3]) for p in end),
        stop=row["stop"],
        input=digest(row["q"]),
        prior=digest(
            [
                row[k]
                for k in (
                    "before",
                    "prepaid",
                    "begin",
                    "prefix",
                    "epoch",
                    "initialEquipment",
                )
            ]
        ),
        ending=digest(
            [
                row[k]
                for k in (
                    "end",
                    "final",
                    "post",
                    "stop",
                    "finishState",
                    "expenditure",
                    "paid",
                    "withdrawal",
                )
            ]
        ),
        receipt=digest(row),
        evidence=row["tape"],
        **summary,
    )


def read_only(root, name, mode, gate, tactic, shop):
    path = root / ("shop" if shop else "openings") / f"{mode}-{name}-{gate}-{tactic}.gz"
    require(path.is_file(), "missing replay")
    return batch(root, name, mode, gate, tactic, 1, shop)


def series(root, gate, tactic, shop):
    modes = ["base", "free", "reserve", "paid"] if shop else ["base", *ARMS]
    before = {}
    points = []
    for name, mode in [("Ref", "base")] + [("Fighter", m) for m in modes]:
        raw = read_only(root, name, mode, gate, tactic, shop)
        require(len(raw) == 128, "missing group")
        if name == "Fighter":
            if mode == "base":
                before["base"] = raw
            else:
                for j, rec in enumerate(raw):
                    require(
                        all(
                            rec[k] == before["base"][j][k]
                            for k in (
                                "before",
                                "prepaid",
                                "begin",
                                "prefix",
                                "epoch",
                                "initialEquipment",
                                "q",
                            )
                        ),
                        "not same starting conditions",
                    )
                    if mode == "inactive":
                        orig = before["base"][j]
                        require(
                            essential(rec) == essential(orig),
                            "inactive permission changed a result",
                        )
                    if not shop and mode == "free":
                        require(
                            essential(rec) == essential(before["empty"][j]),
                            "unused balance changed actions",
                        )
            if mode == "empty":
                before["empty"] = raw
        points.extend(measure(v, name, mode) for v in raw)
    return points


def summarize(points, gate, style, shop):
    out = []
    for name, mode in sorted({(r["label"], r["mode"]) for r in points}):
        for grid in ("square", "alternating"):
            q = [
                r
                for r in points
                if (r["label"], r["mode"], r["grid"]) == (name, mode, grid)
            ]
            ref = [r for r in points if (r["label"], r["grid"]) == ("Ref", grid)]
            base = [
                r
                for r in points
                if (r["label"], r["mode"], r["grid"]) == ("Fighter", "base", grid)
            ]
            require(
                len(q) == 64
                and len({r["seed"] for r in q}) == 64
                and [v["seed"] for v in ref]
                == [v["seed"] for v in q]
                == [v["seed"] for v in base],
                "paired identities",
            )

            def mean(seat, s):
                return sum(v["points"][s] for v in seat) / (10 * len(seat))

            def value(seat):
                return mean(seat, 0)

            lo, hi = value(q), mean(q, 1)
            out.append(
                dict(
                    gear="rapier" if shop else "issued",
                    plan=gate,
                    style=style,
                    grid=grid,
                    role=name,
                    mode=mode,
                    n=len(q),
                    broken=sum(r["broken"] for r in q),
                    disabled=sum(r["masks"]["observed"][0] == "Y" for r in q),
                    exit=sum(r["masks"]["observed"][1] == "Y" for r in q),
                    body=sum(r["masks"]["observed"][2] == "Y" for r in q),
                    deaths=sum(r["deaths"] for r in q),
                    unresolved=sum(r["points"][0] != r["points"][1] for r in q),
                    low=lo,
                    high=hi,
                    relativeLow=lo - mean(ref, 1),
                    relativeHigh=hi - value(ref),
                    addedLow=lo - mean(base, 1),
                    addedHigh=hi - value(base),
                    **{
                        k: sum(r.get(k, 0) for r in q)
                        for k in [
                            "paid",
                            "free",
                            "converted",
                            "damageConversions",
                            "surges",
                        ]
                    },
                    rankEligible=False,
                )
            )
    return out


def audit(root, dest):
    groups = []
    table = []
    for shop in (False, True):
        for gate, style in PLANS:
            raw = series(root, gate, style, shop)
            group = {"shop": shop, "gate": gate, "style": style, "records": raw}
            groups.append(group)
            table.extend(summarize(raw, gate, style, shop))
    require(
        len(table) == 96 and sum(len(v["records"]) for v in groups) == 6144,
        "incomplete witnesses",
    )
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(table[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(table)
    dest.mkdir(exist_ok=True)
    (dest / "results.csv").write_bytes(buf.getvalue().encode("utf-8-sig"))
    (dest / "rolls.json.xz").write_bytes(
        lzma.compress(
            encode({"rule": PIN, "groups": groups, "rankEligible": False}), preset=5
        )
    )
    print(len(table), "confirmed")


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
