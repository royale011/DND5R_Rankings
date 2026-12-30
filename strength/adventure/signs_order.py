"""4A first-person checks on the declaration, turn cues, decision and payment."""

import json
from collections import Counter, defaultdict

from . import aftermath_evidence
from . import grid_policy as grid
from . import rescue_audit as policy
from . import rescue_report as report
from . import signs_ice as experiment
from .decision_trials import table
from .field_profiles import require
from .validation import digest

W, C = policy.W, policy.C
FOES = policy.FOES
CONDITIONS = ("ice", "learned")


def collect(root, label):
    manifest = json.loads((root / "pack.json").read_bytes())
    require(
        manifest["rankEligible"] is False and len(manifest["program"]) == 64,
        "not a diagnostic",
    )
    rows = []
    for lane, q, proof in manifest["rows"]:
        path = root / (lane + "-" + digest(q) + ".json.gz")
        b = experiment.ice.build.earlier.draws.old.load(path)
        require(digest(b) == proof and b["input"] == q, "foreign run")
        rows.append(b)
    hist = aftermath_evidence.condense("4A", rows)
    return [
        manifest["program"],
        hist,
        [[lane, b] for (lane, *_), b in zip(manifest["rows"], rows, strict=True)],
    ]


def witness(r, lane, learn):
    q = r["request"]
    signals = Counter()
    promise = (
        "Mass Heal" in r["begin"]["prepared"][1] and r["begin"]["team"][1][7][8] > 0
    )
    require(promise != q["control"], "bad pledge")
    seen = False
    turns = []
    hits = 0
    last = None
    commits = 0
    grouped = defaultdict(list)
    for e in r["events"]:
        grouped[e["round"], e["owner"]].append(e)
    for j, frame in enumerate(r["frames"]):
        sec, t, actor = frame[:3]
        require(
            sec == r["camp"]["entry"] + 6 * (t - 1) + (j % 7) * 6 // 7, "wrong cue time"
        )
        crew = last[3] if last else [b[2:7] for b in r["begin"]["team"]]
        hp = last[5] if last else 111
        active = [
            name
            for name, n in zip(FOES, last[6] if last else [315, 315], strict=True)
            if n > 0
        ]
        last = frame
        events = grouped.pop((t, actor), [])
        for i, e in enumerate(events):
            kind = e["kind"]
            require(sec == e["at"], "displaced cue")
            if kind == "turn-cue":
                prior = events[i - 1] if i else {}
                required = {C: "main", W: "own-turn", **dict.fromkeys(FOES, "chain")}
                require(
                    learn
                    and t == 1
                    and actor in required
                    and actor not in turns
                    and actor == e["from"]
                    and prior.get("id") == actor
                    and prior.get("kind") == required[actor]
                    and crew[0][0] > 0,
                    "unseen or repeated turn",
                )
                grid.consistent(
                    0 <= e["feet"] <= 60 and (actor != W or e["feet"] == 0),
                    "remote turn cue",
                )
                turns.append(actor)
            if (
                kind == "dragon-damage"
                and e["amount"] > e["tempSpent"]
                and e["hp"] > 0
                and crew[0][0] > 0
            ):
                hits += 1
            if kind == "pledge-seen":
                require(
                    lane == "gesture"
                    and actor == e["from"] == C
                    and e["id"] == W
                    and promise
                    and crew[0][0] > 0
                    and any(
                        z["kind"] == "main" and z["what"] == "Mass Heal"
                        for z in events[:i]
                    ),
                    "unseen message",
                )
                grid.consistent(0 <= e["feet"] <= 60, "remote gesture")
                seen = True
                signals["seen"] += 1
            if kind != "rescue-decision":
                continue
            signs = e["signs"]
            support = bool(promise and crew[1][0] > 0)
            require(
                actor == W
                and e["visibleFoes"] == active
                and e["helper"] == support
                and hp > 0
                and not (j and r["frames"][j - 1][4])
                and len(e["before"]) == 64,
                "invalid decision window",
            )
            grid.consistent(0 <= e["feet"] <= 60, "unseen prisoner")
            if not active:
                window = "clear"
            elif not support:
                window = "absent"
            elif learn and {W, C, *active} <= set(turns):
                after = turns[turns.index(W) + 1 :] + turns[: turns.index(W)]
                window = (
                    "first"
                    if all(after.index(C) < after.index(foe) for foe in active)
                    else "later"
                )
            elif learn:
                window = "unknown"
            else:
                window = signs["window"]  # checked by the original independent auditor
            signals[window] += 1
            if learn:
                require(
                    signs
                    == {
                        "strikes": min(hits, 3),
                        "distress": True,
                        "warning": False,
                        "injured": hp <= 111,
                        "fallen": sum(row[0] == 0 for row in crew[1:]),
                        "promise": promise,
                        "window": window,
                        "failed": seen,
                    },
                    "private initiative or advance information",
                )
                action = policy.decision("regular", signs)
                require(
                    e["act"] == e["normal"] == action and not e["fork"],
                    "unexpected override",
                )
                committed = int(action == "commit")
                commits += committed
                require(
                    sum(a["kind"] == "wish-attempt" for a in events)
                    == sum(a["kind"] == "main" and a["what"] == "Wish" for a in events)
                    == committed,
                    "unpaid rescue",
                )
                if not committed:
                    require(
                        not any(p[1:4] == [t, W, W] and p[5] == 9 for p in r["paid"]),
                        "wrong reserve",
                    )
    require(
        not grouped
        and (
            not learn
            or commits == sum(e["kind"] == "wish-attempt" for e in r["events"])
        ),
        "unmatched action",
    )
    return signals


