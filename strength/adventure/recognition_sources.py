"""Reassemble the full opening cohort, keeping the last applicable pre-arrival decision."""

import json

from . import cavern_archive as prior
from . import harbour_bundle as harbour
from . import harbour_report as receipt
from . import recognition_trials as trial
from . import signal_ledger as ledger
from . import tabletop_archive as older
from .field_profiles import require
from .live_pilot import sha
from .validation import digest


def signed(root, label):
    pins = json.loads((root / "summary.json").read_bytes())["files"]
    data = ledger.read(root, label)
    require(
        all(sha(b) == pins[n] for n, b in data.items()), "unverified baseline receipt"
    )
    return data


def history():
    location = trial.rescue.PUBLIC
    for k, j, r in harbour.restore(signed(location, "corner"), "corner"):
        if k[-2] == "ordinary" and j[3] == "fixed":
            yield "corner", k[0], j, r
    for m, arm, j, r in prior.restore(
        signed(trial.druid.PUBLIC, "ordinary"), "ordinary"
    ):
        if j[3] == "fixed":
            require(arm == "ordinary", "different signal")
            yield "ordinary", m, j, r
    for kind in ("scout", "bard"):
        for m, j, r in older.restore(signed(trial.source.PUBLIC, kind), kind, None):
            if j[3] == "fixed":
                yield kind, m, j, r


def prefix(k, r):
    ref = k[2] == "Ref"
    session = older.flat("bard" if ref else "scout", r)
    v = session["visit"]
    z = v.get("first", v)["prior"]
    before = {n: a for n, a in session.items() if n != "visit"}
    first = before["first"]
    require(
        all(z[n] == a for n, a in first.items()) and z["seed"] == k[-1],
        "foreign session",
    )
    before["first"] = {**first, "initial": {**first["initial"], "prior": None}}
    return digest([before, z["next"]])


def baseline():
    # 4 builds share one stand-in per grid and seed. Do not multiply
    # reference observations or truncate any denominator to successful arrivals.
    out = {}
    seen = set()
    for x in receipt.read_prior(trial.rescue.PUBLIC, "delivered"):
        if x["arm"] != "ordinary":
            continue
        k = receipt.key(x)[:-1]
        ref = (k[0], "fixed", "Ref", "owl", k[-1])
        require(
            k not in out
            and out.setdefault(ref, int(x["reference"])) == int(x["reference"]),
            "changed pair",
        )
        out[k] = int(x["corner"])
    require(len(out) == 1280, "missing adventurer")
    for src, m, j, r in history():
        k = trial.source.identity(m, j)
        require((src, k) not in seen, "duplicate opening")
        seen.add((src, k))
        if k in out and type(out[k]) is not int:
            continue
        v = r["visit"]
        yes = bool(v)
        goal = int(yes and v["after"]["stage"] == "installed")
        require(out[k] == goal, "different control")
        if yes:
            require(
                src != "scout"
                and v.get("first", v)["prior"]["last"]["stage"] == "hand-contact",
                "unexpected entry",
            )
        out[k] = (src, prefix(k, r) if yes else None, r if yes else None)
    require(
        all(type(v) is tuple for v in out.values())
        and sorted(k for k, v in out.items() if v[1])
        == list(map(tuple, json.loads(trial.STARTS.read_bytes()))),
        "different entrance population",
    )
    return out
