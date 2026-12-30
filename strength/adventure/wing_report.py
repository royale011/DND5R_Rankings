"""Compare entire openings. Counterfactuals never become extra attempts."""

import argparse
import csv as spreadsheet
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

from . import dens_grid as board
from . import grid_policy as grid
from . import wing_catalog as catalog
from . import wing_count as audit
from . import wing_ledger as ledger
from . import wing_staff as staff
from . import wing_trials as bard
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .treasury_sight import site
from .validation import digest, encode

PUBLIC = bard.PUBLIC
SAFE = {"cove", "vane", "square"}
PROGRAMS = ledger.MODULES
# This signed study covers the cove. Later museum modules also use wing_*
# and have their own source checks in roving_report.pins.
CHECKERS = (
    "wing_audit.py",
    "wing_care.py",
    "wing_catalog.py",
    "wing_count.py",
    "wing_edition.py",
    "wing_ledger.py",
    "wing_measure.py",
    "wing_muster.py",
    "wing_posts.py",
    "wing_report.py",
    "wing_reserve.py",
    "wing_sensor.py",
    "wing_staff.py",
    "wing_team.py",
    "wing_transfer.py",
    "wing_trials.py",
)
SIZES = {
    "bard": 624,
    "muster": 1928,
    "transfer": 646,
    "sensor": 256,
    "reserve": 128,
    "care": 128,
    "posts": 66,
}


def vicinity(m):
    # Inspect a one-square change of the reported displacement and preserve
    # the chosen passenger offset. No probability model for such an error.
    rows = []
    for where in ("cove", "trail-30", "trail-60", "trail-65"):
        for dx, dy in product((-5, 0, 5), repeat=2):
            primary = [160 + dx, 90 + dy, 0]
            guest = [primary[0] + 5, *primary[1:]]
            feet = board.span(m, site(where), primary)
            rows.append(
                {
                    "grid": m,
                    "fromSite": where,
                    "east": dx,
                    "south": dy,
                    "feet": feet,
                    "outside": int(feet > 500),
                    "casterBlocked": int(board.wall(primary)),
                    "otherBlocked": int(board.wall(guest)),
                }
            )
    return rows


def context(n, r):
    if n == "sensor":
        return r
    if n in ("reserve", "care"):
        return r["retry"]
    return r.get("visit")


def count(n, r):
    visit = context(n, r)
    field = r.get("route")
    if n == "bard":
        a = r["source"]
        field = a["probe"]
        origin = a["first"]
        physical = bool(a["retreat"]["seen"])
        home = bool(a["retreat"]["jump"])
        marked = False
        report = False
        stage = r["trip"]["stage"]
    elif n == "sensor":
        origin = visit.get("first", visit)["prior"]
        physical = bool(origin.get("next", {}).get("eye", {}).get("picture"))
        home = False
        marked = False
        report = bool(origin.get("next", {}).get("relay"))
        stage = origin["stop"]
    else:
        origin = r["first"]
        physical = bool(field and field["picture"])
        home = bool(
            field and field["location"] == "cove" and field["join"] and field["hp"]
        )
        marked = bool(field and field.get("marks"))
        report = bool(field and field["outcome"] == "reported")
        stage = field["outcome"] if field else "early-" + origin["stop"]
    active = False
    alarm = False
    again = False
    installed = False
    people = []
    if visit:
        base = visit.get("first", visit)
        active = bool(base["after"])
        start = base["prior"]
        alarm = bool(start.get("next", {}).get("departure", {}).get("heard"))
        again = "first" in visit
        if active:
            stage = visit["after"]["stage"]
            end = visit["after"]["end"]
            people = end["people"]
            installed = stage == "installed"
            require(
                installed
                == (
                    end["gems"] == [["B6-gem", "vane", None], ["B13-gem", "vane", None]]
                ),
                "missing installation",
            )
        else:
            stage = start.get("last", {}).get("stage", start["stop"])
    safe = sum(t[1] in SAFE and not t[3] for t in people)
    dead = sum(t[3] for t in people)
    return stage, {
        "openingReturned": int(origin["stop"] == "returned"),
        "saw": int(physical),
        "scoutBack": int(home),
        "marked": int(marked),
        "report": int(report),
        "down": int(bool(field and field.get("outcome") == "down")),
        "awokeRisk": int(alarm),
        "contact": int(active),
        "nextDecision": int(again),
        "reenter": int(again and bool(visit["after"]["departed"])),
        "firstInstalled": int(installed and not again),
        "laterInstalled": int(installed and again),
        "installed": int(installed),
        "safe": safe,
        "dead": dead,
        "left": len(people) - safe - dead,
    }


