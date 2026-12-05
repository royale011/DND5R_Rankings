"""Portable absolute observations. No final scores, tiers, caps or task weights are stored."""

from __future__ import annotations

from collections import defaultdict
from contextlib import closing
import gzip, json
from pathlib import Path
from ..storage import atomic_bytes, checksum, read_only, write_json
from ..function.core import CORE, FIXED, REF, LINKED, packed, tier
from ..function.cold_context import SELECT
from ..damage.store import LANES, unpack

MEASURES = ("success", "primary_rate", "secondary_rate", "both_rate")
CONTROLS = ("panel", "ward", "alarm", "civil", "joint")
FIELDS = tuple((i, b, h) for i in range(17) for b in (0, 1) for h in range(2 if i < 6 else 1))
METRICS = ("n", "own", "central", "unit", "scarce", "rich")
SCHEMA = "dnd5r-raw/1"


def invalid_number(value):
    raise ValueError(("Non-finite measurement", value))


def read(file):
    b = Path(file).read_bytes()
    return json.loads(gzip.decompress(b) if b.startswith(b"\x1f\x8b") else b, parse_constant=invalid_number)


def put(file, data):
    atomic_bytes(file, gzip.compress(packed(data).encode(), compresslevel=6, mtime=0))


def alias(k, s):
    return (
        k + {"same": "", "related": LINKED, "selective": SELECT}[s]
        if not k.startswith("build:")
        else (k if s == "default" else packed([k, s]))
    )


def days(lv):
    start = 5 * (tier(lv) - 1)
    return [(d, j, r) for d in range(start, start + 5) for j in (0, 1) for r in (0, 1)]


def key(co, k, area):
    return packed([int(bool(co)), k, area])


def controls(c):
    return [c[x] for x in CONTROLS]


def record(store, co, name, l, area):
    d, f, c = store._data(co, name, l, area, 2)
    day = [[d[t][n] for n in (*MEASURES, "margin")] for t in days(l)] if d else []
    field = [[f[t]["a"], f[t]["b"]] for t in FIELDS] if f else []
    ctl = controls(c) if c and "panel" in c else []
    if ctl and c.get("panel_ref"):
        ctl.extend([c["panel_ref"], c["panel_bard"]])
    return [day, field, ctl]


def checked_put(bank, k, item):
    if k not in bank:
        bank[k] = item
        return
    previous = bank[k]
    for i, value in enumerate(item):
        if not value:
            continue
        if not previous[i]:
            previous[i] = value
        elif previous[i] != value:

            def close(a, b):
                if isinstance(a, (list, tuple)):
                    return len(a) == len(b) and all(close(x, y) for x, y in zip(a, b, strict=True))
                return a == b or abs(a - b) < 1e-9

            if not close(previous[i], value):
                raise ValueError(("Mismatched role", k, i))


def raw_scene(data, lv, seat):
    d = {}
    f = {}
    for coord, seats in data:
        if seat not in seats:
            continue
        m = seats[seat]["mean"]
        what, i, b, h, team, rep = coord
        if what == "day":
            ix = i, int(team == "bard"), rep
            if ix in d or team not in ("mixed", "bard"):
                raise ValueError(("Duplicate or unknown day coordinate", coord))
            d[ix] = [m[x] for x in (0, 3, 4, 5)]
        elif what == "field":
            ix = i, b, int(h), rep
            if ix in f:
                raise ValueError(("Duplicate field coordinate", coord))
            f[ix] = m[0]
        else:
            raise ValueError(("Unknown measurement", what))
    return [[d[x] for x in days(lv)] if d else [], [[f[*x, 0], f[*x, 1]] for x in FIELDS] if f else [], []]


def named_scene(data, lv, seat):
    rows = []
    for kind, i, j, *rest in data["absolute"]:
        h, rep, seats = rest if kind == "field" else (0, *rest)
        rows.append(((kind, i, j, h, "bard" if kind == "day" and j else "mixed", rep), seats))
    return raw_scene(rows, lv, seat)


def compact_plan(plan):
    shelves = []
    for k, s, lv, cls, kind, region, share in plan["shelves"]:
        # Plans produced before the loop-variable correction could copy a
        # job type onto the next level. Validate membership again at compilation.
        if kind == "controls" and alias(k, s) in plan["calibration_sources"] and plan.get("legacy_labels"):
            kind = "public"
        if kind != "public":
            raise ValueError(("Unexpected roster role", k, lv, kind))
        shelves.append([k, s, lv, cls, kind, region, share])
    return {"shelves": shelves, "calibration_sources": plan["calibration_sources"]}


