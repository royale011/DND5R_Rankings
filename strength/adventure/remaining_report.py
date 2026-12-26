"""Preserve earned rescues. Assess the hypothetical end of one continuous mission separately."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import intervention_results as study
from strength.adventure import rescue_episode as rule
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import remaining_party as field
else:
    import remaining_party as field

PUBLIC = ROOT / "docs/work-notes/station-end-20261226"
TAPE = "field.jsonl.xz"


def read_full(observed, back, prior):
    # The old equality flag was signed on the outcome and contribution,
    # not the entire history. Do not inherit it as proof of equal combat.
    if back is None:
        return prior
    require(
        observed
        and observed["same"]
        and observed["checks"]
        and digest(back) != digest(prior)
        and back[1] == prior[1],
        "unwitnessed revision",
    )
    require(
        set(prior[2]) == set(back[2])
        and all(back[2][n].get("met") == prior[2][n].get("met") for n in prior[2]),
        "different mission requires a new panel",
    )
    return back


def stage(battle, march, latest):
    walking, assigned, crew, clock = march
    ((present, foes, court, tick, joined, boss, defeated, pending, courier),) = battle
    require(
        0 < clock
        and joined is not None
        and tick == latest["tick"]
        and courier in walking
        and len(crew) == 7
        and [t[0] for t in crew] == list(range(7))
        and [v[0] for v in present] == list(range(len(present)))
        and set(walking) == {p[0] for p in present[:4] if p[1]}
        and not set(walking).intersection(assigned)
        and all(crew[x][8] for x in assigned)
        and len(walking) == latest["present"]
        and len(defeated) + latest["remaining"] == 7,
        "unverified deployment",
    )
    require(
        latest["stop"] == "fallen"
        and not latest["up"]
        and latest["norStable"] + latest["norDead"] == 1
        and not pending
        and foes
        and not any(v[1] and (v[2] or v[5] or v[8]) for v in present)
        and not any(v[6] or v[7] for v in present[:4])
        and all(v[3] or v[4] for v in present[:4]),
        "active or missing actor",
    )
    require(len(court) == len(set(court)) == 3, "different withdrawal")
    behind = [p for p in crew[:4] if p[0] not in walking]
    require(
        all((p[3] or p[4]) and not p[8] and not p[2] for p in behind)
        and all(k >= 4 for k in assigned),
        "remaining original party can help",
    )
    return Counter(
        exhausted=1,
        four=int(len(walking) == 4),
        split=int(bool(behind)),
        stableBehind=sum(v[3] for v in behind),
        deadBehind=sum(v[4] for v in behind),
        watchers=int(bool(assigned)),
        courtGone=1,
        patrolAway=int(any(not v[1] and v[2] for v in present[4:boss])),
        norDead=latest["norDead"],
        norStable=latest["norStable"],
    )


def verdict(route, *, return_possible):
    # This does not govern other parties, a fresh campaign, a returning
    # patrol or a volunteer choosing to act outside the assumed orders.
    require(type(return_possible) is bool, "state the return condition")
    no = rule.State.EXHAUSTED
    return rule.Episode(
        route,
        "alliance",
        0,
        (
            rule.Check(rule.Channel.SELF, no, "no original actor on their feet"),
            rule.Check(
                rule.Channel.TEAM,
                no,
                "all other original members are incapacitated or dead",
            ),
            rule.Check(rule.Channel.EFFECT, no, "no automatic revival in this opening"),
            rule.Check(rule.Channel.INCOMING, no, "no scheduled on-site assistance"),
            rule.Check(
                rule.Channel.ALLY,
                rule.State.GAP if return_possible else no,
                "withdrawn or staying with the injured",
            ),
            rule.Check(rule.Channel.RETURN, no, "no flight home and no able dispatch"),
            rule.Check(rule.Channel.RETRY, no, "no free reset of this engagement"),
        ),
        True,
        "enemy controls the fort",
    ).decide()


def compute(out):
    totals = defaultdict(Counter)
    changed = []
    signs = list(field.engine.play.model.fresh())
    with lzma.open(out / TAPE) as f:
        for j, c, requests in field.inputs():
            tag, rows = json.loads(next(f))
            require(c == signs[j] and tag == c[0], "wrong start")
            records = {(i, h, g): rest for i, h, g, *rest in rows}
            require(len(records) == len(rows), "duplicated arrival")
            for ix, h, grid, where, status, v, prior, _asset, flags in requests:
                t = totals[grid, ix]
                t.update(n=1)
                if flags is None:
                    if where in ("retreat", "halted"):
                        t[where] += 1
                    continue
                march, battle, new = records.pop((ix, h, grid))
                t.update(arrived=1)
                actual = read_full(flags, new, prior)
                outcome = field.day.assess(status, v, c[1].index(0))
                require(
                    outcome["arrived"] and outcome["finish"] == flags["now"],
                    "not witnessed",
                )
                if new is not None:
                    old = prior[2]["wait"]
                    fresh = new[2]["wait"]
                    details = [
                        k
                        for k in sorted(set(old) | set(fresh))
                        if old.get(k) != fresh.get(k)
                    ]
                    t.update(
                        rebuilt=1,
                        stamp=int(new[0] != prior[0]),
                        detail=int(bool(details)),
                        norChanged=int(old["norDead"] != fresh["norDead"]),
                    )
                    if details:
                        changed.append(
                            {
                                "seed": tag,
                                "grid": grid,
                                "index": ix,
                                "before": old["tick"],
                                "after": fresh["tick"],
                                "oldNor": old["norDead"],
                                "currentNor": fresh["norDead"],
                                "oldOther": old["guardDead"],
                                "newOther": fresh["guardDead"],
                                "keys": "/".join(details),
                                "rankEligible": False,
                            }
                        )
                if where == "check" or (where == "contact" and battle):
                    require(
                        battle and actual[1] in ("offsite", "window"), "changed stop"
                    )
                    t["afterWindow"] += int(actual[1] == "window")
                    values = stage(battle, march, actual[2]["wait"])
                    route = f"{tag}/{grid}/{ix}"
                    require(
                        verdict(route, return_possible=False) == rule.Verdict.ENDED
                        and verdict(route, return_possible=True)
                        == rule.Verdict.UNKNOWN,
                        "unsupported effect",
                    )
                    t.update(values)
                elif where in ("postwithdraw", "contact"):
                    t[where] += 1
            require(not records, "unexpected witness")
        require(not f.read(1), "extra result")
    raw = []
    original = [
        x
        for x in data(study.PUBLIC / "day.csv")
        if x["batch"] == "all" and x["arm"] == "ground"
    ]
    layout = sorted(set().union(*totals.values()))
    for q in original:
        g, i = q["grid"], int(q["index"])
        x = totals.pop((g, i))
        fields = {k: x[k] for k in layout}
        require(
            int(q["n"]) == x["n"] == 572
            and x["arrived"] == int(q["arrived"])
            and x["exhausted"]
            == x["four"] + x["split"]
            == x["norDead"] + x["norStable"]
            and sum(
                x[k]
                for k in ("retreat", "halted", "postwithdraw", "contact", "exhausted")
            )
            == int(q["handOpen"]),
            "unresolved count",
        )
        narrowed = int(q["handOpen"]) - x["exhausted"]
        high = int(q["high"]) - 9 * x["exhausted"]
        require(
            high == int(q["low"]) + int(q["taskOpen"]) + 9 * narrowed,
            "duplicate rescue",
        )
        raw.append(
            dict(
                grid=g,
                index=i,
                identity=q["identity"],
                **fields,
                rescueOpen=int(q["taskOpen"]),
                handOpen=int(q["handOpen"]),
                limited=narrowed,
                low12=int(q["low"]),
                upper12=int(q["high"]),
                limited12=high,
                rankEligible=False,
            )
        )
    require(not totals and len(raw) == 82, "missing comparison")
    return {"stops": raw, "updated": changed}


def meta(out):
    return {
        "rankEligible": False,
        "earlier": sha((study.PUBLIC / "evidence.json").read_bytes()),
        "code": sha(Path(__file__).read_bytes()),
        "programs": field.stamp(),
        "evidence": sha((out / TAPE).read_bytes()),
    }


def publish(src, out):
    require(
        not out.exists()
        and not out.resolve().is_relative_to(ROOT.resolve())
        and (src / "inputs.txt").read_bytes() == encode(field.stamp()),
        "wrong programme",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for j in range(572):
            f.write((src / f"{j}.json").read_bytes() + b"\n")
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
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
