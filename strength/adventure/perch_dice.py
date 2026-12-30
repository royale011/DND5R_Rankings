"""Pair by the resolved action. An extra opportunity must remain a real extra action."""

import json
from collections import Counter, defaultdict

from . import perch_audit as audit
from . import perch_ledger as ledger
from . import perch_repeat as repeat
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, verify_bundle


def read(folder):
    tag, groups = json.loads((folder / "complete.json").read_bytes())
    require(tag == sha((HERE / "perch_repeat.py").read_bytes()), "different dice")
    builds = {}
    items = []
    for phase, ref, source, mid, engine, x, y in groups:
        for uid in [engine] + ([mid] if mid != source else []):
            builds[uid] = verify_bundle(folder / uid, uid)
        a, b, batch = json.loads((folder / f"{engine}-0.json").read_bytes())
        require([a, b] == [x, y] and digest(batch) == b, "changed repeated trial")
        for v in batch:
            items.append([v["prior"]["initial"]["prior"], v["after"]])
    return {"code": tag, "groups": groups, "programs": builds}, items


def legends(tape):
    result = {}
    occurrences = Counter()
    for i, e in enumerate(tape):
        n, owner, kind, *args = e
        if kind != "legend":
            continue
        move, target, stock, key = args
        code, times = key.split("/")
        prefix, epoch, method, role = json.loads(code)
        occurrences[code] += 1
        require(
            prefix == "legend"
            and method == move
            and role == target
            and int(times) == occurrences[code]
            and 0 <= stock < 4
            and owner != "Sablewing"
            and 0 <= epoch <= n
            and (n, key) not in result,
            "foreign reaction or reused dice",
        )
        # Keep the first die when a changed advantage condition adds another.
        x = tape[i + 1]
        if move == "insects":
            require(x[:5] == [n, owner, "save", target, "insects"], "missing save")
        else:
            if x[2] == "shield":
                require(
                    x[:4] == [n, owner, "shield", target] and x[5] == x[4] + 5,
                    "different shield target",
                )
                shield = x
                x = tape[i + 2]
                require(x[9] == shield[5], "unapplied reaction")
            require(
                move == "pounce"
                and x[:6] == [n, owner, "attack", "Sablewing", target, "rend"],
                "missing attack",
            )
        result[n, key] = (owner, x[6])
    return result


def checked(index, payload, groups, original, case):
    rows = iter(payload)
    out = {}
    seen = set()
    require(
        groups["code"] == sha((HERE / "perch_repeat.py").read_bytes()),
        "unknown draw scheme",
    )
    for (phase, ref, native, uid, jobs), head in zip(
        repeat.groups(index["headers"]), groups["groups"], strict=True
    ):
        p, r, source, mid, engine, a, b = head
        require((p, r, source) == (phase, ref, uid), "wrong follow-up")
        build = index["programs"][uid]
        if source != mid:
            build = ledger.compare(
                groups["programs"], build, mid, (), ("storm.mjs", "split_return.mjs")
            )
            seen.add(mid)
        ledger.compare(groups["programs"], build, engine, (), ("contest_rounds.mjs",))
        seen.add(engine)
        batch = []
        for k, t, q, old in jobs:
            key = k, t, r, old["seed"]
            tag, s = next(rows)
            prior = ledger.main.reproduce(original[key][1]["prior"], tag)
            trial = {"prior": prior, "after": s}
            batch.append(trial)
            audit.check("square", key, q, trial)
            item = case("square", key, (q, trial, None))[0]
            require(
                key not in out
                and original[key][1]["after"]["record"]["combat"]["order"]
                == s["record"]["combat"]["order"],
                "changed initiative",
            )
            out[key] = (item, legends(s["record"]["combat"]["tape"]))
        require(
            a == digest([q for k, t, q, v in jobs]) and b == digest(batch),
            "unpaired reaction data",
        )
    require(
        next(rows, None) is None and seen == set(groups["programs"]),
        "unverified extra records",
    )
    results = []
    totals = defaultdict(Counter)
    for key, (item, rolls) in out.items():
        k, plan, ref, seed = key
        baseline, other = out[
            (k, "chart", True, seed) if plan == "chart" else (k, "recover", None, seed)
        ]
        common = set(rolls) & set(other)
        moved = 0
        for identity in common:
            x, y = rolls[identity], other[identity]
            size = min(len(x[1]), len(y[1]))
            require(
                size > 0 and x[1][:size] == y[1][:size], "same reaction was rerolled"
            )
            moved += int(x[0] != y[0])
        row = {
            "plan": plan,
            "seat": item["seat"],
            "seed": seed,
            "before": baseline["stage"],
            "after": item["stage"],
            "shared": len(common),
            "changedTurn": moved,
            "events": len(rolls),
            "unassisted": len(other),
            "proof": item["proof"],
        }
        results.append(row)
        totals[plan, item["seat"]].update(
            cases=1,
            shared=len(common),
            changedTurn=moved,
            gained=int(item["installed"] and not baseline["installed"]),
            lost=int(baseline["installed"] and not item["installed"]),
            **{
                c: item[c]
                for c in (
                    "installed",
                    "safe",
                    "dead",
                    "unconfirmed",
                    "wizardEntered",
                    "wizardDoors",
                    "afterContactSlots",
                )
            },
        )
    return results, [dict(plan=k, seat=s, **v) for (k, s), v in sorted(totals.items())]
