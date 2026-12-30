"""Full-cohort, paired 1C checks. Staff permissions are fixed before the first grab."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from functools import lru_cache
from pathlib import Path

from . import gala_armor as ward
from . import gala_complete as full
from . import gala_leather as suit
from . import gemstone_audit as audit
from . import gemstone_report as old
from . import gemstone_service as service
from . import grid_policy as grid
from . import outrun_stats as bounds
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/gala-20261224"
NAMES = ("party", "by-opening")
PROGRAMS = (
    "armor.py",
    "armor.js.inc",
    "complete.py",
    "leather.py",
    "leather.js.inc",
    "report.py",
)
TAPE = "ledger.jsonl.xz"
SEATS = {
    "ref": ("base", 13),
    "control": ("skip", 13),
    "ref-kit": ("base", 15),
    "kit": ("skip", 15),
    "ward": ("ward", 16),
}
CODES = {
    "ward-service-grasp": "8b2423584db6b9cea9d3041830f20346f5ff35bb19ad4b1d9e7edf8f7ee0cd7c",
    "ward-service-none": "fcdb75c1de6d868ab81e9fc81bb136cb79f32c89de8cd80b1ff4bc660ae558be",
    "ward-gallery-none": "96d20cdbed29f5a7e3be681b68f47f3c219e6cc616f87f4fa79a0c0a5c56c5dd",
    "suit-service-grasp": "e06166a2dc22b69fcfd437c89fbba36e70e6b0f6e3d4e3a3f0f5be0277ff15e5",
    "suit-service-none": "c4a910a785fa41e2d7e2a8216c58e45aeabc0afdf31388958cc5d83ae9a92f82",
    "suit-gallery-none": "577235d5470c1093155bee60332e9021357ec4a05d615bffa2a190bd6172b00a",
    "service-grasp": audit.EDITIONS["service"]["grasp"],
    "service-none": audit.EDITIONS["service"]["none"],
    "gallery-none": audit.EDITIONS["gallery"]["none"],
}


@lru_cache(None)
def program(name):
    plan = name.split("-")[-1]
    active = "service" in name
    if name.startswith("ward-"):
        script = ward.driver(plan, active)
    elif name.startswith("suit-"):
        script = suit.driver(plan, active)
    else:
        script = (service.driver if active else full.gem.driver)(plan)
    return CODES[name], digest(script)


def sources():
    prior = old.PUBLIC / "evidence.json"
    require(
        json.loads(prior.read_bytes())["sources"] == old.authority()["sources"],
        "changed gallery",
    )
    chapter = full.gem.gate.gear
    book = chapter.CH
    fields = [
        "/6/entries/0",
        "/6/entries/4/entries/0",
        "/6/entries/4/entries/4",
        "/6/entries/4/entries/8",
        "/7/entries/2/entries/10",
        "/7/entries/2/entries/11",
        "/7/entries/2/entries/14",
        "/5/entries/5/entries/6",
    ]
    spell = read("spells/spells-xphb.json", "/spell/216")
    require(
        spell["name"] == "Mage Armor"
        and spell["duration"][0]["duration"] == {"type": "hour", "amount": 8},
        "different duration",
    )
    return {
        "schema": "gala-v1",
        "rankEligible": False,
        "scoresWritten": False,
        "prior": sha(prior.read_bytes()),
        "staff": full.authority(),
        "equipment": suit.rules(),
        "ward": digest(spell),
        "chapter": {
            book + "#" + chapter.DATA + s: digest(read(book, chapter.DATA + s))
            for s in fields
        },
        "sources": {
            name: sha((HERE / ("gala_" + name)).read_bytes()) for name in PROGRAMS
        },
        "programs": {name: list(program(name)) for name in CODES},
    }


def tickets(key, q, original, cards):
    start = full.opening(key, q, original, cards)
    for name, (slot, ac) in SEATS.items():
        h, v, r, packet = full.route(key, q, start, slot, cards, leather=ac == 15)
        label = ("suit-" if ac == 15 else "") + ward.group(key, slot, packet)
        yield name, start, h, v, r, label, packet


def equipment(name, q, body):
    (_, ac) = SEATS[name]
    wizard = name not in ("ref", "ref-kit")
    slots = body["body"][0][3]
    require(
        q["subject"] == ("Wizard" if wizard else "Ref")
        and q["expedition"]["prep"]["agent"] == ("one" if wizard else "examined"),
        "wrong opener",
    )
    if wizard:
        require(slots[0] == (1 if ac == 16 else 2), "recovered spell slot")
    require(
        bool(body.get("suit")) == (ac == 15) and bool(body.get("ward")) == (ac == 16),
        "stacked AC",
    )
    if ac == 16:
        require(
            q["expedition"]["ward"]["source"] == ward.SPELL
            and body["ward"]
            == {
                "payment": [["three", 6, 1]],
                "remaining": 1,
                "ac": 16,
                "begins": -600,
                "ends": 28200,
            },
            "no touch or unpaid spell",
        )
    if ac == 15:
        mark = body["suit"]
        events = mark["dressing"]
        require(
            mark["location"]["holder"] == "three"
            and mark["location"]["at"] == body["body"][-1][1]
            and len(events) == 6,
            "duplicate kit",
        )
        first = events[0][0]
        require(
            [e[:3] for e in events]
            == [
                [first + 6 * i, q["expedition"]["prep"]["agent"], op]
                for i, op in enumerate(
                    ("unpack-suit", "leave-suit", "return-from-bay", "describe-stash")
                )
            ]
            + [[7206, "three", "retrieve-suit"], [7266, "three", "don-suit"]]
            and first + 18 < 3600
            and events[2][3] == {"from": "bay", "to": "gallery"},
            "unpaid armor",
        )
    return ac


def aggregate(rows):
    summary = defaultdict(Counter)
    for row in rows:
        k = (row["seed"], row["mode"], row["plan"], row["arm"])
        result = summary[k]
        result["starts"] += 1
        for f in (
            "entered",
            "took",
            "through",
            "delivery",
            "free",
            "hp",
            "unconscious",
            "hits",
            "stable",
            "far",
        ):
            result[f] += row[f]
    require(
        len(summary) == 160 and all(r["starts"] == 128 for r in summary.values()),
        "unbalanced openings",
    )
    return [
        dict(seed=s, mode=m, plan=p, arm=a, **r)
        for (s, m, p, a), r in sorted(summary.items())
    ]


def calculate(load):
    info = sources()
    cases = Counter()
    seen = set()
    switched = Counter()
    rows = []
    faults = {m: {} for m in grid.MODES}
    cards = full.gem.earlier.party()
    require(
        "Mage Armor" in cards["Wizard"]["known"] and cards["Ranger"]["dex"] == 3,
        "wrong character",
    )
    for key, q, original in ward.starts(cards):
        seed, n, mode, plan = key
        require(key not in seen, "second launch")
        seen.add(key)
        pair = {}
        for name, s, h, v, r, tag, packet in tickets(key, q, original, cards):
            k = (seed, n, plan, name)
            group = faults[mode]
            group[k] = None
            stamp = digest(packet)
            body = load(tag, stamp, packet)
            ac = equipment(name, packet, body)
            try:
                audit.check(key, "pass", s, h, v, r, ac=ac)
            except grid.RangeConflict as err:
                group[k] = str(err)
            audit.observe(key, h, v, r, packet, body, binding=program(tag))
            cases[tag] += 1
            a = body["award"]
            hits = [z for z in h["log"] if z[1] == "strike"]
            late = [] if not v else [z for z in v["steps"] if z[1] == "strike"]
            require(
                all(t[4] == ac and (t[3] + 3 >= ac) == (t[8] > 0) for t in late),
                "wrong late AC",
            )
            reach = (
                bounds.check(key, v, r) if r and r["stop"] == "street-contact" else None
            )
            row = {
                "seed": seed,
                "repeat": n,
                "mode": mode,
                "plan": plan,
                "arm": name,
                "armor": ac,
                "entered": int("relief" in packet["expedition"]),
                "took": int(bool(h["owner"])),
                "through": int(bool(v)),
                "delivery": int(a["handoff"] == 75),
                "free": int(a["free"] == 25),
                "hp": body["body"][-1][2],
                "unconscious": int(body["watchDuty"]["unconsciousRunner"]),
                "hits": sum(z[6] > 0 for z in hits) + sum(z[8] > 0 for z in late),
                "stop": r["stop"] if r else ("V12" if v else "V13"),
                "stable": int(bool(reach and reach["secure"])),
                "far": int(bool(reach and reach["shielded"])),
                "point": body["stone"]["at"],
                "end": body["at"],
                "stamp": stamp,
                "trace": digest([s, h, v, r]),
            }
            rows.append(row)
            pair[name] = row
        for left, right in (("ref", "control"), ("ref-kit", "kit")):
            require(
                pair[left]["trace"] == pair[right]["trace"], "different shared route"
            )
        for a, b in (("control", "kit"), ("kit", "ward")):
            for metric in ("delivery", "free"):
                change = pair[b][metric] - pair[a][metric]
                switched[f"{a}/{b}/{metric}/{change}"] += 1
    require(len(seen) == 4096, "missing launch")
    info["changes"] = dict(switched)
    info["counts"] = dict(cases)
    info["distance"] = grid.choose(
        faults, lambda mode, k, error: grid.consistent(not error, error)
    )
    require(info["distance"]["primary"] == "square", "full fallback review")
    return info, [rows, aggregate(rows)]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh external folder",
    )
    for addr in CODES.values():
        verify_bundle(root / "museum-code" / addr, addr)
    out.mkdir(parents=True)
    with lzma.open(out / TAPE, "wb", preset=4) as f:

        def load(tag, key, q):
            v = json.loads((root / tag / (key + ".json")).read_bytes())
            require(v.pop("q") == q, "request swapped")
            raw = encode([tag, key, v])
            require(
                b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 100000,
                "unpublishable",
            )
            f.write(raw + b"\n")
            return v

        info, rows = calculate(load)
    info["tape"] = sha((out / TAPE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k == "party") for k, t in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["counts"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / TAPE).read_bytes()), "changed ledger")
    with lzma.open(folder / TAPE, "rb") as f:

        def load(tag, key, q):
            label, k, v = json.loads(next(f))
            require((tag, key) == (label, k), "wrong room")
            return v

        expected, rows = calculate(load)
        require(next(f, None) is None and expected == info, "stale references")
    for k, table, (file, n, s) in zip(NAMES, rows, tables, strict=True):
        require(
            file == k + ".csv" + (".gz" if k == "party" else "")
            and n == len(table)
            and sha((folder / file).read_bytes()) == s
            and data(folder / file)
            == [
                {k: str(v) if v is not None else "" for k, v in r.items()}
                for r in table
            ],
            "changed table",
        )
    return expected["counts"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
