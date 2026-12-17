"""Source-locked replays of approach, payment, withdrawal and actual (conditional) regrouping."""

import argparse
import gzip
import json
from collections import Counter
from pathlib import Path

from . import (
    burden_report,
    escape_report,
    grid_policy,
    outpost_deadline,
    outpost_relief,
)
from . import outpost_audit as audit
from . import outpost_entry as gate
from . import outpost_odds as odds
from . import outpost_review as review
from . import outpost_score as scoring
from . import outpost_trials as field
from .decision_trials import table
from .field_profiles import require
from .live_pilot import ROOT, sha, write
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = escape_report.PUBLIC.parent / "outpost-20261217"


def pins():
    read = field.burden_sheets.read
    d = read("adventure/adventure-wdmm.json")["adventureData"][0]["data"]
    entries = d[23]["entries"][3]["entries"]
    f = read("bestiary/bestiary-mm.json")["monster"][142]
    g = read("bestiary/bestiary-wdmm.json")["monster"][79]
    require(
        f["name"] == "Flameskull"
        and f["passive"] == 12
        and f["spellcasting"][0]["spells"]["3"]["slots"] == 1
        and g["name"] == "Scaladar"
        and g["hp"]["average"] == 94
        and g["ac"][0]["ac"] == 19
        and g["dex"] == 10
        and g["str"] == 19
        and g["size"] == ["H"],
        "different defense",
    )
    require(
        [entries[n]["id"] for n in (9, 10, 11, 12, 14)]
        == ["b2b", "b2d", "b31", "b37", "b40"],
        "different dungeon",
    )
    sources = {
        "Flameskull": digest(f),
        "Scaladar": digest(g),
        "rooms": {entries[n]["id"]: digest(entries[n]) for n in (9, 10, 11, 12, 14)},
        "ring": digest(d[25]["entries"][11]),
        "fireball": digest(read("spells/spells-phb.json")["spell"][139]),
        "hide": digest(read("actions.json")["action"][23]),
        "dodge": digest(read("actions.json")["action"][11]),
        "shortbow": digest(read("items-base.json")["baseitem"][177]),
        "spells": {
            str(k): digest(read("spells/spells-xphb.json")["spell"][k])
            for k in (79, 86, 99, 200, 380)
        },
        "approach": escape_report.rules(),
        "knowledge": field.sim.pins(),
        "sight": digest(
            read("book/book-xdmg.json")["bookData"][0]["data"][1]["entries"][8][
                "entries"
            ][5]["entries"][4]
        ),
        "classes": {},
    }
    for role, ids in {
        "rogue": [24, 29, 34, 37, 38],
        "warlock": [21],
        "fighter": [35, 40, 46],
        "paladin": [35],
        "barbarian": [28],
    }.items():
        book = read("class/class-" + role + ".json")["classFeature"]
        for n in ids:
            sources["classes"][role + "/" + str(n)] = digest(book[n])
    return sources


def programs():
    return {
        f.name: sha(f.read_bytes())
        for f in HERE.glob("outpost_*")
        if f.suffix in (".py", ".mjs", ".inc")
    }


def labels():
    yield from (("all", k) for k in field.schedule())
    yield from (("entry", (w, p)) for w in gate.SUBJECTS for p in gate.PLANS)
    yield from (("after", (w,)) for w in gate.SUBJECTS)


def read_meta(root):
    return [
        json.loads((root / n).read_bytes())
        for n in [
            "all/design.json",
            "all/complete.json",
            "entry/complete.json",
            "after/complete.json",
        ]
    ]


def index(spec, record, held, later):
    require(
        spec["rankEligible"] is False
        and record["spec"] == digest(spec)
        and spec["n"] == field.N
        and spec["starts"] == list(field.STARTS)
        and spec["study"] == list(map(list, field.schedule()))
        and not held["rankEligible"]
        and not held["pilot"],
        "wrong panel",
    )
    for h in (spec, held):
        actors = h.get("versions", h.get("actors"))
        require(
            set(actors) == set(field.SEATS)
            and all(len(v) == 64 for v in [*actors.values(), h["driver"]]),
            "wrong team seal",
        )
    require(
        later["rankEligible"] is False
        and len(later["driver"]) == 64
        and all(len(k) == 64 for _, k, _ in later["records"]),
        "bad extension",
    )
    raw = record["records"] + held["rows"] + [[w, h] for w, k, h in later["records"]]
    require(
        [name for name, v in raw] == ["-".join(keys) for tag, keys in labels()],
        "incomplete trial registration",
    )
    return dict(raw)


def requests(tag, key, mode):
    if tag == "after":
        return outpost_deadline.sample(key[0], mode)
    return field.sample(key, mode) if tag == "all" else gate.sample(*key, mode)


def read_lines(f):
    return list(map(json.loads, f.read_bytes().splitlines()))


def supplement(root):
    return [
        json.loads((root / n).read_bytes())
        for n in ["dash/runs.json", "rescue/rescues.json", "walk/escort.json"]
    ]


