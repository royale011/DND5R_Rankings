"""An own-turn gesture by a conscious traveller. No permission on behalf of fallen PCs."""

import argparse
import json
from pathlib import Path

from . import backup_signal as alert
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def sources():
    refs = {}
    for lang in ("src", "cn"):
        data = json.loads(
            (ROOT / ("5etools-" + lang) / "data/book/book-xphb.json").read_bytes()
        )["bookData"][0]

        def find(x):
            if type(x) is dict:
                if x.get("id") == "073":
                    yield x
                else:
                    for v in x.values():
                        yield from find(v)
            if type(x) is list:
                for v in x:
                    yield from find(v)

        (text,) = find(data)
        require(
            text.get("page") == 24
            and text.get("ENG_name", text["name"]) == "Communicating",
            "changed communication rule",
        )
        refs[lang] = digest(text)
    return refs


def groups(pilot=False):
    for m, test, base, native, jobs in alert.requests():
        if test:
            yield m, base, native, jobs[:24] if pilot else jobs


def bind(body):
    alert.child.bind(body)
    # Acceptance is a monotone change of state. It does not burn the free
    # object interaction, nor make unlimited gestures a source of actions.
    alert.install(
        body,
        "storm.mjs",
        [
            (
                "const budget=()=>({at:clock(),main:",
                "const budget=()=>({accept:league.relief.report().ledger.some(e=>e.key==='accept'&&e.who===id),at:clock(),main:",
            ),
            (
                "before.object&&!after.object||before.carried&&!after.carried",
                "before.object&&!after.object||before.carried&&!after.carried||d.adapterId==='split-accept'&&!before.accept&&after.accept",
            ),
        ],
    )
    alert.install(
        body,
        "split_return.mjs",
        [
            (
                "      channelFree(o.actorId, 'main') &&\n      meet(o.actorId)",
                "      !!leaseFor(o.actorId) &&\n      meet(o.actorId)",
            ),
            ("? [{ to: mission.id }]", "? [{ to: mission.id, channel: 'free' }]"),
            (
                "log('accept', { who: willing, action: ctx.actionId });",
                """assert.equal(ctx.plan.channel,'free');
      log('accept', { who: willing, action: ctx.actionId,channel:ctx.plan.channel });""",
            ),
        ],
    )
    alert.install(
        body,
        "contest_observer.mjs",
        [
            (
                "    backup:{",
                """    gestures:actions('split-accept').map(e=>[e.actorId,e.at,e.actionId,e.channel,e.before[e.actorId].state.hp,e.after[e.actorId].state.hp]),
    backup:{""",
            )
        ],
    )


def plan(pilot=False):
    return {
        "pilot": pilot,
        "rankEligible": False,
        "rules": sources(),
        "code": sha((HERE / "backup_consent.py").read_bytes()),
        "initial": alert.plan(),
    }


def run(root, path, workers, pilot):
    require(
        not path.is_relative_to(ROOT)
        and not path.is_relative_to(root)
        and not (path / "complete.json").exists(),
        "fresh comparison folder",
    )
    infos = plan(pilot)
    path.mkdir(parents=True, exist_ok=True)
    if not (path / "plan.json").exists():
        write(path / "plan.json", encode(infos))
    require((path / "plan.json").read_bytes() == encode(infos), "changed comparison")
    records = []
    for m, base, native, jobs in groups(pilot):
        verify_bundle(root / base, base)
        alert.clone(root, path, native)
        body = alert.trials.first.parent.reach_edition.load(root / base)
        bind(body)
        prog = alert.seal(path, body)
        pins = []
        for i in range(0, len(jobs), 64):
            part = path / f"{prog.name}-{i}.json"
            batch = jobs[i : i + 64]
            if not part.exists():
                data = alert.trials.first.driver.jobs(
                    [
                        *alert.trials.first.driver.NODE,
                        str(prog / "contest_observer.mjs"),
                    ],
                    batch,
                    workers,
                    1,
                )
                write(part, encode([digest(batch), digest(data), data]))
            q, d, rows = json.loads(part.read_bytes())
            pins.append(d)
            require(
                q == digest(batch) and d == digest(rows) and len(rows) == len(batch),
                "wrong runs",
            )
            print(m, i + len(rows), sum(len(r["gestures"]) for r in rows), flush=True)
        records.append([m, prog.name, pins])
    write(path / "complete.json", encode([digest(infos), records]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("original", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    run(a.original.resolve(), a.dest.resolve(), a.workers, a.pilot)
