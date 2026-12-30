"""Pair a second mission by the actual field kit. A mechanically identical sheet warrants review."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from contextlib import ExitStack
from pathlib import Path

from strength.adventure import arsenal_report, companion_report, expedition_report
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import reach_replay as repeat
else:
    import reach_replay as repeat

test = repeat.mission
old = test.shared_actions_report
PUBLIC = ROOT / "docs/work-notes/paired-kits-20261226"
TAPE = "pairs.jsonl.xz"
RULERS = test.second_mission.road.GRIDS
EARLIER = (expedition_report, arsenal_report, companion_report)
FIELDS = ("engine", "acquired", "delivered", "crossed", "dead", "totalSlots")


def catalogue(manifest):
    source = {}
    for folder, filename, label, near, far, total in (
        (
            expedition_report.PUBLIC,
            "inventory",
            "packed",
            "oldNear",
            "oldFar",
            "ammunition",
        ),
        (arsenal_report.PUBLIC, "gear", "issued", "close", "far", "ammo"),
        (companion_report.PUBLIC, "gear", "ordinary", "near", "far", "stock"),
    ):
        for v in data(folder / (filename + ".csv")):
            if v.get("arm", label) == label and v.get("status", "priced") == "priced":
                actual = v[near]
                if label == "packed" and v["class"] == "Ranger (Revised)":
                    require(
                        "1×Rapier " in v["items"] and actual == "熟练近战武器",
                        "unpriced rapier",
                    )
                    actual = "Rapier"
                source[v["identity"], int(v["hand"]), label] = (
                    int(v["mass"]),
                    actual,
                    v[far],
                    int(v[total]),
                )
    groups = defaultdict(Counter)
    parents = test.expected()
    for name, tag, hands in manifest:
        for h, (weight, sig, p, q, n) in enumerate(hands):
            require(
                (weight, p, q, test.AMMO[q]) == source[name, h, tag]
                and 1 <= n <= 2
                and len(sig) == 64,
                "unpriced card",
            )
            groups[name][sig] += weight
    require(
        len(groups) == len(manifest) == 48
        and set(groups) == set(parents) | set(parents.values())
        and all(sum(d.values()) == 10**12 for d in groups.values()),
        "different roles",
    )
    return groups, parents


def read_old(f):
    u, v, w = (json.loads(next(x)) for x in f)
    return [
        {i: k[0] for i, (k, h) in enumerate(u[1])},
        *[{i: key[0] for i, _, key, *_ in p} for p in (v, w)],
    ]


def previous(streams, keys, seed, pos):
    answers = {}
    for src, idmap, tag in zip(
        streams, keys, ("packed", "issued", "ordinary"), strict=True
    ):
        n, j, rows, *_ = json.loads(next(src))
        require(n == seed and j == pos, "identity moved")
        for i, h, arm, used, cost, matches in rows:
            if arm != tag:
                continue
            name = idmap[i]
            require(name not in answers, "double role")
            answers[name] = [i, h, cost, used, matches]
    return answers


def inspect(paths, far):
    result, receipts, counters = paths
    outcomes = old.validate_modes(result)
    log = Counter(dict(zip(test.KEYS, counters, strict=True)))
    require(
        log["fired"] == log["denShots"] + log["mouthShots"]
        and log["farMiss"] <= log["fired"]
        and len(receipts) == 2
        and receipts[0][:2] == receipts[1][:2],
        "moved start",
    )
    for left, chamber, used in receipts:
        require(
            0 <= left == test.AMMO[far] - log["fired"] and used in (0, 1),
            "missing weapon or extra shots",
        )
        if far == "Revolver":
            require(
                0 <= chamber == min(50, 6 + 6 * log["reload"]) - log["fired"] <= 6
                and not log["loading"],
                "unpaid reload",
            )
        else:
            require(
                not (chamber or used or log["reload"] or log["recoil"] or log["quick"]),
                "wrong hero",
            )
        require(not log["loading"] or far == "Light Crossbow", "unlisted loading")
    return outcomes, log


def tally(history):
    path, first, arrived, last = history
    value = Counter(dict(zip(repeat.book.FIELDS, first, strict=True)))
    require(
        value["start"] == 50 and value["fired"] + value["left"] == 50,
        "changed starting action",
    )
    require(
        bool(arrived)
        == bool(last)
        == bool(path[1] and path[1][0][repeat.day.play.DETAIL.index("arrived")]),
        "fort drift",
    )
    if last:
        final = dict(zip(repeat.book.FIELDS, last, strict=True))
        require(
            final["start"] == value["left"] and value["saved"] + final["saved"] <= 1,
            "repeated inventory",
        )
    return value


def compute(folder):
    cross = defaultdict(Counter)
    paired = defaultdict(Counter)
    changed = defaultdict(Counter)
    with ExitStack() as stack:
        f = stack.enter_context(lzma.open(folder / TAPE))
        manifest = json.loads(next(f))
        groups, parents = catalogue(manifest)
        sources = [stack.enter_context(lzma.open(m.PUBLIC / m.TAPE)) for m in EARLIER]
        keys = read_old(sources)
        for seed, order, _ in test.pilot.draws():
            pos = order.index(0)
            earlier = previous(sources, keys, seed, pos)
            (s, seat, values), (u, p, move) = json.loads(next(f))
            require(s == u == seed and seat == p == pos, "different roll")
            current = {}
            for (name, arm, options), (h, load, results) in zip(
                manifest, values, strict=True
            ):
                _, old_h, stock, *_ = earlier[name]
                require((h, load) == (old_h, stock), "different traveller")
                weapon = options[h][3]
                current[name] = results
                for grid, raw in zip(RULERS, results, strict=True):
                    outcomes, log = inspect(raw, weapon)
                    for label, out, life in zip(
                        old.STYLES, outcomes, raw[1], strict=True
                    ):
                        t = cross[name, grid, label]
                        t.update(n=1, **{a: out[a] for a in FIELDS}, prevented=life[2])
                        t.update(log)
            for a, b in parents.items():
                v = paired[a]
                v["n"] += 1
                v["different"] += int(current[a] != current[b])
                for key in FIELDS:
                    column = test.engine.OUTPUT.index(key)
                    v[key] += int(
                        any(
                            x[column] != y[column]
                            for r, t in zip(current[a], current[b], strict=True)
                            for x, y in zip(r[0], t[0], strict=True)
                        )
                    )
            names = set()
            for ix, h, arms in move:
                who = keys[2][ix]
                require(
                    who not in names and earlier[who][:2] == [ix, h],
                    "different purchase",
                )
                names.add(who)
                for j, (grid, obs) in enumerate(zip(RULERS, arms, strict=True)):
                    for view, (a, b, use, outside) in zip(
                        repeat.VIEWS, obs, strict=True
                    ):
                        path, first, _entered, post = a
                        if view == "rush":
                            require(
                                first == earlier[who][3][j]
                                and path[0] == earlier[who][4][j][3],
                                "not the signed gunner",
                            )
                            require(
                                not any(use + outside)
                                and (b is None or b == current[who][j]),
                                "wrong control",
                            )
                        early = tally(a)
                        require(
                            (b is not None) == (who in current), "mismatched weapon"
                        )
                        d = repeat.day.assess(path[0], path[1], pos)
                        t = changed[who, grid, view]
                        t.update(
                            n=1,
                            rescued=d["first"],
                            entered=d["arrived"],
                            delivered=d["finish"],
                            dead=d["dead"],
                            selfSafe=d["selfSafe"],
                            friends=d["friends"],
                            unresolved=d["open"],
                        )

                        later = (
                            Counter(dict(zip(repeat.book.FIELDS, post, strict=True)))
                            if post
                            else Counter()
                        )
                        t.update(
                            moved=use[1],
                            aim=use[2],
                            shots=early["fired"],
                            close=early["melee"],
                            postShots=later["fired"],
                        )
                        if b is not None:
                            results, stat = inspect(b, "Revolver")
                            x, y = results
                            t.update(
                                vault=1,
                                otherHeld=outside[1],
                                otherShots=stat["fired"],
                                otherMelee=stat["close"],
                                otherDelivered=x["delivered"],
                                otherFast=y["delivered"],
                                otherDead=x["dead"],
                                heroDead=x["heroDead"],
                                restDead=x["dead"] - x["heroDead"],
                                last=x["heroOut"],
                                restOut=x["crossed"] - x["heroOut"],
                                reload=stat["reload"],
                            )
            require(len(names) == 8, "partial set")
        require(not any(v.read(1) for v in (f, *sources)), "surplus rows")
    rows = []
    for k, b in sorted(parents.items()):
        same = groups[k] == groups[b]
        require(
            paired[k]["n"] == 572 and (not same or not paired[k]["different"]),
            "unexplained difference",
        )
        rows.append(
            dict(
                identity=k,
                parent=b,
                sameCard=int(same),
                **paired[k],
                rankEligible=False,
            )
        )
    stored = [
        dict(identity=k, grid=g, method=mode, **v, rankEligible=False)
        for (k, g, mode), v in sorted(cross.items())
    ]
    # Only the six tied comparisons went to both missions. Leave omitted
    # measurements blank, rather than treating them as zero observations.
    columns = list(max(changed.values(), key=len))
    fit = [
        dict(
            identity=k,
            grid=g,
            policy=mode,
            **{col: v.get(col, "") for col in columns},
            rankEligible=False,
        )
        for (k, g, mode), v in sorted(changed.items())
    ]
    require(
        len(rows) == 38
        and len(stored) == 192
        and len(fit) == 32
        and all(v["n"] == 572 for v in stored + fit),
        "missing set",
    )
    return {"pairs": rows, "observed": stored, "position": fit}


def meta(out):
    return {
        "rankEligible": False,
        "programs": repeat.stamp(),
        "source": [sha((v.PUBLIC / v.TAPE).read_bytes()) for v in EARLIER],
        "validator": sha(Path(__file__).read_bytes()),
        "raw": sha((out / TAPE).read_bytes()),
    }


def publish(earlier, later, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (earlier / "inputs.txt").read_bytes() == encode(test.version())
        and (later / "inputs.txt").read_bytes() == encode(repeat.stamp()),
        "changed sample",
    )
    cards = {t.read_bytes() for t in earlier.glob("cards*.txt")}
    require(len(cards) == 1, "incomplete equipment")
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as z:
        z.write(cards.pop() + b"\n")
        for j in range(572):
            z.write(
                b"["
                + (earlier / f"{j}.json").read_bytes()
                + b","
                + (later / f"{j}.json").read_bytes()
                + b"]\n"
            )
    items = compute(out)
    (out / "evidence.json").write_bytes(
        encode(meta(out) | {"tables": [save(out, k, v) for k, v in items.items()]})
        + b"\n"
    )


def verify(out=PUBLIC):
    state = json.loads((out / "evidence.json").read_bytes())
    tables = state.pop("tables")
    require(encode(state) == encode(meta(out)), "source mismatch")
    for (k, v), (name, n, pin) in zip(compute(out).items(), tables, strict=True):
        require(
            name == k + ".csv"
            and len(v) == n
            and sha((out / name).read_bytes()) == pin
            and data(out / name) == [{s: str(q) for s, q in z.items()} for z in v],
            "changed ending",
        )
    return sum(z[1] for z in tables)


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 3:
        publish(*args)
    else:
        print(verify(*args))
