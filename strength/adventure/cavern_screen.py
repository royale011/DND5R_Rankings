"""Optional check of choice equivalence before paying for full replays."""

import json

from . import cavern_audit as audit
from . import cavern_trial as trial
from .field_profiles import require
from .validation import digest


def same_path(r, policy):
    """Stop at the first changed resource, direction or cry, never at a better score."""
    f = r["route"]
    history = f["deep"]["records"]
    call = None
    ends = {a[0]: a[2] for a in f["turns"]}
    for x in history:
        view = x["view"]
        t = x["at"]
        i = ends[t]
        homeward = (
            view["homeward"]
            or x["rise"] is not None
            or (f["marks"] and f["marks"][-1]["at"] <= t)
        )
        # When the path bends at the destination, price the individual steps.
        last = x["from"]
        delta = 0
        for loc, at, _, feet, *_ in f["legs"]:
            if at == t:
                delta += feet * (1 if loc < last else -1)
                last = loc
        assume, when = audit.decision(
            view, policy, (view["path"] + delta, bool(homeward))
        )
        if assume["retreat"] != bool(x["rise"]) or assume["renew"] != bool(x["renew"]):
            return False
        if when and call is None:
            call = (t, x["from"] if when == "start" else i)
    real = f["deep"]["call"]
    return call == ((real["at"], real["i"]) if real else None)


def selection(folder):
    """Reduced same-table arms for a later probe, independent of the crossed benchmark."""
    plan, heads = json.loads((folder / "complete.json").read_bytes())
    require(
        plan == {"version": digest(trial.protocol()), "jobs": None},
        "different selection",
    )
    keys = {}
    for (m, uid, native, group), h in zip(trial.schedule(), heads, strict=True):
        require([m, uid, native] == h[:3], "wrong roster")
        for i, pair in zip(range(0, len(group), trial.STRIDE), h[4], strict=True):
            rows = group[i : i + trial.STRIDE]
            a, b, answers = json.loads((folder / f"{h[3]}-{i}.json").read_bytes())
            require(
                pair == [a, b]
                and a == digest([v[-1] for _, v in rows])
                and b == digest(answers),
                "changed probe",
            )
            for (_, j), r in zip(rows, answers, strict=True):
                keys[trial.base.identity(m, j)] = [
                    n
                    for n, (reserve, caution, call, table) in trial.ARMS.items()
                    if table == "standard"
                    and n != "ordinary"
                    and not same_path(
                        r, {"reserve": reserve, "caution": caution, "call": call}
                    )
                ]
    return keys
