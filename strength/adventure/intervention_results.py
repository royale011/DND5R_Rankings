"""Match the same patrol to its actual station outcome. All units are integer twelfths."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import paired_intervention as run
else:
    import paired_intervention as run

study, report, day = run.study, run.report, run.day
SOURCE = day.SOURCE
TAPE = "after.jsonl.xz"
PUBLIC = ROOT / "docs/work-notes/intervention-20261226"
ENDINGS = ("first", "finish", "selfSafe", "friends", "saved", "dead", "open", "low")
ARMS = ("ground", *study.ARMS)


def measure(summary, stats, *, changed, contact):
    if summary["conflict"]:
        require(not changed and stats is None, "compromised outcome")
        return Counter(n=1, conflict=1, taskOpen=3, open=4, high=12, broad=12)
    require(
        stats["first"] == summary["rescued"]
        and stats["saved"] + stats["open"] + stats["dead"] == 4,
        "lost status",
    )
    # A certified end on the active road also stops THIS continuous effort
    # to deliver the stone. Never create a second ten-minute cutoff at the fort.
    stopped = bool(summary["groundBreak"])
    require(
        not stopped
        or (not stats["arrived"] and not stats["trip"] and not stats["saved"]),
        "independent route",
    )
    delivery = (
        True if stats["finish"] else (False if stopped or stats["dead"] == 4 else None)
    )
    low, high = day.CURRENT.bounds(summary["rescued"], summary["taskOpen"], delivery)
    _, broad = day.CURRENT.bounds(
        summary["rescued"], summary["unknownIfExtra"], True if delivery else None
    )
    require(stats["lower"] == low * 12 and low <= high <= broad, "outcome drift")
    return Counter(
        n=1,
        ran=int(changed),
        conflict=0,
        arrived=stats["arrived"],
        trip=stats["trip"],
        first=stats["first"],
        ended=summary["ended"],
        taskOpen=summary["taskOpen"],
        finish=stats["finish"],
        handOpen=int(delivery is None),
        handClosed=int(delivery is False),
        selfSafe=stats["selfSafe"],
        friends=stats["friends"],
        saved=stats["saved"],
        dead=stats["dead"],
        open=stats["open"],
        low=int(low * 12),
        high=int(high * 12),
        broad=int(broad * 12),
        laterLoss=contact[3].bit_count() if contact else 0,
    )


def series(folder, history):
    deck = {
        int(r["index"]): r["identity"]
        for r in data(day.play.archived.checks.PUBLIC / "parties.csv")
    }
    checks = defaultdict(Counter)
    proofs = []
    with (
        lzma.open(folder / TAPE) as updated,
        lzma.open(SOURCE / day.play.archived.TAPE) as archive,
        lzma.open(day.OUTPUT / day.TAPE) as controls,
        lzma.open(report.base.PUBLIC / report.base.TAPE) as road,
        lzma.open(report.prior.PUBLIC / report.prior.TAPE) as ledger,
        lzma.open(history / report.TAPE) as previous,
    ):
        for j, case in enumerate(day.play.play.model.fresh()):
            seed, active, _, guard = json.loads(next(archive))
            a, originals, _, _ = json.loads(next(controls))
            b, baseline = json.loads(next(road))
            c, mounted = json.loads(next(ledger))
            d, pre, probes = json.loads(next(previous))
            f, reruns = json.loads(next(updated))
            require(seed == a == b == c == d == f == case[0], "lost starting point")
            requests = list(run.requests(probes))
            site = {}
            for (rec, activity, state), (key, pin, new) in zip(
                requests, reruns, strict=True
            ):
                require(
                    rec == key and pin == digest(activity) and state == new[0],
                    "unlinked payment",
                )
                i, h, g, _, k, _ = key
                site[i, h, g, k] = new
            require(len(site) == len(requests), "duplicate new arrivals")
            slot = case[1].index(0)
            edits = {(k, i, g): v for k, i, g, v in guard if k == "respond"}
            prior = {(i, h, g): z for k, i, h, g, z in originals if k == "respond"}
            earlier = {}
            trial = {}
            for i, h, g, k, owner, (reg, trace, at, action), _ in report.join(
                case, baseline, mounted, pre, probes, deck
            ):
                if k not in ARMS:
                    continue
                sig = i, h, g
                hand, unit, raw = active[2 * i + sorted(day.play.MODES).index(g)]
                require(hand == h and unit == g, "wrong seat")
                changed = False
                if k == "ground":
                    old, body = day.play.archived.apply_guard(
                        Counter(), raw, edits, ("respond", i, g)
                    )
                    old = old[:11]
                    body = body[:2] if body is not None else None
                    details = prior.pop(sig, None)
                    if details is not None:
                        require(details[:2] == [old, body], "old receipt")
                    require(old == reg, "old position")
                    earlier[sig] = (body, details)
                elif action and action[0]:
                    trial[i, g, k] = measure(
                        Counter(conflict=1), None, changed=False, contact=None
                    )
                    continue
                elif action and action[2]:
                    changed = True
                    details = site.pop((*sig, k))
                    require(reg == details[0], "new position")
                    body = details[1]
                else:
                    require(reg == raw[0][:11], "unpaid change")
                    body, details = earlier[sig]
                stats = day.assess(reg, body, slot)
                require(not stats["arrived"] or details, "no visit")
                contact = None
                if details and body:
                    day.contact(details, stats, "respond")
                    contact = details[2]
                report.base.admit("contact", reg, trace, bool(stats["finish"]))
                support = report.score.incomplete_support(
                    deck[i], case[2], mounted=owner is not None
                )
                value, _ = report.score.summarize(
                    f"{seed}/{i}/{g}/{k}", reg, trace, at, owner, k, action, support
                )
                trial[i, g, k] = measure(value, stats, changed=changed, contact=contact)
            require(
                not edits and not prior and not site and len(trial) == 82 * len(ARMS),
                "unused day",
            )
            for (i, g, k), z in trial.items():
                old = trial[i, g, "ground"]
                ref = trial[0, g, k]
                stand = trial[0, g, "ground"]
                done = not z["conflict"] and not ref["conflict"]
                body = not z["conflict"]
                inc = {name: z[name] - old[name] for name in ENDINGS}
                gain = {name: inc[name] - ref[name] + stand[name] for name in ENDINGS}
                if (
                    body
                    and z["ran"]
                    and (inc["finish"] or inc["first"] * inc["low"] < 0)
                ):
                    proofs.append(
                        {
                            "seed": seed,
                            "grid": g,
                            "arm": k,
                            "index": i,
                            "before": old["first"],
                            "after": z["first"],
                            "was": old["finish"],
                            "handed": z["finish"],
                            "safe": z["saved"],
                            "died": z["dead"],
                            "pending": z["open"],
                            "change12": inc["low"],
                            "both": int(done),
                            "netChange12": gain["low"] if done else "",
                        }
                    )
                for batch in ("all", "ab"[j // 286]):
                    t = checks[(g, k, i, batch)]
                    t.update(z)
                    t.update(
                        common=int(done),
                        own=int(body),
                        newHand=int(body and inc["finish"] > 0),
                        lostHand=int(body and inc["finish"] < 0),
                        versus=z["low"] - ref["low"],
                        least=z["low"] - ref["high"] if i else 0,
                        most=z["high"] - ref["low"] if i else 0,
                        **{"own_" + n: inc[n] * int(body) for n in ENDINGS},
                        **{"matched_" + n: inc[n] * int(done) for n in ENDINGS},
                        **{
                            "reference_" + n: (ref[n] - stand[n]) * int(done)
                            for n in ENDINGS
                        },
                        **{"paired_" + n: gain[n] * int(done) for n in ENDINGS},
                    )
        require(
            all(
                not stream.read(1)
                for stream in (updated, archive, controls, road, ledger, previous)
            ),
            "extra data",
        )
    seats = data(history / "seats.csv")
    evidence = []
    for v in seats:
        g, k, i, b = v["grid"], v["policy"], int(v["index"]), v["batch"]
        if k not in ARMS:
            continue
        t = checks.pop((g, k, i, b))
        require(
            (t["first"], t["ended"], t["taskOpen"], t["common"], t["paired_first"])
            == tuple(
                int(v[q])
                for q in ("rescued", "ended", "taskOpen", "common", "checkedChange")
            ),
            "incompatible road judgement",
        )
        require(
            t["n"] == (572 if b == "all" else 286)
            and t["conflict"] + t["own"] == t["n"]
            and t["saved"] + t["dead"] + t["open"] == 4 * t["n"]
            and t["saved"] == t["selfSafe"] + t["friends"]
            and t["finish"] + t["handClosed"] + t["handOpen"] + t["conflict"] == t["n"]
            and t["least"] <= t["versus"] <= t["most"]
            and (i or t["least"] == t["most"] == 0)
            and all(
                t["matched_" + name] - t["reference_" + name] == t["paired_" + name]
                for name in ENDINGS
            )
            and t["paired_low"] == t["paired_first"] + 9 * t["paired_finish"]
            and t["own_finish"] == t["newHand"] - t["lostHand"],
            "duplicate task or person",
        )
        evidence.append(
            dict(
                grid=g,
                arm=k,
                index=i,
                identity=deck[i],
                batch=b,
                **{p: t[p] for p in COLUMNS},
                rankEligible=False,
            )
        )
    require(not checks and len(evidence) == 738, "missing result")
    return {"day": evidence, "changed": proofs}


COLUMNS = [
    "n",
    "ran",
    "conflict",
    "arrived",
    "trip",
    "first",
    "ended",
    "taskOpen",
    "finish",
    "handOpen",
    "handClosed",
    "selfSafe",
    "friends",
    "saved",
    "dead",
    "open",
    "low",
    "high",
    "broad",
    "laterLoss",
    "common",
    "own",
    "newHand",
    "lostHand",
    "versus",
    "least",
    "most",
] + [
    prefix + n
    for prefix in ("own_", "matched_", "reference_", "paired_")
    for n in ENDINGS
]


def record(folder, history):
    a = day.measurement()
    b = json.loads((history / "evidence.json").read_bytes())["distance"]
    return {
        "schema": "intervention/1",
        "rankEligible": False,
        "original": run.signature(history),
        "procedure": sha(Path(__file__).read_bytes()),
        "history": sha((folder / TAPE).read_bytes()),
        "primary": "alternating"
        if "alternating" in (a["primary"], b["primary"])
        else "square",
        "measurements": [a, b],
    }


def publish(root, history, folder):
    require(
        not folder.exists() and not folder.resolve().is_relative_to(ROOT.resolve()),
        "new outside directory",
    )
    require(
        json.loads((root / "inputs.txt").read_bytes()) == run.signature(history),
        "inputs changed",
    )
    folder.mkdir()
    with lzma.open(folder / TAPE, "wb", preset=4) as dst:
        for seed, *_ in day.play.play.model.fresh():
            dst.write((root / f"{seed}.json").read_bytes() + b"\n")
    items = series(folder, history)
    indices = [save(folder, name, rows) for name, rows in items.items()]
    (folder / "evidence.json").write_bytes(
        encode(record(folder, history) | {"files": indices}) + b"\n"
    )


def verify(folder=PUBLIC, history=report.PUBLIC):
    manifest = json.loads((folder / "evidence.json").read_bytes())
    indices = manifest.pop("files")
    require(manifest == record(folder, history), "manifest mismatch")
    items = series(folder, history)
    for (key, rows), (name, n, pin) in zip(items.items(), indices, strict=True):
        require(
            name == key + ".csv"
            and len(rows) == n
            and sha((folder / name).read_bytes()) == pin
            and data(folder / name)
            == [{k: str(v) for k, v in row.items()} for row in rows],
            "inconsistent day table",
        )
    require(
        {x.name for x in folder.iterdir()}
        == {"evidence.json", TAPE, *(name for name, _, _ in indices)},
        "surplus results",
    )
    return len(items["day"])


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