def run(out=PUBLIC, root=None):
    build = root is not None
    if build:
        require(
            not out.exists()
            and not out.resolve().is_relative_to(ROOT)
            and not root.resolve().is_relative_to(ROOT),
            "new external destination required",
        )
        out.mkdir(parents=True)
    else:
        old = json.loads((out / "summary.json").read_bytes())
        require(
            old["programs"] == programs()
            and old["sources"] == pins()
            and not old["rankEligible"],
            "rule or code changed",
        )
    names = {}

    def emit(k, raw):
        require(k not in names, "repeated evidence")
        if build:
            write(out / k, raw)
        else:
            require(raw == (out / k).read_bytes(), "modified " + k)
        names[k] = sha(raw)

    def package(k, load):
        filename = k + ".json.gz"
        if build:
            data = load()
            emit(filename, burden_report.compact(data))
            return data
        raw = (out / filename).read_bytes()
        names[filename] = sha(raw)
        require(names[filename] == old["files"][filename], "bad archive " + k)
        return json.loads(gzip.decompress(raw))

    meta = (
        read_meta(root) if build else json.loads((out / "manifest.json").read_bytes())
    )
    emit("manifest.json", encode(meta))
    pending = index(*meta)
    modes = {m: {} for m in grid_policy.MODES}
    candidates = Counter()
    cards = {}
    for who in field.SEATS:
        selected = [(tag, k) for tag, k in labels() if k[0] == who]

        def collect(selected=selected):
            return [
                read_lines(root / tag / ("-".join(k) + ".jsonl")) for tag, k in selected
            ]

        for (tag, k), batch in zip(selected, package(who, collect), strict=True):
            key = "-".join(k)
            require(
                pending.pop(key) == digest(batch)
                and [r["q"] for r in batch]
                == [q for m in grid_policy.MODES for q in requests(tag, k, m)],
                "broken opening set",
            )
            for row in batch:
                q = row["q"]
                event = tag, key, q["seed"]
                require(event not in modes[q["grid"]], "duplicate")
                if tag == "after":
                    audit.same_prefix(
                        modes[q["grid"]]["entry", who + "-two", q["seed"]], row
                    )
                modes[q["grid"]][event] = row
                require(
                    cards.setdefault(who, row["prefix"]["member"])
                    == row["prefix"]["member"],
                    "card changed",
                )
                candidates[row["prefix"]["reason"]] += 1
        print(who, len(selected), flush=True)
    require(not pending, "dropped records")

    # No comparison is taken before both matrices have passed the ruler checks.
    def geometry(mode, k, row):
        audit.prepare(row)
        audit.geometry(mode, k, row)

    ruling = grid_policy.choose(modes, geometry)
    forks, patients = review.watch_revisions(
        package("probes", lambda: supplement(root))
    )
    fire = package(
        "skulls",
        lambda: [
            json.loads((root / "fire1/manifest.json").read_bytes()),
            [read_lines(root / "fire1" / (w + ".jsonl")) for w in field.SEATS],
        ],
    )
    emit("fire.csv", review.check_fire(*fire))
    attempts = [
        [
            "name",
            "grid",
            "seed",
            "originalAll",
            "originalRogue",
            "attack",
            "harm",
            "afterHalving",
            "newRogue",
            "laterDeath",
        ]
    ]
    paid = [
        [
            "stage",
            "name",
            "grid",
            "seed",
            "history",
            "pact",
            "rite",
            "spells",
            "patientReached",
            "met",
            "seconds",
            "remaining",
        ]
    ]
    data = {}
    words = {}
    counts = Counter()
    for grid, batch in modes.items():
        for (tag, name, seed), b in batch.items():
            k = review.key(tag, name, b)
            q = b["q"]
            swap = None
            revision = patients.pop(k, None)
            if k in forks:
                probe = forks.pop(k)
                attempts.append([name, grid, seed, *review.attempt(b, probe)])
            require(bool(revision) == outpost_relief.subject(b), "missing follow-up")
            if revision:
                require(
                    set(revision)
                    == (
                        {"spent", "available", "escort"}
                        if b["end"][2][7][-1] == 0
                        else {"spent", "available"}
                    ),
                    "incomplete histories",
                )
                for option, new in revision.items():
                    paid.append(
                        [tag, name, grid, seed, *review.check_patient(b, new, option)]
                    )
                # The ready history can upgrade only the separate capability
                # comparison. An unknown prior cannot provide a free rite.
                swap = revision["spent"]
            if grid in ruling["quarantined"]:
                continue
            if "post" in b:
                audit.followup(b)
                audit.inner(b, words, counts)
            label = (
                "route" if tag == "all" else "door",
                grid,
                q["who"],
                next(
                    n for n, v in field.sim.RINGS.items() if list(v) == q["initiative"]
                ),
                q.get("gate", q["coord"]),
                q["arm"],
            )
            data.setdefault(label, {})[seed] = scoring.entry(b, swap)
            if q.get("gate") == "two":
                fixed = (*label[:4], "held", label[5])
                data.setdefault(fixed, {})[seed] = scoring.fixed_clock(
                    b, data[label][seed]
                )
    require(not forks and not patients, "unexpected branches")
    emit("dash.csv", table(attempts))
    emit("relief.csv", table(paid))
    for name, body in {
        **odds.tables(cards),
        **scoring.summaries(data, ruling["primary"]),
        "timing.csv": scoring.matched(data),
    }.items():
        emit(name, body)
    result = {
        "rankEligible": False,
        "complete": False,
        "formalScore": None,
        "programs": programs(),
        "sources": pins(),
        "files": names,
        "ruler": ruling,
        "admission": dict(candidates),
        "draws": dict(counts),
        "executions": sum(candidates.values()),
        "dash": len(attempts) - 1,
        "followup": len(paid) - 1,
        "skulls": sum(map(len, fire[1])),
    }
    if build:
        write(out / "summary.json", encode(result))
    else:
        require(
            result == old
            and {f.name for f in out.iterdir()} == {"summary.json", *names},
            "mismatched results",
        )
    print(result["executions"], result["admission"], result["ruler"])
    return result


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--out", type=Path, default=PUBLIC)
    p.add_argument("--root", type=Path)
    a = p.parse_args()
    run(a.out.resolve(), a.root.resolve() if a.root else None)
