"""Check the original cohort and the repair at every eligible idle turn."""

import sys
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import picket_audit as check
from . import picket_redirect as redirect
from . import picket_relief as relief
from . import picket_rules as sources
from . import picket_runs as trials
from .chain_catalog import require
from .live_pilot import sha
from .ritual_trials import load, record
from .validation import digest

I = trials.I
HERE = Path(__file__).parent


def prefix(x):
    log = x["contact"]["operation"]["log"]
    order = next((k for k, e in enumerate(log) if e["type"] == "move" and e["why"] == "run"), len(log))
    # Ignore label-only changes. All actions, damage, healing and movement
    # leading up to this first visible departure must be identical.
    return digest(
        [
            {**e, "request": {k: v for k, v in e["request"].items() if k != "style"}} if "request" in e else e
            for e in log[:order]
        ]
    )


def projection(x, side):
    q = x["q"]
    w = x["contact"]
    o = w["operation"]
    events = o["log"]
    runners = o["runner"]
    start = runners[0]["at"] if runners else None
    stop = o["stop"] or "unresolved"
    after = [v for v in events if start is not None and v["at"] > start]
    shots = [r for r in after if r.get("chase")]
    steps = [r for r in after if r.get("why") in ("mouth", "steps")]
    flight = [r for r in events if r.get("why") == "run"]
    hand = [r for r in after if r["type"] in ("aid", "heal")]
    turns = [t for t in after if t["type"] == "decide"]
    physical = [
        (i, t)
        for i, t in enumerate(w["actors"])
        if t in I.PEOPLE
        and start is not None
        and start < w["at"] + i <= o.get("stopAt", x["now"])
        and w["at"] + i < x["now"] + 1
    ]
    prep = {t["target"] for t in shots if t["before"] <= t["amount"]}
    crew = o["end"]["players"]
    chief = next((v for v in events if v["type"] == "fallen" and v["id"] == "watch-chief"), None)
    cause = next((v for v in events if v["type"] == "release"), None)
    saw = any(z["viewers"] for z in runners)
    if start is None:
        reason = "noRun"
    elif not saw:
        reason = "unseen"
    elif shots:
        reason = "attack"
    elif not physical:
        reason = "noTurn"
    elif not turns:
        reason = "noFreeAction"
    elif any(t["request"]["alliesDown"] for t in turns) or hand:
        reason = "care"
    elif any(t["action"] in ("hold", "leave") for t in turns):
        reason = "hold"
    elif any(t.get("why") == "withdraw" for t in after):
        reason = "recall"
    elif any(t["type"] == "lit" for t in after):
        reason = "light"
    else:
        reason = "lostSight"
    c = Counter(r["type"] for r in events)
    return {
        "source": "archive" if q["seed"] < I.BLOCKS["repeat"][0] else "repeat",
        "side": side,
        "level": q["level"],
        "grid": q["grid"],
        "case": q["posture"],
        "seed": q["seed"],
        "style": q["picket"],
        "driver": q["driver"],
        "stop": stop,
        "start": w["at"],
        "at": o.get("stopAt", x["now"]),
        "marked": o["marked"],
        "held": o["held"],
        "leader": chief["at"] if chief else None,
        "flight": start,
        "release": cause["at"] if cause else None,
        "sourceRunner": cause["id"] if cause else "",
        "control": int(stop == "controlled"),
        "rally": int(stop == "back"),
        "wolf": int(bool(cause)),
        "lost": int(stop == "down"),
        "open": int(stop == "unresolved"),
        "advantage": int(o["marked"] is not None),
        "out": int(bool(runners)),
        "runners": len(runners),
        "saw": int(saw),
        "window": int(bool(physical)),
        "choice": int(bool(turns)),
        "follow": int(bool(steps)),
        "paid": sum(r["paid"] for r in steps),
        "lighting": int(c["lit"] + c["uncover"] > 0 or q.get("shaded") == "alarm"),
        "revealed": c["uncover"],
        "prepSeconds": (w["at"] - x["look"]["preparation"]["before"] - (0 if q["shaded"] == "alarm" else 60))
        if q.get("shaded")
        else 0,
        "freeNow": int(
            bool(cause and any(n["id"] == cause["id"] and n["at"] == cause["at"] for n in runners))
        ),
        "dash": int(any(r["dash"] for r in flight)),
        "chaseHit": int(any(t["amount"] > 0 for t in shots)),
        "shot": int(bool(shots)),
        "shots": len(shots),
        "killed": len(prep),
        "kill": int(bool(prep)),
        "stillReleased": int(bool(prep and cause)),
        "why": reason,
        "treatment": int(bool(hand)),
        "switches": c["retarget"],
        "redirects": c["redirect"],
        "swaps": c["assign"],
        "stands": c["rise"],
        "paidSpells": sum(r[3] > 0 for r in x["spent"]),
        "slots": sum(sum(r[3]) for r in x["crew"] if r[0] != q["driver"]),
        "spentKit": x["look"]["stock"]["kit"] - o["end"]["kit"],
        "dead": sum(q["dead"] for q in crew),
        "zero": sum(q["hp"] == 0 and not q["dead"] for q in crew),
        "standing": sum(q["hp"] > 0 for q in crew),
        "enemies": sum(r["hp"] > 0 for r in o["end"]["enemies"]),
        "last": sum(r["hp"] for r in crew),
        "trace": digest(x),
        "untilRun": prefix(x),
        "controlledWithHelp": int(c["assign"] > 0 and stop == "controlled"),
    }


