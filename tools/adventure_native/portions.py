"""Label the original 24 proxies. A measured segment is not a complete day."""

import csv, json, sys
from statistics import mean
from pathlib import Path
from strength.storage import ROOT, checksum
from strength.adventure.validation import encode
from strength.adventure.chain_catalog import require

D = ROOT / "docs/work-notes"


def read(path):
    return json.loads(path.read_bytes())


def capture(root, output, *, salvage, gold, spa):
    inputs = {f.stem: read(f) for f in sorted(root.glob("*.json"))}
    require(len(inputs) == 8, "eight segment jobs")
    for x in inputs.values():
        require(
            x["inputs"]
            == checksum(ROOT / "strength/adventure" / (x["module"] + ".py")),
            "changed recipe",
        )
    bell = read(root / "bell/measure.json")
    for case in bell:
        prior = next(
            v
            for v in read(D / "exact-20261228/vecna.json")
            if (v["width"], v["role"]) == (case["width"], case["role"])
        )
        require(
            all(case[k] == v for k, v in prior.items() if k not in ["sum", "seconds"]),
            "4E chapter changed",
        )
    throne = read(root / "crown/timing.json")
    old = read(D / "exact-20261228/crown.json")
    for group in ("measure", "alternate"):
        for a, b in zip(throne[group], old[group], strict=True):
            require(
                all(a[k] == v for k, v in b.items() if k not in ("wall", "loop")),
                "crown changed",
            )
    wall = {"salvage": salvage, "gold": gold, "spa": spa}
    proofs = {}
    for key, sub, archive in [
        ("spa", "confirm", "lily-confirm-20261227"),
        ("salvage", "relay", "salvage-20261218"),
        ("gold", None, "mine-groups-20261226"),
    ]:
        old = D / archive
        proofs[key] = {
            p.name: checksum(p) for p in sorted(old.iterdir()) if p.is_file()
        }
        if sub:
            require(
                proofs[key]
                == {p.name: checksum(p) for p in (root / sub).iterdir() if p.is_file()},
                "changed " + key,
            )
    data = dict(
        jobs=inputs,
        throne=throne,
        bell=bell,
        sanctum=read(root / "sanctum/measured.json"),
        wall=wall,
        checks=proofs,
        rankEligible=False,
    )
    output.write_bytes(encode(data))


def make(src, target):
    meta = read(src)
    base = D / "anchors-20261228/scope.csv"
    with base.open(encoding="utf-8-sig", newline="") as f:
        rows = [
            r
            for r in csv.DictReader(f)
            if r["scope"] != "timed" and r["case"] != "colossus"
        ]
    require(len(rows) == 24 and not meta["rankEligible"], "different question pool")
    w = meta["wall"]
    jobs = meta["jobs"]
    measured = {
        "gold": (w["gold"], "1", "矿洞交涉和接应，按 286 组同伴还原并复核原表"),
        "salvage": (w["salvage"], "1", "2,112 项搬运和交接，另核两张表及验收记录"),
        "spa": (w["spa"], "16", "既定开局下三席救援收束，384 组记录，36 项检查"),
        "4E@18": (
            sum(meta["sanctum"]["timing"]),
            "16",
            "512 个开局，分工、行动、追踪及报告",
        ),
        "4E@20": (
            next(a["seconds"] for a in meta["bell"] if a["role"] == "full"),
            "16",
            "固定原队，144 个开局，含 84 个未进终室的情况。四组换人另存",
        ),
        "throne": (
            mean(a["wall"] for a in meta["throne"]["measure"] if a["mode"] == "full"),
            "16",
            "21,736 个位置，两次完整执行取平均。另有共享和反应对照",
        ),
    }
    for key, text in {
        "hollow": "送回及恢复",
        "miners": "病人、行程和交付",
        "axe": "取琴接触与交付",
        "nightsea": "誓约、坐标、书与抄本",
        "pangil": "腐化解除与猎人离场，含旧版对照",
    }.items():
        measured[key] = (jobs[key]["wall"], "1", text)
    measured["spire"] = (
        jobs["spire"]["wall"] + jobs["haven"]["wall"],
        "1+1",
        "登高和整备两个进程分别计时，列两项之和",
    )
    for name in ("rhyme", "shard"):
        measured[name] = (jobs["spirit"]["wall"], "1", "两题同次执行，合计只算一次")
    require(
        len(measured) == 14 and set(measured) <= set(x["case"] for x in rows),
        "unmatched coverage",
    )
    with target.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.writer(output, lineterminator="\n")
        writer.writerow(
            [
                "case",
                "level",
                "title",
                "job",
                "seconds",
                "cores",
                "measured",
                "missing",
                "replaceFullEstimate",
                "rankEligible",
            ]
        )
        for r in rows:
            k = r["case"]
            duration, cores, note = measured.get(k, (None, "", "只有终点条件，未计时"))
            missing = (
                r["remaining"]
                if k != "salvage"
                else "登船前段、阻拦、特殊运输与送抵受领人"
            )
            job = ("spirit" if k in ("rhyme", "shard") else k) if duration else ""
            writer.writerow(
                [
                    k,
                    r["level"],
                    r["title"],
                    job,
                    round(duration, 5) if duration else "",
                    cores,
                    note,
                    missing,
                    False,
                    False,
                ]
            )


if __name__ == "__main__":
    if len(sys.argv) == 6:
        capture(
            Path(sys.argv[1]),
            Path(sys.argv[2]),
            salvage=float(sys.argv[3]),
            gold=float(sys.argv[4]),
            spa=float(sys.argv[5]),
        )
    else:
        make(Path(sys.argv[1]), Path(sys.argv[2]))
