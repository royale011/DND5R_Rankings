"""A versioned, conditional extension of the museum ledger, not a full roster release."""

import argparse
import json
from collections import Counter
from pathlib import Path

from . import museum_egress as old
from . import museum_outfit as kit
from . import night_audit as audit
from . import night_depart as abandon
from . import night_driver as pilot
from . import night_edition as edition
from . import night_grid as grid
from . import night_owl as owl
from . import night_panel as panel
from . import night_recall as recall
from . import night_retry as retry
from . import night_song as song
from . import night_watch as watch
from . import ruling_report as previous
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/night-20261224"
NAMES = (
    "bodies",
    "results",
    "openings",
    "changes",
    "grants",
    "pressure",
    "interceptions",
    "kits",
    "policy",
    "stations",
    "timing",
    "chase",
)
ZIPPED = ("bodies", "results", "grants", "interceptions")
FILES = (
    "audit.py",
    "contact.py",
    "depart.py",
    "driver.py",
    "edition.py",
    "exit.js.inc",
    "grid.py",
    "owl.js.inc",
    "owl.py",
    "panel.py",
    "pursuit.py",
    "recall.py",
    "retry.py",
    "rope.py",
    "second.py",
    "song.js.inc",
    "song.py",
    "watch.py",
    "report.py",
)
NUMBERS = dict(
    nearby=718,
    escort=654,
    withdraw=1104,
    recall=226,
    retry=590,
    encourage=4720,
    pet=772,
)


def bindings():
    return dict(
        schema="night-1C-v1",
        rankEligible=False,
        primary="fly",
        comparison="all-entries",
        editions=audit.ED,
        drivers=audit.DRIVERS,
        refs=audit.refs(),
        previous=sha((previous.PUBLIC / "evidence.json").read_bytes()),
        source={k: sha((HERE / ("night_" + k)).read_bytes()) for k in FILES},
        grid=grid.qualification(),
        dispatch=watch.roster(),
    )


def inputs():
    b = json.loads((old.PUBLIC / "evidence.json").read_bytes())
    p = json.loads((previous.PUBLIC / "evidence.json").read_bytes())
    require(
        p["parent"] == sha((old.PUBLIC / "evidence.json").read_bytes())
        and all(p.get(k) == v for k, v in previous.header().items()),
        "previous changed",
    )
    for name, num, h in p["tables"]:
        require(sha((previous.PUBLIC / name).read_bytes()) == h, "prior trials changed")
    return b["roles"], b["spell"]


def issues(cards, spell):
    for q in pilot.packets(cards, spell):
        yield ("nearby" if q["expedition"]["bird"] else "escort"), q
    for tag, stream in [
        ("withdraw", abandon.requests(cards, spell)),
        ("recall", recall.requests(cards, spell)),
        ("retry", retry.requests(cards)),
        ("encourage", song.requests(cards)),
        ("pet", owl.packets(cards, spell)),
    ]:
        for q in stream:
            yield tag, q


def stations():
    for alt in (False, True):
        for secret in (True, False):
            for k in sorted(set(watch.GUARDS) - set(watch.ACTIVE)):
                path = watch.route(k, secret)
                for i, (a, b, c, d) in enumerate(watch.moves(k, secret, alt)):
                    yield dict(
                        mode=grid.grid.MODES[int(alt)],
                        secret=int(secret),
                        guard=k,
                        turn=i + 1,
                        start=path[a],
                        last=path[b],
                        feet=c,
                        action=d,
                        route=path[a : b + 1],
                    )


def sensitivity(q, cards):
    for name, adjust in [
        ("observed", {}),
        ("through", dict(identification="probe")),
        ("step-ahead", dict(anticipate=True)),
        ("crowd", dict(road="crowd")),
        ("straight", dict(road="direct")),
        ("single", dict(rope_share=False)),
        ("stop", dict(press=False)),
    ]:
        x, _, _ = pilot.plan(q, cards, **adjust)
        yield name, x


