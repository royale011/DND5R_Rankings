"""Equal openings for real alarm responses. Do not choose a strategy by future injuries."""

import argparse
import json
from pathlib import Path

from . import signal_crew as crew
from . import signal_edition as edition
from . import signal_pressure as pressure
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .treasury_transport import jobs
from .validation import digest, encode, verify_bundle

STRIDE = 32
CONTACTS = HERE / "signal_contacts.json"
DEFAULT = {
    "when": "late",
    "intercept": False,
    "jump": True,
    "consent": True,
    "extract": True,
    "order": "rolled",
    "stay": False,
    "cloak": False,
    "heal": 1,
}
ARMS = {
    "code": {},
    "immediate": {"when": "early"},
    "missed": {"when": "silent"},
    "no-sortie": {"stay": True},
    "decoded": {"intercept": True},
    "room": {"local": True},
    "room-decoded": {"local": True, "intercept": True},
    "first": {"order": "first"},
    "last": {"order": "last"},
    "walk": {"jump": False},
    "no-assent": {"consent": False},
    "cloak": {"cloak": True},
    "greater": {"heal": 3},
    "guide": {"responder": "rogue", "jump": False},
}
SKIP = {"guide"}
MIX = {"walk", "no-assent", "cloak", "greater"}


def request(original, seat, plan, team, condition, seed, label):
    payer = "fixed" if team == "fixed" else plan
    spell = "Invisibility" if team == "fixed" else crew.PASS if plan == "aura" else None
    req = crew.template(original, seat, payer, spell, seed)
    cfg = req["world"]["situation"]
    cfg["wing"]["quiet"] = plan == "quiet"
    cfg["lookout"]["infer"] = "positive" if condition == "search" else "repeat"
    opts = {
        "responder": "warlock" if team == "fixed" else "cleric",
        **DEFAULT,
        **ARMS[label],
    }
    if team == "mixed":
        opts["jump"] = False
    if opts.pop("local", False):
        cfg["lookout"]["sound"] = "local"
    cfg["signal"] = opts
    return req


def schedule(src):
    selection = json.loads(CONTACTS.read_bytes())
    spec, headers = json.loads((src / "complete.json").read_bytes())
    require(spec == digest(crew.protocol()), "crew edition")
    for (m, uid, native, rows), head in zip(crew.schedule(), headers, strict=True):
        require(head[:3] == [m, uid, native], "foreign seed")
        group = []
        for grid, team, seat, plan, condition, seed in selection:
            if grid != m:
                continue
            for label in ARMS:
                if label in (MIX if team == "mixed" else SKIP):
                    continue
                job = request(rows[0][-1], seat, plan, team, condition, seed, label)
                group.append((seat, plan, label, team, condition, job))
        yield m, head[-2], native, group


def protocol():
    return {
        "crew": digest(crew.protocol()),
        "pressure": digest(pressure.protocol()),
        "labels": ARMS,
        "base": DEFAULT,
        "files": {
            n: sha((HERE / n).read_bytes())
            for n in (
                *edition.NEW,
                CONTACTS.name,
                "signal_edition.py",
                "signal_trials.py",
            )
        },
    }


def prepare(src, out, study):
    require(
        not out.is_relative_to(ROOT)
        and not out.is_relative_to(src)
        and not (out / "complete.json").exists(),
        "new output",
    )
    out.mkdir(parents=True, exist_ok=True)
    plan = study.protocol()
    if not (out / "plan.json").exists():
        write(out / "plan.json", encode(plan))
    require((out / "plan.json").read_bytes() == encode(plan), "different plan")
    for m, uid, native, group in study.schedule(src):
        clone(src, out, native)
        app = edition.build(src, uid, out)
        yield m, uid, native, group, app


def run(src, out, workers, study, received=None):
    pins = []
    for m, uid, native, group, app in prepare(src, out, study):
        stamps = []
        for i in range(0, len(group), STRIDE):
            qs = [row[-1] for row in group[i : i + STRIDE]]
            target = out / f"{app.name}-{i}.json"
            if not target.exists():
                rs = (
                    jobs(app, qs, workers)
                    if received is None
                    else [next(received) for _ in qs]
                )
                write(target, encode([digest(qs), digest(rs), rs]))
            a, b, r = json.loads(target.read_bytes())
            require(
                a == digest(qs) and b == digest(r) and len(r) == len(qs),
                "unverified reply",
            )
            stamps.append([a, b])
            print(m, i + len(qs), len(group), flush=True)
        verify_bundle(app, app.name)
        pins.append([m, uid, native, app.name, stamps])
    require(received is None or next(received, None) is None, "extra results")
    write(out / "complete.json", encode([digest(study.protocol()), pins]))


def cli(study):
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    q = p.parse_args()
    run(q.src.resolve(), q.out.resolve(), q.workers, study)


if __name__ == "__main__":
    import sys

    cli(sys.modules[__name__])
