"""Full no-visit replays and pre-registered same-opening visit contrasts."""

import sys
from pathlib import Path

from . import bayvisit_edition as ed
from . import bayvisit_window as timing
from . import gala_report as prior
from .chain_catalog import require
from .validation import digest

ARMS = {
    "base": "dress",
    "skip": "dress",
    "base-kit": "exchange",
    "skip-kit": "exchange",
    "ward": "spell",
}
PROBES = ARMS | {"base-cache": "cache", "skip-cache": "cache"}


def cases(cards, *, subset=None):
    for key, q, s in prior.ward.starts(cards):
        _seed, n, _mode, plan = key
        if subset == "visit" and n:
            continue
        start = prior.full.opening(key, q, s, cards)
        existing = {}
        for case, visit in timing.CASES.items():
            if case != "quiet" and n:
                continue
            if subset == "main" and case != "quiet":
                continue
            for name, method in (PROBES if not n else ARMS).items():
                if case == "quiet" and (
                    (method == "cache" and subset == "main")
                    or (method != "cache" and subset == "visit")
                ):
                    continue
                _outcome, ac, _ = timing.predict(method, visit)
                role = name.split("-")[0]
                if (role, ac) not in existing:
                    existing[role, ac] = prior.full.route(
                        key, q, start, role, cards, leather=ac == 15
                    )
                h, v, r, parent = existing[role, ac]
                packet = ed.packet(
                    parent,
                    method,
                    visit.packet() if visit else None,
                    visit.report() if visit else None,
                )
                staff = "relief" in packet["expedition"]
                magic = method == "spell"
                label = tag(plan, staff, magic)
                yield key, case, name, method, start, h, v, r, label, packet


def tag(plan, staff, magic):
    return "-".join(
        ["bay", plan, "service" if staff else "pair", "wand" if magic else "mundane"]
    )


def program(root, label):
    _, plan, group, kit = label.split("-")
    return ed.build(root, plan, group == "service", kit == "wand"), ed.driver(
        plan, group == "service", kit == "wand"
    )


def run(root, workers, subset=None):
    require(subset in (None, "main", "visit"), "unregistered batch")
    prior.full.gem.earlier.prepare(root, workers)
    cards = prior.full.gem.earlier.party()
    jobs = {}
    for _, _, _, _, _, _, _, _, label, packet in cases(cards, subset=subset):
        jobs.setdefault(label, {})[digest(packet)] = packet
    for label, packets in jobs.items():
        code, script = program(root, label)
        prior.full.gem.gate.receipt.execute(
            root, workers, code, label, script, list(packets.values())
        )


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3] if len(sys.argv) > 3 else None)
