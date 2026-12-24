"""Reconstruct the decision points without consulting an old scoreboard."""

import argparse
import json
import lzma
from collections import Counter, defaultdict
from pathlib import Path

from . import advance_audit, treasury_lane
from . import grid_policy as grid
from . import museum_outfit as gear
from . import night_report as night
from . import support_aisle as aisle
from . import support_audit as audit
from . import support_cove as shore
from . import support_facts as facts
from . import support_gate as gate
from . import support_gateproof as release
from . import support_geometry as geometry
from . import support_hill as hill
from . import support_touch as kennel
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .live_pilot import ROOT, sha
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/support-20261224"
COVE = [
    "a9c25be463330e56b3987030d576f7c3e40f18cdad82bc53b698ad18f614cec8",
    "65f8125fe7a4992cf50d6f2560824b9c49ea4fd42fdddc01d743b34924093970",
    "20b3c9894c16a9aab76f164bc7d3a9831f162fadf0d1fea991693bf314f91142",
    "cb11e2fac874f20d74f599fea342f0979e3d95667ccfece0cc81ba16d96fd37a",
]
DOG = {
    "extra": {
        "1": "eae0e194fd50d949f17b7db15b20514c98beea0e8f87b3fffc3fd9291a1dd6b2",
        "2": "96580f01a34f2c73ae7288d86fccb52c3932b266794cba87cb0203bbb04cc7a4",
        "main": "28aca7f54b6ea01692f2f31ca96d39ba617df7501954313b22610e0a60244cbd",
    },
    "same": {
        "1": "b81fe3d9047d846cfea98aefc12d5ccca26cee17de5c1aad7807e9227150c540",
        "2": "af3a93b826332bcff8ddded548defc7696a912d4a81311440297da58be11c526",
        "main": "61b8b6ead33e7c829e639d4c5843c6a9e8172b8fca133f475eff6d4c7bdfe2d8",
    },
    "still": {
        "1": "b9eac7261062a21484f7c071e8c1bd4fba2f576c4c2dcb8fdbbd515ca799d221",
        "2": "fb4b824480c88367795a316f3622fd8b2bed23acbcd745ece56a7281a65d7767",
        "main": "56fcaf0e2060f52a6a774215abc08dd94c3d213a6e86ba1f888d34c2b2d93b34",
    },
}
HILL = "becbf858548c45fde095177eb5935ea213534789e23a22c880e6317ac0f8d721"
PROGS = (
    "aisle.py",
    "audit.py",
    "cove.py",
    "facts.py",
    "gate.py",
    "gateproof.py",
    "geometry.py",
    "hill.js.inc",
    "hill.py",
    "touch.js.inc",
    "touch.py",
    "report.py",
)
NAMES = (
    "kennel",
    "journey",
    "investigation",
    "posts",
    "paired",
    "recheck",
    "responses",
)
COUNTS = {"1A": 150, "2D": 2048, "3A": 96, "1C": 3930}


def authority():
    earlier = night.PUBLIC / "evidence.json"
    manifest = json.loads(earlier.read_bytes())
    require(
        all(sha((night.PUBLIC / t).read_bytes()) == h for t, _, h in manifest["tables"])
        and all(
            sha((night.HERE / ("night_" + name)).read_bytes()) == h
            for name, h in manifest["source"].items()
        ),
        "changed earlier observations",
    )
    return dict(
        schema="support-v1",
        scoresWritten=False,
        rankEligible=False,
        prior=sha(earlier.read_bytes()),
        classes={"cove": COVE, "post": release.CODE, "steading": HILL, "kennel": DOG},
        drivers={
            "post": release.DRIVER,
            "steading": digest(hill.driver.driver("field")),
        },
        files={name: sha((HERE / ("support_" + name)).read_bytes()) for name in PROGS},
        scope=facts.references(),
        kennel=advance_audit.sources(),
        map=treasury_lane.rules(),
        oldKen=sha((kennel.PUBLIC / "kennel.csv").read_bytes()),
        cases=COUNTS,
    )