def collect_jobs(work, plan, lv):
    from ..function.rebuild import keyid

    bank = {}
    by_name = {alias(k, s): cls for k, s, l, cls, *_ in plan["shelves"] if l == lv}
    for job in plan["units"]:
        k, l, area, kind = job
        if l != lv:
            continue
        place = work / "functions/jobs" / keyid([plan["plan_id"], job, "on"])
        receipt = read(place / "receipt.json")
        data = read(place / receipt["file"])
        co = int(
            kind.startswith("publisher-") or k in plan["calibration_sources"] or by_name.get(k, k) not in CORE
        )
        if data["identity"] != k or data["level"] != lv:
            raise ValueError(job)
        if "outcomes" in data:
            for who in (k, REF, "Bard" if co else FIXED):
                values = controls(data["outcomes"][who])
                if not co and who == k:
                    values.extend([data["outcomes"][REF]["panel"], data["outcomes"][FIXED]["panel"]])
                checked_put(bank, key(co, who, "standard"), [[], [], values])
        else:
            rows = [(r["coordinate"], r["seats"]) for r in data["observations"]]
            for seat, who in (("candidate", k), ("reference", REF), ("bard", FIXED)):
                checked_put(bank, key(co, who, area), raw_scene(rows, lv, seat))
    for receipt in (work / "named-functions").glob("*/receipt.json"):
        r = read(receipt)
        if r["level"] != lv:
            continue
        item = named_scene(read(receipt.parent / "scenes.json.gz"), lv, "candidate")
        item[2] = controls(read(receipt.parent / "controlled.json.gz"))
        checked_put(bank, key(1, alias(r["identity"], r["variant"]), "standard"), item)
    return bank


def damage_rows(damage, edition, named, out, *, allowed=None):
    """Export unrounded personal and total deliveries, never existing grade/score rows."""
    with (
        closing(read_only(damage / "damage.sqlite3")) as db,
        closing(read_only(named / "damage-build-results.sqlite3")) as nd,
    ):
        for lv in range(1, 21):
            rows = defaultdict(dict)
            for r in db.execute(
                """select i.identity,i.shelf,c.lane,q.* from current_cell q
                join cell c on c.id=q.cell join identity i on c.who=i.id where q.edition=? and c.level=? order by i.identity,i.shelf,c.lane""",
                (edition, lv),
            ):
                who = alias(r["identity"], r["shelf"])
                if allowed is not None and (who, lv) not in allowed:
                    continue
                rows[who][r["lane"]] = [r[x] for x in METRICS]
            for r in nd.execute("select * from lane where level=? order by identity,variant,lane", (lv,)):
                value = unpack(r["payload"])
                rows[alias(r["identity"], r["variant"])][r["lane"]] = [
                    value["N"]["attributed"],
                    value["own"]["attributed"],
                    value["base"],
                    value["unit"],
                    value["scarce"],
                    value["rich"],
                ]
            put(out / f"damage-{lv:02}.gz", {k: [r[l] for l in LANES] for k, r in rows.items()})


def write_bundle(out, plan, kind, **info):
    write_json(out / "scope.json", compact_plan(plan))
    files = {
        n: checksum(out / n)
        for n in [
            "scope.json",
            "regions.gz",
            "peers.gz",
            "witnesses.gz",
            *[f"{g}-{l:02}.gz" for l in range(1, 21) for g in ("damage", "function")],
        ]
    }
    write_json(out / "observations.json", dict(schema=SCHEMA, origin=kind, files=files, **info))
    return files


def verify_bundle(out):
    doc = read(out / "observations.json")
    if doc["schema"] != SCHEMA:
        raise ValueError("Wrong measurement schema")
    expected = {
        "scope.json",
        "regions.gz",
        "peers.gz",
        "witnesses.gz",
        *[f"{g}-{l:02}.gz" for l in range(1, 21) for g in ("damage", "function")],
    }
    if set(doc["files"]) != expected:
        raise ValueError("Incomplete measurement set")
    for n, h in doc["files"].items():
        if checksum(out / n) != h:
            raise ValueError(("Changed raw observations", n))
    return doc
