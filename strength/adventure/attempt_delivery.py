"""Play out confirmed victories with the available travellers, including the paired control."""

import argparse
from pathlib import Path

from . import attempt_follow as follow
from . import attempt_trials as first
from . import stone_days as driver
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle


def won(row):
    combat = row["battle"]["combat"]
    return bool(combat and combat["victory"])


def adapt(files):
    # The original scout keeps the first gem and can renew consent with a new caster.
    # The second caster may come back alone when their partner has died.
    # Nothing in this controller reads the grade, dawn time, or future rolls.
    install(
        files,
        "contest_day.mjs",
        [
            ("let replacement = null;", "let replacement = null, partial = false;"),
            (
                "} else return failed('victory, unconfirmed casualty recovery');",
                """} else if (strategy==='clear' && (able(pilot)||(extra && able(extra))) && able(scout) &&
                  party.every(p=>here(p.id)&&(able(p.id)||member(p.id).actor.dead)) &&
                  party.some(p=>member(p.id).actor.dead)) {
            if(!able(pilot)){
              const ok=s.view(scout).attempts.find(d=>d.adapterId==='offer-passage'&&d.to===extra);
              if(!ok || clock()+6>=h.nightAt)return failed('no renewed passage');
              s.execute(scout,ok);
            }
            partial=true;
          } else return failed('victory, unconfirmed casualty recovery');""",
            ),
            (
                "party.some((x) => !able(x.id) && !(replacement && x.id === scout))",
                "party.some((x) => !able(x.id) && !(partial && member(x.id).actor.dead) && !(replacement && x.id === scout))",
            ),
            (
                "return id === pilot ? (replacement ? null : scout) : escort;",
                "return partial && !able(pilot) ? scout : id === pilot ? (replacement ? null : scout) : (partial && member(escort).actor.dead ? null : escort);",
            ),
            (
                "if (!here(id)) continue;",
                "if (!here(id) || (partial && !able(id))) continue;",
            ),
            (
                "return ids.filter((id) => !(replacement && id === scout));",
                """if (partial) return ids.filter(id=>able(id)&&!here(id));
    return ids.filter((id) => !(replacement && id === scout));""",
            ),
            (
                "if (travellers(party.map((p) => p.id)).some((id) => at(id) !== 'cove'))",
                """if (partial && (at(scout)!=='cove'||at(able(pilot)?pilot:extra)!=='cove'))return failed('return incomplete');
    if (travellers(party.map((p) => p.id)).some((id) => at(id) !== 'cove'))""",
            ),
            (
                "checkpoints:()=>structuredClone({boundaries,examined:aid.examined})",
                "checkpoints:()=>structuredClone({boundaries,examined:aid.examined,partial})",
            ),
        ],
    )
    install(
        files,
        "reach_scene.mjs",
        [
            (
                "assert.ok(id === alert.actor);",
                """if (id !== alert.actor) {
          assert.ok(engaged && h.member(alert.actor).actor.dead && standing(id));
          alert.departedBy=id;
        }""",
            )
        ],
    )
    install(
        files,
        "storm_cove_policy.mjs",
        [("if(!pending()||!live.every", "if(!live.length||!pending()||!live.every")],
    )
    install(
        files,
        "contest_observer.mjs",
        [
            (
                "...game.league.checkpoints(),at:game.session.now,",
                """...game.league.checkpoints(),at:game.session.now,
      offers:actions('offer-passage').map(e=>[e.at,e.actorId,e.declaration.to,e.actionId]),
      returners:game.league.travellers(game.party.actors.map(m=>m.id)),""",
            )
        ],
    )


def label():
    return {
        "parent": follow.label(),
        "code": sha((HERE / "attempt_delivery.py").read_bytes()),
        "rankEligible": False,
    }


def run(work, dest, workers):
    require(
        not dest.is_relative_to(ROOT)
        and not dest.is_relative_to(work)
        and not (dest / "sealed.json").exists(),
        "separate work folder required",
    )
    original = follow.original(work)
    # A victory for either party triggers the same test for all four
    # conditions. A victory detected after the first window must be added
    # too before the published table can pass its independent audit.
    keys = {
        follow.identifier(r)
        for _, _, _, rows in original.values()
        for r in rows
        if won(r)
    }
    specs = []
    dest.mkdir(parents=True, exist_ok=True)
    print("victory controls", len(keys), flush=True)
    for (mode, control), (uid, native, jobs, rows) in original.items():
        clone(work, dest, native)
        body = first.parent.reach_edition.load(work / uid)
        follow.corrected(body)
        adapt(body)
        variant = seal(dest, body)
        batch = [
            q for q, r in zip(jobs, rows, strict=True) if follow.identifier(r) in keys
        ]
        require(len(batch) == len(keys), "incomplete extension")
        result = driver.jobs(
            [*driver.NODE, str(variant / "contest_observer.mjs")], batch, workers, 1
        )
        write(dest / (variant.name + ".json"), encode(result))
        verify_bundle(variant, variant.name)
        specs.append([mode, control, uid, variant.name, digest(batch), digest(result)])
        print(
            mode,
            control,
            [(r["seed"], r["vane"], r["gap"]) for r in result],
            flush=True,
        )
    write(dest / "sealed.json", encode([digest(label()), specs]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("work", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.work.resolve(), a.dest.resolve(), a.workers)
