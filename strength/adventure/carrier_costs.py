"""Carry each attributable recovery into the same start, once. Leave unknown routes open."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import blast_review as checks
from strength.adventure import carrier_outcomes as before
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.choice_passage import Turns
from strength.adventure.exit_masks import bits
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import carrier_return as audit
else:
    import carrier_return as audit
PUBLIC = ROOT / "docs/work-notes/rope-aftermath-20261226"
TAPE = "field.jsonl.xz"
PLANS = before.PLANS
FIELDS = (
    "finish",
    "acquired",
    "escaped",
    "safe",
    "dead",
    "unknown",
    "me",
    "friends",
    "tests",
    "blast",
)
MEMO = (
    "checked",
    "touched",
    "above",
    "upper",
    "moving",
    "descent",
    "paid",
    "complete",
    "fall",
    "fellDead",
    "falls5",
    "additionalDeath",
    "object",
    "blocked",
    "assisted",
    "walked",
    "wait",
)
FILES = ("totals", "matched", "history", "directions", "additional", "pending")


def account(party, masks, falls, drop, seed):
    persons, loose = falls
    ids = set()
    rng = Turns(seed)
    rng.round = 9
    require(
        bool(loose) == bool(drop and 0 < drop[2] < 85)
        and (not loose or (loose == drop and drop[:2] in ([0, 0], [5, 0]))),
        "different object at the base",
    )
    for i, x, h, tied, loss, (fail, dead), current, end in persons:
        p = party[i]
        require(
            i not in ids
            and p[0] == i
            and not p[2]
            and p[6] == [x, 0, h]
            and h % 5 == 0
            and 0 < h < 85
            and p[1] == "inside"
            and x in (0, 5)
            and type(tied) is bool
            and (fail, dead) == (p[9], p[5])
            and loss == rng.dice(f"collapse/fall/{i}", h // 10, 6),
            "wrong fall",
        )
        require(
            not any(
                q[1] == "inside" and q[6][:2] == [x, 0] and q[6][2] < h for q in party
            ),
            "unresolved impact",
        )
        if dead or not loss:
            require((fail, dead) == (current, end), "free injury")
        else:
            require(
                bool(end) == (fail + 1 >= 3) and (end or current == fail + 1),
                "not a single fall",
            )
        ids.add(i)
    require(
        ids
        == {p[0] for p in party if p[1] == "inside" and not p[2] and 0 < p[6][2] < 85},
        "omitted fall",
    )
    return ids


def revisit(case, slot, job, block, record):
    seed = case[0]
    pins, body, rights, _ = block
    index = before.OLD.JOBS.index(job)
    facts = audit.test.T.assignment_entry.outcomes(body)
    audit.test.T.assignment_entry.check(pins, facts)
    v = facts[index]
    name, proof = rights[index]
    require(
        name == job
        and bool(record) == bool(v["acquired"] and (not v["delivered"] or v["blast"])),
        "mismatched activation",
    )
    observed = audit.track.exit_masks.verify(proof, slot, v)
    first = Counter(
        start=1,
        finish=v["delivered"],
        acquired=v["acquired"],
        escaped=v["pieceOut"],
        dead=v["dead"],
        safe=observed["selfSafe"] + observed["friends"],
        unknown=observed["open"],
        me=observed["selfSafe"],
        friends=observed["friends"],
        blast=v["blast"],
        tests=v["attemptClimb"],
    )
    count = Counter({key: 0 for key in MEMO})
    current = first.copy()
    if not record:
        return first, current, count, None
    actual, stamp, masks, stage, gravity, extra, solo, open_, descent = record
    _, second, third, dropped, party = stage
    require(
        actual == job
        and stamp == pins[index][1]
        and masks == proof
        and len(party) == 4
        and [q[0] for q in party] == list(range(4))
        and bool(dropped) == (not any(q[7] for q in party))
        and (dropped or party[third][7])
        and bits(q[0] for q in party if q[1] == "outside") == proof[0]
        and bits(q[0] for q in party if q[5]) == proof[3],
        "changed assignments",
    )
    count.update(checked=1, touched=int(not v["delivered"]))
    if open_:
        require(
            open_ == ["occupied landing"]
            and gravity is None
            and v["delivered"]
            and not extra
            and solo is None,
            "investigate other branches",
        )
        require(
            any(
                p[1] == "inside"
                and not p[2]
                and 0 < p[6][2] < 85
                and any(
                    q[1] == "inside" and q[6][:2] == p[6][:2] and q[6][2] < p[6][2]
                    for q in party
                )
                for p in party
            ),
            "false collision",
        )
        count["blocked"] = 1
        return first, current, count, "occupied"
    falling = account(party, masks, gravity, dropped, seed)
    count.update(
        fall=len(falling),
        fellDead=sum(t[5][1] for t in gravity[0]),
        falls5=sum(t[2] == 5 for t in gravity[0]),
        object=int(bool(gravity[1])),
    )
    dead = proof[3] | bits(q[0] for q in gravity[0] if q[-1])
    upper = [
        0 if second in falling else party[second][6][2],
        0 if gravity[1] else (dropped or party[third][6])[2],
    ]
    require(
        not solo
        and bool(extra) == ((not any(upper) or bool(descent)) and not v["delivered"])
        and (not extra or proof[0]),
        "unverified retrieval",
    )
    exitmask = proof[0]
    mark = None
    if extra:
        if descent:
            i, start, stop, route, labels, pace, main, bonus, next_state = descent
            p = party[i]
            require(
                i == second == third
                and p[2] > 0
                and p[3]
                and p[7]
                and stage[0] == start
                and next_state[0] == stop == start + 1
                and route[0] == p[6]
                and route[-1] == next_state[4][i][6]
                and 0 < route[0][2] <= 20
                and route[-1][2] == 0
                and next_state[4][i][2] == p[2]
                and len(route) - 1 == len(labels)
                and all(
                    (
                        a[0] == b[0] and a[2] - b[2] == 5
                        if segment == "shaft"
                        else segment == "rubble"
                        and a[2] == b[2] == 0
                        and a[0] - b[0] == 5
                    )
                    and a[1] == b[1] == 0
                    for a, b, segment in zip(route[:-1], route[1:], labels, strict=True)
                )
                and 10 * len(labels) <= pace * (1 + int(not main) + int(not bonus)),
                "unpaid or unsupported descent",
            )
            count["descent"] = 1
        data_ = checks.follow(descent[-1] if descent else stage, proof, extra, slot)
        require(data_["completed"] and extra[9][3] & dead == dead, "safety drift")
        dead = extra[9][3]
        exitmask = extra[9][0]
        count.update(
            paid=1,
            complete=data_["completed"],
            assisted=data_["rescues"],
            walked=data_["walked"],
            wait=data_["hours"],
        )
        current.update(finish=1, escaped=1 - v["pieceOut"])
        mark = "descent" if descent else "completed"
    elif not v["delivered"]:
        count["above"] = 1
        require(max(upper) <= 85 and min(upper) >= 0, "unknown height")
        mark = "upper" if 85 in upper else "moving"
        count[mark] = 1
    require(not exitmask & dead and proof[0] & exitmask == proof[0], "doubled exit")
    current["safe"] = exitmask.bit_count()
    current["me"] = int(bool(exitmask & 1 << slot))
    current["friends"] = current["safe"] - current["me"]
    current["dead"] = dead.bit_count()
    current["unknown"] = 4 - current["safe"] - current["dead"]
    count["additionalDeath"] = current["dead"] - first["dead"]
    require(
        current["unknown"] >= 0
        and count["additionalDeath"] >= 0
        and current["finish"] <= 1
        and count["above"] + count["complete"] == count["touched"],
        "changed credit",
    )
    return first, current, count, mark


def collect(folder):
    sums = defaultdict(Counter)
    changes = defaultdict(Counter)
    follow = defaultdict(Counter)
    examples = []
    with (
        lzma.open(before.PUBLIC / before.TAPE) as prior,
        lzma.open(folder / TAPE) as archive,
    ):
        for j, (line, earlier, case) in enumerate(
            zip(archive, prior, audit.test.roster(), strict=True)
        ):
            seed, mark, rows = json.loads(line)
            raw = json.loads(earlier)
            tag, slot, cards = raw
            require(
                tag == seed == case[0]
                and slot == case[1].index(0)
                and mark == digest(raw),
                "mismatched supply",
            )
            witness = {(name, g, i, s[0]): s for name, g, i, fd in rows for s in fd}
            require(len(witness) == sum(len(t[3]) for t in rows), "duplicate replay")
            for name, i, h, gear, grids in cards:
                for grid, states in grids:
                    for task in before.OLD.JOBS:
                        captions = {}
                        for index, (plan, pair) in enumerate(
                            zip(PLANS, states, strict=True)
                        ):
                            record = witness.pop((name, grid, index, task), None)
                            try:
                                old, new, bill, kind = revisit(
                                    case, slot, task, pair[0], record
                                )
                            except Exception as ex:
                                raise ValueError(
                                    (seed, name, grid, index, task)
                                ) from ex
                            captions[plan] = new
                            for b in ("all", "a" if j < 286 else "b"):
                                key = name, grid, task, b, plan
                                sums[key].update(new)
                                follow[key].update(bill)
                                follow[key].update(
                                    {"prior_" + k: v for k, v in old.items()}
                                )
                            if kind in ("occupied", "completed", "moving", "descent"):
                                examples.append(
                                    {
                                        "seed": seed,
                                        "name": name,
                                        "grid": grid,
                                        "task": task,
                                        "plan": plan,
                                        "status": kind,
                                        "added": bill["complete"],
                                        "prior": old["finish"],
                                        "now": new["finish"],
                                        "deaths": bill["additionalDeath"],
                                        "rankEligible": False,
                                    }
                                )
                        for a, b in before.MATCHES:
                            for batch in ("all", "a" if j < 286 else "b"):
                                changes[name, grid, task, batch, a, b].update(
                                    before.change(captions[a], captions[b])
                                )
            require(not witness, "unclaimed observation")
    return sums, changes, follow, examples


def tables(folder):
    scores, shifts, charges, examples = collect(folder)
    earlier = {
        (t["name"], t["grid"], t["task"], t["batch"], t["plan"]): t
        for t in data(before.PUBLIC / "totals.csv")
    }
    require(set(earlier) == set(scores) == set(charges), "missing roster")
    notes = []
    for key, t in charges.items():
        s = earlier[key]
        require(
            all(int(s[k]) == t["prior_" + k] for k in FIELDS)
            and t["complete"] + t["above"] == t["touched"]
            and t["moving"] + t["upper"] == t["above"],
            "different earlier outcome",
        )
        notes.append(
            dict(zip(("name", "grid", "task", "batch", "plan"), key, strict=True))
            | dict(t)
            | {"rankEligible": False}
        )
    totals = []
    changes = []
    history = data(before.PUBLIC / "history.csv")
    ledger_ = defaultdict(Counter)
    comparisons = []
    for name, g, task, b in product(
        audit.test.NAMES, before.OLD.GRIDS, before.OLD.JOBS, ("all", "a", "b")
    ):
        key = name, g, task, b
        n = 572 if b == "all" else 286
        roles = {p: scores[*key, p] for p in PLANS}
        ctrl = {p: scores["Ref", g, task, b, p] for p in PLANS}
        ident = {
            "name": name,
            "grid": g,
            "task": task,
            "batch": b,
            "n": n,
            "rankEligible": False,
        }
        for p, v in roles.items():
            old = earlier[*key, p]
            require(
                v["start"] == n
                and v["dead"] + v["safe"] + v["unknown"] == 4 * n
                and v["me"] + v["friends"] == v["safe"]
                and int(old["finish"]) + charges[*key, p]["complete"] == v["finish"],
                "wrong totals",
            )
            role = {
                **ident,
                "plan": p,
                **dict(v),
                **{
                    k: int(old[k])
                    for k in (
                        "chance",
                        "success",
                        "try",
                        "passed",
                        "newUsers",
                        "planned",
                    )
                },
            }
            role["front"] = int(not any(before.dominates(t, v) for t in roles.values()))
            role["net"] = F(v["finish"] - ctrl[p]["finish"], n)
            totals.append(role)
        for old, new in before.MATCHES:
            a, d = roles[old], roles[new]
            u, v = ctrl[old], ctrl[new]
            x = shifts[*key, old, new]
            benefit = d["finish"] - a["finish"]
            baseline = v["finish"] - u["finish"]
            require(benefit == x["won"] - x["lost"], "unpaired delivery")
            changes.append(
                {
                    **ident,
                    "before": old,
                    "after": new,
                    **dict(x),
                    **{k: d[k] - a[k] for k in before.SCORES},
                    "reference": baseline,
                    "difference": benefit - baseline,
                    "dominates": int(before.dominates(d, a)),
                }
            )
            if name == "Ref":
                continue
            for metric in ("finish", "safe"):
                scope = f"13/lower/{g}/{task}/{b}/{old}-{new}/{metric}"
                note = ledger.flow(
                    scope,
                    name,
                    "travel",
                    old + "-" + new,
                    metric,
                    "Ref",
                    (a, d, u, v),
                    lambda row, metric=metric, n=n: before.contribution(row, metric, n),
                )
                ledger_[scope][note["known"]] += 1
                comparisons.append(note)
    require(
        len(ledger_) == 120
        and len(comparisons) == 1560
        and len(history) == 1890
        and not set(ledger_) & {v["scope"] for v in history},
        "history size",
    )
    history += [
        dict(scope=k, n=sum(t.values()), **{p: t[p] for p in ledger.LABELS})
        for k, t in sorted(ledger_.items())
    ]
    return totals, changes, history, comparisons, notes, examples


def meta(folder):
    return {
        "rankEligible": False,
        "program": sha(Path(__file__).read_bytes()),
        "model": audit.stamp(),
        "earlier": sha((before.PUBLIC / "evidence.json").read_bytes()),
        "review": sha(Path(checks.__file__).read_bytes()),
        "archive": sha((folder / TAPE).read_bytes()),
    }


def build(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(audit.stamp()),
        "wrong archive",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for i in range(572):
            f.write((src / f"{i}.json").read_bytes() + b"\n")
    manifest = [save(out, k, v) for k, v in zip(FILES, tables(out), strict=True)]
    (out / "evidence.json").write_bytes(encode(meta(out) | {"files": manifest}) + b"\n")
    print(manifest)


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    manifest = info.pop("files")
    require(encode(meta(folder)) == encode(info), "changed field")
    for (file, n, h), k, rows in zip(manifest, FILES, tables(folder), strict=True):
        require(
            file == k + ".csv"
            and n == len(rows)
            and sha((folder / file).read_bytes()) == h
            and data(folder / file)
            == [{k: str(z) for k, z in r.items()} for r in rows],
            "evidence drift",
        )
    return [t[1] for t in manifest]


if __name__ == "__main__":
    if len(sys.argv) == 3:
        build(*map(Path, sys.argv[1:]))
    else:
        print(verify())