def chain(m, items):
    # An entire opening may enter the fallback exactly once, never after a
    # different outcome is known. Ignore only the program's initial seal.
    links = []
    expected = set()
    for (n, role, label, seed), (_, r) in items.items():
        if n != "reserve":
            continue
        prior = items["transfer", role, "survey", seed][1]
        direct = items["sensor", role, "eye", seed][1]
        original = direct.get("first", direct)["prior"]

        def comparable(x):
            return {
                k: v
                for k, v in x.items()
                if k not in ("initial", "label", "seed", "next", "last")
            } | {"initial": {k: v for k, v in x["initial"].items() if k != "prior"}}

        require(
            r["route"] == prior["route"]
            and comparable(r["first"])
            == comparable(prior["first"])
            == comparable(original),
            "changed first leg",
        )
        probe = r["route"]
        arm = probe["outcome"] if probe else "earlier"
        require(not (prior["visit"] and r["retry"]), "two contradictory trips")

        def label_for(x):
            return x["after"]["stage"] if x and x["after"] else "not-reached"

        a = label_for(direct)
        b = label_for(prior["visit"])
        follow = label_for(r["retry"])
        resolved = prior["visit"] or r["retry"]
        cure = {}
        wounded = arm == "back-without-view"
        for name in ("wait", "first", "second", "third"):
            if not wounded:
                continue
            key = "care", role, name, seed
            expected.add(key)
            t = items[key][1]
            require(
                t["route"] == probe
                and comparable(t["first"]) == comparable(prior["first"])
                and t["retry"]
                and r["retry"],
                "different patient",
            )
            cure[name] = t
        links.append(
            {
                "grid": m,
                "seed": seed,
                "stop": arm,
                "eye": a,
                "flight": b,
                "retry": follow,
                "both": label_for(resolved),
                "equalWait": label_for(cure["wait"]["retry"]) if wounded else "",
                "rank1": label_for(cure["first"]["retry"]) if wounded else "",
                "rank2": label_for(cure["second"]["retry"]) if wounded else "",
                "rank3": label_for(cure["third"]["retry"]) if wounded else "",
                "withCare": label_for(cure["first"]["retry"] if wounded else resolved),
                "before": probe["hp"] if wounded else "",
                "after": cure["first"]["care"]["newHP"] if wounded else "",
                "slot4": probe["after"][3] if probe else "",
                "eyeFallback": int(bool(r["retry"])),
            }
        )
    require(
        len(links) == 64 and expected == {k for k in items if k[0] == "care"},
        "missing care control",
    )
    return links


def match(m, items):
    rows = []
    for (n, role, plan, seed), (_, r) in items.items():
        if n != "transfer":
            continue
        trial = "survey" if plan == "missing" else plan
        check = items["muster", role, trial, seed][1]
        require(r["first"]["stop"] == check["first"]["stop"], "different guide")
        z = r["route"]
        earlier = check["route"]
        if not z:
            continue
        require(
            z["before"] == earlier["before"]
            and z["join"] == earlier["join"]
            and z["hides"][:1] == earlier["hides"][:1],
            "different approach",
        )
        require(
            bool(z["picture"]) == bool(earlier["picture"]), "different initial view"
        )
        if plan == "missing":
            other = items["transfer", role, "survey", seed][1]["route"]
            require(
                z["marks"] == other["marks"]
                and z["legs"] == other["legs"]
                and not r["visit"]
                and other["picture"]["report"]["bearing"],
                "free coordinates",
            )
        rows.append(
            {
                "grid": m,
                "seat": role,
                "plan": plan,
                "seed": seed,
                "saw": int(bool(z["picture"])),
                "shortStop": earlier["outcome"],
                "surveyStop": z["outcome"],
                "shortHP": earlier["hp"],
                "surveyHP": z["hp"],
                "shortAt": earlier["at"],
                "surveyAt": z["at"],
                "relay": int(bool(r["visit"])),
                "outcome": count(n, r)[0],
            }
        )
    return rows


