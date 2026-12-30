"""Enable the native funded-menu cache only in a disposable child catalogue."""

from __future__ import annotations
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
from time import perf_counter_ns as now
import sqlite3, sys
from strength.adventure.validation import digest, encode
from strength.adventure.chain_catalog import require
from strength.damage.store import digest as measure
from strength.damage import sampler, actions
from totals import db, load, rolls, fingerprint, collect, readout
from dpr_report import RUNS, rows
from stage_opening import SUB
import meter


def menu_table(root, who):
    # The existing reader can replace a source hash by a verified common
    # policy handle. Check the actual payloads and the identity link, not the
    # spelling of the lookup path.
    view = {}
    with db(root / "damage-actions.sqlite3") as c:
        for profile, lane, weight, choice, derived, features, m, rules in c.execute(
            """
              SELECT a.profile,u.lane,u.weight,a.choice,a.derived,a.resources,u.menu,u.source_hash
              FROM menu_use u JOIN actor_card a ON u.card=a.key WHERE a.identity=?""",
            (who,),
        ):
            [row] = c.execute(
                "SELECT physics,measurement_key,body FROM evaluation WHERE menu=? AND rules=?",
                (m, rules),
            )
            physics, witness, body = row
            require(
                measure((m, rules, physics, actions.unpack(body))) == witness,
                "invalid predecessor measurement",
            )
            pairs = list(
                c.execute(
                    "SELECT ordinal,candidate,role FROM menu_candidate WHERE menu=? ORDER BY ordinal",
                    (m,),
                )
            )
            q = c.execute(
                "SELECT kind,scope,payload FROM conditional_receipt WHERE menu=? ORDER BY kind,scope",
                (m,),
            ).fetchall()
            require(
                {
                    "actual scope tags",
                    "actual scope weights",
                    "confirmed joint offers",
                    "post-pricing state selections",
                }
                <= {r[0] for r in q},
                "incomplete receipt",
            )
            require(
                c.execute(
                    "SELECT 1 FROM geometry_use WHERE identity=? AND profile=? AND lane=? AND menu=? AND realization=?",
                    (who, profile, lane, m, witness),
                ).fetchone(),
                "wrong funding link",
            )
            require((profile, lane) not in view, "different scenario")
            view[profile, lane] = [
                m,
                witness,
                weight,
                *[digest(actions.unpack(v)) for v in (choice, derived, features)],
                digest(pairs),
                digest([[k, s, digest(actions.unpack(blob))] for k, s, blob in q]),
            ]
    require(view and len({k[1] for k in view}) == 6, "missing lane")
    return view


def run(root, label, parent, who):
    initial = meter.evidence
    out = root / label
    counts = {}
    used = []
    constructor = sampler.Sampler.__init__

    def prime(self, *args, **kw):
        constructor(self, *args, **kw)
        used.append(self)

    def include(path, shared, candidate):
        t = now()
        sign = initial(path, shared, candidate)
        base = candidate.split("/")[0]
        old = menu_table(path, base)
        counts["sourceNS"] = now() - t
        stamp = now()
        with (
            db(path / "damage-actions.sqlite3") as source,
            closing(sqlite3.connect(out / "damage-actions.sqlite3")) as dest,
        ):
            require(
                source.execute("pragma quick_check").fetchone() == ("ok",),
                "invalid graph",
            )
            require(
                source.execute("SELECT DISTINCT identity FROM actor_card").fetchall()
                == [(base,)],
                "unexpected seats",
            )
            source.backup(dest)
        counts["prior"] = len(old)
        counts["backupNS"] = now() - stamp
        return sign

    with (
        patch.object(sampler.Sampler, "__init__", prime),
        patch.object(meter, "evidence", include),
    ):
        meter.profile(out, root / "rules", who, root / parent)
    counts.update(
        reused=sum(getattr(v, "reused_joint_menus", 0) for v in used),
        computed=sum(getattr(v, "computed_joint_menus", 0) for v in used),
    )
    require(
        counts["reused"] + counts["computed"]
        == load(out / "timed.json")["verified"]["fixed_cards"],
        "missing choice",
    )
    (out / "menus.json").write_bytes(encode(counts))
    print(who, counts)


def check(root, dest):
    evidence = []
    for label, actor, (cold, warm, base) in zip(
        ("menuF", "menuL", "menuE"), SUB, RUNS, strict=True
    ):
        orig = menu_table(root / cold, actor)
        current = menu_table(root / label, actor)
        require(current == orig, "changed source obligation")
        raw = fingerprint(root / cold)
        actual = collect(root, label)
        require(
            raw[:2] == actual["evidence"][:2]
            and rows(root / label) == rows(root / cold),
            "changed full answers",
        )
        cached = rolls(root / base)
        more = rolls(root / label)
        ref = rolls(root / cold)
        require(
            not cached.keys() & more.keys()
            and all(v == ref[k] for k, v in more.items()),
            "reissued or misdelivered",
        )
        stats = readout(actual)
        signed = load(root / label / "menus.json")
        jobs = rolls(root / warm)
        require(
            more.keys() <= jobs.keys() and len(more) == stats["new"],
            "wrong assigned work",
        )
        entry = dict(
            identity=actor,
            scope=actual["verified"],
            clock=stats,
            catalogue=signed,
            proof=digest([[*k, v] for k, v in sorted(current.items())]),
            catalogueJobSavings=len(jobs) - len(more),
        )
        evidence.append(entry)
        print(actor, stats["wall"], stats["unpaused"], stats["new"], signed)
    (dest / "menus.json").write_bytes(encode(dict(actors=evidence, rankEligible=False)))


if __name__ == "__main__":
    if sys.argv[1] == "check":
        check(*map(Path, sys.argv[2:4]))
    else:
        run(Path(sys.argv[1]), *sys.argv[2:5])
