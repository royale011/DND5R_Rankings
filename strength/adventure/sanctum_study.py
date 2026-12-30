"""Two held-out batches. The approach policy is declared before initiative; no frequency for DM responses."""

import sys
from itertools import product
from pathlib import Path

from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import sanctum_clash as combat
else:
    import sanctum_clash as combat
watch = combat.watch
SEEDS = tuple(b + i for b in (43711000, 43973000) for i in range(256))
SLOTS = (-1, *combat.HANDS)
LINES = {
    "handoff": {},
    "borrow": {"swords": False, "loan": ("rapier", "rapier", "unknown", "unknown")},
    "borrow-f": {"swords": False, "loan": ("rapier", "other", "unknown", "unknown")},
    "borrow-r": {"swords": False, "loan": ("other", "rapier", "unknown", "unknown")},
    "borrow-switch": {
        "swords": False,
        "loan": ("rapier", "rapier", "unknown", "unknown"),
        "react_to_healing": True,
    },
    "switch": {"react_to_healing": True},
    "escape-quarter": {"react_to_healing": True, "withdraw_at": 25},
    "escape-half": {"react_to_healing": True, "withdraw_at": 50},
    "wish": {"enchant": 1, "swords": False},
    "wish-higher": {"enchant": 3, "swords": False},
    "no-pass": {"relay": False},
    "stationary": {"pickup": "stationary", "relay": False},
    "off-guard": {"surprise": True},
    "reveal-turn": {"exposed": False},
    "mundane": {"swords": False},
    "personal": {"hand_down": False},
    "strict-cover": {"high_cover": True},
    "separate": {"separate_end": True},
    "save-ninth": {"reserve_ninth": True},
}
OUTCOMES = (
    "spoke",
    "unsecured",
    "no-witness",
    "no-testimony",
    "theft",
    "departed-empty",
    "contained",
    "window",
    "incapacitated",
)


def options(mode):
    for name, args in LINES.items():
        for plan, sub in product(combat.LAYOUT, SLOTS):
            yield name, combat.Condition(mode, plan, sub, **args)
    for sub in SLOTS:
        yield (
            "attuned",
            combat.Condition(mode, "guard", sub, swords=False, attuned=True),
        )
    for i in combat.HANDS:
        for plan in combat.LAYOUT:
            for replacement in (-1, i):
                yield (
                    "alone-" + str(i),
                    combat.Condition(mode, plan, replacement, keeper=i, onwatch=i),
                )


def choices():
    for mode in watch.MODES:
        yield from options(mode)


def run_one(q, seed, record=False):
    # The desk is supervised. Kas has nonetheless chosen to make the
    # attempt where the PC is present. A delayed reveal is a separate path.
    plan = (
        (watch.Custody.SPLIT if q.plan == "guard" else watch.Custody.OVERSEE)
        if q.onwatch is not None
        else watch.Custody.KEEP
        if q.plan == "guard"
        else watch.Custody.WATCH
    )
    m = combat.Meeting(seed, q, record=record)
    duty = watch.Intent(plan, m.keeper)
    require(
        duty.owner == m.owner
        and m.present == duty.present
        and not duty.suspects
        and watch.opening(duty, observed_post=True, attempts_anyway=True) == "contest",
        "premise",
    )
    result = m.run()
    require(result[0] in OUTCOMES, "unclassified outcome")
    return result, m.log


def stamp():
    return [
        sha(Path(lib.__file__).read_bytes())
        for lib in (sys.modules[__name__], combat, watch, combat.targets)
    ] + [
        sha(combat.FILE.read_bytes()),
        digest(SEEDS),
        digest([[a, vars(b)] for a, b in choices()]),
    ]


def replay(i):
    seed = SEEDS[i]
    results = []
    for name, q in choices():
        try:
            results.append(run_one(q, seed)[0])
        except Exception as e:
            raise ValueError((seed, name, q)) from e
    return [seed, results]


def launch(src, n):
    require(
        not src.resolve().is_relative_to(ROOT.resolve())
        and 1 <= n <= 16
        and not src.exists(),
        "private workspace",
    )
    src.mkdir()
    (src / "inputs.txt").write_bytes(encode(stamp()))
    jobs = [
        Job(
            str(k),
            [sys.executable, "-B", __file__, str(src), str(n), str(k)],
            timeout=1600,
        )
        for k in range(n)
    ]
    errors = [
        v.stderr.decode()[-1104:]
        for v in run_jobs(jobs, n)
        if v.exitcode or v.timed_out or v.error
    ]
    require(not errors, str(errors[:2]))


if __name__ == "__main__":
    out = Path(sys.argv[1])
    n = int(sys.argv[2])
    if len(sys.argv) == 3:
        launch(out, n)
    else:
        for j in range(int(sys.argv[3]), len(SEEDS), n):
            (out / f"{j}.json").write_bytes(encode(replay(j)))