def proof(old, home, helped, second, dest, partial):
    require(not dest.resolve().is_relative_to(ROOT.resolve()), "external only")
    sources.check()
    meta = trials.first.public()
    original = trials.versions(old, home)
    newer = relief.programs(home, helped)
    final = redirect.versions(helped, second)
    stamp = {p.name: sha(p.read_bytes()) for p in (Path(check.__file__), Path(__file__))}
    dest.mkdir(exist_ok=True, parents=True)
    for style, case, side in relief.batches():
        key = relief.key(style, case, side)
        f = key + ".gz"
        if partial and not (second / f).exists():
            continue
        authority = [sha((k / f).read_bytes()) for k in (home, helped, second)]
        if (dest / f).exists():
            prev = load(dest, key)
            require(
                prev["stamp"] == stamp
                and prev["authority"] == authority
                and prev["versions"] == [original, newer, final],
                "stale cell",
            )
            continue
        base = load(old, f"{case}-{side}-aid")
        raw = load(home, key)
        fresh = load(helped, key)
        require(
            meta["raw"][f"{case}-{side}-aid"] == [len(base), digest(base)]
            and [v["q"] for v in raw] == trials.queries(side, case, style)
            and [v["q"] for v in fresh] == [r["q"] for r in raw if relief.eligible(r)],
            "mismatched roster",
        )
        index = {I.a.addr(t): t for t in fresh}
        redo = load(second, key)
        prior = [index.get(I.a.addr(x), x) for x in raw]
        require(
            [x["q"] for x in redo] == [x["q"] for x in prior if redirect.opportunity(x) is not None],
            "wrong multiattack panel",
        )
        lookup = {I.a.addr(t): t for t in redo}
        switched = []
        rows = []
        care = []
        pairs = {z: {} for z in I.MODES}
        for x, first in zip(raw, base, strict=True):
            addr = I.a.addr(x)
            sel = index.get(addr, x)
            try:
                check.actor_state(sel, first, side)
                r = projection(sel, side)
                if x is not sel:
                    old_result = projection(x, side)
                    check.actor_state(x, first, side)
                    require(
                        x["spent"] == sel["spent"]
                        and x["contact"]["shots"] == sel["contact"]["shots"]
                        and all(
                            old_result[k] == r[k]
                            for k in ("dead", "leader", "flight", "release", "killed", "shots", "slots")
                        ),
                        "earlier action changed after clearance",
                    )
                    care.append(
                        {
                            k: r[k]
                            for k in (
                                "style",
                                "case",
                                "side",
                                "level",
                                "grid",
                                "seed",
                                "driver",
                                "control",
                                "controlledWithHelp",
                                "swaps",
                                "dead",
                                "standing",
                                "zero",
                            )
                        }
                        | {"prior": old_result["stop"], "now": r["stop"]}
                    )
                latest = lookup.get(addr, sel)
                if latest is not sel:
                    k = redirect.opportunity(sel)
                    require(
                        sel["contact"]["operation"]["log"][: k + 1]
                        == latest["contact"]["operation"]["log"][: k + 1],
                        "continuation diverged before boss hit",
                    )
                    check.actor_state(latest, first, side)
                    new = projection(latest, side)
                    switched.append(
                        {
                            k: new[k]
                            for k in (
                                "style",
                                "case",
                                "side",
                                "level",
                                "grid",
                                "seed",
                                "driver",
                                "switches",
                                "control",
                                "dead",
                                "standing",
                                "zero",
                            )
                        }
                        | {
                            "prior": r["stop"],
                            "now": new["stop"],
                            "previousDeaths": r["dead"],
                            "wasStanding": r["standing"],
                        }
                    )
                    r = new
            except Exception:
                print(key, addr, flush=True)
                raise
            rows.append(r)
            pairs[addr[2]][addr[:2]] = latest
        for group in pairs.values():
            for other in pairs.values():
                for k in other:
                    group.setdefault(k, None)
        mask = check.ruler.choose(pairs, check.geometry)
        record(
            dest,
            key,
            {
                "rows": rows,
                "relief": care,
                "second": switched,
                "revision": [len(redo), digest(redo)],
                "grid": mask,
                "versions": [original, newer, final],
                "raw": [len(raw), digest(raw)],
                "patch": [len(fresh), digest(fresh)],
                "stamp": stamp,
                "authority": authority,
            },
        )
        print(key, len(rows), sum(z["control"] for z in rows), mask["primary"], flush=True)


if __name__ == "__main__":
    proof(*(Path(t) for t in sys.argv[1:6]), "--partial" in sys.argv)
