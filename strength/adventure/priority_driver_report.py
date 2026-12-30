"""Compare one driver's receipt with the two paired party routes. Do not add rescue credit."""

import json
import sys
from itertools import product
from pathlib import Path

from strength.storage import ROOT

from . import priority_driver as driver
from . import priority_report as main
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .ritual_trials import load
from .validation import digest, verify_bundle

a = main.a
j = a.j
HERE = Path(__file__).parent


def verify(row):
    done = row["done"]
    positions = row["positions"]
    require(
        not row["rankEligible"]
        and row["road"]["finished"]
        and row["road"]["started"]
        and positions["barthen"] == ["village", None],
        "unverified wagon",
    )
    require(
        all(positions[i][0] == "junction" for i in ("wizard", "cleric", "rogue", "bearer1", "bearer2")),
        "excess travelers",
    )
    if row["road"]["lost"]:
        require(
            done is None
            and row["assignment"] == "road-not-cleared"
            and not row["receipts"]
            and "leg" not in row,
            "free delivery",
        )
        return
    leg = row["leg"]
    require(
        leg["from"] == "junction"
        and leg["to"] == "village"
        and leg["driver"] == "warlock"
        and leg["roster"] == ["warlock", "supply-wagon", "ox-a", "ox-b"]
        and leg["delta"] == 14400
        and leg["seconds"] in (14400, 14403)
        and leg["spent"] == 28800
        and row["assignment"] == "driver-arrived"
        and done == row["now"]
        and done >= leg["at"] + 600
        and 600 <= (done + 25200) % 86400 <= 46800,
        "wrong journey or daylight",
    )
    require(
        row["receipts"] == [{"at": done, "id": "hand-over", "start": done - 600, "who": "warlock"}]
        and positions["warlock"][0] == "village"
        and positions["provisions"] == ["village", "supply-wagon"]
        and all(positions[k] == ["village", "barthen"] for k in leg["roster"][1:]),
        "missing transfer",
    )


def inputs(out):
    return {
        k.name: sha(k.read_bytes())
        for k in (
            out / "evidence.json",
            Path(__file__),
            HERE / "priority_driver.py",
            HERE / "priority_driver.js.inc",
            HERE / "wagon_sources.json",
        )
    }


def records(folder, side, arm, signature):
    rows = load(folder, arm + "-" + side)
    require(signature == [len(rows), digest(rows)], "unverified route")
    return {a.addr(v): v for v in rows if v["q"]["level"] == 1}


def report(source, clock, hauls, hold, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external report")
    meta = main.public(out)
    parents = a.runs.gate.public()["clock"]["deliver"]
    codes = load(source, "links")
    for k, v in parents.items():
        require(codes[k] == driver.child(source / "programs", clock / "programs" / v).name, "changed split")
        verify_bundle(source / "programs" / codes[k], codes[k])
    prior = j.parent.public()["runs"]
    rows = []
    proofs = {}
    for side in a.SIDES:
        trips = load(source, side)
        require([r["q"] for r in trips] == driver.questions(side), "incomplete traveler check")
        proofs[side] = [len(trips), digest(trips)]
        bank = {}
        for arm in a.runs.ORDERS:
            digest_key = arm + "-" + side
            for src, folder, authority in (("archive", hauls, prior), ("repeat", hold, meta["raw"])):
                for key, x in records(folder, side, arm, authority[digest_key]).items():
                    # Only compare the shared road prefix and first approach. No
                    # post-rest settlements from the previous edition are reused.
                    k = (key, arm)
                    require(k not in bank, "repeated start")
                    bank[k] = (src, x)
        for r in trips:
            verify(r)
            k = a.addr(r)
            src, y = bank[k, "deliver"]
            _, p = bank[k, "pursue"]
            require(
                r["q"] == y["q"]
                and r["road"] == y["checkpoint"]["road"] == p["checkpoint"]["road"]
                and r["draws"] == y["addressed"][: len(r["draws"])]
                and r["draws"],
                "inconsistent opening",
            )
            reached = r["done"] is not None
            if reached:
                require(
                    [x[1:] for x in r["personnel"]] == [z[:2] for z in y["haul"]["rests"][0]["before"]]
                    and r["personnel"][2][0] == "warlock"
                    and p["checkpoint"]["entered"] is not None,
                    "different health or first contact",
                )
            rows.append(
                {
                    "source": src,
                    "grid": k[2],
                    "side": side,
                    "seed": k[1],
                    "roadWon": int(reached),
                    "driverHP": r["personnel"][2][1] if reached else None,
                    "depart": r["leg"]["at"] - r["leg"]["seconds"] if reached else None,
                    "standingCost": r["leg"]["seconds"] - 14400 if reached else None,
                    "receipt": r["done"],
                    "wholeReceipt": y["haul"]["received"],
                    "pursuitH6": p["checkpoint"].get("entered"),
                    "pursuitActor": int(any(t[0] == "h6" and t[1] == "warlock" for t in p["combat"])),
                    "pursuitTarget": int(any(t[0] == "h6" and t[3] == "warlock" for t in p["combat"])),
                    "trace": digest(r),
                }
            )
    info = {
        "basis": inputs(out),
        "programs": codes,
        "raw": proofs,
        "file": save(out, "driver", rows),
        "rankEligible": False,
        "threePersonRescue": False,
        "primary": meta["primary"],
    }
    (out / "driver.json").write_text(json.dumps(info, sort_keys=True, indent=2) + "\n")
    public(out)
    for src, mode, side in product(a.runs.BLOCKS, j.grid.MODES, a.SIDES):
        g = [x for x in rows if (x["source"], x["grid"], x["side"]) == (src, mode, side) and x["roadWon"]]
        print(
            src,
            mode,
            side,
            len(g),
            max(x["receipt"] for x in g),
            sum(x["pursuitH6"] < x["receipt"] for x in g),
            sum(x["receipt"] != x["wholeReceipt"] for x in g),
            sum(x["driverHP"] == 1 for x in g),
            flush=True,
        )


def public(out=main.PUBLIC):
    meta = main.public(out)
    info = json.loads((out / "driver.json").read_bytes())
    f, n, h = info["file"]
    require(
        info["rankEligible"] is False
        and info["threePersonRescue"] is False
        and info["basis"] == inputs(out)
        and info["primary"] == meta["primary"]
        and f == "driver.csv"
        and n == 2048
        and sha((out / f).read_bytes()) == h,
        "driver evidence",
    )
    keys = {(r["source"], r["grid"], r["side"], int(r["seed"])) for r in main.read(out / f)}
    require(
        keys
        == {
            (tag, m, s, seed + i)
            for tag, pair in a.runs.BLOCKS.items()
            for seed, m, s, i in product(pair, j.grid.MODES, a.SIDES, range(a.runs.SIZE))
        },
        "missing opener",
    )
    return info


if __name__ == "__main__":
    report(*(Path(k) for k in sys.argv[1:]))
