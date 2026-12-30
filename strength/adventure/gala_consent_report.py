"""Verify formal attire, confiscation, monitored re-entry, a real handover and later detention independently."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import artwing_check as checks
from strength.adventure import artwing_report as prior
from strength.adventure import grid_policy
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle

if __package__:
    from . import gala_compliance as run
else:
    import gala_compliance as run

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/gala-return-20261225"
TAPE = "offers.jsonl.xz"
CLOSE = 7200


def old_records():
    archive = prior.PUBLIC / prior.TAPE
    require(
        sha(archive.read_bytes())
        == json.loads((prior.PUBLIC / "evidence.json").read_bytes())["tape"],
        "old shift",
    )
    selected = {}
    with lzma.open(archive) as f:
        for name, k, v in map(json.loads, f):
            if (
                name.startswith("visitor-")
                and v["storage"]["response"]["response"] == "appeal"
            ):
                require(k not in selected, "duplicate predecessor")
                selected[k] = v
    require(len(selected) == 896, "incomplete comparison")
    return selected


def phase(v, earlier, case):
    e = v["q"]["expedition"]
    method = e["storage"]["method"]
    decision = e["oversight"]
    guard = decision["look"]
    gear = decision["gear"]
    s = v["storage"]
    past = earlier["storage"]
    t = s["contact"]["at"]
    visit = checks.clock.CASES[case]
    events = s["response"]["journal"]
    answer = v["route"]["why"]
    require(
        v["rankEligible"] is False
        and e["responseToStaff"] == "comply"
        and guard in run.WINDOWS
        and gear in ("accept", "exclude")
        and s["contacts"] == past["contacts"]
        and s["contact"] == past["contact"]
        and s["heard"] == past["heard"]
        and visit.packet() == e["storage"]["visit"]
        and t < CLOSE
        and events[:3] == past["response"]["journal"][:3]
        and [x for x in v["responseLog"] if x[0] <= t + 6]
        == [x for x in earlier["responseLog"] if x[0] <= t + 6]
        and [a["event"] for a in events[:3]] == ["seen", "returned", "questioned"]
        and events[1]["at"] == events[2]["at"] == t + 6
        and not checks.events(v, "shout")
        and not checks.events(v, "appeal"),
        "changed demand",
    )
    visible = events[1]["carried"]
    require(visible == (method == "exchange" and case in run.EXPOSED), "visible gear")
    custody = checks.events(v, "suit-visible")
    action = [x for x in v["responseLog"] if x[2] == "turn-over-suit"]
    require(len(custody) == len(action) == int(visible), "wrong hand")
    if visible:
        accepted = gear == "accept"
        require(
            custody[0]["at"] == t + 12
            and custody[0]["accepted"] == accepted
            and action[0]
            == [
                t + 12,
                "three",
                "turn-over-suit",
                [["studded", "gallery", "wing-guard"]] if accepted else [],
            ]
            and s["at"]["holder"] == ("wing-guard" if accepted else "three")
            and not s["fitted"]
            and s["armor"] == 13
            and not checks.times(v, "fit-suit"),
            "kept armor",
        )
    if gear == "exclude":
        require(
            visible
            and answer == "visible armor"
            and v["dead"]["status"] == "asked-to-leave"
            and v["at"] == t + 12
            and not checks.events(v, "at-gala"),
            "unsupported resolution",
        )
        first = None
    else:
        (proof,) = checks.events(v, "at-gala")
        first = (
            t
            + 12
            + 6 * int(visible)
            + 12 * int(method == "exchange" and case == "inside")
        )
        require(
            proof["at"] == first
            and proof["place"] == "gallery"
            and [first, "three", "accept-escort", []] in v["responseLog"]
            and first < CLOSE,
            "unpaid escort",
        )
        if method == "exchange" and case == "inside":
            require(
                [
                    t + 12,
                    e["prep"]["agent"],
                    "return-armor",
                    [["studded", "bay", "loan-bag"]],
                ]
                in v["responseLog"],
                "repacking",
            )
        stop = CLOSE if guard == "close" else first + guard
        watched = checks.events(v, "clearance")
        require(
            watched
            and all(
                a["at"] == first + (i + 1) * 6
                and a["watched"] == (a["at"] < stop)
                and a["busy"] == (a["at"] < stop or a["at"] < visit.end)
                and a["at"] < CLOSE
                for i, a in enumerate(watched)
            ),
            "unobserved opening",
        )
        require(all(a["busy"] for a in watched[:-1]), "passed a quiet opening")
    award = v["award"]
    if answer == "route observation":
        entries = [a[0] for a in v["responseLog"] if a[1:3] == ["three", "enter-bay"]]
        require(
            len(entries) == 2
            and first
            and entries[-1] == watched[-1]["at"] + 6 < CLOSE
            and not watched[-1]["busy"]
            and v["gate"]["clearance"]
            and v["gate"]["fixed"]
            and checks.one(v, "take-post") < CLOSE
            and e["actualArmor"] == s["armor"],
            "unpaid return",
        )
        require(
            bool(s["fitted"]) == (s["armor"] == 15)
            and (method == "spell") == (s["armor"] == 16),
            "protection",
        )
        if method == "spell":
            require(
                v["ward"]["remaining"] == 1
                and v["ward"]["payment"] == [["three", 6, 1]],
                "duplicate spell",
            )
        if s["fitted"]:
            require(
                s["at"]["holder"] == "three"
                and checks.one(v, "fit-suit") == 7260 + 6 * int(method == "cache"),
                "bad fitting",
            )
    else:
        require(
            answer in ("V15", "no return", "visible armor")
            and all(award[k] is None for k in ("handoff", "free", "total", "event"))
            and not any(
                t[2] in ("roof-step", "receipt", "recover-egg")
                for t in v["transitions"]
            ),
            "unearned mission",
        )
        if answer == "V15":
            require(
                s["response"]["guide"] == s["response"]["runner"] == "V15"
                and checks.events(v, "stall")[0]["at"]
                == watched[-1]["at"] + 60
                < CLOSE,
                "unbound diversion",
            )
        if answer == "no return":
            require(v["at"] + 12 >= CLOSE, "free time")
    return first, visible


def stats(load):
    ref = {
        (int(t["seed"]), int(t["repeat"]), t["mode"], t["plan"], t["arm"]): t
        for t in data(prior.old.previous.PUBLIC / "party.csv.gz")
    }
    old = old_records()
    calls, totals = Counter(), defaultdict(Counter)
    rows = []
    plans = {}
    lanes = {g: {} for g in grid_policy.MODES}
    finals = {}
    matched = []
    for key, case, arm, look, cust, prev, packet, label, q, after in run.plans():
        seed, n, g, plan = key
        name = run.tag(label)
        vals = load(name, digest(q), q)
        require(
            q == vals["q"] and digest(run.driver(label)) == vals["driver"],
            "changed player",
        )
        require(
            plans.setdefault(name, vals["edition"]) == vals["edition"],
            "different program",
        )
        old_entry = old[digest(packet)]
        t, seen = phase(vals, old_entry, case)
        outcome = vals["route"]["why"]
        s = vals["storage"]
        calls[name] += 1
        error = None
        if outcome == "route observation":
            try:
                checks.terminal(
                    (key, *after, vals),
                    ref[(*key, prior.old.reference(arm, s["armor"]))],
                )
            except grid_policy.RangeConflict as exc:
                error = str(exc)
        index = (seed, n, plan, arm, case, look, cust)
        require(index not in lanes[g], "duplicate replay")
        lanes[g][index] = error
        hand = int(vals["award"]["handoff"] == 75)
        free = int(vals["award"]["free"] == 25)
        oldhand = int(old_entry["award"]["handoff"] == 75)
        failed = not checks.events(old_entry, "appeal")[0]["success"]
        row = Counter(
            n=1,
            exposed=int(seen),
            calledBefore=int(failed),
            oldHand=oldhand,
            ready=int(outcome == "route observation"),
            deposit=int(seen and cust == "accept"),
            stall=int(outcome == "V15"),
            closing=int(outcome == "no return"),
            leave=int(outcome == "visible armor"),
            plate=int(s["fitted"]),
            delivery=hand,
            free=free,
            recovered=int(hand and failed),
            gained=int(hand > oldhand),
            lost=int(hand < oldhand),
            statusOpen=int(vals["award"]["free"] is None),
        )
        for which in (arm, "all"):
            for at in (case, "all"):
                totals[g, str(look), cust, which, at].update(row)
        rows.append(
            dict(
                grid=g,
                seed=seed,
                plan=plan,
                arm=arm,
                case=case,
                look=str(look),
                custody=cust,
                admission=t or 0,
                armor=s["armor"],
                stop=outcome,
                at=vals["at"],
                id=digest(q),
                **row,
            )
        )
        finals[key, case, arm, look, cust] = row
    for (key, case, arm, look, cust), item in finals.items():
        if not arm.startswith("base"):
            continue
        other = finals[key, case, arm.replace("base", "skip"), look, cust]
        matched.append(
            {
                "grid": key[2],
                "seed": key[0],
                "plan": key[3],
                "arm": arm,
                "case": case,
                "look": str(look),
                "custody": cust,
                "before": other["oldHand"] - item["oldHand"],
                "after": other["delivery"] - item["delivery"],
                "free": other["free"] - item["free"],
                "unresolved": item["statusOpen"] + other["statusOpen"],
            }
        )

    def check_dist(mode, key, issue):
        grid_policy.consistent(issue is None, str(issue))

    geo = grid_policy.choose(lanes, check_dist)
    require(len(rows) == 3712 and len(old) == 896, "incomplete comparison")
    groups = [
        dict(grid=g, look=k, custody=a, arm=b, case=c, **v)
        for (g, k, a, b, c), v in sorted(totals.items())
    ]
    return {"executors": plans, "sizes": dict(calls), "distance": geo}, {
        "routes": rows,
        "counts": groups,
        "paired": matched,
    }


def meta(out):
    stops = prior.batch.ed.facts()
    gala = read(prior.batch.ed.CH, prior.batch.ed.ENTRY + "6/entries")
    condition = next(v for v in gala if isinstance(v, str) and "visible armor" in v)
    return {
        "rankEligible": False,
        "schema": "return-to-gala-v1",
        "assumptions": list(run.WINDOWS),
        "rules": {"dress": digest(condition), "other": digest(stops)},
        "parents": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "tape": sha((out / TAPE).read_bytes()),
        "programs": {
            f.name: sha(f.read_bytes())
            for f in (
                Path(__file__),
                Path(run.__file__),
                Path(checks.__file__),
                Path(prior.__file__),
                HERE / "gala_escort.js.inc",
                HERE / "gala_guest.js.inc",
            )
        },
    }


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "external",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=5) as tape:

        def load(name, key, q):
            data = json.loads((root / name / (key + ".json")).read_bytes())
            require(data.pop("q") == q, "earlier action")
            tape.write(encode([name, key, data]) + b"\n")
            return data | {"q": q}

        h, tables = stats(load)
    for name, count in h["sizes"].items():
        require(len(list((root / name).glob("*.json"))) == count, "extra case")
        folder = h["executors"][name]
        verify_bundle(root / "museum-code" / folder, folder)
        require(
            run.driver("bay-" + name.split("-", 1)[1])
            == (root / (name + ".mjs")).read_text(),
            "driver changed",
        )
    h.update(meta(out))
    h["files"] = [
        save(out, name, t, compress=name != "counts") for name, t in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(h) + b"\n")
    print(h["sizes"], h["distance"])


def verify(out=PUBLIC):
    raw = json.loads((out / "evidence.json").read_bytes())
    files = raw.pop("files")
    require(
        {f.name for f in out.iterdir()}
        == {TAPE, "evidence.json", *(i[0] for i in files)},
        "extra file",
    )
    with lzma.open(out / TAPE) as src:

        def load(name, key, q):
            n, k, b = json.loads(next(src))
            require((name, key) == (n, k) and "q" not in b, "missing trace")
            return b | {"q": q}

        h, tables = stats(load)
        require(not src.read(1) and h | meta(out) == raw, "wrong program")
    for (name, rows), (file, n, token) in zip(tables.items(), files, strict=True):
        require(
            file == name + (".csv" if name == "counts" else ".csv.gz")
            and len(rows) == n
            and sha((out / file).read_bytes()) == token
            and data(out / file) == [{k: str(v) for k, v in q.items()} for q in rows],
            "changed " + file,
        )
    return h["distance"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
