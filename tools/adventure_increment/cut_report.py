"""Compare independent rough-screen searches using the original dice engine."""

from pathlib import Path
import lzma, sys
from strength.adventure.chain_catalog import require
from strength.adventure.validation import digest, encode
from strength.damage.handoff import COLUMNS
from field_report import guarded
from totals import load, table
from numerical import portfolio

TRIALS = {
    "roughControl": "old",
    "roughKey": "ledger",
    "roughReverse": "rev",
    "roughShuffle": "shuffle",
    "roughEach": "equipment",
    "roughSupport": "assistance",
    "roughBoth": "both",
    "roughFlipped": "flipped",
    "roughUnordered": "unordered",
    "roughOrig": "old",
    "roughCold": "both",
}


def verify(trials):
    a = trials["roughControl"]
    b = trials["roughBoth"]
    for k, v in trials.items():
        names = sum(len(row["changed"]) for row in v["summary"])
        require(
            v["mode"] == TRIALS[k]
            and v["rankEligible"] is False
            and v["signed"]["complete"],
            "invalid trial",
        )
        require(
            a["original"] == v["original"]
            and all(row["identicalPayers"] for row in v["summary"]),
            "different sources",
        )
        require(
            sum(row["windows"] for row in v["summary"]) == 252
            and v["shares"] == a["shares"],
            "missing categories",
        )
        require(
            v["work"]
            == v["reused"] + v["executed"]
            == 20213 + v["added"] - v["removed"]
            == sum(v["after"].values()),
            "work",
        )
        if k in ("roughOrig", "roughCold"):
            require(v["reused"] == 0 and not v["parents"], "warm controlled run")
        if k in ("roughControl", "roughKey", "roughOrig"):
            require(
                v["raw"] == a["original"] and not names and v["result"] == a["result"],
                "non-numerical control changed",
            )
        if k in ("roughFlipped", "roughUnordered", "roughCold", "roughOrig"):
            base = a if k == "roughOrig" else b
            for key in (
                "querySet",
                "result",
                "cohorts",
                "after",
                "summary",
                "raw",
                "summaryCounts",
                "routes",
            ):
                require(v[key] == base[key], (k, key))
        if k in ("roughReverse", "roughShuffle", "roughBoth"):
            require(names == 16, "original witness")
    require(set(trials) == set(TRIALS), "partial timing")
    require(
        a["work"] == 20213 and b["work"] == 27588 and b["executed"] == 8810, "coverage"
    )


def report(root, out):
    base = portfolio(root / "firstcold")[0]
    results = {}
    keys = {}
    records = []
    for name, mode in TRIALS.items():
        folder = root / name
        d = load(folder / "trial.json")
        d["time"] = guarded(root, name)
        d["routes"] = []
        keys[name] = {
            key
            for _, _, _, rows in load(folder / "timed.json")["requests"]
            for key in rows
        }
        require(digest(sorted(keys[name])) == d["querySet"], "different tasks")
        menus, values, shares = portfolio(folder)
        require(values == d["raw"] and base.keys() == menus.keys(), "different cells")
        for choice in sorted(menus):
            a, b = base[choice], menus[choice]
            require(
                a["best"].keys() == b["best"].keys() and a["weights"] == b["weights"],
                "scope",
            )
            d["routes"].extend(
                [
                    [*choice, k, a["best"][k], v]
                    for k, v in sorted(b["best"].items())
                    if v != a["best"][k]
                ]
            )
        c = d["summaryCounts"]
        t = d["time"]
        records.append(
            dict(
                trial=name,
                mode=mode,
                equipment=c["equipmentSelected"],
                assistance=c["assistanceSelected"],
                offers=d["counts"]["offers"],
                differentRoutes=len(d["routes"]),
                queries=sum(d["before"].values()),
                jobs=d["work"],
                newSinceOld=d["added"],
                removed=d["removed"],
                reused=d["reused"],
                executed=d["executed"],
                inputMS=d["setupNS"] / 1e6,
                solverMS=d["solverNS"] / 1e6,
                wall=t["wall"] / 1e9,
                thermal=t["pause"] / 1e9,
                active=t["active"] / 1e9,
                peakC=t["peak"],
            )
        )
        results[name] = d
    verify(results)
    a = keys["roughEach"] - keys["roughControl"]
    b = keys["roughSupport"] - keys["roughControl"]
    both = keys["roughBoth"] - keys["roughControl"]
    joint = dict(
        bothOnly=len(both - a - b), singleOnly=len((a | b) - both), common=len(a & b)
    )
    out.mkdir(exist_ok=True)
    (out / "rough.json.xz").write_bytes(
        lzma.compress(
            encode(
                dict(rankEligible=False, columns=COLUMNS, sets=joint, trials=results)
            ),
            preset=1,
        )
    )
    table(out / "rough.csv", records)
    print(joint)
    for r in records:
        print(
            r["trial"],
            r["jobs"],
            r["executed"],
            r["differentRoutes"],
            r["wall"],
            r["active"],
        )


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:3]))
