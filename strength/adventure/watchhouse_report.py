"""Rebuild the 1C intervention windows and their paired receipts. Do not write scores."""

import itertools
import json
import lzma
import sys
from collections import Counter
from pathlib import Path

from . import grid_policy as grid
from . import support_aisle as aisle
from . import support_report as previous
from . import watchhouse_audit as audit
from . import watchhouse_batch as batch
from . import watchhouse_board as board
from . import watchhouse_depart as depart
from . import watchhouse_escort as escort
from . import watchhouse_rules as rules
from . import watchhouse_stats as stats
from . import watchhouse_street as street
from .captive_report import data
from .chain_catalog import read, require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/watchhouse-20261224"
FILE = "receipts.jsonl.xz"
NAMES = ("holds", "departure", "openings")
SOURCES = (
    "gate.py",
    "board.py",
    "rules.py",
    "escort.py",
    "street.py",
    "audit.py",
    "batch.py",
    "scene.py",
    "report.py",
    "stats.py",
    "depart.py",
    "duty.js.inc",
)


def facts():
    chapter = batch.gate.gear.CH
    entries = batch.gate.gear.DATA
    refs = [(chapter, entries + "/6/entries/4/entries/" + str(i)) for i in (5, 6, 7)]
    refs.extend(
        (chapter, entries + "/7/entries/2/entries/" + str(i))
        for i in (2, 13, 14, 15, 16)
    )
    refs += [
        ("book/book-xdmg.json", "/bookData/0/data/2/entries/3"),
        ("spells/spells-xphb.json", "/spell/86"),
    ]
    for f, table, indices in [
        ("variantrules", "variantrule", [117, 142, 195, 225]),
        ("conditionsdiseases", "condition", [7, 11, 29]),
    ]:
        refs.extend((f + ".json", "/" + table + "/" + str(i)) for i in indices)
    return {path + "#" + p: digest(read(path, p)) for path, p in refs}


def authority():
    prior = previous.PUBLIC / "evidence.json"
    old = json.loads(prior.read_bytes())
    require(
        all(sha((previous.PUBLIC / t).read_bytes()) == h for t, _, h in old["tables"])
        and all(
            sha((previous.HERE / ("support_" + k)).read_bytes()) == h
            for k, h in old["files"].items()
        ),
        "support dependency changed",
    )
    return {
        "schema": "watchhouse-v1",
        "scoresWritten": False,
        "rankEligible": False,
        "files": {s: sha((HERE / ("watchhouse_" + s)).read_bytes()) for s in SOURCES},
        "code": audit.CODE,
        "driver": audit.DRIVER,
        "previous": sha(prior.read_bytes()),
        "party": digest(batch.party()),
        "references": facts(),
    }


def check_road(mode, k, entry):
    line, r = entry
    for t, verb, *row in r["actions"]:
        if verb == "advance":
            _, start, end, paid, purse = row
            steps = line[start : end + 1]
            grid.consistent(
                steps and paid <= purse <= 60 and t >= r["release"], "bad continuation"
            )
            expected = 0
            for a, b in itertools.pairwise(steps):
                grid.consistent(
                    sum(abs(x - y) for x, y in zip(a, b)) == 1, "street discontinuity"
                )
                expected += 5 * (
                    1 + int(a[2] != b[2] and (a, b) != (aisle.g.PANE, aisle.g.RIM))
                )
            grid.consistent(paid == expected, "vertical movement cost")
        elif verb == "break":
            before, after, at, rolls, score, success = row
            require(
                at > after + 1
                and street.screen(before, after, at, r["policy"])
                and success == (score > 12)
                and score <= min(rolls) + 5,
                "unearned escape",
            )
    if r["stop"] == "clear":
        require(r["ground"] and r["runner"] >= street.GROUND, "no confirmed exit")