def dogs(get):
    rows = []
    for side, prior, requests in kennel.candidates():
        for choice, links in DOG.items():
            key = digest([links, side, requests])
            for i, (q, old) in enumerate(zip(requests, prior, strict=True)):
                v = get("1A", key, i, q)
                require(v["q"] == q, "wrong kennel")
                rows.append(audit.wolves(choice, side, old, v))
    return rows


def water(get):
    rows = []
    frames = []
    for (mode, ref, uid, native, qs), code in zip(shore.schedule(), COVE, strict=True):
        for i in range(0, len(qs), 64):
            requests = qs[i : i + 64]
            key = code + "-" + digest(requests)
            for j, q in enumerate(requests):
                r = get("2D", key, j, q)
                row = audit.cave(mode, ref, q, r)
                frames.append((mode, (ref, row["seed"], row["plan"]), r))
                rows.append(row)
    result = geometry.compare_lanes(frames)
    paired = defaultdict(dict)
    for r in rows:
        paired[r["mode"], r["side"], r["seed"]][r["plan"]] = r
    require(len(paired) == 256, "lost group")
    for group in paired.values():
        require(
            set(group) == set(shore.CASES)
            and len({r["fire"] for r in group.values()}) == 1,
            "different fire",
        )
        for s, r in group.items():
            require(
                r["valid"] == int(s in ("mile", "shore"))
                and r["stop"] == group["mile" if r["valid"] else "none"]["stop"],
                "unexpected use",
            )
    return rows, result


def barrel(get):
    rows = []
    for spec, arm in hill.schedule():
        key = digest([HILL, digest(hill.driver.driver("field")), spec, arm])
        v = get("3A", key, 0, spec)
        rows.append(audit.cask(spec, arm, v))
    for i in range(0, len(rows), len(hill.PLANS)):
        group = rows[i : i + len(hill.PLANS)]
        require(
            len({(r["seed"], r["route"], r["face"]) for r in group}) == 1,
            "unpaired roll",
        )
    return rows


