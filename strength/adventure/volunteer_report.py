"""Produce compact diagnostic evidence for two independent tests, without a publication path."""

import json
import lzma
import sys
from pathlib import Path

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import volunteer_mine as mine
    from . import volunteer_panel as board
else:
    import volunteer_mine as mine
    import volunteer_panel as board

HERE = Path(__file__).parent
SITE = ROOT / "strength/adventure"
EARLY = ROOT / "docs/work-notes"
PUBLIC = EARLY / "volunteers-20261225"
TAPE = "trials.jsonl.xz"
PARTS = ("charged", "p3", "careers")
SCRIPTS = [
    "trios",
    "post",
    "packs",
    "named",
    "mine",
    "run",
    "ledger",
    "crew",
    "witness",
    "panel",
    "read",
    "report",
]
LINKS = [
    "choice_climb",
    "choice_continue",
    "choice_passage",
    "choice_battle",
    "choice_people",
    "choice_station",
    "choice_giant",
    "roles_actions",
    "roles_loadout",
    "roles_engine",
    "roles_flight",
    "roles_defence",
    "fort_units",
    "fort_heroes",
    "fort_encounter",
    "fort_attack",
    "relay_march",
    "relay_station",
    "secure_portal",
    "station_events",
    "sortie_return",
    "sortie_guard",
    "sortie_trials",
    "sortie_clock",
    "sortie_snapshot",
    "sortie_access",
    "fort_cards",
    "inquiry_cards",
    "inquiry_report",
    "inquiry_paths",
    "social_actions",
    "goldwarren_routes",
    "goldwarren_floor",
    "goldwarren_inquiry",
    "current_bank",
    "lane_position",
    "lane_trio_report",
    "lane_trios",
    "repeated_scoring",
    "burden_sheets",
    "expedition_supply",
]
PRIOR = (
    "lane-20261221/third.json",
    "sortie-20261220/audit.json",
    "inquiry-20261218/audit.json",
    "inquiry-20261218/mine.csv",
    "social-20261218/audit.json",
    "priorities-20261221/allocation.csv",
)


def header():
    mine.old.sources()
    board.base.kits.audit()
    chapter = board.base.kits.gear.read("class/class-bard.json")["subclassFeature"][78]
    require(
        chapter["source"] == "XPHB" and "cantrips" in str(chapter),
        "wrong College of Valor",
    )
    grid = mine.old.routes()[1]
    paths, other = board.base.end.full.verify_geometry()
    require(
        grid == other
        and set(paths) == set(board.check.MODES) - set(grid["quarantined"]),
        "review measurement before aggregating",
    )
    return {
        "version": "same-party-volunteers-v1",
        "rankEligible": False,
        "bankWritten": False,
        "rulers": grid,
        "forms": list(board.crew.METRICS),
        "outcome": list(board.base.DETAIL),
        "actions": list(board.base.tr.OBSERVED),
        "ability": digest(chapter),
        "scripts": {
            p.name: sha(p.read_bytes())
            for p in [
                *(HERE / ("volunteer_" + j + ".py") for j in SCRIPTS),
                *(SITE / (n + ".py") for n in LINKS),
            ]
        },
        "prior": {k: sha((EARLY / k).read_bytes()) for k in PRIOR},
    }


def read_tape(folder, deck, meetings):
    with lzma.open(folder / TAPE) as f:

        def get(case):
            line = next(f)
            require(
                len(line) < 1_000_000
                and b"/home/" not in line
                and b"/tmp/" not in line,
                "unexpected receipt",
            )
            return json.loads(line)

        rows, n = board.measurements(deck, get, meetings)
        require(not f.read(1), "more runs than openings")
        return rows, n


def external(out):
    require(
        not out.resolve().is_relative_to(ROOT.resolve()) and not out.exists(),
        "new external directory required",
    )
    out.mkdir()


def collect(src, root, out):
    external(out)
    deck, named, cfg = board.ledger.prepare(src)
    roster = board.ledger.bundles(deck)
    meetings = board.ledger.collect(root, cfg, roster)
    (out / "receipts.json").write_bytes(
        encode({"deck": deck, "inventory": named, "handoffs": meetings}) + b"\n"
    )
    print("confirmed", len(meetings), flush=True)
    expected = {str(c[0]) + ".json" for c in board.base.groups.cases("fresh")}
    for name in PARTS:
        require(
            {q.name for q in (root / name).iterdir()} == expected,
            "missing or stale execution " + name,
        )
    with lzma.open(out / TAPE, "wb", preset=4) as f:
        for case in board.base.groups.cases("fresh"):
            f.write(encode(board.ledger.read(root, case[0])) + b"\n")
    print(sha((out / TAPE).read_bytes()), flush=True)


def emit(src, raw, out):
    external(out)
    meta = header()
    records = json.loads((raw / "receipts.json").read_bytes())
    require(len(records["deck"]) == 41, "missing class")
    for name in ("receipts.json", TAPE):
        b = (raw / name).read_bytes()
        (out / name).write_bytes(b)
        meta[name] = sha(b)
    campus, counts = read_tape(out, records["deck"], records["handoffs"])
    results, num, modes = mine.rows(src)
    require(modes == meta["rulers"], "different geometry")
    meta["counts"] = counts
    meta["skills"] = num
    tables = {
        "mine": results,
        "equipment": records["inventory"],
        "meetings": records["handoffs"],
        **campus,
    }
    meta["files"] = [
        save(out, k, v, compress=k in ("mine", "crossings", "directions"))
        for k, v in tables.items()
    ]
    (out / "evidence.json").write_bytes(encode(meta) + b"\n")
    return counts


def verify(folder=PUBLIC):
    meta = json.loads((folder / "evidence.json").read_bytes())
    marks = meta.pop("files")
    counts = meta.pop("counts")
    skills = meta.pop("skills")
    wanted = {"evidence.json", "receipts.json", TAPE, *[n for n, _, _ in marks]}
    require({p.name for p in folder.iterdir()} == wanted, "different inventory")
    for name in ("receipts.json", TAPE):
        require(meta.pop(name) == sha((folder / name).read_bytes()), "raw data changed")
    require(meta == header(), "changed procedure")
    raw = json.loads((folder / "receipts.json").read_bytes())
    tables, n = read_tape(folder, raw["deck"], raw["handoffs"])
    tables.update(meetings=raw["handoffs"], equipment=raw["inventory"])
    require(
        n == counts
        and len(tables) + 1 == len(marks)
        and {p.split(".")[0] for p, _, _ in marks} == set(tables) | {"mine"},
        "missing table",
    )
    for name, size, h in marks:
        file = folder / name
        require(sha(file.read_bytes()) == h, "changed table " + name)
        rows = data(file)
        require(len(rows) == size, "missing evidence " + name)
        key = name.split(".")[0]
        if key == "mine":
            require(
                len(rows) == 13584
                and skills["cases"] == 2691
                and all(
                    r["mobileVerified"]
                    == r["listedVerified"]
                    == r["reverseVerified"]
                    == r["sharedVerified"]
                    for r in rows
                ),
                "different verification",
            )
        else:
            require(
                rows == [{k: str(v) for k, v in item.items()} for item in tables[key]],
                "different tally " + name,
            )
    return n


if __name__ == "__main__":
    args = sys.argv[1:]
    if len(args) == 4 and args[0] == "--collect":
        collect(*map(Path, args[1:]))
    elif len(args) == 4 and args[0] == "--write":
        print(emit(*map(Path, args[1:])))
    elif len(args) <= 1:
        print(verify(*map(Path, args)))
    else:
        raise SystemExit("use --collect, --write or a verification folder")
