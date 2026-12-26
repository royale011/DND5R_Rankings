"""A cue can justify checking a bend but cannot reveal a target."""

from . import duty_later as later
from . import duty_ledger as log
from . import duty_other as noise
from . import duty_sight as sight
from .chain_catalog import require
from .cordon_grants import roll
from .ritual_trials import load
from .validation import digest

v = log.v


def from_wolf(item):
    # The older kennel log uses "witness" with the victim's id.
    return item["type"] == "witness" and item["id"].startswith("hound-")


def validate(y, reverse):
    event = v.op(y)
    seen = set()
    heard = {}
    signals = {}
    checked = []
    q = y["q"]
    actions = event["log"]
    for j, e in enumerate(actions):
        k = e["type"]
        if k == "hear-aid":
            r = e["id"]
            faces = [roll(q["seed"], 20, "post-entry", "listen-aid", r, i) for i in (0, 1)]
            require(
                faces == e["rolls"]
                and e["heard"] == ((max(faces) + 3 >= 15) != reverse)
                and r not in heard
                and any(
                    t["type"] == "aid"
                    and t["at"] == e["at"]
                    and t["id"] == e["by"]
                    and e["point"] == t["patient"]
                    and log.proof.distance(q["grid"], t["point"], e["loc"]) <= 10
                    for t in actions[:j]
                )
                and log.proof.distance(q["grid"], e["loc"], e["point"]) <= 5,
                "unobserved noise",
            )
            heard[r] = e
        if from_wolf(e):
            r = e["id"]
            require(
                r not in signals
                and e["lit"]
                and log.proof.space.visible(tuple(e["from"]), tuple(e["point"]), True)
                and log.proof.distance(q["grid"], e["from"], e["point"]) <= 5
                and any(
                    t["at"] == e["at"] and t["type"] == "fallen" and t["id"] == e["who"] for t in actions[:j]
                ),
                "false stimulus",
            )
            signals[r] = e
        if k in ("check-bend", "check-fall"):
            r = e["id"]
            cause = (signals if k == "check-fall" else heard)[r]
            require(
                (k, r) not in seen
                and cause.get("heard", True)
                and e["point"] == cause["point"]
                and cause["round"] <= e["round"] <= cause["round"] + 1
                and cause["at"] <= e["at"],
                "no reason to move",
            )
            seen.add((k, r))
            checked.append(e)
    return (
        len(heard),
        sum(t["heard"] for t in heard.values()),
        len(signals),
        len(checked),
        sum(bool(t.get("seen")) for t in checked),
    )


def collect(z):
    home, root = z.home, z.root
    probes = noise.trial
    out = []

    def ingest(name, g, x, y, kind):
        v1 = validate(y, kind == "opposite")
        require(
            x["look"] == y["look"] and x["contact"]["party"] == y["contact"]["party"], "different approach"
        )
        a = v.op(x)["log"]
        b = v.op(y)["log"]
        n = next((j for j, t in enumerate(b) if from_wolf(t) or t["type"] == "hear-aid"), len(b))
        require(a[:n] == b[:n], "future cue")
        if not v1[3]:
            require(log.gate.observe(y) == log.gate.observe(x), "unseen effect")
        q = x["q"]
        out.append(
            {
                "arm": g[0],
                "case": g[1],
                "side": g[2],
                "level": g[3],
                "grid": q["grid"],
                "seed": q["seed"],
                "face": v.wave(x)["asked"],
                "test": kind,
                "sound": v1[0],
                "heard": v1[1],
                "witness": v1[2],
                "checks": v1[3],
                "saw": v1[4],
                "prior": log.audit.outcome(x),
                "result": log.audit.outcome(y),
                "before": log.audit.status(x),
                "after": log.audit.status(y),
                "oldHostage": int(x["delivered"]),
                "newHostage": int(y["delivered"]),
                "basis": digest(x),
                "trace": digest(y),
            }
        )

    for sub, mod, parent in (
        ("sound", probes, home),
        ("other", noise, root / "sound"),
        ("sight", sight, root / "sound"),
    ):
        later.extra(z, sub, root / sub, mod.binding(parent, root / sub))
    for label, g, key, base in probes.tasks(home):
        test = load(root / "sound", label)
        z.check("sound", label, test, [x["q"] for x in base])
        for x, y in zip(base, test, strict=True):
            ingest(label, g, x, y, "listen")
        subset = [(x, y) for x, y in zip(base, test, strict=True) if noise.cues(y)]
        opp = load(root / "other", label)
        z.check("other", label, opp, [x["q"] for x, y in subset])
        for (x, y), r in zip(subset, opp, strict=True):
            (e,) = noise.cues(y)
            (a,) = noise.cues(r)
            require(a == dict(e, heard=not e["heard"]), "different roll")
            ingest(label, g, x, r, "opposite")
    for label, g, key, base in sight.tasks(home):
        data = load(root / "sight", label)
        z.check("sight", label, data, [x["q"] for x in base])
        for x, y in zip(base, data, strict=True):
            ingest(label, g, x, y, "sight")
    return out