def contact(get, cards):
    historical = {
        (int(r["seed"]), int(r["repeat"]), r["mode"], r["plan"]): r
        for r in data(night.PUBLIC / "interceptions.csv.gz")
        if r["rule"] == "ongoing"
    }
    by_run = []
    tally = defaultdict(Counter)
    witnesses = []
    options = defaultdict(Counter)
    for plan, alt, q, n, tape, v in gate.groups(cards):
        seed = q["seed"]
        mode = grid.MODES[int(alt)]
        key = (seed, n, mode, plan)
        old = historical.pop(key, None)
        require(
            (old is not None) == (tape["stop"] == "street"), "lost previous contact"
        )
        crew = []
        for person in ("Wizard", "Ref"):
            req = gate.route(q, n, alt, plan, tape, v, cards, person)
            packet = get("1C", "post-" + plan, 0, req)
            crew.append(release.receipt(v, req, packet, plan))
        require(crew[0] == crew[1], "different physical outcome")
        entry = crew[0][1] == 75
        require(
            v["reached"] == entry
            and (old is None or v["initial"] == (old["terminal"] == "held")),
            "different first contact",
        )
        by_run.append(
            dict(
                seed=seed,
                repeat=n,
                mode=mode,
                plan=plan,
                old=int(bool(old)),
                arrival=v["arrival"],
                passTurn=v["when"],
                station=v["spot"],
                initial=int(v["initial"]),
                usedBefore=int(v["spentV13"]),
                usedLater=int(bool(v["spent"])),
                attempts=v["attempts"],
                escaped=v["escaped"],
                stop=v["stop"],
                heldBy=" ".join(v["holders"]),
                receipt=crew[0][1],
                free=None,
                end=crew[0][0],
                trace=digest(v),
            )
        )
        for name, condition in aisle.TACTICS.items():
            a = (
                v
                if name == "working"
                else aisle.support(seed, n, alt, tape, plan, cards, condition)
            )
            release.segment(seed, n, alt, plan, a, condition)
            c = options[mode, plan, name]
            c["n"] += 1
            c[a["stop"]] += 1
            c["old"] += int(bool(old))
            c["kept"] += int(bool(old) and a["reached"])
            c["first"] += int(bool(old) and a["initial"])
            c["recovered"] += int(a["initial"] and a["reached"] and bool(old))
            if name == "clock" and old and old["terminal"] == "held":
                witnesses.append(
                    dict(
                        seed=seed,
                        repeat=n,
                        mode=mode,
                        plan=plan,
                        was=old["intercept"],
                        now=v["first"],
                        oldGrab=1,
                        retimed=int(a["initial"]),
                        inspired=int(bool(v["spent"])),
                        broken=v["escaped"],
                        atEdge=int(v["reached"]),
                        stop=v["stop"],
                    )
                )
        b = tally[seed, mode, plan]
        b["entries"] += 1
        b["old"] += int(bool(old))
        b["kept"] += int(bool(old) and entry)
        b["new"] += int(entry and not old)
        b["now"] += int(entry)
        b["challenge"] += int(bool(old) and v["initial"])
        b["recovered"] += int(bool(old) and v["initial"] and entry)
        b["lateGift"] += int(bool(v["spent"]))
        b["retry"] += int(v["attempts"] > 0)
    # The 718 flying controls did not use the faulty crawling detour.
    # Independently check both ruler copies and their response timing.
    require(len(historical) == 718, "dropped openings")
    for (seed, n, mode, arm), record in historical.items():
        (check,) = [
            r
            for r in aisle.reserve.check({}, mode == "alternating", True, seed, n)
            if r["rule"] == "ongoing"
        ]
        require(
            arm == "wing"
            and record["route"] == "owl"
            and record["terminal"] == check["terminal"] == "late"
            and int(record["arrival"]) == check["arrival"],
            "unmatched flying control",
        )
    pairs = [
        dict(seed=s, mode=m, plan=k, pairs=128, **v)
        for (s, m, k), v in sorted(tally.items())
    ]
    arms = [
        dict(
            mode=m,
            plan=k,
            case=t,
            contacts=v["n"],
            before=v["old"],
            matched=v["kept"],
            first=v["first"],
            recovered=v["recovered"],
            edge=v["edge"],
            held=v["held"],
            double=v["two-holds"],
            knockout=v["knocked-out"],
            guardTook=v["guard-carry"],
        )
        for (m, k, t), v in sorted(options.items())
    ]
    require(
        len(pairs) == 32 and len(arms) == 4 * len(aisle.TACTICS), "wrong comparisons"
    )
    return [by_run, pairs, witnesses, arms]


def calculate(get):
    h = authority()
    tally = Counter()

    def load(tag, key, index, q):
        tally[tag] += 1
        return get(tag, key, index, q)

    route = aisle.check_grid()
    k = dogs(load)
    w, mode = water(load)
    h["grid"] = {"cove": mode, "aisle": route}
    require(
        not any(r["quarantined"] for r in h["grid"].values()), "isolate failing ruler"
    )
    hills = barrel(load)
    cards = json.loads((night.old.PUBLIC / "evidence.json").read_bytes())["roles"]
    tables = [k, w, hills, *contact(load, cards)]
    require(tally == COUNTS, "missing observations")
    return h, tables


