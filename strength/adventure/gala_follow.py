"""Paired continuations. No observer may substitute a completed exit for an unplayed route."""

import json
import lzma
import sys
from collections import Counter, defaultdict
from fractions import Fraction as F
from pathlib import Path

from strength.adventure import grid_policy as grid
from strength.adventure import repeated_scoring as tree
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode, verify_bundle

if __package__:
    from . import gala_consent_report as guest
    from . import gala_continuation as trial
else:
    import gala_consent_report as guest
    import gala_continuation as trial

PUBLIC = ROOT / "docs/work-notes/gala-choices-20261225"
TAPE = "late.jsonl.xz"
PLANS = {
    "skip": "base",
    "skip-kit": "base-kit",
    "skip-cache": "base-cache",
    "ward": "base",
    "ward-kit": "base-kit",
}
SITE = tree.Site.repeat("intercept", trial.REPEATS)
DESIGN = tree.Design((SITE,))


def equality(x, y):
    def initial(v):
        shell = v["storage"]
        e = v["q"]["expedition"]
        gift = v.get("gift")
        if gift:
            require(
                gift["spent"] is None or gift["spent"][0] >= trial.TURN,
                "gift already used",
            )
        return [
            v["responseLog"],
            v["check"],
            e.get("ward"),
            e["prep"],
            {
                k: shell[k]
                for k in (
                    "events",
                    "contacts",
                    "contact",
                    "armor",
                    "fitted",
                    "heard",
                    "lastLook",
                )
            },
            shell["response"]["journal"],
            gift | {"spent": None} if gift else None,
            [s for s in v["transitions"] if s[0] < trial.TURN],
            [s for s in e["night"]["steps"] if s[0] <= trial.TURN],
        ]

    a, b = initial(x), initial(y)
    require(a == b, "moved preparation or gift")
    return digest(a)


def leaf(v):
    p = v["award"]
    hand, free = p["handoff"], p["free"]
    require(
        p["rankEligible"] is False
        and hand in (0, 75, None)
        and free in (0, 25, None)
        and bool(p["event"] is not None) == (hand == 75)
        and p["total"]
        == ((hand + free) if hand is not None and free is not None else None),
        "invented result",
    )
    return F((hand or 0) + (free or 0), 100), F(
        (hand if hand is not None else 75) + (free if free is not None else 25), 100
    )


def earlier():
    path = guest.PUBLIC / guest.TAPE
    require(
        sha(path.read_bytes())
        == json.loads((guest.PUBLIC / "evidence.json").read_bytes())["tape"],
        "changed entrance",
    )
    out = {}
    with lzma.open(path) as f:
        for name, key, v in map(json.loads, f):
            out[name, key] = v
    require(len(out) == 3712, "missing arrival")
    return out


def summary(series):
    rows = []
    for (g, p, case, role), seeds in sorted(series.items()):
        edges = []
        for seed, choices in sorted(seeds.items()):
            name = "ward" if role == "ward-kit" else role

            def path(k, choices=choices):
                return tree.Node("intercept", tuple(choices[k]))

            edges.append(tree.Pair(seed, path(name), path(PLANS[role])))
        require(len(edges) == 8, "missing start")
        for batch, part in (("a", edges[:4]), ("b", edges[4:]), ("all", edges)):
            sample = tree.cohort(DESIGN, [p.seed for p in part], part)

            def points(attr, sample=sample):
                return str(sum(getattr(item, attr) for item in sample) / len(sample))

            rows.append(
                {
                    "grid": g,
                    "gift": p,
                    "case": case,
                    "role": role,
                    "batch": batch,
                    "openings": len(sample),
                    "perOpening": trial.REPEATS,
                    "confirmed": points("confirmed"),
                    "min": points("low"),
                    "max": points("high"),
                }
            )
    return rows


