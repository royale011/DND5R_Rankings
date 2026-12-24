"""Condition on patrol arrival. Rebuild the two rulers, including unresolved links."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from pathlib import Path

from . import conduit_volley as volley
from . import grid_audit, grid_policy, rejoin, vault_checks, vault_odds, vault_west
from . import vault_report as parent
from . import vault_results as stats
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/conduit-20261225"
TAPE = "patrol.jsonl.xz"
CODE = "a1b883ff4893bf3fe35fec1729ee289f046b3787b249ad631b3d1b59d1863b53"
DRIVER = digest(volley.driver())


@lru_cache(None)
def chance(hp, separate):
    """Chance of defeating one Dread Warrior with just this volley. No change of target."""
    require(
        type(hp) is int and type(separate) is bool and 1 <= hp <= 37, "invalid target"
    )
    total = F()
    for roll in product(range(2, 6), repeat=4):
        remaining = hp
        alive = F(1)
        for damage in roll if separate else (sum(roll),):
            if damage >= remaining:
                alive *= vault_odds.withstand(damage)
            remaining = max(1, remaining - damage)
        total += 1 - alive
    return total / 256


def before_control(v, q):
    # Opportunity screen only. Do not count Dispel Magic as cast, or infer
    # it would leave all later actions intact if it replaced Fire Bolt.
    survivors = {h["id"] for h in q["picket"]["people"] if h["type"] == "Dread Warrior"}
    for hit in v["hitsWest"]:
        if hit["at"] < 14430 and hit["after"]["dead"]:
            survivors.discard(hit["id"])
    shots = [s for s in v["turns"] if s[:2] == [14430, "wizard"] and s[3] == "main"]
    require(len(shots) <= 1, "extra action")
    focused = bool(
        shots and shots[0][2] == "cast-fire-bolt" and shots[0][4] in survivors
    )
    branch = next(x for x in v["branch"] if x["stage"] == "west")
    before = branch["actors"][0][2][4] - sum(
        t >= branch["at"]
        and t < 14430
        and actor == "wizard"
        and route == "slot"
        and rank == 5
        for t, actor, op, rank, route, target in v["spells"]
    )
    return {
        "mode": q["lane"],
        "retry": q["retry"],
        "active": len(survivors),
        "fifth": before,
        "aimed": int(focused),
        "screen": int(len(survivors) == 1 and focused and before > 0),
        "observedFull": int(stats.early(v)),
        "observedLink": int(v["stop"] == "var"),
    }


def source_records(inputs):
    meta = json.loads((parent.PUBLIC / "evidence.json").read_bytes())
    require(
        meta["tape"] == sha((parent.PUBLIC / parent.TAPE).read_bytes()),
        "altered vault tape",
    )
    wants = {}
    for tag in ("shields", "advance", "repeats", "confirm"):
        mod, code = parent.PROGRAMS[tag]
        for q in mod.cases(inputs):
            if (
                stats.mode(q)[:2] != (9, 12)
                or q["arm"] != "banish-local"
                or q["shield"] != "hidden"
            ):
                continue
            if tag == "advance" and not q["offset"]:
                continue
            if tag in ("repeats", "confirm") and (
                not q["retry"] or q["chosen"] != "rested"
            ):
                continue
            wants[tag, digest(q)] = (q, code, digest(mod.driver()))
    starts, matches, earlier = {}, {}, []
    with lzma.open(parent.PUBLIC / parent.TAPE) as stream:
        for raw in stream:
            if not raw.startswith(
                (b'["shields",', b'["advance",', b'["repeats",', b'["confirm",')
            ):
                continue
            tag, key, v = json.loads(raw)
            if (tag, key) not in wants:
                continue
            q, code, control = wants.pop((tag, key))
            require(v["code"] == code and v["driver"] == control, "wrong reference")
            if tag == "shields":
                starts[q["lane"]] = v
            elif tag == "advance":
                matches[q["lane"], q["retry"]] = v
            else:
                earlier.append(before_control(v, q))
    require(
        not wants and len(starts) == 2 and len(matches) == 34, "incomplete references"
    )
    require(len(earlier) == 128, "missing preemptive comparison")
    return starts, matches, earlier


def paid(v):
    """Check the actual opportunity, damage, Undead Fortitude, and end-of-day balance."""
    arm = v["q"]["finish"]
    w = next(x for x in v["branch"] if x["stage"] == "west")
    opening = w["actors"][0]
    ending = v["actors"][0]
    budget = Counter(
        r
        for t, i, op, r, via, target in v["spells"]
        if t >= w["at"] and i == "wizard" and via == "slot"
    )
    require(
        opening[0] == ending[0] == "wizard"
        and all(
            a - budget[i] == b >= 0
            for i, (a, b) in enumerate(zip(opening[2], ending[2], strict=True), 1)
        ),
        "unpaid reserve",
    )
    paid_casts = [
        (t, target)
        for t, i, op, r, route, target in v["spells"]
        if t >= 14418
        and op == "cast-magic-missile"
        and i == "wizard"
        and r == 2
        and route == "slot"
        and target.startswith("west-")
    ]
    require(
        paid_casts == [(x["at"], x["target"]) for x in v["volley"]], "missing volley"
    )
    for x in v["volley"]:
        t, target, rolls = x["at"], x["target"], x["rolls"]
        require(
            t in (14424, 14430)
            and arm in ("combined", "separate")
            and x["finish"] == arm
            and x["actor"] == "wizard"
            and x["rank"] == 2
            and x["seen"] == [target]
            and x["bloody"]
            and 0 < x["atRange"] <= 120
            and len(rolls) == 4
            and all(type(i) is int and 2 <= i <= 5 for i in rolls),
            "invalid volley",
        )
        require(
            [t, "wizard", "cast-magic-missile", "main", target, 2] in v["turns"],
            "missing action",
        )
        # The wizard is the first party member to act after the enemies in this replay.
        live = {"west-" + str(n): 37 for n in range(1, 5)}
        for h in v["hitsWest"]:
            if h["at"] < t and h["id"] in live:
                live[h["id"]] = h["after"]["hp"]
        require(
            [g for g, hp in live.items() if hp] == [target] and live[target] * 2 <= 37,
            "not the last bloodied warrior",
        )
        amount = rolls if arm == "separate" else [sum(rolls)]
        hits = [h for h in v["hitsWest"] if h["at"] == t and h["by"] == "wizard"]
        hp = live[target]
        for i, part in enumerate(amount, 1):
            require(len(hits) >= i, "missing dart")
            h = hits[i - 1]
            require(
                h["id"] == target
                and h["amount"] == part
                and h["type"] == "force"
                and h["before"]["hp"] == hp
                and h["sourceRef"].endswith("#/spell/220"),
                "damage moved",
            )
            hp = 1 if h.get("stand") else max(0, hp - part)
            require(
                (arm != "separate" or h.get("beam") == i) and h["after"]["hp"] == hp,
                "wrong result",
            )
            if not hp:
                break
        require(len(hits) == i, "reused dart")


def geometry(mode, key, v):
    vault_west.geometry(mode, key, v)
    for event in v["volley"]:
        target = event["target"]
        step = next(
            (
                x
                for x in v["approachMoves"]
                if x["actor"] == target and x["at"] <= event["at"]
            ),
            None,
        )
        dest = step["to"] if step else [-30, 0, 0]
        grid_policy.consistent(
            grid_audit.span(grid_audit.diff([0, 0, 0], dest), mode) == event["atRange"],
            "wrong missile range",
        )


def unchanged(v, ref):
    # The two policies must remain identical until the first actual action change.
    require(v["branch"][:2] == ref["branch"][:2], "unmatched start")
    if not v["volley"]:
        parent.compare_visit(v, ref)
        return
    i = v["volley"][0]["at"]
    for field in ("turns", "spells", "salvos"):
        require(
            [x for x in v[field] if x[0] < i] == [x for x in ref[field] if x[0] < i],
            "early change",
        )
    require(
        [x for x in v["hitsWest"] if x["at"] < i]
        == [x for x in ref["hitsWest"] if x["at"] < i],
        "early damage",
    )


def metadata():
    warrior, remote = [
        read("bestiary/bestiary-tftyp.json", f"/monster/{i}") for i in (13, 113)
    ]
    require(
        warrior["hp"]["average"] == 37
        and warrior["name"] == "Dread Warrior"
        and warrior["con"] == 16
        and "con" not in warrior["save"]
        and remote["name"] == "Tarul Var"
        and remote["save"]["con"] == "+8"
        and any(t["name"] == "Legendary Resistance (3/Day)" for t in remote["trait"]),
        "changed caster",
    )
    return {
        "schema": "conduit-1",
        "rankEligible": False,
        "scoresWritten": False,
        "package": CODE,
        "driver": DRIVER,
        "parent": sha((parent.PUBLIC / "evidence.json").read_bytes()),
        "sources": {
            p.name: sha(p.read_bytes()) for p in (Path(__file__), Path(volley.__file__))
        },
        "rules": [
            digest(x)
            for x in (
                warrior,
                remote,
                read("spells/spells-xphb.json", "/spell/220"),
                read("spells/spells-xphb.json", "/spell/79"),
            )
        ],
    }


def windows():
    """Other already-run policies with the same contact. Don't infer a cast from a warning."""
    root = parent.PUBLIC
    signed = {
        fname: key
        for fname, _, key in json.loads((root / "evidence.json").read_bytes())["tables"]
    }
    for name in ("links.csv", "alarm.csv.gz"):
        require(
            sha((root / name).read_bytes()) == signed[name],
            "altered connection evidence",
        )
    by_actor = defaultdict(dict)
    for record in data(root / "links.csv"):
        if record["chosen"].startswith("close-"):
            continue
        key = record["mode"], record["chosen"], record["retry"]
        require(record["actor"] in ("wizard", "warlock"), "unknown ready actor")
        require(
            record["actor"] not in by_actor[key]
            and record["at"] == "14436"
            and record["rank"] == "5"
            and record["dc"] == "17"
            and record["warrior"] == "13/20"
            and record["var"] == "2/5",
            "unverified reaction",
        )
        by_actor[key][record["actor"]] = int(record["visible"])
    counts = defaultdict(Counter)
    for row in data(root / "alarm.csv.gz"):
        if row["group"] not in ("repeats", "confirm") or row["retry"] == "0":
            continue
        mode, plan, i = row["mode"], row["chosen"], row["retry"]
        actors = by_actor.pop((mode, plan, i), {})
        sources = int(row["linked"])
        require(
            all(0 < count <= sources for count in actors.values())
            and (sources > 0) == (row["now"] == "var"),
            "absent conduit",
        )
        counts[mode, plan].update(
            runs=1,
            linked=int(sources > 0),
            multiple=int(sources > 1),
            wizard=int("wizard" in actors),
            warlock=int("warlock" in actors),
            both=int(len(actors) == 2),
            unopposed=int(bool(sources) and not actors),
        )
    require(not by_actor and len(counts) == 12, "missed reaction")
    return [dict(mode=k[0], plan=k[1], **v) for k, v in sorted(counts.items())]


