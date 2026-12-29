"""Audit entire decisions against fresh controls and the prior independent experiment."""

from __future__ import annotations
import sys, lzma, gzip, json
from time import perf_counter_ns as now
from collections import defaultdict, Counter
from pathlib import Path
from strength.adventure.chain_catalog import require
from strength.adventure.validation import encode, digest
from strength.adventure.volunteer_crew import METRICS
from strength.adventure.volunteer_trios import DETAIL
from strength.adventure.volunteer_confirm import fresh
from stage_opening import SUB
from totals import load

CORE = ("Ref", "Fighter", SUB[0])
SKILLS = ("disciple", "preserve", "blessed", "potent", "empowered", "sculpt")


def guarded(root, name):
    q = load(root / (name + ".json"))
    require(q["status"] == 0, "guard")
    wait = sum(y - x for x, y in q["intervals"])
    return dict(
        wall=q["wall"],
        waiting=q["wait"],
        pause=wait,
        active=q["wall"] - wait,
        cores=q["count"],
        peak=q["peak"],
    )


def folder(root, name):
    return root / (name + "-data")


def read_manifest(path):
    return {
        k: v
        for row in load(path / "timing.json")["records"]
        for k, v in row[-1].items()
    }


def verify_batch(path, ticket, i):
    r = json.loads(gzip.decompress((path / f"{i}.gz").read_bytes()))
    x = r["batch"]
    require(i == x[0] and ticket == r["proof"] == digest(x), "member proof")
    return x[1:]


def raw(b):
    return sorted([[r[0], r[3], r[4], r[6], r[7]] for r in b])


def compare_trace(traces):
    first = min(map(len, traces))
    for i, row in enumerate(zip(*traces)):
        if any(x != row[0] for x in row[1:]):
            return i
    return first