def publish(root, out):
    require(
        not out.exists()
        and not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve()),
        "use new output outside the project",
    )
    root = root.resolve()
    for folder, address in [
        (root / "hill/units", HILL),
        *[
            (root / "camp/kennel/programs", v)
            for group in DOG.values()
            for v in group.values()
        ],
        *[(root / "cove", v) for v in COVE],
        *[(root / "museum-code", v) for v in release.CODE.values()],
    ]:
        verify_bundle(folder / address, address)
    archive = []

    def get(tag, key, index, q):
        if tag in ("1A", "2D"):
            if index == 0:
                values = json.loads(
                    (
                        root / ("camp" if tag == "1A" else "cove") / (key + ".json")
                    ).read_bytes()
                )
                if tag == "2D":
                    require(
                        key.endswith(values[0]) and digest(values[2]) == values[1],
                        "changed return",
                    )
                    values = values[2]
                get.batch = values
            value = get.batch[index]
        elif tag == "3A":
            value = json.loads((root / "hill/window" / (key + ".json")).read_bytes())
        else:
            value = json.loads((root / key / (digest(q) + ".json")).read_bytes())
            require(value["q"] == q, "unmatched dispatch")
            # Fully deterministic request regenerated from the same schedule.
            del value["q"]
        raw = encode([tag, digest([key, index, q]), value])
        require(
            b"/tmp/" not in raw and b"/home/" not in raw and len(raw) < 250000,
            "unpublishable proof",
        )
        archive.append(raw + b"\n")
        return value | {"q": q} if tag == "1C" else value

    h, rows = calculate(get)
    out.mkdir(parents=True)
    body = lzma.compress(b"".join(archive), preset=4)
    (out / "play.jsonl.xz").write_bytes(body)
    h["receipts"] = [len(archive), sha(body)]
    h["tables"] = [
        save(out, k, v, compress=k == "posts") for k, v in zip(NAMES, rows, strict=True)
    ]
    (out / "evidence.json").write_bytes(encode(h) + b"\n")
    return h["tables"]


def unpack(folder):
    with lzma.open(folder / "play.jsonl.xz", "rb") as f:
        for s in f:
            yield json.loads(s)


def verify(folder=PUBLIC):
    h = json.loads((folder / "evidence.json").read_bytes())
    total, key = h.pop("receipts")
    manifest = h.pop("tables")
    require(
        total == sum(COUNTS.values())
        and sha((folder / "play.jsonl.xz").read_bytes()) == key,
        "receipt hash",
    )
    cursor = unpack(folder)

    def get(tag, k, i, q):
        t, stamp, value = next(cursor)
        require((t, stamp) == (tag, digest([k, i, q])), "missing or forged schedule")
        return value | {"q": q} if t == "1C" else value

    info, expected = calculate(get)
    require(next(cursor, None) is None and h == info, "source or coverage changed")
    for name, rows, (filename, n, hashval) in zip(
        NAMES, expected, manifest, strict=True
    ):
        require(
            filename == name + ".csv" + (".gz" if name == "posts" else "")
            and n == len(rows)
            and sha((folder / filename).read_bytes()) == hashval
            and data(folder / filename)
            == [
                {k: str(x) if x is not None else "" for k, x in a.items()} for a in rows
            ],
            name + " did not reproduce",
        )
    return manifest


def run(root, workers, door, shade):
    require(
        1 <= workers <= 16 and not root.resolve().is_relative_to(ROOT.resolve()),
        "physical cores and external work directory required",
    )
    root.mkdir(parents=True, exist_ok=True)
    kit = gear.summon(root)
    dest = root / "wizard.json"
    if not dest.exists():
        dest.write_bytes(encode(kit))
    require(kit == json.loads(dest.read_bytes()), "ritual drift")
    kennel.run(shade, root / "camp", workers)
    shore.run(door, root, workers)
    (root / "hill").mkdir(exist_ok=True)
    hill.run(root / "hill", workers)
    gate.live(root, workers)


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    mode = cli.add_mutually_exclusive_group()
    mode.add_argument("--verify", type=Path, default=PUBLIC)
    mode.add_argument("--publish", nargs=2, type=Path)
    mode.add_argument("--run", nargs=3, type=Path, metavar=("ROOT", "DOOR", "SHADE"))
    cli.add_argument("--workers", type=int, default=8)
    opt = cli.parse_args()
    if opt.run:
        run(opt.run[0], opt.workers, *opt.run[1:])
    elif opt.publish:
        print(publish(*opt.publish))
    else:
        print(verify(opt.verify))