def calculate(get):
    cards, spell = inputs()
    h = bindings()
    require(
        all(
            a["primary"] == "square" and not a["quarantined"]
            for a in (h["grid"], h["dispatch"])
        ),
        "check whole run",
    )
    records = []
    blobs = {}
    seen = set()
    tallies = Counter()
    chase = Counter()
    for tag, q in issues(cards, spell):
        key = digest(q)
        require((tag, key) not in seen, "repeated trial")
        seen.add((tag, key))
        v = get(tag, q)
        row = audit.proof(q, v, tag)
        s = encode({k: r for k, r in v.items() if k != "q"})
        row["body"] = blobs.setdefault(s, len(blobs))
        records.append(row)
        tallies[tag] += 1
        if tag in ("nearby", "escort") and not q["exitPolicy"]:
            for name, x in sensitivity(q, cards):
                chase[tag, q["subject"], row["mode"], name, x["stop"]] += 1
                if name == "observed":
                    require(x["stop"] == row["response"], "chase differs")
    require(tallies == NUMBERS, "unpaired run")
    main = panel.evaluate(records, cards, spell)
    return h, [
        [dict(id=v, payload=k.decode()) for k, v in blobs.items()],
        records,
        *main,
        list(panel.kit_check(cards)),
        list(grid.rules()),
        list(stations()),
        list(panel.schedule(cards)),
        [
            dict(group=t, person=c, mode=m, policy=a, status=s, count=n)
            for (t, c, m, a, s), n in sorted(chase.items())
        ],
    ]


def publish(root, out):
    require(
        not out.exists()
        and all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (out, root)),
        "use fresh external staging",
    )
    require(
        kit.profiles(root) == inputs()[0]
        and json.loads((root / "wizard.json").read_bytes()) == inputs()[1],
        "party changed",
    )
    for tag, path in [
        ("nearby", edition.build(root, True)),
        ("escort", edition.build(root, False)),
        ("withdraw", abandon.build(root)),
        ("recall", recall.build(root)),
        ("pet", owl.build(root)),
        ("encourage", song.build(root)),
    ]:
        require(path.name == audit.ED[tag], "sealed edition changed")

    def get(tag, q):
        raw = (root / tag / (digest(q) + ".json")).read_bytes()
        require(
            b"/home/" not in raw and b"/tmp/" not in raw and len(raw) < 64000,
            "unexpected content",
        )
        v = json.loads(raw)
        require(encode(v) == raw, "foreign record")
        return v

    h, rows = calculate(get)
    out.mkdir(parents=True)
    h["tables"] = [
        save(out, name, r, compress=name in ZIPPED)
        for name, r in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(h) + b"\n")
    return h["tables"]


def verify(folder=PUBLIC):
    header = json.loads((folder / "evidence.json").read_bytes())
    tables = header.pop("tables")
    require(
        [t[0] for t in tables]
        == [k + ".csv" + (".gz" if k in ZIPPED else "") for k in NAMES],
        "invalid tables",
    )
    raw = []
    for k, n, h in tables:
        require(sha((folder / k).read_bytes()) == h, "altered " + k)
        raw.append(data(folder / k))
        require(len(raw[-1]) == n, "missing lines in " + k)
    cursor = iter(raw[1])

    def get(tag, q):
        r = next(cursor, None)
        require(r and r["group"] == tag, "wrong order")
        return json.loads(raw[0][int(r["body"])]["payload"]) | {"q": q}

    h, rows = calculate(get)
    require(next(cursor, None) is None and header == h, "lost trial or source changed")
    for label, expected, observed in zip(NAMES, rows, raw, strict=True):
        require(
            observed
            == [
                {k: str(v) if v is not None else "" for k, v in row.items()}
                for row in expected
            ],
            "mismatch in " + label,
        )
    return tables


def run(root, n):
    root = root.resolve()
    require(
        not root.is_relative_to(ROOT.resolve()) and 1 <= n <= 16,
        "external directory and physical cores",
    )
    root.mkdir(exist_ok=True, parents=True)
    p = root / "wizard.json"
    cast = kit.summon(root)
    if p.exists():
        require(json.loads(p.read_bytes()) == cast, "stale ritual")
    else:
        p.write_bytes(encode(cast))
    for module in (pilot, abandon, recall, retry, song, owl):
        module.run(root, n)


if __name__ == "__main__":
    cmd = argparse.ArgumentParser()
    group = cmd.add_mutually_exclusive_group()
    group.add_argument("--run", type=Path)
    group.add_argument("--publish", type=Path, nargs=2)
    group.add_argument("--verify", type=Path, default=PUBLIC)
    cmd.add_argument("--workers", type=int, default=8)
    opts = cmd.parse_args()
    if opts.run:
        run(opts.run, opts.workers)
    elif opts.publish:
        print(publish(*opts.publish))
    else:
        print(verify(opts.verify))
