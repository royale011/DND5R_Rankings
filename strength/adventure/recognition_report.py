"""Paired, full-denominator observations. No ranking or best-of-seed route."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import courier_audit as air
from . import courier_replay as old
from . import courier_report as courier
from . import grid_policy as grid
from . import recognition_archive as archive
from . import recognition_audit as audit
from . import recognition_carry as carry
from . import recognition_sources as parent
from . import recognition_trials as trial
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import encode

PUBLIC = trial.PUBLIC
KEYS = ("grid", "team", "seat", "plan", "seed")
CASES = (("hand", "compare"), *trial.CASES)
CARGO = ("arrived", "took", "down", "atCove", "installed", "shapeUses")
METRICS = (
    "firstAction",
    "finish",
    "contact",
    "stage",
    "installed",
    "dead",
    "down",
    "fourth",
    "fifth",
)


def describe(k):
    return dict(
        zip(KEYS, k, strict=True), batch="prior" if k[4] < 350000000 else "check"
    )


def record(k, errors, verify, *args):
    try:
        return verify(*args)
    except grid.RangeConflict as e:
        errors[k[0]][k[4]].append(str(e))
        return None


def fixed(files, errors):
    control = parent.baseline()
    results = {}
    count = 0
    for k, j, r in archive.restore(files, "trial"):
        seed = k[:5]
        src, token, original = control[seed]
        require(
            token and parent.prefix(seed, r) == token and k not in results,
            "different pre-entry history",
        )
        if k[-2:] == trial.CASES[0]:
            prior = (*seed, "hand", "compare")
            require(prior not in results, "duplicate original")
            original_q = {
                **j[-1],
                "policy": {
                    n: a for n, a in j[-1]["policy"].items() if n != "appearance"
                },
                "world": {
                    **j[-1]["world"],
                    "situation": {
                        n: a
                        for n, a in j[-1]["world"]["situation"].items()
                        if n != "appearance"
                    },
                },
            }
            results[prior] = record(k, errors, audit.check, prior, original_q, original)
        results[k] = record(k, errors, audit.check, k, j[-1], r)
        count += 1
    require(count == 1557 and len(results) == 2076, "missing contrast")
    cases = []
    index = {}
    for k, (src, eligible, _) in sorted(control.items()):
        for route, appearance in CASES:
            match = results.pop((*k, route, appearance)) if eligible else None
            row = {
                **describe(k),
                "source": src,
                "entered": int(bool(eligible)),
                "route": route,
                "appearance": appearance,
            }
            row.update({n: match[n] if match else "" for n in METRICS})
            if not eligible:
                row.update(stage="no-entry", installed=0)
            index[(*k, route, appearance)] = row
            cases.append(row)
    require(not results, "orphan experiment")
    differences = []
    groups = []
    for k in sorted(control):
        m, _, seat, _, seed = k
        if seat == "Ref":
            continue
        for route, appearance in CASES:
            role = index[(*k, route, appearance)]
            ref = index[m, "fixed", "Ref", "owl", seed, route, appearance]
            if role["installed"] == "" or ref["installed"] == "":
                continue
            differences.append(
                {
                    **describe(k),
                    "route": route,
                    "appearance": appearance,
                    "entered": role["entered"],
                    "referenceEntered": ref["entered"],
                    "installed": role["installed"],
                    "reference": ref["installed"],
                    "net": role["installed"] - ref["installed"],
                }
            )
    if not any(x for by_seed in errors.values() for x in by_seed.values()):
        for group, rows in clustered(differences, ("route", "appearance")):
            groups.append(
                {
                    **group,
                    **total(
                        rows,
                        (
                            "entered",
                            "referenceEntered",
                            "installed",
                            "reference",
                            "net",
                        ),
                    ),
                }
            )
    return {
        "fixed.csv": csv(cases),
        "pairs.csv": csv(differences),
        "fixed-groups.csv": csv(groups) if groups else b"",
    }


def clustered(rows, names=()):
    index = defaultdict(list)
    columns = ("grid", "team", "seat", "plan", "batch", *names)
    for x in rows:
        index[tuple(x[n] for n in columns)].append(x)
    for k, v in sorted(index.items()):
        require(len(v) == len({r["seed"] for r in v}) == 64, "incomplete cohort")
        yield dict(zip(columns, k, strict=True), n=len(v)), v


def total(rows, cols):
    return {n: sum(x[n] for x in rows) for n in cols}


def body(r):
    b = r["carrierTest"]["room"]
    opposition = [e for e in b["events"] if e["op"] == "opposition"]
    check = next(
        (x for x in b["room"]["tape"] if x[2:5] == ["save", "wizard", "breath"]), None
    )
    return b["arrived"], opposition[0]["point"], int(check[10]) if check else ""


def mixed(files, errors):
    root = courier.PUBLIC
    patch = (root / "clearance.json").read_bytes()
    require(
        sha(patch)
        == json.loads((root / "summary.json").read_bytes())["files"]["clearance.json"],
        "unstamped correction",
    )
    earlier = {}
    for k, _, r in old.revised(parent.signed(root, "courier"), patch, Counter()):
        if k[-1] == "search":
            earlier[k] = (air.prefix(r), body(r), courier.summarize(r))
    require(len(earlier) == 650, "missing flight")
    outside = {}
    for k, _, r in courier.archive.restore(parent.signed(root, "outside"), "outside"):
        x = courier.summarize(r)
        require(
            not r["route"]["join"]
            and not x["arrived"]
            and not x["installed"]
            and x["end"] in ("declined", "seen-in-B6"),
            "later decision reached",
        )
        outside[k[:-1]] = x
    require(len(outside) == 82, "missing outside controls")
    adjusted = {}
    for k, j, r in archive.restore(files, "damage"):
        require(
            air.prefix(r) == earlier[k][0] and body(r) == earlier[k][1],
            "first exposure changed before any new signal",
        )
        adjusted[k] = record(k, errors, carry.damage, k[0], j, r)
    held = {}
    for k, j, r in archive.restore(files, "hands"):
        prefix, before, then = earlier.pop(k)
        require(air.prefix(r) == prefix, "different party at departure")
        result = record(k, errors, carry.verify, k[0], j, r)
        update = adjusted.pop(k)
        if result is not None and update is not None:
            entry, position, save = body(r)
            require(entry == before[0], "different starting state")
            held[k[:-1]] = (
                then,
                result,
                update,
                int(position == before[1]),
                before[2],
                save,
            )
    require(not adjusted, "unpaired observations")
    require(not earlier, "unpaired carried gem")
    rows = []
    for original in parent.receipt.read_prior(root, "delivery"):
        if original["order"] != "search":
            continue
        m, seat, plan, seed = (
            original["grid"],
            original["seat"],
            original["plan"],
            int(original["seed"]),
        )
        k = m, "mixed", seat, plan, seed
        ready = int(original["first"])
        common = oldsave = newsave = ""
        if k in held:
            a, b, c, common, oldsave, newsave = held.pop(k)
            require(
                ready and all(int(original[x]) == a[x] for x in CARGO),
                "wrong coupled flight",
            )
        elif k in outside:
            a = outside.pop(k)
            require(
                ready and all(int(original[x]) == a[x] for x in CARGO),
                "earlier stop changed",
            )
            b = {**a, "stowed": 0, "reshaped": 0}
            c = {**a, "learned": 0, "adjusted": 0}
        else:
            if ready:
                require(errors[m][seed], "missing departure")
                continue
            a = b = {x: 0 for x in (*CARGO, "stowed", "reshaped")}
            c = {**a, "learned": 0, "adjusted": 0}
        rows.append(
            {
                **describe(k),
                "first": ready,
                "sameFirstPosition": common,
                "owlSave": oldsave,
                "handSave": newsave,
                **{"aware_" + x: c[x] for x in (*CARGO, "learned", "adjusted")},
                "aware_gained": int(c["installed"] > a["installed"]),
                "aware_lost": int(c["installed"] < a["installed"]),
                "handsOverAware": int(b["installed"] > c["installed"]),
                "awareOverHands": int(b["installed"] < c["installed"]),
                **{"owl_" + x: a[x] for x in CARGO},
                **{x: b[x] for x in (*CARGO, "stowed", "reshaped")},
                "gained": int(b["installed"] > a["installed"]),
                "lost": int(b["installed"] < a["installed"]),
            }
        )
    require(not held and not outside, "unknown policy")
    groups = []
    if len(rows) == 1024:
        for item, cohort in clustered(rows):
            groups.append(
                {
                    **item,
                    **total(
                        cohort,
                        (
                            "first",
                            *("owl_" + key for key in CARGO),
                            *(
                                "aware_" + key
                                for key in (
                                    *CARGO,
                                    "learned",
                                    "adjusted",
                                    "gained",
                                    "lost",
                                )
                            ),
                            "handsOverAware",
                            "awareOverHands",
                            *CARGO,
                            "stowed",
                            "reshaped",
                            "gained",
                            "lost",
                        ),
                    ),
                    "sameFirstPosition": sum(
                        x["sameFirstPosition"] == 1 for x in cohort
                    ),
                    "saveFlips": sum(x["owlSave"] != x["handSave"] for x in cohort),
                }
            )
    return {"hands.csv": csv(rows), "hands-groups.csv": csv(groups) if groups else b""}


def chapter():
    evidence = courier.source()
    for lang in ("src", "cn"):
        data = json.loads(
            (
                ROOT / ("5etools-" + lang) / "data/adventure/adventure-drde-bts.json"
            ).read_bytes()
        )
        rooms = data["adventureData"][0]["data"][1]["entries"][7]["entries"][6][
            "entries"
        ]
        texts = {
            k: next(
                x for x in rooms[n]["entries"] if type(x) is dict and x.get("id") == k
            )
            for n, k in ((6, "2d5"), (8, "2dc"), (13, "2e9"), (13, "2ea"))
        }
        evidence["observation-" + lang] = {
            key: sha(encode(text)) for key, text in texts.items()
        }
    return evidence


def render(load):
    errors = {m: {s: [] for s in trial.source.seeds()} for m in grid.MODES}
    data = {}
    for label in ("trial", "hands", "damage"):
        data.update(load(label))
    data.update(fixed(data, errors))
    data.update(mixed(data, errors))

    def review(m, k, problems):
        grid.consistent(not problems, str(problems))

    decision = grid.choose(errors, review)
    data["summary.json"] = encode(
        {
            "rankEligible": False,
            "grid": decision,
            "runs": {"trial": 1557, "hands": 650, "damage": 650},
            "source": chapter(),
            "ancestors": {
                p.name: sha((p / "summary.json").read_bytes())
                for p in (
                    trial.source.PUBLIC,
                    trial.druid.PUBLIC,
                    trial.rescue.PUBLIC,
                    courier.PUBLIC,
                )
            },
            "code": {
                p.name: sha(p.read_bytes())
                for p in sorted(HERE.glob("recognition_*"))
                if p.is_file()
            },
            "files": {n: sha(b) for n, b in data.items()},
        }
    )
    return data


def verify(root=PUBLIC):
    data = render(lambda name: parent.signed(root, name))
    require(
        set(data) == {f.name for f in root.iterdir()}
        and all((root / k).read_bytes() == v for k, v in data.items()),
        "record mismatch",
    )
    return json.loads(data["summary.json"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--generate", nargs=2, type=Path)
    a = p.parse_args()
    if a.generate:
        src, dst = a.generate
        require(
            not dst.exists() and not dst.resolve().is_relative_to(ROOT),
            "new external output only",
        )
        data = render(lambda n: archive.pack(src / n, n))
        for k, v in data.items():
            write(dst / k, v)
        print(json.loads(data["summary.json"])["grid"])
    else:
        print(verify()["grid"])