def calculate(load):
    meta = metadata()
    inputs = rejoin.frozen()
    starts, matching, earlier = source_records(inputs)
    paired = {m: {} for m in grid_policy.MODES}
    totals = defaultdict(Counter)
    raw = []
    for q in volley.cases(inputs):
        mode, i, arm = q["lane"], q["retry"], q["finish"]
        v = load(digest(q), q)
        require(
            v["q"] == q and v["code"] == CODE and v["driver"] == DRIVER,
            "changed runtime",
        )
        group = paired[mode]
        require((i, arm) not in group, "duplicate case")
        group[i, arm] = v
        ref = group[i, "cantrip"]
        if arm == "cantrip" and i <= 16:
            parent.compare_visit(v, matching[mode, i])
        vault_checks.common(v)
        vault_checks.shield(v)
        vault_west.west(v, starts[mode])
        vault_west.advance(v, ref)
        paid(v)
        unchanged(v, ref)
        if arm == "separate":
            other = group[i, "combined"]["volley"]
            require(
                [{k: y for k, y in e.items() if k != "finish"} for e in other[:1]]
                == [
                    {k: y for k, y in e.items() if k != "finish"}
                    for e in v["volley"][:1]
                ],
                "different first volley",
            )
        temporal = "original" if not i else "initial" if i <= 16 else "additional"
        useful = stats.alert_row("conduit", v)
        available = stats.witness(v)
        numbers = {
            "runs": 1,
            "paid": len(v["volley"]),
            "full": useful["full"],
            "linked": int(bool(useful["linked"])),
            "deaths": useful["dead"],
            "eligible": int(bool(available)),
            "improved": int(stats.early(v) and not stats.early(ref)),
            "lost": int(not stats.early(v) and stats.early(ref)),
        }
        totals[mode, temporal, arm].update(numbers)
        raw.append(
            dict(
                mode=mode,
                batch=temporal,
                retry=i,
                choice=arm,
                **numbers,
                seconds=v["at"],
                second=useful["second"],
                enemies=useful["linked"],
                candidates=" ".join(x["actor"] for x in available),
                missiles=" ".join(
                    f"{e['at']}/{e['target']}/" + ",".join(map(str, e["rolls"]))
                    for e in v["volley"]
                ),
                opening=digest(v["branch"][:2]),
            )
        )
    require(len(raw) == 390 and len(totals) == 18, "missing trial")
    meta["rulers"] = grid_policy.choose(paired, geometry)
    return meta, {
        "outcomes": raw,
        "windows": windows(),
        "prior": earlier,
        "summary": [
            dict(mode=m, batch=b, choice=f, **counts)
            for (m, b, f), counts in sorted(totals.items())
        ],
        "chance": [
            {
                "hp": hp,
                "combined": str(chance(hp, False)),
                "separate": str(chance(hp, True)),
            }
            for hp in range(1, 19)
        ],
    }


