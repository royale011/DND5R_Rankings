"""Non-overlapping measured work only. Keep heat and predecessor costs separate."""

from pathlib import Path
import sys, lzma, json
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode
from totals import table, load
from field_report import guarded
from stage_opening import SUB


def artifact(path):
    return json.loads(lzma.decompress(path.read_bytes()))


def scenario(root, out):
    hand = artifact(out / "damage.json.xz")["rows"]
    doors = artifact(out / "gate.json.xz")
    runs = load(root / "field.json")
    signed = {x["identity"]: x for x in load(out / "menus.json")["actors"]}
    full = []
    population = []
    raw = {}
    for i, sub in enumerate(SUB):
        card = load(root / ("role" + str(i)) / "card.json")
        gate = ("gateF", "gateL", "gateE")[i]
        role = ("fighter", "life", "evoker")[i]
        prep = ("prepareF", "prepareL", "prepareE")[i]
        dpr = ("menuF", "menuL", "menuE")[i]
        receipt = runs[role]
        count = len(card["profiles"])
        duty = doors["timings"][gate]
        require(
            card["actor"] == sub == duty["signed"]["group"]
            and receipt["actors"] == [sub]
            and receipt["matches"] in runs,
            "mismatched subject",
        )
        enrolled = hand[sub]["warm"]
        name = receipt["task"]
        codes = [
            ("input", prep),
            ("gate", gate),
            ("missionPair", name),
            ("damage", dpr),
        ]
        clocks = [guarded(root, source) for stage, source in codes]
        checks = [load(root / (k + ".json")) for _, k in codes]
        batches = sorted((x["origin"], x["origin"] + x["wall"]) for x in checks)
        require(all(y <= x for (_, y), (x, _) in zip(batches, batches[1:])), "overlap")
        require(
            clocks[2] == receipt["workers"]
            and clocks[1] == duty["guard"]
            and clocks[-1]["wall"] / 1e9 == signed[sub]["clock"]["wall"]
            and signed[sub]["scope"] == enrolled["verified"],
            "wrong accounting",
        )
        raw[sub] = dict(cards=card, timing=clocks, labels=codes)
        at3 = [r for r in doors["summary"] if r["identity"] == sub]
        require(
            len(at3) == 4 and all(r["worlds"] == at3[0]["worlds"] for r in at3), "scope"
        )
        require(
            all(n[-1] and len(n[-1]) == count for n in receipt["observed"]),
            "profile totals",
        )
        for entry in at3:
            population.append(
                dict(
                    subject=sub,
                    level=3,
                    grid=entry["ruler"],
                    task="mountain",
                    batch=entry["batch"],
                    paidProfiles=entry["worlds"] // 286,
                    observedProfiles=entry["totalTraceClasses"],
                    tested=entry["worlds"],
                    differentPerOpening=entry["decisions"],
                    eventPaths=entry["events"],
                    sameLogDifferentResult="",
                )
            )
        for _, mode, task, stats, paths, example, _, weights in receipt["observed"]:
            population.append(
                dict(
                    subject=sub,
                    level=13,
                    grid=mode,
                    task=task,
                    batch="both",
                    paidProfiles=len(weights),
                    observedProfiles=paths,
                    tested=stats["calls"],
                    differentPerOpening=stats["actions"],
                    eventPaths="",
                    sameLogDifferentResult=stats["sameLogDistinctResult"],
                )
            )
        for stage in ("wall", "active"):
            order = sorted(range(len(codes)), key=lambda j: -clocks[j][stage])
            total = sum(t[stage] for t in clocks)
            for rank, j in enumerate(order):
                time = clocks[j]
                full.append(
                    dict(
                        identity=sub,
                        view=stage,
                        part=codes[j][0],
                        position=rank + 1,
                        cores=time["cores"],
                        seconds=time[stage] / 1e9,
                        pauseSeconds=time["pause"] / 1e9,
                        warmupOutside=time["waiting"] / 1e9,
                        portion=round(time[stage] / total, 7),
                        measuredSum=total / 1e9,
                        completeArticle=False,
                    )
                )
        print(
            sub,
            "DPR",
            len(enrolled["menus"]),
            "profiles",
            count,
            "observed sec",
            [round(q["active"] / 1e9, 2) for q in clocks],
        )
    table(out / "segments.csv", full)
    table(out / "paths.csv", population)
    (out / "field.json.xz").write_bytes(
        lzma.compress(
            encode(dict(tasks=runs, initial=raw, rankEligible=False)), preset=2
        )
    )


if __name__ == "__main__":
    scenario(*map(Path, sys.argv[1:3]))