def compare(label, source):
    program, hist, rows = source
    learn = label == "learned"
    requests = [
        q
        for q in experiment.requests(experiment.ice.SIZE)
        if not learn or q["policy"] == "private"
    ]
    expected = {(lane, digest(q)): q for lane in experiment.LANES for q in requests}
    versions = {}
    episodes = {m: {} for m in grid.MODES}
    require(len(program) == 64, "unbound runner")
    for lane, b in rows:
        q = b["input"]
        key = lane, digest(q)
        require(q == expected.pop(key, None), "wrong matched request")
        pin = versions.setdefault((lane, *experiment.ice.address(q)), b["edition"])
        experiment.ice.build.earlier.crown.validate(q, b, pin)
        r = b["observation"]
        policy.draws.verify_words(q, "separate", r["words"])
        k = lane, q["policy"], q["control"], q["seed"]
        episodes[q["mode"]][k] = dict(r, request=q)
    require(
        not expected
        and len(versions) == 8
        and all(len(v) == 64 for v in versions.values()),
        "incomplete crown",
    )

    def check(mode, k, row):
        if not learn or k == ("coverage",):
            policy.inspect(mode, k, row)
        else:
            policy.crown.inspect(mode, k, row)
            require(
                not any(
                    len(k) == 5 and k[4] == "other" and k[0] != "entry"
                    for k, _ in row["words"]
                ),
                "unkeyed draw",
            )
            policy.follow.cost(row["request"], row)
            policy.camp(row["request"], row)
        if k != ("coverage",):
            witness(row, k[0], learn)

    chosen = grid.choose(
        {m: {**r, ("coverage",): (hist[m], r)} for m, r in episodes.items()}, check
    )
    results = {}
    for mode, trials in episodes.items():
        if mode in chosen["quarantined"]:
            continue
        for (lane, condition, control, seed), r in trials.items():
            signals = witness(r, lane, learn)
            status, values = report.economics(r["request"], r)
            results[mode, ("learned" if learn else condition), lane, control, seed] = (
                signals,
                values,
                digest([status, r["end"], r["stop"], r["custody"], r["paid"], values]),
            )
    return {"editions": len(versions), "episodes": len(rows), **chosen}, results


def tables(by_study):
    # A range fault in either study retires the fixed-grid arm of BOTH.
    main = (
        "alternating"
        if any(v[0]["primary"] == "alternating" for v in by_study.values())
        else "square"
    )
    rows = {
        k: v
        for _, data in by_study.values()
        for k, v in data.items()
        if main == "square" or k[0] == main
    }
    keys = [
        "attempts",
        "blocked",
        "instant",
        "lost",
        "freed",
        "cleared",
        "received",
        "deaths",
        "openMembers",
        "taskLow",
        "taskHigh",
    ]
    header = [
        "mode",
        "order",
        "signal",
        "subject",
        "n",
        "seen",
        "first",
        "later",
        "unknown",
        "absent",
        "differentFromPublic",
        "differentWithoutCue",
    ]
    totals = [[*header, *keys]]
    net = [
        [
            "mode",
            "order",
            "signal",
            "pairs",
            "taskNetLow",
            "taskNetHigh",
            "freedNet",
            "receivedNet",
            "deathsNet",
        ]
    ]
    grouped = defaultdict(Counter)
    for (m, condition, lane, control, seed), (signals, val, outcome) in sorted(
        rows.items()
    ):
        a = grouped[m, condition, lane, control]
        a.update(signals)
        a.update({k: val[k] for k in keys})
        a["n"] += 1
        a["public"] += outcome != rows[m, "regular", lane, control, seed][2]
        a["silent"] += outcome != rows[m, condition, "silent", control, seed][2]
        if control:
            require(not a["silent"], "promise on a substitute")
    for (m, condition, lane, control), s in sorted(grouped.items()):
        n = s["n"]
        require(n == 2 * experiment.ice.SIZE, "missing actor")
        totals.append(
            [
                m,
                condition,
                lane,
                "Ref" if control else C,
                *[
                    s[k]
                    for k in [
                        "n",
                        "seen",
                        "first",
                        "later",
                        "unknown",
                        "absent",
                        "public",
                        "silent",
                        *keys,
                    ]
                ],
            ]
        )
        if not control:
            base = grouped[m, condition, lane, True]
            net.append(
                [
                    m,
                    condition,
                    lane,
                    n,
                    round((s["taskLow"] - base["taskHigh"]) / n, 6),
                    round((s["taskHigh"] - base["taskLow"]) / n, 6),
                    *[s[k] - base[k] for k in ("freed", "received", "deaths")],
                ]
            )
    return {"primary": main, **{k: v[0] for k, v in by_study.items()}}, {
        "4a-teams.csv": table(totals),
        "4a-net.csv": table(net),
    }