def responses(m, group):
    rows = []
    expected = set()
    for (n, role, plan, seed), (_, parent) in group.items():
        if n != "transfer" or plan == "missing" or not parent["route"]:
            continue
        base = parent["route"]
        if base["outcome"] not in ("seen-in-B2", "seen-in-B6"):
            continue
        room = base["outcome"].split("-")[-1]
        for control in (("ordinary", "heard") if room == "B2" else ("ordinary",)):
            key = ("posts", role, plan + "-" + control, seed)
            expected.add(key)
            trial = group[key][1]
            actual = trial["route"]
            clue = actual["sightings"][0]
            require(
                clue["post"] == room
                and clue["i"] == base["i"]
                and clue["at"] == base["at"]
                and clue["tolerate"]
                and base["legs"] == actual["legs"][: len(base["legs"])]
                and base["hides"] == actual["hides"][: len(base["hides"])],
                "different observation or changed approach",
            )
            if control == "heard":
                require(
                    actual["outcome"] == "seen-in-B6"
                    and not trial["visit"]
                    and actual["sightings"][-1]["post"] == "B6"
                    and not actual["sightings"][-1]["tolerate"],
                    "reused concealment",
                )
            stage, stats = count(n, trial)
            rows.append(
                dict(
                    grid=m,
                    seat=role,
                    plan=plan,
                    seed=seed,
                    post=room,
                    control=control,
                    earliest=clue["at"],
                    scout=actual["outcome"],
                    outcome=stage,
                    **stats
                )
            )
    require(
        expected == {k for k in group if k[0] == "posts"}, "filtered by later success"
    )
    return rows


def link_parents(data):
    for n in ("transfer", "sensor", "reserve", "care", "posts"):
        child = data[n][0]
        for h in child["info"][1]:
            f = child["parents"]
            if n == "reserve":
                for j, label in ((4, "sensor"), (5, "transfer")):
                    require(
                        f[h[j]] == data[label][0]["programs"][h[j]], "changed fallback"
                    )
            else:
                label = {"care": "reserve", "posts": "transfer"}.get(n, "muster")
                require(
                    f[h[4]] == data[label][0]["programs"][h[4]],
                    "changed source manifest",
                )
            require(h[3] in data["muster"][0]["programs"], "unknown native source")


def paired(m, group):
    # Join the actual Guide/Ref attempt, including pre-B12 interruptions.
    # Compare *confirmed repairs* only. A dash is not a measured zero.
    base = bard.PRIOR / "entry.csv"
    meta = json.loads((bard.PRIOR / "summary.json").read_bytes())
    require(meta["files"]["entry.csv"] == sha(base.read_bytes()), "different reference")
    with base.open(encoding="utf-8-sig") as f:
        rows = [
            v
            for v in spreadsheet.DictReader(f)
            if v["grid"] == m and v["seat"] == "Ref" and v["plan"] == "owl"
        ]
    require(len(rows) == len({v["seed"] for v in rows}) == 64, "unmatched reference")
    result = []

    def stage(k):
        if k is None:
            return "not-reached", None, None
        val = k["after"]
        if not val:
            return "early-alert", None, None
        people = val["end"]["people"]
        return (
            val["stage"],
            sum(t[1] in SAFE and not t[3] for t in people),
            sum(t[3] for t in people),
        )

    checks = [
        ("sensor", "Wizard", "eye"),
        ("sensor", staff.AU, "eye"),
        ("transfer", staff.AU, "survey"),
        ("transfer", "Druid", "survey"),
        ("transfer", "Druid", "quiet"),
        ("transfer", staff.MOON, "survey"),
        ("transfer", staff.MOON, "quiet"),
    ]
    for row in rows:
        seed = int(row["seed"])
        ref = group.get(("bard", "Ref", "observed", seed))
        require(
            bool(ref) == (row["stage"] in ("reverted", "view")), "missing paired Bard"
        )
        reference = ref[1]["visit"] if ref else None
        if reference:
            require(row["stage"] == "view", "free entrance")
        rs, alive, dead = stage(reference)
        for kind, who, choice in checks:
            _q, r = group[kind, who, choice, seed]
            observed = context(kind, r)
            phase, here, lost = stage(observed)
            tag = phase if observed else count(kind, r)[0]
            both = alive is not None and here is not None
            result.append(
                {
                    "grid": m,
                    "seat": who,
                    "plan": choice,
                    "seed": seed,
                    "referenceRoute": row["stage"],
                    "reference": rs,
                    "trial": tag,
                    "referenceInstall": int(rs == "installed"),
                    "install": int(phase == "installed"),
                    "commonEntry": int(both),
                    "safeChange": here - alive if both else "",
                    "deadChange": lost - dead if both else "",
                }
            )
    return result