def publish(root, folder):
    require(
        not folder.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, folder)),
        "fresh folder outside repo",
    )
    verify_bundle(root / "vault" / CODE, CODE)
    verify_bundle(root / "vault" / parent.NATIVE, parent.NATIVE)
    require((root / "conduit.mjs").read_text() == volley.driver(), "changed driver")
    folder.mkdir(parents=True)
    with lzma.open(folder / TAPE, "wb", preset=3) as stream:

        def load(key, q):
            run = json.loads((root / "conduit" / (key + ".json")).read_bytes())
            record = encode([key, {k: v for k, v in run.items() if k != "q"}])
            require(
                len(record) < 524288
                and b"/home/" not in record
                and b"/tmp/" not in record,
                "private path",
            )
            stream.write(record + b"\n")
            return run

        meta, tables = calculate(load)
    meta["tape"] = sha((folder / TAPE).read_bytes())
    meta["tables"] = [save(folder, k, rows) for k, rows in tables.items()]
    (folder / "evidence.json").write_bytes(encode(meta) + b"\n")
    return meta["rulers"]


def verify(folder=PUBLIC):
    require(
        {x.name for x in folder.iterdir()}
        == {
            TAPE,
            "evidence.json",
            "summary.csv",
            "windows.csv",
            "prior.csv",
            "outcomes.csv",
            "chance.csv",
        },
        "unexpected evidence set",
    )
    meta = json.loads((folder / "evidence.json").read_bytes())
    files = meta.pop("tables")
    require(meta.pop("tape") == sha((folder / TAPE).read_bytes()), "changed tape")
    with lzma.open(folder / TAPE) as stream:

        def load(key, q):
            hit, row = json.loads(next(stream))
            require(hit == key and "q" not in row, "changed order")
            return row | {"q": q}

        rebuilt, tables = calculate(load)
        require(meta == rebuilt and next(stream, None) is None, "stale result")
    for (label, rows), (name, n, h) in zip(tables.items(), files, strict=True):
        require(
            name == label + ".csv"
            and len(rows) == n
            and sha((folder / name).read_bytes()) == h
            and data(folder / name)
            == [{k: str(v) for k, v in r.items()} for r in rows],
            "changed " + label,
        )
    return meta["rulers"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    require(len(args) <= 2, "expected [folder] or [root new-folder]")
    print(publish(*args) if len(args) == 2 else verify(*args))