def calculate(load):
    info = authority()
    cards = batch.party()
    records = []
    outside = []
    expected = Counter()
    previous_key = None
    frames = {m: {} for m in grid.MODES}
    require(
        aisle.check_grid()["primary"] == "square"
        and board.check_grid()["primary"] == "square",
        "rebuild deployments under the same grid",
    )
    distribution = Counter()
    for plan, alt, q, n, _, _ in batch.gate.groups(cards):
        distribution[q["seed"], n, alt, plan] += 1
    require(
        len(distribution) == 1965 and set(distribution.values()) == {1},
        "duplicate entry",
    )

    def pair(key, label, x, packets, clear=False):
        answers = []
        for slot, q in packets.items():
            require(
                q["subject"] == slot
                and q["seed"] == key[0]
                and q["repeat"] == key[1]
                and q["alternate"] == (key[2] == "alternating"),
                "unpaired seed",
            )
            stamp = digest(q)
            if stamp not in cache:
                group = label + "-" + key[3]
                result = load(group, stamp, q)
                expected[group] += 1
                cache[stamp] = audit.receipt(key[3], x, q, result, clear=clear)
            answers.append(cache[stamp])
        require(
            set(packets) == {"Wizard", "Ref"} and answers[0] == answers[1],
            "different selected party result",
        )
        return digest([digest(q) for q in packets.values()])

    for key, name, v, x, requests in batch.trials(cards):
        mode = key[2]
        if previous_key != key:
            cache = {}
            previous_key = key
        try:
            audit.incident(key, x, rules.VARIANTS[name])
            r = escort.carry(x, mode == "alternating")
            if r:
                audit.march(mode, key, r)
        except grid.RangeConflict as e:
            frames[mode]["movement"] = str(e)
        row = stats.record(key, name, v, x)
        records.append(row | {"paired": pair(key, "duty", x, requests)})
    previous_key = None
    for key, name, x, r, requests in depart.routes(cards):
        if previous_key != key:
            cache = {}
            previous_key = key
        try:
            check_road(key[2], key, (street.path(x), r))
        except grid.RangeConflict as e:
            frames[key[2]]["movement"] = str(e)
        proof = pair(key, "street", x, requests, True) if r["stop"] == "clear" else None
        outside.append(stats.departure(key, name, r) | {"paired": proof})

    def qualify(mode, key, issue):
        grid.consistent(not issue, issue)

    for checks in frames.values():
        checks.setdefault("movement", None)
    info["distance"] = grid.choose(frames, qualify)
    require(
        info["distance"]["primary"] == "square",
        "quarantine square results and rebuild the release under alternate",
    )
    info["cases"] = dict(expected)
    by_opening = stats.summarize(records, outside)
    require(
        len(records) == 1965 * len(rules.VARIANTS)
        and len(by_opening) == 32 * len(rules.VARIANTS)
        and sum(r["original"] for r in records if r["policy"] == "relief") == 752,
        "changed coverage",
    )
    return info, [records, outside, by_opening]


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "fresh output outside the checkout",
    )
    for c in audit.CODE.values():
        verify_bundle(root / "museum-code" / c, c)
    out.mkdir(parents=True)
    with lzma.open(out / FILE, "wb", preset=4) as f:

        def read(tag, key, q):
            r = json.loads((root / tag / (key + ".json")).read_bytes())
            require(r.pop("q") == q, "wrong native request")
            payload = encode([tag, key, r])
            require(
                b"/tmp/" not in payload
                and b"/home/" not in payload
                and len(payload) < 100000,
                "unpublishable",
            )
            f.write(payload + b"\n")
            return r

        info, tables = calculate(read)
    info["tape"] = sha((out / FILE).read_bytes())
    info["tables"] = [
        save(out, k, t, compress=k != "openings")
        for k, t in zip(NAMES, tables, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(info) + b"\n")
    return info["cases"]


def verify(folder=PUBLIC):
    info = json.loads((folder / "evidence.json").read_bytes())
    tables = info.pop("tables")
    require(info.pop("tape") == sha((folder / FILE).read_bytes()), "changed receipt")
    with lzma.open(folder / FILE, "rb") as reader:

        def replay(tag, key, q):
            label, stamp, value = json.loads(next(reader))
            require((label, stamp) == (tag, key), "substituted evidence")
            return value

        meta, expected = calculate(replay)
        require(next(reader, None) is None and meta == info, "incomplete or stale")
    for k, t, (file, count, h) in zip(NAMES, expected, tables, strict=True):
        p = folder / file
        require(
            file == k + ".csv" + (".gz" if k != "openings" else "")
            and sha(p.read_bytes()) == h
            and count == len(t)
            and data(p)
            == [{a: str(b) if b is not None else "" for a, b in r.items()} for r in t],
            "result mismatch " + k,
        )
    return meta["cases"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    print(publish(*args) if len(args) == 2 else verify(*args))
