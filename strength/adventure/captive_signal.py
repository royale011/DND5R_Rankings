"""Audit the courier separately so warning Klarg cannot also add an enemy at H6."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_alarm as action
from . import captive_report as prior
from . import grid_policy as grid
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load
from .validation import digest, verify_bundle

trial = action.trial
ARMS = ("ordinary", "able", "ordinary-post", "able-post", "ordinary-chief", "able-chief")
PAIRS = (
    ("ordinary", "able"),
    ("ordinary-post", "able-post"),
    ("ordinary-chief", "able-chief"),
    ("ordinary", "ordinary-post"),
    ("able", "able-post"),
    ("ordinary-post", "ordinary-chief"),
    ("able-post", "able-chief"),
    ("ordinary", "ordinary-chief"),
    ("able", "able-chief"),
)


def verify_alarm(c, signal):
    a = c["alarm"]
    require(
        c["bolted"] == [a["id"]] and not c["goers"] and a["kind"] == signal and a["hp"] > 0,
        "duplicate runner",
    )
    t = c["fled"]
    require(a["post"] == t + 6000 and c["entered"] > t + 6126, "not enough time")
    path = [[t, "junction", "trail"], [t + 6000, "trail", "outer-post"]]
    if signal == "chief":
        require(
            [a[k] for k in ("reached", "heard", "departed")] == [t + 6060, t + 6066, t + 6126],
            "missing report",
        )
        path.extend([[t + 6060, "outer-post", "h8"], [t + 6126, "h8", "outer-post"]])
    else:
        require("heard" not in a and "reached" not in a, "unexpected warning")
    require(
        c["movements"] == path
        and any(
            e["id"] == a["id"] and e["hp"] == a["hp"] and e["zone"] == "outer-post" and e["escaped"]
            for e in c["goblins"]
        ),
        "lost scout",
    )


def verify_start(before, x, signal):
    c = x["checkpoint"]
    verify_alarm(c, signal)
    old = before["checkpoint"]
    for k in (
        "bolted",
        "flight",
        "capture",
        "guard",
        "awake",
        "location",
        "escort",
        "ready",
        "legs",
        "pit",
        "arrival",
        "entered",
    ):
        require(c.get(k) == old.get(k), "advance knowledge " + k)
    require(
        [r for r in x["combat"] if r[0] == "road"] == [r for r in before["combat"] if r[0] == "road"],
        "changed road",
    )
    for event in x["steps"]:
        d = event[4] or {}
        if d.get("action") == "inner-entry":
            require(
                d["warned"] == (signal == "chief") and c["alarm"]["id"] not in d["active"],
                "phantom reinforcement",
            )


def basis(out):
    return {
        p.name: sha(p.read_bytes())
        for p in [
            Path(__file__),
            Path(action.__file__),
            prior.HERE / "captive_alarm.js.inc",
            out / "proof.json",
        ]
    }


def collect(parent, main, extra, verify_rolls=None):
    codes = load(extra, "links")
    require(
        load(main, "links") == parent["programs"] and codes.keys() == parent["programs"].keys(),
        "different baseline",
    )
    with tempfile.TemporaryDirectory(dir=extra) as tmp:
        for k, v in parent["programs"].items():
            verify_bundle(extra / "programs" / codes[k], codes[k])
            require(codes[k] == action.build(Path(tmp), main / "programs" / v).name, "program mismatch")
    rows = []
    counts = {}
    measures = {}
    details = []
    for side in trial.SIDES:
        group = action.parents(main, side)
        base = {}
        for arm, positions in group.items():
            raw = load(main, arm + "-" + side)
            require([len(raw), digest(raw)] == parent["inputs"][arm + "-" + side], "changed input")
            for key, x in positions.items():
                r = prior.audit.inspect(x, side, arm)
                base[arm, key] = r
                rows.append(r)
        for signal in action.SIGNALS:
            qs = action.candidates(group, signal)
            answers = {}
            batches = {m: {} for m in grid.MODES}
            for flight in ("living", "fighting"):
                file = side + "-" + signal + "-" + flight
                raw = load(extra, file)
                counts[file] = [len(raw), digest(raw)]
                require(
                    [v["q"] for v in raw] == [q for q in qs if q["captive"]["flight"] == flight],
                    "incomplete courier",
                )
                for x in raw:
                    k = trial.addr(x)
                    require((k, flight) not in answers, "duplicate branch")
                    source = group["ordinary" if flight == "living" else "able"][k]
                    verify_start(source, x, signal)
                    if verify_rolls:
                        verify_rolls(x)
                    r = prior.audit.inspect(x, side, flight)
                    answers[k, flight] = r
                    c = x["checkpoint"]
                    details.append(
                        {
                            a: r[a]
                            for a in (
                                "side",
                                "grid",
                                "seed",
                                "level",
                                "arm",
                                "delivered",
                                "open",
                                "dead",
                                "safe",
                                "witness",
                            )
                        }
                        | {
                            "signal": signal,
                            "fledAt": c["fled"],
                            "reportedAt": c["alarm"].get("heard", ""),
                            "h6At": c["entered"],
                            "reachedH8": r["entered"],
                        }
                    )
                    batches[k[2]][k[:2], flight] = x
            # Pair on intended inputs, including absent runners. Never require
            # a runner to escape under both rulers in order to keep the opening.
            aligned = {m: {} for m in grid.MODES}
            for arm, positions in group.items():
                for k, x in positions.items():
                    fk = (k, x["q"]["captive"]["flight"])
                    if x["checkpoint"]["bolted"]:
                        r = answers[fk]
                        measured = batches[k[2]][k[:2], fk[1]]
                    else:
                        r = base[arm, k]
                        measured = None
                    aligned[k[2]][arm, *k[:2]] = measured
                    rows.append({**r, "arm": arm + "-" + signal})
            measures[side + "-" + signal] = grid.choose(
                aligned, lambda m, k, x: None if x is None else prior.audit.geometry(m, k, x)
            )
            print(side, signal, len(answers), flush=True)
            del batches, aligned
        del group
    return rows, details, codes, counts, measures


def report(main, extra, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (main, extra, out)), "external evidence"
    )
    parent = prior.public(out)
    rows, details, codes, counts, measures = collect(parent, main, extra)
    teams, pairs, effects = prior.summarize(rows, ARMS, PAIRS)
    mode = prior.primary(parent, measures)
    history = prior.data(out / "history.csv")
    for col in ("direction", "withOpen"):
        group = Counter(
            e[col]
            for e in effects
            if e["grid"] == mode and e["part"] == "all" and e["before"] + "-" + e["after"] != "ordinary-able"
        )
        history.append({"scope": "runner-" + col, "n": sum(group.values()), **{k: group[k] for k in LABELS}})
    meta = {
        "rankEligible": False,
        "programs": codes,
        "basis": basis(out),
        "inputs": counts,
        "geometry": measures,
        "primary": mode,
        "executed": len(details),
        "files": [
            save(out, "runner", details, compress=True),
            save(out, "runner-teams", teams),
            save(out, "runner-paired", pairs),
            save(out, "runner-effects", effects),
            save(out, "runner-history", history),
        ],
    }
    (out / "runner.json").write_text(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    public(out)


def public(out=prior.PUBLIC):
    parent = prior.public(out)
    meta = json.loads((out / "runner.json").read_text())
    require(
        meta["rankEligible"] is False
        and meta["basis"] == basis(out)
        and meta["primary"] == prior.primary(parent, meta["geometry"])
        and set(meta["geometry"]) == {s + "-" + a for a in action.SIGNALS for s in trial.SIDES}
        and set(meta["inputs"])
        == {
            s + "-" + a + "-" + f for a in action.SIGNALS for s in trial.SIDES for f in ("living", "fighting")
        }
        and sum(n for n, h in meta["inputs"].values()) == meta["executed"],
        "unbound runner",
    )
    expected = {
        "runner-teams.csv": 144,
        "runner-paired.csv": 72,
        "runner-effects.csv": 108,
        "runner.csv.gz": meta["executed"],
        "runner-history.csv": len(prior.data(out / "history.csv")) + 2,
    }
    require(
        len(meta["files"]) == len(expected) and {k: n for k, n, h in meta["files"]} == expected,
        "missing signal",
    )
    for k, n, h in meta["files"]:
        require(sha((out / k).read_bytes()) == h and len(prior.data(out / k)) == n, "changed signal " + k)
    return meta


if __name__ == "__main__":
    report(*(Path(a) for a in sys.argv[1:]))
