"""Readouts of the old shortcuts during the calibration sample, without changing outcomes."""

import json
from collections import Counter
from functools import lru_cache

from .field_profiles import require
from .live_pilot import encode, sha, write

SCENES = "tier-adventure-days/trial/scenes.mjs"
HIGH = "tier-adventure-days/trial/high.mjs"
WATCHED = (4, 6, 10, 13, 15, 16)


def insert(filename, text):
    def note(condition, name):
        return f"if({condition})d.w.sceneCount?.('witness:{name}');"

    def line(old, extra):
        nonlocal text
        require(text.count(old) == 1, "recheck historical scenario: " + old)
        text = text.replace(old, extra + old)

    if filename == SCENES:
        line(
            "return out(fraction(entry,withdrawal),0,entry,withdrawal);",
            note("withdrawal", "withdrew")
            + note("withdrawal&&allies", "alliesSufficient")
            + note("withdrawal&&d.choices(all).length<4", "fewerThanFourActive")
            + note("withdrawal&&d.party.some(x=>x.dead)", "deadMember"),
        )
        line(
            "if(console)lanes=3;",
            note("console", "console") + note("console&&lanes<2", "consoleReplacesHold"),
        )
        condition = "const orders=document(d,back,quiet?14:18)||b&&d.choices(front).length>0;"
        require(text.count(condition) == 1, "recheck legacy locator")
        text = text.replace(
            condition,
            "const docFound=document(d,back,quiet?14:18);const orders=docFound||b&&d.choices(front).length>0;"
            + note("orders", "orders")
            + note("orders&&!docFound", "noDocument"),
        )
        line(
            "return out(fraction(guarded,returned),fraction(discovered,sealed),guarded,returned);",
            note("returned", "returned")
            + note("sealed", "sealed")
            + note("sealed&&discovered", "priorDiscovery"),
        )
    elif filename == HIGH:
        line(
            "return out(avg(freed,safe),token,freed,safe);",
            note("freed", "dragonFreed") + note("safe", "threatRemoved") + note("token", "assumedHandoff"),
        )
        line(
            "return out(0,.25*Number(market)+.25*Number(hostages)+.50*Number(neutral),market,hostages);",
            note("hostages", "hostages") + note("market", "market") + note("neutral", "assumedTruce"),
        )
    return text


@lru_cache(None)
def decorate(directory):
    files = json.loads((directory / "function-engine.json").read_bytes())
    updated = {}
    for rel, expected in files.items():
        data = (directory / rel).read_bytes()
        require(sha(data) == expected, "changed original observations")
        updated[rel] = insert(rel, data.decode()).encode() if rel in (SCENES, HIGH) else data
    require({k for k, v in updated.items() if sha(v) != files[k]} == {SCENES, HIGH}, "missing sensor")
    out = directory.parent / ("signals-" + sha(encode({k: sha(v) for k, v in updated.items()})))
    for name, data in updated.items():
        write(out / name, data)
    return out


def check_pair(baseline, observed, samples):
    signals = {}
    for a, b in zip(baseline, observed, strict=True):
        for role in ("candidate", "reference"):
            before = a[role]
            after = b[role]
            counts = after["costs"]
            stripped = {k: v for k, v in counts.items() if not k.startswith("witness:")}
            require(before == {**after, "costs": stripped}, "observation changed an outcome or policy")
            events = {k.split(":")[1]: v for k, v in counts.items() if k.startswith("witness:")}
            require(
                all(type(x) is int and 0 <= x <= samples for x in events.values()), "invalid witness count"
            )
            signals.setdefault(role, Counter()).update(events)
    return signals