def read_job(root, name, reference=None):
    t = now()
    path = folder(root, name)
    info = load(path / "timing.json")
    clock = guarded(root, name)
    summary = Counter()
    proofs = {}
    for index, init, wall, counts, hashes in info["records"]:
        summary.update({(a, b): n for a, b, n in counts})
        require(not proofs.keys() & hashes.keys(), "same opening twice")
        proofs.update(hashes)
    require(len(proofs) == 572 and info["positions"] == list(range(572)), "incomplete")
    verify = []
    cover = defaultdict(Counter)
    samples = defaultdict(set)
    earliest = defaultdict(Counter)
    first = {}
    details = defaultdict(Counter)
    marks = defaultdict(list)
    identities = tuple(info["actors"])
    for i, expected in enumerate(fresh()):
        case, rows = verify_batch(path, proofs[str(i)], i)
        require(encode(case) == encode(expected), "wrong roll stream")
        if reference:
            key = "variant" if info["variant"].startswith("edit") else "primary"
            items = [
                v
                for v in reference["primary"][i][1]
                if v[0] in identities and (key != "variant" or v[0] != SUB[0])
            ]
            if key == "variant":
                items += reference[key][i][1]
            require(
                encode([case, raw(rows)])
                == encode([reference[key][i][0], sorted(items)]),
                ("disagrees with earlier run", name, i),
            )
        verify.append(digest([case, rows]))
        seen = set()
        by = defaultdict(list)
        for role, idx, w, ruler, scenario, head, answer, ev, actions in rows:
            k = role, ruler, scenario
            require((k, idx) not in seen and w > 0 and role in identities, "selection")
            seen.add((k, idx))
            road, end = answer
            require((road is None) == (scenario == "colossus"), "shifted")
            counts = cover[k + (i // 286,)]
            counts["mass"] += w
            samples[k].add((idx, w))
            if end is None:
                require(
                    road is not None and road[5] + road[6] == 1, "lost after return"
                )
                counts["returned"] += w
                safe, dead = road[3:5]
                require((safe | dead) == 15 and not safe & dead, "incomplete return")
                counts["confirmed"] += safe.bit_count() * w
                counts["dead"] += dead.bit_count() * w
                counts["open"] += 0
            else:
                state = dict(zip(DETAIL, end[0], strict=True))
                result = dict(zip(METRICS, end[1], strict=True))
                require(
                    state["safe"] + state["open"] + state["dead"] == 4
                    and not state["confirmed"] & state["loss"]
                    and state["task"] <= result["delivery"] <= 1,
                    "bad partition",
                )
                counts["delivery"] += result["delivery"] * w
                counts["confirmed"] += state["safe"] * w
                counts["dead"] += state["dead"] * w
                counts["open"] += state["open"] * w
            if road is not None:
                require(
                    0 <= (road[0] | road[1]) <= 7 and not road[0] & road[1],
                    "road status",
                )
                counts["roadSafe"] += int(road[0]).bit_count() * w
            for op in actions:
                if op[0] in SKILLS:
                    require(
                        op[1] == case[1].index(0) and role in SUB[1:], "unowned power"
                    )
                    if op[0] == "sculpt":
                        require(
                            len(op[-1]) <= op[-2] + 1 and op[1] not in op[-1],
                            "bad protection",
                        )
                    details[k]["calls_" + op[0]] += 1
            for used in {op[0] for op in actions if op[0] in SKILLS}:
                counts["any_" + used] += w
                details[k]["with_" + used] += 1
            # Receipts of the same action sequence can carry distinct save,
            # observation and attrition histories. Keep the decision-relevant
            # readout separate from the proof of how it was reached.
            accepted = [
                road[:11] if road is not None else None,
                end[:2] if end is not None else None,
            ]
            by[k].append((idx, actions, digest(accepted)))
        require(len(by) == 4 * len(identities), "missing trial")
        for k, tapes in by.items():
            expect = {a: weight for a, weight in samples[k]}
            require(
                len(tapes) == len(expect) and sum(expect.values()) == 10**12,
                "changed stakes",
            )
            signatures = [digest(tape) for j, tape, x in tapes]
            for (j, _, x), h in zip(tapes, signatures, strict=True):
                marks[k + (j,)].append(h)
            n = len(set(signatures))
            details[k]["calls"] += len(tapes)
            details[k]["actions"] += n
            details[k]["outcomes"] += len({t[2] for t in tapes})
            joint = {(h, row[2]) for row, h in zip(tapes, signatures, strict=True)}
            details[k]["combined"] += len(joint)
            details[k]["sameLogDistinctResult"] += int(len(joint) > n)
            if n > 1:
                at = compare_trace([w[1] for w in tapes])
                earliest[k][at] += 1
                first.setdefault(
                    k,
                    [
                        i,
                        at,
                        [
                            tape[at][0] if len(tape) > at else "end"
                            for _, tape, _ in tapes
                        ],
                    ],
                )
    require(
        all(
            c["confirmed"] + c["open"] + c["dead"] == 4 * c["mass"]
            for c in cover.values()
        ),
        "missing passengers",
    )
    record = []
    for k, observations in sorted(details.items()):
        sigs = Counter(digest(marks[k + (i,)]) for i, w in samples[k])
        record.append(
            [
                *k,
                dict(observations),
                len(sigs),
                first.get(k),
                sorted(earliest[k].items()),
                sorted(samples[k]),
            ]
        )
    require(all(s["mass"] == 286 * 10**12 for s in cover.values()), "missing mass")
    return dict(
        task=name,
        mode=info["variant"],
        actors=identities,
        receipt=digest(verify),
        dependencies=info["epoch"],
        setup=info["setup"],
        workers=clock,
        expenses=[[*k, n] for k, n in sorted(summary.items())],
        observed=record,
        checks=[[*k, dict(c)] for k, c in sorted(cover.items())],
        firstValidated=now() - t,
        rankEligible=False,
    )


def edit_summary(root):
    def fetch(name, i):
        path = folder(root, name) / f"{i}.gz"
        return json.loads(gzip.decompress(path.read_bytes()))["batch"][2]

    def earned(row):
        end = row[6][1]
        return int(end[1][METRICS.index("delivery")]) if end else 0

    changes = defaultdict(Counter)
    sample = []
    for i in range(572):
        for a, b in zip(fetch("fieldCold", i), fetch("fieldEdit", i), strict=True):
            if a[0] != SUB[0]:
                require(a == b, "joint effect needs replay")
                continue
            require(a[:5] == b[:5] and a[5] != b[5], "edited opening not invalidated")
            tag = (a[3], a[4])
            change = earned(b) - earned(a)
            changes[tag].update(
                positions=1,
                changed=a[6:] != b[6:],
                outcomes=a[6] != b[6],
                decisions=a[8] != b[8],
                gained=change == 1,
                lost=change == -1,
            )
            if change:
                sample.append([i, *tag, change, digest(a), digest(b)])
    return {
        "byTask": [[*k, dict(v)] for k, v in sorted(changes.items())],
        "crossings": sample,
        "rankEligible": False,
    }


def check(root, source, dest, labels):
    ref = json.loads(lzma.decompress((source / "records.json.xz").read_bytes()))[
        "field"
    ]
    runs = {}
    for name in labels:
        s = read_job(
            root,
            name,
            ref if name not in ("fieldC", "fieldW", "soloC", "soloW") else None,
        )
        runs[s["mode"]] = s
        print(
            name,
            s["workers"]["active"] / 1e9,
            runs[s["mode"]]["receipt"][:12],
            [(x[-2], x[-1]) for x in s["expenses"] if x[0] in ("hit", "timing")],
            flush=True,
        )
    require(len({v["dependencies"] for v in runs.values()}) == 1, "mixed versions")
    if "increment" in runs:
        for a, b in (("increment", "controls"), ("edit", "editFull")):
            if a not in runs:
                continue
            require(runs[a]["receipt"] == runs[b]["receipt"], "changed witness")
            require(
                sum(v for k, j, v in runs[a]["expenses"] if k == "hit") == 4576,
                "expected 2 seats",
            )
    # In a solo trial do not charge any concurrent parent work to the new entry.
    # Compare the normalized answer, including the source and payment identity.
    for solo, peer in (
        ("fighter", "controls"),
        ("life", "cleric"),
        ("evoker", "wizard"),
    ):
        if solo not in runs:
            continue
        q = runs[solo]
        case_hashes = []
        path = folder(root, runs[peer]["task"])
        raw = read_manifest(path)
        for i in range(572):
            case, rows = verify_batch(path, raw[str(i)], i)
            filtered = [r for r in rows if r[0] in q["actors"]]
            case_hashes.append(digest([case, filtered]))
        require(q["receipt"] == digest(case_hashes), "different solo choices")
        q["matches"] = peer
    if "edit" in runs:
        runs["edit"]["effects"] = edit_summary(root)
    dest.write_bytes(encode(runs))


if __name__ == "__main__":
    check(*map(Path, sys.argv[1:4]), sys.argv[4:])
