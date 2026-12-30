"""Paired fort repetitions. The road, the journey and costs do not reroll."""

import json
import lzma
import sys
from collections import Counter
from pathlib import Path
from unittest.mock import patch

from strength.adventure import watch_carry
from strength.adventure.abveku import Dice
from strength.adventure.chain_catalog import require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

if __package__:
    from . import intervention_results as scored
else:
    import intervention_results as scored

run = scored.run
day = scored.day
play = day.play
STEPS = (1, 2, 4, 8)
SITE = play.FIRST.Delivery


def pins(guide, base):
    require(
        run.signature(guide)
        == json.loads((base / "evidence.json").read_bytes())["original"],
        "unrelated day",
    )
    return [
        sha(Path(__file__).read_bytes()),
        sha((base / "evidence.json").read_bytes()),
        sha(Path(watch_carry.__file__).read_bytes()),
        list(STEPS),
    ]


def paired(guide, base):
    with (
        lzma.open(base / scored.TAPE) as active,
        lzma.open(day.SOURCE / play.archived.TAPE) as native,
    ):
        for j, game, rows in run.cases(guide):
            seed, controls, _, audit = json.loads(next(native))
            tag, costs = json.loads(next(active))
            require(tag == seed == game[0], "different seed")
            changes = {(arm, i, g): v for arm, i, g, v in audit if arm == "respond"}
            offers = []
            for (item, credit, status), (key, hsh, after) in zip(
                run.requests(rows), costs, strict=True
            ):
                require(
                    item == key and hsh == digest(credit) and after[0] == status,
                    "changed road",
                )
                i, h, g, _actor, style, _late = item
                if style != "cross":
                    continue
                # Eligibility depends only on a real, uncontested touch on
                # the approach. No condition on the outcome of the fort.
                n, grid, old = controls[2 * i + sorted(play.MODES).index(g)]
                require(n == h and grid == g, "unmatched hand")
                first, stage = play.archived.apply_guard(
                    Counter(), old, changes, ("respond", i, g)
                )
                offers.append(
                    (
                        item,
                        credit,
                        [first[:11], stage[:2] if stage else None],
                        after[:2],
                    )
                )
            yield j, game, offers
        require(not native.read(1) and not active.read(1), "surplus pair")


def inventory(team):
    return [[p.i, int(p.active), watch_carry.ledger(p)] for p in team]


def test_round(args, item, activity, base, repeat, enabled):
    _, _, _, holder, style, late = item
    attach = SITE.attach
    ordinary = SITE.address
    seen = {}
    at = []

    def arrive(g, game, departure, *a, **kw):
        attach(g, game, departure, *a, **kw)
        entry = [
            game.tick,
            inventory(game.team),
            [p.hp for p in game.men],
            g.committed.elapsed,
            inventory(g.party[:4]),
            sorted(g.patrol.values()),
            g.keeper,
            list(g.goods.bottles),
        ]
        at.append(entry)

    def address(g, event):
        name = ordinary(g, event)
        require(name.startswith("fort/"), "affected earlier roll")
        return name if not repeat else f"{name}/station-repeat/{repeat}"

    draw = Dice.d

    def face(die, name, n=20):
        v = draw(die, name, n)
        # Damage calls d once per die with the repr of (name, index).
        if name.startswith(("fort/", "('fort/")):
            require(seen.setdefault((name, n), v) == v, "switched event values")
        return v

    with (
        patch.object(SITE, "attach", arrive),
        patch.object(SITE, "address", address),
        patch.object(Dice, "d", face),
    ):
        result = (
            run.reach(args, holder, style, late, activity, base[0])
            if enabled
            else play.trial(args, "prior")
        )
    require(
        encode(result[0]) == encode(base[0])
        and (repeat or encode(result[:2]) == encode(base)),
        "changed control",
    )
    stats = day.assess(*result[:2], args[1])
    if result[1] is not None:
        day.contact(result, stats, "respond")
    require(at and stats["arrived"] and all(x == at[0] for x in at), "changed arrival")
    return result, at[0], seen


def one(args, item, activity, base, after):
    trials = []
    for n, value in enumerate((base, after)):
        yes = day.assess(*value, args[1])["arrived"]
        if not yes:
            trials.append(([], None, []))
            continue
        results = []
        marker = None
        rolls = []
        for rep in range(STEPS[-1]):
            output, entry, raw = test_round(args, item, activity, value, rep, bool(n))
            if marker is None:
                marker = entry
            require(marker == entry and raw, "changed approach")
            results.append(output)
            rolls.append(raw)
        trials.append((results, marker, rolls))
    words = []
    for a, b in zip(trials[0][2], trials[1][2]):
        match = sorted(a.keys() & b.keys())
        require(all(a[k] == b[k] for k in match), "unrelated paired dice")
        words.append([len(a), len(b), len(match), digest([[k, a[k]] for k in match])])
    return [item, trials[0][:2], trials[1][:2], words]


def worker(src, guide, base, out, n, i):
    data = play.play.led
    setup, _, cfg = data.prepare(src)
    deck = data.bundles(setup)
    jobs, opt, panels, cost = cfg
    for j, game, entries in paired(guide, base):
        if j % n != i:
            continue
        seed = game[0]
        file = out / f"{seed}.json"
        if file.exists():
            tag, rows = json.loads(file.read_bytes())
            require(
                tag == seed and [t[0] for t in rows] == [t[0] for t in entries],
                "incomplete restart",
            )
            continue
        team, slot = play.play.base.groups.crew(game, opt)
        poses = list(data.assigned(game, deck))
        rows = []
        for item, activity, before, after in entries:
            ix, h, mode, who, _, _ = item
            key, hand, plan = poses[ix]
            team[slot] = jobs[key][h][0]
            require(
                hand == h and run.early.selected(team, slot) == who, "different actor"
            )
            args = (
                tuple(team),
                slot,
                seed,
                mode,
                key,
                cost,
                panels[mode],
                plan,
                "respond",
            )
            try:
                rows.append(one(args, item, activity, before, after))
            except Exception as e:
                raise ValueError((seed, item, str(e))) from e
        temp = file.with_suffix(".partial")
        temp.write_bytes(encode([seed, rows]))
        temp.replace(file)


def dispatch(src, guide, base, out, n):
    require(
        1 <= n <= 16 and not out.resolve().is_relative_to(ROOT.resolve()),
        "external storage",
    )
    out.mkdir(exist_ok=True)
    marker = out / "inputs.txt"
    token = encode(pins(guide, base))
    if not marker.exists():
        require(not list(out.glob("*.json")), "no input stamp")
        marker.write_bytes(token)
    require(marker.read_bytes() == token, "new source")
    jobs = [
        Job(
            str(i),
            [
                sys.executable,
                "-B",
                __file__,
                str(src),
                str(guide),
                str(base),
                str(out),
                str(n),
                str(i),
            ],
            timeout=4000,
        )
        for i in range(n)
    ]
    errors = []
    for x in run_jobs(jobs, n):
        if x.exitcode or x.timed_out or x.error:
            errors.append([x.key, x.stderr.decode()[-1300:]])
            if len(errors) == 1:
                print(errors[0], flush=True)
    require(not errors, str(errors[:2]))
    require(len(list(out.glob("*.json"))) == 572, "lost history")


if __name__ == "__main__":
    src, guide, base, out = map(Path, sys.argv[1:5])
    n = int(sys.argv[5])
    if len(sys.argv) == 6:
        dispatch(src, guide, base, out, n)
    else:
        worker(src, guide, base, out, n, int(sys.argv[6]))
