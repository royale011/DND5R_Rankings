"""Always replay both seats. A byte-identical input may be reused across contrasts."""

import json
from pathlib import Path

from . import support_gate as gate
from . import support_report as previous
from . import watchhouse_gate as ledger
from . import watchhouse_rules as rules
from . import watchhouse_scene as scene
from .captive_report import data
from .chain_catalog import require
from .live_pilot import ROOT
from .validation import digest, encode


def party():
    return json.loads((previous.night.old.PUBLIC / "evidence.json").read_bytes())[
        "roles"
    ]


def trials(cards, choices=tuple(rules.VARIANTS)):
    anchors = {
        (int(r["seed"]), int(r["repeat"]), r["mode"], r["plan"]): r["trace"]
        for r in data(previous.PUBLIC / "posts.csv.gz")
    }
    for plan, alt, base, n, source, v in gate.groups(cards):
        key = (base["seed"], n, ("square", "alternating")[int(alt)], plan)
        require(anchors.pop(key) == digest(v), "original window changed")
        known = {}
        for name in choices:
            x = scene.run(
                base["seed"], n, alt, source, plan, cards, rules.VARIANTS[name]
            )
            stamp = digest(x)
            if stamp not in known:
                known[stamp] = {
                    a: ledger.bind(base, n, alt, plan, source, x, cards, a)
                    for a in ("Ref", "Wizard")
                }
            yield key, name, v, x, known[stamp]
    require(not anchors, "missing branch")


def prepare(root, workers):
    require(
        not root.resolve().is_relative_to(ROOT.resolve()) and 1 <= workers <= 16,
        "external directory and physical cores",
    )
    root.mkdir(parents=True, exist_ok=True)
    profile = root / "wizard.json"
    native = gate.gear.summon(root)
    if not profile.exists():
        profile.write_bytes(encode(native))
    require(
        json.loads(profile.read_bytes()) == native
        and gate.gear.profiles(root) == party(),
        "unknown party",
    )


def live(root, workers, choices=tuple(rules.VARIANTS)):
    prepare(root, workers)
    cards = party()
    queue = {"grasp": {}, "none": {}}
    for key, _, _, _, requests in trials(cards, choices):
        for q in requests.values():
            queue[key[3]][digest(q)] = q
    for plan, packets in queue.items():
        yes = plan == "grasp"
        code = ledger.build(root, yes)
        gate.receipt.execute(
            root,
            workers,
            code,
            "duty-" + plan,
            ledger.driver(yes),
            list(packets.values()),
        )


if __name__ == "__main__":
    import sys

    live(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:] or tuple(rules.VARIANTS))
