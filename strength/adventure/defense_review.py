"""Verify the source edition, outcomes, turn order or damage mix on paid reloads."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure import (
    ability_review,
    ability_sources,
)
from strength.adventure import protector_results as previous
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import initiative_arms, matched_arms, typed_wards
else:
    import initiative_arms
    import matched_arms
    import typed_wards

CATEGORIES = {"order": initiative_arms, "resistance": typed_wards}
OUT = ROOT / "docs/work-notes"
TAPE = previous.TAPE


def directory(name):
    require(name in CATEGORIES, "unknown study")
    return OUT / f"defense-{name}-20261226"


def sources(model):
    heroes = {r["identity"]: r for r in data(ability_review.PUBLIC / "subjects.csv")}
    nodes = data(ability_review.PUBLIC / "nodes.csv")
    proof = {}
    for code, (who, short, _) in model.SHEETS.items():
        header = heroes[who]
        src = header["source"]
        root = json.loads(ability_sources.path_of(src).read_bytes())
        path = header["header"]
        top = root["subclass"][int(path.split("/")[-1])]
        require(
            header["pool"] == "core"
            and digest(top) == header["sha256"]
            and ability_sources.identity(top) == who
            and top["shortName"] == short,
            "changed identity",
        )
        for level, feat in model.FEATURES[code]:
            [item] = [
                row
                for row in nodes
                if row["identity"] == who
                and row["name"] == feat
                and int(row["level"]) == level
            ]
            point = item["pointer"]
            value = root["subclassFeature"][int(point.split("/")[-1])]
            require(
                value["source"] == item["source"] == top["source"]
                and value["subclassShortName"] == short
                and value["name"] == feat
                and value["classSource"] == header["reference"]
                and value["level"] == level <= 13
                and digest(value) == item["sha256"],
                "different text",
            )
            proof[code, feat] = [
                who,
                header["group"],
                src,
                point,
                header["reference"],
                level,
                item["sha256"],
            ]
    return [[code, name, *v] for (code, name), v in sorted(proof.items())]


def costs(model, tag, arm, marks):
    require(
        arm in ("off", *model.SHEETS[tag][2])
        and set(marks) <= set(model.CUES)
        and all(type(a) is int and a >= 0 for a in marks.values()),
        "unknown trigger",
    )
    c = Counter(marks)
    if model is initiative_arms:
        require(
            c["check"] == 1
            and c["ready"] <= 1
            and c["active"] == int(arm != "off")
            and c["first"] <= c["present"] <= 1
            and bool(c["position"]) == bool(c["present"])
            and c["first"] == int(c["position"] == 1)
            and c["bonus"] == (5 if tag == "draw" else 4) * c["active"],
            "not a valid check",
        )
    else:
        charge = sum(c[k] for k in model.LIMITS[arm])
        require(
            c["strike"] >= c["reduced"] >= c["onlyBlade"]
            and c["deflected"] + c["dodge"] <= c["strike"]
            and c["asleep"] <= c["blast"]
            and c["resisted"] + c["noRage"] == charge
            and c["noRage"] * (arm != "mourning") == 0
            and c["raw"] <= 2 * c["removed"] <= c["raw"] + c["resisted"]
            and c["removed"] <= c["raw"]
            and bool(c["resisted"]) == bool(c["raw"]),
            "check type and rounding",
        )
    return c


def exposed(model, counts, site):
    rooms = (
        {"trail", "station"}
        if site == "road"
        else {"den", "overhang", "mouth", "exit-" + site}
    )
    return int(
        any(
            q["resisted"] or q["active"]
            for k, v in counts.items()
            if k in rooms
            for q in v
        )
    )


def durations(model, folder):
    result = []
    with lzma.open(folder / TAPE) as stream:
        for raw in stream:
            seed, slot, cases = json.loads(raw)
            for code, _, _, _, rows in cases:
                off = {}
                for grid, arm, road, giant, counts, _cert, people, reps in rows:
                    if arm == "off":
                        off[grid] = counts
                    if model is initiative_arms and arm != "off":
                        baseline = off[grid]["trail"]
                        trial = counts["trail"]
                        require(
                            trial["position"] <= baseline["position"]
                            and trial["ready"] == baseline["ready"] == 1,
                            "bad shared initiative",
                        )
                        result.append(
                            {
                                "seed": seed,
                                "seat": slot,
                                "tag": code,
                                "grid": grid,
                                "prior": baseline["position"],
                                "active": trial["position"],
                                "passed": baseline["position"] - trial["position"],
                                "rankEligible": False,
                            }
                        )
    return result


def residuals(folder):
    """Follow a reduction to the correct terminal, with no added weight for third-party subchoices."""
    from collections import defaultdict

    from strength.adventure import volunteer_exit as trial

    groups = defaultdict(Counter)
    with lzma.open(folder / TAPE) as f:
        for raw in f:
            _, slot, cases = json.loads(raw)
            bit = 1 << slot
            for tag, _, _, _, lines in cases:
                for g, arm, z, paths, info, cert, people, repeat in lines:
                    if arm == "off":
                        old = (g, paths, people)
                        continue
                    require(old[0] == g, "other scale")
                    for j, (name, v) in enumerate(people):
                        q = groups[tag, g, arm, name]
                        probe = Counter(info.get("exit-" + name, {}))
                        past = old[2][j][1]
                        q["n"] += 1
                        if not probe["resisted"]:
                            continue
                        q.update(
                            contact=1,
                            recordChange=int(paths[j] != old[1][j]),
                            statusChange=int(v != past),
                            slotsChange=int(
                                paths[j][trial.OUTPUT.index("totalSlots")]
                                != old[1][j][trial.OUTPUT.index("totalSlots")]
                            ),
                        )
                        for mark, body in (("old", past), ("new", v)):
                            out, hp, stable, dead, through, _missing = body
                            ending = (
                                "dead"
                                if bit & dead
                                else "through"
                                if bit & through
                                else "outside"
                                if bit & out
                                else "insideHP"
                                if bit & hp
                                else "stable"
                                if bit & stable
                                else "dying"
                            )
                            q[mark + "_" + ending] += 1
    out = []
    for (k, g, a, mode), t in sorted(groups.items()):
        props = ("dead", "through", "outside", "insideHP", "stable", "dying")
        require(
            t["n"] == 572
            and all(
                sum(t[m + "_" + p] for p in props) == t["contact"]
                for m in ("old", "new")
            ),
            "lost terminal",
        )
        fields = (
            "n",
            "contact",
            "recordChange",
            "statusChange",
            "slotsChange",
            *(m + "_" + p for m in ("old", "new") for p in props),
        )
        out.append(
            dict(
                tag=k,
                grid=g,
                arm=a,
                task=mode,
                **{k: t[k] for k in fields},
                rankEligible=False,
            )
        )
    return out


def evaluate(model, folder):
    # Use the same group+clock checks as the earlier paired observations.
    with (
        patch.object(previous.trial, "feature", model),
        patch.object(previous, "FIELDS", model.CUES),
        patch.object(previous, "condition", lambda *args: costs(model, *args)),
        patch.object(previous, "exposure", lambda *args: exposed(model, *args)),
    ):
        result = previous.evaluate(folder)
    if model is initiative_arms:
        result["queue"] = durations(model, folder)
    else:
        result["endpoints"] = residuals(folder)
    return result


def stamp(model, folder):
    return {
        "rankEligible": False,
        "proof": sources(model),
        "version": matched_arms.stamp(model),
        "modules": {
            Path(m.__file__).stem: sha(Path(m.__file__).read_bytes())
            for m in [
                sys.modules[__name__],
                previous,
                previous.archive,
                previous.ability_summary,
            ]
        },
        "inputs": [sha(p.read_bytes()) for p in previous.archive.PRIOR],
        "endings": sha((previous.exit_confirm.PUBLIC / "evidence.json").read_bytes()),
        "blade": digest(read("bestiary/bestiary-xmm.json", "/monster/292")),
        "blast": digest(
            read(
                "adventure/adventure-veor.json",
                "/adventureData/0/data/4/entries/8/entries/6/entries/8",
            )
        ),
        "tape": sha((folder / TAPE).read_bytes()),
    }


def generate(name, src, out):
    model = CATEGORIES[name]
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(matched_arms.stamp(model)),
        "unpaid",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
    tables = [save(out, k, t) for k, t in evaluate(model, out).items()]
    (out / "evidence.json").write_bytes(
        encode(stamp(model, out) | {"tables": tables}) + b"\n"
    )
    print(tables)


def verify(name, folder=None):
    model = CATEGORIES[name]
    folder = folder or directory(name)
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(encode(info) == encode(stamp(model, folder)), "source mismatch")
    for (k, t), (file, n, h) in zip(
        evaluate(model, folder).items(), tables, strict=True
    ):
        require(
            file == k + ".csv"
            and len(t) == n
            and sha((folder / file).read_bytes()) == h
            and data(folder / file)
            == [{k: str(v) for k, v in row.items()} for row in t],
            "changed comparisons",
        )
    return {key: n for key, n, h in tables}


if __name__ == "__main__":
    mode = sys.argv[1]
    if len(sys.argv) == 4:
        generate(mode, *map(Path, sys.argv[2:]))
    else:
        print(verify(mode))