def render(pack):
    link_parents(pack)
    work = {m: {} for m in grid.MODES}
    out = {}
    for n, source_rows in pack.items():
        require(len(source_rows[1]) == SIZES[n], "incomplete study")
        out.update(ledger.files(n, *source_rows))
        for m, key, q, r in ledger.unpack(n, *source_rows):
            require(key not in work[m], "duplicate case")
            work[m][key] = (q, r)
    union = sorted(set().union(*work.values()))

    def examine(m, key, data):
        if data is not None:
            audit.audit(m, key, *data)

    decision = grid.choose(
        {m: {k: v.get(k) for k in union} for m, v in work.items()}, examine
    )
    require(
        work["square"].keys() ^ work["alternating"].keys()
        == {
            k
            for k in union
            if k[0] in ("bard", "care")
            and (k in work["square"]) != (k in work["alternating"])
        },
        "asymmetric openings",
    )
    post_rows = []
    paired_rows = []
    detail = []
    paths = []
    landmarks = []
    offsets = []
    totals = defaultdict(Counter)
    compare = defaultdict(dict)
    for m, group in work.items():
        if m in decision["quarantined"]:
            continue
        paths.extend(chain(m, group))
        post_rows.extend(responses(m, group))
        paired_rows.extend(paired(m, group))
        landmarks.extend(match(m, group))
        offsets.extend(vicinity(m))
        for (n, role, plan, seed), (q, r) in group.items():
            stage, stats = count(n, r)
            if plan.startswith("without-"):
                require(stage == "no-grant", "extra power")
            totals[m, n, role, plan].update(cases=1, **stats)
            if (
                n == "transfer"
                and plan == "missing"
                or n == "reserve"
                and not r["retry"]
            ):
                require(not stats["installed"], "phantom retry")
            if (
                n == "muster"
                and role in ("Druid", staff.MOON)
                and not plan.startswith("without-")
            ):
                compare[m, plan, seed][role] = stats
            if n == "bard" and plan == "observed":
                pair = group["bard", "Ref", "observed", seed][1]
                require(
                    r["source"]["retreat"]["hp"] == pair["source"]["retreat"]["hp"]
                    and r["trip"]["image"] == pair["trip"]["image"]
                    or (
                        r["trip"]["image"]
                        and pair["trip"]["image"]
                        and r["trip"]["image"]["kind"] == pair["trip"]["image"]["kind"]
                        and r["source"]["retreat"]["hp"]
                        == pair["source"]["retreat"]["hp"]
                    ),
                    "different scout",
                )
            if n == "sensor" and role == "Wizard":
                peer = group[n, staff.AU, plan, seed][1]
                require(
                    (stage, stats) == count(n, peer), "unexplained school difference"
                )
            detail.append(
                dict(
                    grid=m,
                    study=n,
                    seat=role,
                    plan=plan,
                    seed=seed,
                    stage=stage,
                    **stats,
                    proof=digest(r)
                )
            )
    pairs = []
    for (m, plan, seed), sample in compare.items():
        base = sample["Druid"]
        moon = sample[staff.MOON]
        pairs.append(
            {
                "grid": m,
                "plan": plan,
                "seed": seed,
                "baseView": base["saw"],
                "moonView": moon["saw"],
                "baseReport": base["report"],
                "moonReport": moon["report"],
                "baseDown": base["down"],
                "moonDown": moon["down"],
            }
        )
    out.update(
        {
            "cases.csv": csv(detail),
            "summary.csv": csv(
                [
                    dict(grid=m, study=n, seat=k, plan=p, **stats)
                    for (m, n, k, p), stats in totals.items()
                ]
            ),
            "recovery.csv": csv(paths),
            "measurement.csv": csv(landmarks),
            "circle.csv": csv(pairs),
            "errors.csv": csv(offsets),
        }
    )
    out["pairs.csv"] = csv(paired_rows)
    out["contacts.csv"] = csv(post_rows)
    out.update(catalog.render())
    out["summary.json"] = encode(
        {
            "cases": SIZES,
            "records": len(detail),
            "grid": decision,
            "rankEligible": False,
            "programs": {n: digest(mod.protocol()) for n, mod in PROGRAMS.items()},
            "scope": "level-10-2D-conditional-only",
            "checkers": {name: sha((HERE / name).read_bytes()) for name in CHECKERS},
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    out = render({n: ledger.parse(path, n) for n in PROGRAMS})
    from .study_sources import check_receipt
    require(set(out) == {f.name for f in path.iterdir()}, "stale file list")
    recorded = (path / "summary.json").read_bytes()
    require(encode(json.loads(recorded)) == recorded, "changed summary bytes")
    check_receipt(json.loads(recorded), json.loads(out.pop("summary.json")), "checkers")
    require(all((path / k).read_bytes() == v for k, v in out.items()), "stale route records")
    return json.loads(recorded)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", nargs=2, type=Path)
    a = parser.parse_args()
    if a.generate:
        src, target = a.generate
        require(
            not target.exists() and not target.resolve().is_relative_to(ROOT),
            "new external output",
        )
        output = render({n: ledger.read(src, n) for n in PROGRAMS})
        for name, b in output.items():
            write(target / name, b)
        final = json.loads(output["summary.json"])
    else:
        final = verify()
    print(final["grid"], final["records"])
