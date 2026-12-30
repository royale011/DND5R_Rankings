"""Close the observation gap on the same physical clocks. Never select only an improved seat."""

import argparse
import json
from pathlib import Path

from . import attempt_trials as first
from . import draw_cove_report as draws
from . import stone_days as driver
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

PREVIOUS = "3c90d4b1eebc649bcfa798cee510e16a25af278015da0bf5453790fb7203c7b0"


def sources():
    rules = {}
    for language in ("src", "cn"):
        data = ROOT / ("5etools-" + language) / "data"
        rules[language] = [
            digest(json.loads((data / (path + ".json")).read_bytes())[section][number])
            for path, section, number in (
                ("bestiary/bestiary-xmm", "monster", 114),
                ("conditionsdiseases", "condition", 7),
                ("trapshazards", "hazard", 67),
                ("variantrules", "variantrule", 212),
            )
        ]
    require(
        rules == json.loads((HERE / "attempt_rules.json").read_bytes()),
        "different ongoing condition",
    )
    return rules


def identifier(row):
    r = row["relief"]
    return row["label"], row["seed"], row["battle"]["strategy"], r["plan"], r["delay"]


def air(fight):
    # An attached but uncovered traveller can still breathe. Several
    # simultaneous coverings still produce just one increment per turn.
    attached = {}
    levels = {}
    dead = set()
    if fight:
        for n, owner, kind, *args in fight["tape"]:
            if kind == "attach":
                enemy, target, cover = args
                attached[enemy] = (target, cover)
            if kind == "detach" and args[-1]:
                attached.pop(args[1], None)
            if kind == "down":
                attached.pop(args[0], None)
            covered = {t for t, flag in attached.values() if flag}
            levels = {k: v for k, v in levels.items() if k in covered}
            if kind == "air":
                victim, value = args
                require(
                    victim == owner
                    and victim in covered
                    and value == 1 + levels.get(victim, 0) <= 6,
                    "wrong exhaustion step",
                )
                levels[victim] = value
                if value == 6:
                    dead.add(victim)
        live = {r[0] for r in fight["final"] if not r[3] and not r[4]}
        ended = {r[0] for r in fight["final"] if r[3]}
        require(dead <= ended, "exhaustion death missing")
        return {t for t, flag in attached.values() if flag and t in live}, dead
    return set(), set()


def cause(row):
    end = (row["battle"]["ending"] or {}).get("reason")
    pending, dead = air(row["battle"]["combat"])
    if end == "round limit":
        return "round-limit"
    if pending:
        return "ongoing"
    if any(p[2] and p[3] for p in row["stopEvidence"]["people"]):
        require(
            all(p[0] in dead for p in row["stopEvidence"]["people"] if p[2] and p[3]),
            "contradictory signs",
        )
        return "stale-stability"
    return None


def original(work, pilot=False):
    plan = json.loads((work / "plan.json").read_bytes())
    current = first.label(pilot)
    # The earlier cove report was reverified after adding chronological
    # assistance. Its calculation, candidates and dice remained identical.
    require(
        plan["previous"] in (PREVIOUS, current["previous"])
        and {**plan, "previous": current["previous"]} == current,
        "different initial trial",
    )
    signature, builds = json.loads((work / "sealed.json").read_bytes())
    require(digest(plan) == signature, "unsealed group")
    groups = {}
    for (mode, ref, jobs), (m, c, uid, prev, native, proofs) in zip(
        first.groups(pilot), builds, strict=True
    ):
        base = first.parent.trials.edition.get(
            first.parent.trials.REF if ref else first.parent.trials.WIZARD, mode
        )
        require(
            (m, c) == (mode, ref)
            and prev == draws.programs(base, ref, True)
            and native == base["native"],
            "bad base",
        )
        for v in (uid, prev, native):
            verify_bundle(work / v, v)
        rows = []
        for start, record in zip(range(0, len(jobs), 64), proofs, strict=True):
            choices, pin, values = json.loads(
                (work / f"{uid}-{start}.json").read_bytes()
            )
            require(
                choices == digest(jobs[start : start + 64])
                and pin == record == digest(values),
                "incorrect execution receipts",
            )
            rows.extend(values)
        require(len(rows) == len(jobs), "incomplete opening list")
        groups[mode, ref] = (uid, native, jobs, rows)
    return groups


def corrected(body):
    install(
        body,
        "contest_rounds.mjs",
        [("u.actor.dead = true;", "u.actor.dead = true; u.actor.stable = false;")],
    )
    install(
        body,
        "contest_day.mjs",
        [
            ("const budget = 12;", "const budget = 30;"),
            (
                "b.present().every(t=>t.actor.dead||t.actor.stable)",
                "b.present().every(t=>t.actor.dead||(t.actor.stable&&b.breathing(t)))",
            ),
        ],
    )
    install(
        body,
        "contest_observer.mjs",
        [("    stopEvidence:{", "    stopEvidence:{extended:true,")],
    )


def child(work, dest, uid, native):
    clone(work, dest, native)
    body = first.parent.reach_edition.load(work / uid)
    corrected(body)
    return seal(dest, body)


def selected(groups):
    return {
        identifier(row)
        for _, _, _, rows in groups.values()
        for row in rows
        if cause(row)
    }


def label():
    return {
        "rules": sources(),
        "first": first.label(False),
        "code": sha((HERE / "attempt_follow.py").read_bytes()),
        "rankEligible": False,
    }


def run(work, dest, workers):
    require(
        not dest.is_relative_to(ROOT)
        and not dest.is_relative_to(work)
        and not (dest / "sealed.json").exists(),
        "isolated destination required",
    )
    groups = original(work)
    wanted = selected(groups)
    specs = []
    print("paired extensions", len(wanted), flush=True)
    dest.mkdir(parents=True, exist_ok=True)
    for (mode, control), (uid, native, jobs, rows) in groups.items():
        program = child(work, dest, uid, native)
        batch = [q for q, r in zip(jobs, rows, strict=True) if identifier(r) in wanted]
        require(len(batch) == len(wanted), "unpaired extension")
        pins = []
        for i in range(0, len(batch), 64):
            requests = batch[i : i + 64]
            part = dest / f"{program.name}-{i}.json"
            if not part.exists():
                result = driver.jobs(
                    [*driver.NODE, str(program / "contest_observer.mjs")],
                    requests,
                    workers,
                    2 if control else 1,
                )
                write(part, encode([digest(requests), digest(result), result]))
            k, cert, answers = json.loads(part.read_bytes())
            require(
                k == digest(requests)
                and cert == digest(answers)
                and len(answers) == len(requests),
                "different extension",
            )
            pins.append(cert)
        verify_bundle(program, program.name)
        specs.append([mode, control, uid, program.name, pins])
        print(mode, control, len(batch), flush=True)
    write(dest / "sealed.json", encode([digest(label()), specs]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work.resolve(), a.out.resolve(), a.workers)
