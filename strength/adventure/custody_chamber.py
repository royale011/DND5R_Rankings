"""Cross-check reuse of a single H8 combat after a paired recovery.
Only rolls through H8's attack, save, damage and initiative helpers change.
All prior rolls, climbing checks, death saves and tie selectors stay paired.
"""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import custody_repeat as repeat
from . import fork_audit as audit
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import digest, verify_bundle

DRAWS = range(828300001, 828300129)


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "outside only")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    codes = {}
    for k, h in load(root / "repeat", "links").items():
        path = root / "repeat" / "programs" / h
        verify_bundle(path, h)
        files = opened(path)
        repeat.f.change(
            files,
            "adventure/ambush_turns.mjs",
            [
                (
                    "face(deal.seed,n,'den',which,",
                    "face(boss?deal.chamberSeed:deal.seed,n,'den',which,",
                )
            ],
        )
        codes[k] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed chamber")
    return codes


def entries(root):
    # Choose by a shared arrival only, never by a win at the next encounter.
    pairs = {}
    for key in ("aid-main", "aid-2"):
        rows = load(root / "repeat", key)
        pairs[key] = {
            r["q"]["repeat"]: r
            for r in rows
            if r["q"]["restart"] == "rise"
            and r["q"]["ground"] == "guard"
            and r["chief"] == "shaft"
        }
    shared = sorted(set.intersection(*(set(d) for d in pairs.values())))
    require(shared, "no shared entry")
    return {k: t[shared[0]] for k, t in pairs.items()}


def requests(x):
    return [dict(x["q"], chamberSeed=n) for n in DRAWS]


def run(root, n):
    out = root / "rear"
    codes = bind(root, out)
    for key, base in entries(root).items():
        repeat.c.launch(out, key, codes[key], requests(base), n)


def check(test):
    root = test.root
    codes = bind(root, root / "rear")
    test.verify("rear", codes)
    records = []
    for key, base in entries(root).items():
        d = (
            root
            / "rear"
            / "programs"
            / codes[key]
            / "adventure"
            / "ambush-binding.json"
        )
        floor = {tuple(t) for t in json.loads(d.read_bytes())["floor"]["h8"]}
        for y in test.batch("rear", key, requests(base)):
            require(
                all(
                    y[k] == base[k]
                    for k in (
                        "road",
                        "contact",
                        "exit",
                        "west",
                        "look",
                        "h6",
                        "cargo",
                    )
                ),
                "earlier chamber changed",
            )
            first = next(
                i
                for i, (ts, e) in enumerate(y["roomLog"])
                if e["action"] == "inner-entry" and e.get("room") == "h8"
            )
            require(
                y["roomLog"][: first + 1] == base["roomLog"][: first + 1],
                "different H8 start",
            )
            # The fork stores the later loss of the driver on the meeting
            # record at the instant the survivors actually start back.
            at = y["roomLog"][first][0]
            current = dict(y["meeting"])
            late = current.pop("survivorsOnly", None)
            require(
                current == base["meeting"]
                and [leg for leg in y["legs"] if leg["at"] <= at]
                == [leg for leg in base["legs"] if leg["at"] <= at],
                "different party at entry",
            )
            if late is not None:
                driver = current["member"]
                require(
                    late is True
                    and next(row[2] for row in y["crew"] if row[0] == driver)
                    and any(
                        leg["at"] > at
                        and leg["from"] == "threshold"
                        and leg["to"] == "junction"
                        and driver not in leg["roster"]
                        for leg in y["legs"]
                    ),
                    "unproved loss after entry",
                )
            q = y["q"]
            audit.interior.path_check(
                q["grid"], floor, [r for _, r in y["roomLog"] if r.get("room") == "h8"]
            )
            records.append(
                {
                    "side": "full" if key == "aid-main" else "ref",
                    "repeat": q["repeat"],
                    "draw": q["chamberSeed"],
                    "at": y["roomLog"][first][0],
                    "life": audit.status(y),
                    "cargo": int(bool(y["cargo"])),
                    "hostage": int(y["delivered"]),
                    "reason": audit.outcome(y),
                    "prior": digest(base),
                    "trace": digest(y),
                }
            )
    return records


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