def assess(load, count=trial.REPEATS):
    histories = guest.old_records()
    parents = earlier()
    sessions = Counter()
    labels = {}
    counts = defaultdict(Counter)
    series = defaultdict(lambda: defaultdict(lambda: defaultdict(list)))
    lanes = {g: {} for g in grid.MODES}
    tables = guest.prior.old.previous.PUBLIC / "party.csv.gz"
    ref = {
        (int(z["seed"]), int(z["repeat"]), z["mode"], z["plan"], z["arm"]): z
        for z in data(tables)
    }
    paid = {}
    for key, case, arm, prev, q, call, label, b, after in trial.variants(count):
        seed, n, g, p = key
        tag = trial.tag(label)
        code = load(tag, digest(b), b)
        require(
            code["q"] == b
            and not code["rankEligible"]
            and code["driver"] == digest(trial.guest.driver(label))
            and labels.setdefault(tag, code["edition"]) == code["edition"],
            "unverified session",
        )
        sessions[tag] += 1
        early = parents[trial.guest.tag(prev), digest(q)] | {"q": q}
        start = equality(early, code)
        old = histories[digest(call)]
        guest.phase(code, old, case)
        ac = b["expedition"]["actualArmor"]
        note = None
        try:
            guest.checks.terminal(
                (key, *after, code), ref[(*key, guest.prior.old.reference(arm, ac))]
            )
        except grid.RangeConflict as fault:
            note = str(fault)
        group = (seed, n, p, case, arm)
        require(group not in lanes[g], "duplicate draw")
        lanes[g][group] = note
        failed = bool(guest.checks.events(old, "shout"))
        low, high = leaf(code)
        receipt = tree.Leaf(
            digest([tag, group, g, code["award"], code["body"]]), low, high
        )
        branch = tree.Edge(n - 1, start, receipt)
        for role, other in PLANS.items():
            if arm in ("ward" if role == "ward-kit" else role, other):
                series[g, p, case, role][seed][arm].append(branch)
        own = code["award"]
        early_award = early["award"]
        gained = int(own["handoff"] == 75)
        action = (code.get("gift") or {}).get("spent")
        paid[g, seed, n, p, case, arm] = (gained, own["free"], ac, failed)
        values = Counter(
            n=1,
            handoff=gained,
            held=int(own["free"] == 0),
            clear=int(own["free"] == 25),
            partial=int(low != high),
            noEarlierHearing=int(not guest.checks.events(early, "appeal")),
            fromShout=int(failed),
            whenShout=int(failed and gained),
            old=int(early_award["handoff"] == 75),
            used=int(action is not None),
            sameSecond=int(bool(action and action[0] == trial.TURN)),
        )
        for event in ("all", case):
            for seat in ("all", arm):
                counts[g, p, event, seat].update(values)
    require(len(paid) == 896 * count, "missing starts")
    require(
        all(
            len(s) == count
            for x in series.values()
            for d in x.values()
            for s in d.values()
        ),
        "unmatched branches",
    )

    def check(mode, key, issue):
        grid.consistent(issue is None, str(issue))

    geo = grid.choose(lanes, check)
    paired = defaultdict(Counter)
    for (g, seed, i, p, case, arm), (a, free, ac, failed) in paid.items():
        if g != "square":
            continue
        b, _, other, stopped = paid["alternating", seed, i, p, case, arm]
        require((ac, failed) == (other, stopped), "changed setup")
        paired[case, arm].update(
            n=1,
            both=a * b,
            primaryOnly=a * (1 - b),
            alternateOnly=b * (1 - a),
            neither=(1 - a) * (1 - b),
        )
    groups = [
        dict(grid=k[0], gift=k[1], case=k[2], arm=k[3], **c)
        for k, c in sorted(counts.items())
    ]
    ruler = [dict(case=case, arm=arm, **z) for (case, arm), z in sorted(paired.items())]
    return {
        "rankEligible": False,
        "distance": geo,
        "versions": labels,
        "sizes": dict(sessions),
    }, {
        "branches": groups,
        "rulers": ruler,
        "net": summary(series) if count == trial.REPEATS else [],
    }


def meta(root):
    refs = (
        Path(__file__),
        Path(trial.__file__),
        Path(guest.__file__),
        Path(tree.__file__),
    )
    return {
        "schema": "museum-retained-v1",
        "intercept": trial.TURN,
        "draws": trial.REPEATS,
        "tape": sha((root / TAPE).read_bytes()),
        "source": sha((guest.PUBLIC / "evidence.json").read_bytes()),
        "programs": {k.name: sha(k.read_bytes()) for k in refs},
    }


def publish(root, out):
    require(
        not out.exists() and not out.resolve().is_relative_to(ROOT.resolve()),
        "new external location",
    )
    out.mkdir()
    with lzma.open(out / TAPE, "wb", preset=5) as fp:

        def read(tag, key, q):
            record = json.loads((root / tag / (key + ".json")).read_bytes())
            require(record.pop("q") == q, "prior mismatch")
            fp.write(encode([tag, key, record]) + b"\n")
            return record | {"q": q}

        header, sheets = assess(read)
    for tag, code in header["versions"].items():
        verify_bundle(root / "museum-code" / code, code)
        require(
            header["sizes"][tag] == len(list((root / tag).glob("*.json")))
            and (root / (tag + ".mjs")).read_text()
            == trial.guest.driver("bay-" + tag.split("-", 1)[1]),
            "unknown steps",
        )
    header.update(meta(out))
    header["files"] = [save(out, k, t) for k, t in sheets.items()]
    (out / "evidence.json").write_bytes(encode(header) + b"\n")
    print(header["sizes"], header["distance"])


def verify(root=PUBLIC):
    header = json.loads((root / "evidence.json").read_bytes())
    files = header.pop("files")
    require(
        {p.name for p in root.iterdir()}
        == {TAPE, "evidence.json", *(f[0] for f in files)},
        "unexpected result",
    )
    with lzma.open(root / TAPE) as fp:

        def read(tag, key, q):
            prep, case, row = json.loads(next(fp))
            require((prep, case) == (tag, key) and "q" not in row, "bad entry")
            return row | {"q": q}

        h, sheets = assess(read)
        require(not fp.read(1) and h | meta(root) == header, "different payment")
    for (k, t), (f, n, s) in zip(sheets.items(), files, strict=True):
        require(
            f == k + ".csv"
            and n == len(t)
            and sha((root / f).read_bytes()) == s
            and data(root / f) == [{a: str(b) for a, b in z.items()} for z in t],
            "different total",
        )
    return h["distance"]


if __name__ == "__main__":
    args = list(map(Path, sys.argv[1:]))
    if len(args) == 2:
        publish(*args)
    else:
        print(verify(*args))
