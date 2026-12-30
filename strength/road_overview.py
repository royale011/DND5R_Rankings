"""A searchable evidence view. Attach names from the edition, never its scores."""

import json
import sys
from fractions import Fraction
from pathlib import Path

from strength.adventure import ability_measurement as resample
from strength.adventure import action_arrival_report as arrival
from strength.adventure import companion_report as last
from strength.adventure import gunner_results as return_fire
from strength.adventure import paired_loadouts as more
from strength.adventure import point_measurement as distance
from strength.adventure import readiness_panel as roster
from strength.adventure import resolution_check as checks
from strength.adventure import rotation_report as rotation
from strength.adventure import shared_actions_report as other
from strength.adventure import tracked_report as actions
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.storage import ROOT

PAGE = ROOT / "docs/weight-preview/road.html"
SOURCE = ROOT / "strength/weight-preview/road.html"
GRIDS = ("square", "alternating")
NAMES = ROOT / "data/strength/score-tables/v2.41.4-strength-1d3c266b34a63cca"


def marked(z):
    if z["role"] != "subclass":
        return z["role"]
    if z["sameRecord"] == "1":
        return "identical"
    if z["everyCount"] == "1":
        return "different"
    if z["equalTotals"] == "1":
        return "cancel"
    return "shift"


def windows(source):
    # Labels refer to individual clauses. Never turn the node count into a ratio.
    people = {
        row["identity"]: {"tag": row["probe"], "nodes": int(row["nodes"]), "cases": {}}
        for row in data(source / "subjects.csv")
    }
    for t in data(source / "results.csv"):
        if t["tag"] == "reserve" or t["batch"] != "all":
            continue
        case = people[t["identity"]]
        require(
            case["tag"] == t["tag"]
            and int(t["starts"]) == 572
            and t["rankEligible"] == "False",
            "instrument mismatch",
        )
        layer = case["cases"].setdefault(t["grid"], {}).setdefault(t["arm"], {})
        part = "road" + t["repeat"] if t["mission"] == "road" else t["mission"]
        row = {
            k: int(t[k])
            for k in (
                "firedStart",
                "higher",
                "lowerThanOff",
                "finish",
                "unconfirmed",
                "delta",
                "scale",
                "selfSafe",
                "friends",
                "dead",
                "open",
                "lifeOnlyAfterUse",
                "lowerNet",
            )
        }
        if part.startswith("road"):
            row.update(
                {k: int(t[k]) for k in ("first", "unresolved", "arrived", "visits")}
            )
        else:
            row.update({k: int(t[k]) for k in ("selfCrossed", "friendsCrossed")})
            require(
                0 <= row["selfCrossed"] <= row["selfSafe"]
                and 0 <= row["friendsCrossed"] <= row["friends"]
                and row["selfSafe"] + row["friends"] + row["dead"] + row["open"]
                == 2288,
                "incompatible exit counts",
            )
        require(part not in layer, "duplicate arm")
        layer[part] = row
    for person in people.values():
        require(
            not person["tag"] or set(person["cases"]) == set(GRIDS), "missing ruler"
        )
        for panel in person["cases"].values():
            require(
                "off" in panel
                and len(panel) >= 2
                and all(
                    set(row) == {"road1", "road2", "road4", "road8", "same", "fast"}
                    for row in panel.values()
                ),
                "missing off or matched ending",
            )
    kit = {}
    for t in data(source / "weapons.csv"):
        if t["batch"] == "all" and (t["mission"] != "road" or t["repeat"] == "8"):
            rows = kit.setdefault(t["grid"], {}).setdefault(t["mission"], {})
            for suffix in ("Before", "After"):
                values = [
                    int(t[field + suffix])
                    for field in (
                        ("first", "arrived", "finish")
                        if t["mission"] == "road"
                        else ("finish",)
                    )
                ]
                arm = t[suffix.lower()]
                require(rows.setdefault(arm, values) == values, "changed mastery")
    require(
        len(people) == 85
        and sum(bool(v["tag"]) for v in people.values()) == 7
        and set(kit) == set(GRIDS)
        and all(
            set(z) == {"short", "long", "mastery"}
            for tests in kit.values()
            for z in tests.values()
        ),
        "source or mastery sample incomplete",
    )
    for t in data(source.parent / "spear-pair-20261226/comparison.csv"):
        if t["batch"] != "all" or t["mission"] == "road" and t["repeat"] != "8":
            continue
        row = kit[t["grid"]][t["mission"]]
        fields = (
            ("first", "arrived", "finish") if t["mission"] == "road" else ("finish",)
        )
        for suffix in ("Base", "Active"):
            row[suffix] = [int(t[k + suffix]) for k in fields]
        row["safeNet"] = sum(
            int(t[k + "Active"]) - int(t[k + "Base"]) for k in ("selfSafe", "friends")
        )
        row["change"] = int(t["change"]) * 100 / int(t["scale"])
    require(
        all(
            "Active" in t and "Base" in t for arm in kit.values() for t in arm.values()
        ),
        "missing matched build",
    )
    return people, kit


def role_slice(folder):
    # Use common integer denominators. Do not round a task, build, or branch before pairing.
    ledger = {}
    for row in data(folder / "styles.csv"):
        if row["repeat"] != "8":
            continue
        n = 572 if row["batch"] == "all" else 286
        scale = 2 * 12 * 8 * n
        values = [Fraction(row[k]) * scale for k in ("archer", "front")]
        require(
            all(m.denominator == 1 for m in values)
            and sum(values) == 2 * scale * Fraction(row["point"])
            and row["rankEligible"] == "False",
            "wrong class scale",
        )
        panel = (
            ledger.setdefault(row["grid"], {})
            .setdefault(row["batch"], {})
            .setdefault(row["exit"], {"scale": scale, "counts": {}})
        )
        require(row["name"] not in panel["counts"], "duplicate route")
        panel["counts"][row["name"]] = [int(v) for v in values]
    for g in GRIDS:
        for batch in ("a", "b", "all"):
            for role in ("same", "fast"):
                require(
                    set(ledger[g][batch][role]["counts"])
                    == {"fighter", "brute", "neko", "dungeon", "breaker", "viking"},
                    "unpaired seat",
                )
    return ledger


def milestones():
    result = {}
    for r in data(ROOT / "docs/work-notes/rod-shares-20261226/seats.csv"):
        if r["method"] != "prior" or r["style"] == "mean":
            continue
        scale = 2 * 12 * 8 * (572 if r["batch"] == "all" else 286)
        panel = (
            result.setdefault(r["input"], {})
            .setdefault(r["grid"], {})
            .setdefault(r["batch"], {})
            .setdefault(r["exit"], {})
        )
        for kind in ("removal", "extraction"):
            values = panel.setdefault(kind, {"scale": scale, "counts": {}})[
                "counts"
            ].setdefault(r["name"], [None, None])
            at = ("archer", "front").index(r["style"])
            amount = scale * Fraction(r[kind])
            require(values[at] is None and amount.denominator == 1, "mixed awards")
            values[at] = int(amount)
    for source in ("original", "farmer"):
        for grid in GRIDS:
            for b in ("a", "b", "all"):
                for role in ("same", "fast"):
                    for phase in ("removal", "extraction"):
                        row = result[source][grid][b][role][phase]
                        require(
                            len(row["counts"]) == 6
                            and all(None not in s for s in row["counts"].values()),
                            "missing outcomes",
                        )
    return result


def _road_uncertainty():
    values = {}
    for origin, folder in (("original", "style-check"), ("farmer", "common-origin")):
        for t in data(ROOT / f"docs/work-notes/{folder}-20261226/outcomes.csv"):
            if t["job"] != "road" or t["repeat"] != "8":
                continue
            k = origin, t["grid"], t["batch"], t["style"], t["name"]
            d = int(t["denominator"])
            pair = int(t["lower"]), int(t["upper"])
            require(
                k not in values
                and 0 <= pair[0] <= pair[1] <= d == 96 * int(t["starts"])
                and t["rankEligible"] == "False",
                "wrong day bounds",
            )
            values[k] = pair
    return values


def _verify_windows(rows):
    checked = 0
    for x in data(ROOT / "docs/work-notes/day-ranges-20261226/scenarios.csv"):
        table = rows[x["origin"]][x["grid"]][x["batch"]][x["exit"]]["lit"]["delivery"]
        n = table["scale"]

        def fraction(k, table=table, x=x, n=n):
            a, b = table[k][x["name"]]
            return {
                "archer": Fraction(a, n),
                "front": Fraction(b, n),
                "mean": Fraction(a + b, 2 * n),
            }[x["style"]]

        known = fraction("counts")
        require(
            x["rankEligible"] == "False"
            and known == Fraction(x["confirmed"])
            and fraction("room") == Fraction(x["actorOpen"])
            and Fraction(table["tail"], n) == Fraction(x["reserveOpen"])
            and known + fraction("room") == Fraction(x["high"])
            and known - Fraction(table["tail"], n) == Fraction(x["low"]),
            "range differs from replay",
        )
        checked += 1
    require(checked == 432, "partial interval check")


def returns():
    records = {}
    pending = _road_uncertainty()
    for x in data(ROOT / "docs/work-notes/conditional-return-20261226/intervals.csv"):
        require(x["rankEligible"] == "False", "unreviewed conditional score")
        unit = 2 * 12 * 8 * int(x["starts"])
        parent = (
            records.setdefault(x["input"], {})
            .setdefault(x["grid"], {})
            .setdefault(x["batch"], {})
            .setdefault(x["exit"], {})
            .setdefault(x["condition"], {})
        )
        for item in ("delivery", "removal", "extraction"):
            table = parent.setdefault(
                item,
                {
                    "scale": unit,
                    "counts": {},
                    "room": {},
                    "unknown": {},
                    "added": {},
                    "remaining": {},
                    "reserve": int(x["reserveOpen"]),
                },
            )
            at = ("archer", "front").index(x["style"])
            value = Fraction(x[item + "TwoTasks"]) * unit
            header = (x["input"], x["grid"], x["batch"])
            lo, hi = pending[*header, x["style"], x["name"]]
            base, ceiling = pending[*header, "reserve", "off"]
            # Here both giant outcomes can still have at most full delivery.
            # This is a broad diagnostic, not a model of how often it happens.
            half = unit // 2
            more = hi - lo - Fraction(x[item + "Low"]) * half
            tail = ceiling - base + Fraction(x[item + "High"]) * half
            require(
                more.denominator == tail.denominator == 1
                and table.setdefault("tail", int(tail)) == tail
                and value == lo - base + Fraction(x[item + "Known"]) * half
                and -unit <= value - tail <= value <= value + more <= unit,
                "unmatched reserve or unbounded outcome",
            )
            require(
                value.denominator == 1
                and table["scale"] == unit
                and table["reserve"] == int(x["reserveOpen"])
                and Fraction(x[item + "Low"])
                <= Fraction(x[item + "Known"])
                <= Fraction(x[item + "High"]),
                "payment or uncertainty changed",
            )
            for key, n in (
                ("counts", int(value)),
                ("room", int(more)),
                ("unknown", int(x["upperRoom"])),
                ("added", int(x["added"])),
                ("remaining", int(x["open"])),
            ):
                row = table[key].setdefault(x["name"], [None, None])
                require(row[at] is None, "duplicated role")
                row[at] = n
    _verify_windows(records)
    return records


def interruption_controls():
    """For one timing study only. Reductions are in raw station score units, not additional points."""
    result = {}

    def identity(row):
        return tuple(row[name] for name in ("origin", "style", "name", "grid", "batch"))

    extra = data(ROOT / "docs/work-notes/return-clocks-20261226/acceptance.csv")
    windows = {identity(row): row for row in extra}
    require(len(windows) == len(extra) == 114, "incomplete time controls")
    for t in data(ROOT / "docs/work-notes/remaining-actions-20261226/branches.csv"):
        n = int(t["starts"])
        key = t["style"] + "/" + t["name"]
        variants = (
            result.setdefault(t["origin"], {})
            .setdefault(t["grid"], {})
            .setdefault(t["batch"], {})
        )
        require(
            key not in variants
            and n == (572 if t["batch"] == "all" else 286)
            and t["rankEligible"] == "False",
            "incomplete match",
        )
        caps = [
            int(t[k])
            for k in ("original", "plusSupport", "deployed", "stayAway", "lower")
        ]
        second = windows.pop(identity(t))
        require(
            second["rankEligible"] == "False"
            and int(second["denominator"]) == 96 * n
            and int(second["earned"]) == caps[-1]
            and int(second["priorCap"]) == caps[-2],
            "wrong departure set",
        )
        caps[-1:-1] = [
            int(second[k]) for k in ("loanOpenCap", "ownOpenCap", "timedForkCap")
        ]
        require(
            caps == sorted(caps, reverse=True) and 0 <= caps[-1] <= caps[0] <= 96 * n,
            "bad envelope",
        )
        variants[key] = [caps[0] - v for v in caps[:-1]]
    require(not windows, "unused schedule")
    return result


def supplemental(seats):
    notes = ROOT / "docs/work-notes"
    results = {}
    for r in data(notes / "ally-defense-20261226/outcomes.csv"):
        if r["batch"] != "all":
            continue
        name = r["identity"]
        require(
            not seats[name]["tag"]
            and int(r["n"]) == 572
            and r["rankEligible"] == "False",
            "unrelated opening",
        )
        sub = results.setdefault(
            name, {"tag": r["tag"], "nodes": seats[name]["nodes"], "cases": {}}
        )
        trial = sub["cases"].setdefault(r["grid"], {}).setdefault(r["arm"], {})
        k = "road8" if r["task"] == "road" else r["task"]
        scale = int(r["denominator"])
        row = {
            field: int(r[field])
            for field in (
                "firedStart",
                "higher",
                "lowerThanOff",
                "first",
                "arrived",
                "unresolved",
                "visits",
                "finish",
                "selfSafe",
                "friends",
                "selfCrossed",
                "friendsCrossed",
                "dead",
                "open",
                "lowerNet",
            )
        }
        n = 4576 if k == "road8" else 572
        require(
            k not in trial
            and r["tag"] == sub["tag"]
            and scale == (54912 if k == "road8" else 572)
            and 0 <= row["higher"] + row["lowerThanOff"] <= row["firedStart"] <= 572
            and row["selfCrossed"] <= row["selfSafe"] <= n
            and row["friendsCrossed"] <= row["friends"] <= 3 * n
            and row["selfSafe"] + row["friends"] + row["dead"] + row["open"] == 4 * n,
            "mismatched beneficiaries",
        )
        if k == "road8":
            require(row["visits"] == 8 * row["arrived"], "changed station weight")
        trial[k] = dict(**row, scale=scale, unconfirmed=n - row["finish"])
    expected = {
        "guardian": {"off", "defend", "distract", "shield", "wait"},
        "swash": {"off", "both", "duel", "footwork"},
        "brew": {"off", "stand"},
    }
    require(
        len(results) == 3 and {u["tag"] for u in results.values()} == set(expected),
        "wrong group",
    )
    for person in results.values():
        require(
            set(person["cases"]) == set(GRIDS)
            and all(
                set(arms) == expected[person["tag"]]
                and all(set(v) == {"road8", "same", "fast"} for v in arms.values())
                for arms in person["cases"].values()
            ),
            "incomplete observation",
        )
    replay = {}
    for r in data(notes / "rogue-confirm-20261226/observed.csv"):
        if r["batch"] != "all":
            continue
        keys = (r["grid"], r["plan"], r["subject"])
        p = replay
        for t in keys:
            p = p.setdefault(t, {})
        require(
            r["task"] not in p and int(r["n"]) == 572 and r["rankEligible"] == "False",
            "mixed observation",
        )
        p[r["task"]] = {
            k: int(r[k])
            for k in (
                "engagedStart",
                "firedStart",
                "used_duel",
                "used_saved",
                "used_opportunity",
                "first",
                "finish",
                "higher",
                "worse",
                "selfSafe",
                "friends",
                "dead",
                "open",
            )
        }
    require(
        set(replay) == set(GRIDS)
        and all(
            set(a) == {"aim", "step", "pressure"}
            and all(
                set(b) == {"rogue", "swash"}
                and all(set(c) == {"road", "same", "fast"} for c in b.values())
                for b in a.values()
            )
            for a in replay.values()
        ),
        "missing method",
    )
    return results, replay


def payload():
    later = returns()
    stages = milestones()
    control = role_slice(ROOT / "docs/work-notes/style-check-20261226")
    backgrounds = role_slice(ROOT / "docs/work-notes/common-origin-20261226")
    for setting, base in (("original", control), ("farmer", backgrounds)):
        for grid in GRIDS:
            for batch in ("a", "b", "all"):
                for mode in ("same", "fast"):
                    paid = later[setting][grid][batch][mode]
                    for key, entry in paid["prior"].items():
                        old = (
                            base[grid][batch][mode]
                            if key == "delivery"
                            else stages[setting][grid][batch][mode][key]
                        )
                        require(
                            old["counts"] == entry["counts"]
                            and old["scale"] == entry["scale"],
                            "unrelated recovery",
                        )
                        after = paid["lit"][key]
                        require(
                            set(after["counts"]) == set(old["counts"])
                            and all(None not in q for q in after["counts"].values()),
                            "partial return",
                        )
                        for who, pending in after["remaining"].items():
                            require(
                                entry["unknown"][who] == after["unknown"][who]
                                and [
                                    v + w
                                    for v, w in zip(
                                        pending, after["added"][who], strict=True
                                    )
                                ]
                                == entry["remaining"][who],
                                "inconsistent unresolved",
                            )
    windows_by_seat, blades = windows(ROOT / "docs/work-notes/ability-review-20261226")
    added, rogue_tactics = supplemental(windows_by_seat)
    lookup = {
        x["身份"]: x
        for table in ("本职", "T3-子职")
        for x in data(NAMES / (table + ".csv"))
    }
    pairs = {
        v["identity"]: v
        for v in data(checks.PUBLIC / "seats.csv") + data(roster.PUBLIC / "new.csv")
    }
    subjects = data(roster.PUBLIC / "readiness.csv")
    index = {x["identity"]: i for i, x in enumerate(subjects) if x["role"] == "base"}
    roles = []
    for z in subjects:
        k = z["identity"]
        label = k
        if k in lookup:
            label = lookup[k]["中文名"] or lookup[k]["英文名"]
        elif z["role"] == "build":
            label = k.removeprefix("build:")
            if "微元素炮台" in label:
                label += (
                    " · 战士二级" if z["variant"] == "Fighter2_turret" else " · 原案"
                )
        else:
            require(z["role"] == "replacement", "unknown subject")
            label = "普通替补"
        values = []
        for g in GRIDS:
            counts = [int(z[g + "_" + field]) for field in ("first", "dead", "unknown")]
            require(
                sum(counts) == 1716 and z["rankEligible"] == "False",
                "inconsistent total",
            )
            if k in pairs:
                counts.extend(
                    int(pairs[k][g + "_" + p])
                    for p in (
                        "plus",
                        "minus",
                        "changedPeople",
                        "changedDead",
                        "changedRecords",
                    )
                )
            values.append(counts)
        parent = index[pairs[k]["parent"]] if k in pairs else index.get(k, -1)
        roles.append([label, k, marked(z), parent, *values])
    require(
        len(roles) == 548
        and len(pairs) == 509
        and roles[0][1] == "Ref"
        and len(index) == 28,
        "not the declared roster",
    )
    for row in roles:
        if row[1] in pairs:
            for g in (4, 5):
                require(
                    row[g][0] - roles[row[3]][g][0] == row[g][3] - row[g][4],
                    "changed parent",
                )
    probes = {}
    for row in data(actions.PUBLIC / "effort.csv"):
        if row["batch"] == "all" and row["arm"] != "base":
            probes.setdefault(row["identity"], {}).setdefault(row["grid"], []).append(
                [
                    row["arm"],
                    *(
                        int(row[k])
                        for k in ("invoked", "changed", "plus", "minus", "finish")
                    ),
                ]
            )
    extra = {}
    for row in data(last.PUBLIC / "continuations.csv"):
        if row["batch"] == "all":
            extra.setdefault(row["grid"], {})[row["policy"]] = [
                int(row[k])
                for k in ("first", "arrived", "finish", "both", "leftHere", "leftPrior")
            ]
    require(
        len(probes) == 3 and all(len(extra[g]) == 4 for g in GRIDS),
        "missing comparison",
    )
    checks_by_name = {
        t["identity"]: [int(t[k]) for k in ("sameCard", "different", "delivered")]
        for t in data(other.PUBLIC / "comparison.csv") + data(more.PUBLIC / "pairs.csv")
    }
    play = {
        (t["identity"], t["grid"], t["open"]): t
        for t in data(other.PUBLIC / "replay.csv")
        if t["role"] == "same"
    }
    variants = {}
    for t in data(arrival.PUBLIC / "groups.csv"):
        if t["batch"] != "all":
            continue
        name, g = t["identity"], t["grid"]
        phase = int(t["arm"] == "enabled")
        cross = play[name, g, str(phase)]
        require(
            t["first"] == cross["road"] and int(t["n"]) == int(cross["n"]) == 572,
            "mixed entry",
        )
        record = [
            int(t[k])
            for k in ("first", "finish", "saved", "dead", "ownChange", "otherChange")
        ]
        record.extend(int(cross[k]) for k in ("acquired", "delivered", "dead"))
        variants.setdefault(name, {}).setdefault(g, {})[phase] = record
    repeats = {}
    for t in data(resample.PUBLIC / "estimates.csv"):
        if t["batch"] == "all":
            n = int(t["repeat"])
            require(int(t["scale"]) == 12 * n * 572, "unexpected denominator")
            repeats.setdefault(t["identity"], {}).setdefault(t["grid"], {})[n] = [
                int(t[k]) for k in ("ordinary", "enabled", "change12", "scale")
            ]
    weapons = {}
    for t in data(more.PUBLIC / "position.csv"):
        line = weapons.setdefault(t["identity"], {}).setdefault(t["grid"], {})
        line[t["policy"]] = [
            int(t[k]) for k in ("shots", "rescued", "entered", "delivered")
        ]
    duties = {}
    nets = {
        (v["grid"], v["pace"], v["choice"]): v
        for v in data(rotation.PUBLIC / "pairs.csv")
        if v["mission"] == "road" and v["batch"] == "all"
    }
    for t in data(return_fire.PUBLIC / "arms.csv"):
        if t["batch"] != "all" or t["repeat"] != "8":
            continue
        g = t["grid"]
        k = t["choice"] + "-" + t["pace"]
        paired = nets[g, t["pace"], t["choice"]]
        require(
            int(t["score12"]) * Fraction(1, int(t["scale"]))
            == Fraction(paired["confirmed"])
            and paired["rankEligible"] == "False",
            "unpaired reading",
        )
        duties.setdefault(g, {})[k] = [
            int(t["first"]),
            int(t["finish"]),
            float(100 * Fraction(paired["net"])),
        ]
    require(len(nets) == 12 and all(len(duties[g]) == 6 for g in GRIDS), "trial subset")
    shots = {}
    for t in data(distance.PUBLIC / "situations.csv"):
        if t["batch"] == "all":
            x = shots.setdefault(t["identity"], {}).setdefault(t["grid"], {})
            x[t["policy"] + "-" + t["pace"]] = [
                int(t[k]) for k in ("finish", "death", "others")
            ]
    require(
        set(checks_by_name) == {v[1] for v in roles if v[2] == "identical"}
        and len(checks_by_name) == 131
        and set(repeats) == set(variants)
        and all(set(v[g]) == {1, 2, 4, 8} for v in repeats.values() for g in GRIDS)
        and len(weapons) == 8
        and len(shots) == 2
        and set(shots) <= set(weapons)
        and len(variants) == 11
        and all(set(item[g]) == {0, 1} for item in variants.values() for g in GRIDS),
        "partial review",
    )
    return {
        "roles": roles,
        "probes": probes,
        "spells": extra,
        "diagnosis": checks_by_name,
        "variants": variants,
        "repeats": repeats,
        "weapons": weapons,
        "shots": shots,
        "duties": duties,
        "windowsBySeat": windows_by_seat,
        "added": added,
        "rogueTactics": rogue_tactics,
        "stops": interruption_controls(),
        "roleSlice": control,
        "originSlice": backgrounds,
        "stageShare": stages,
        "returnStudy": later,
        "blades": blades,
    }


def render():
    t = SOURCE.read_text()
    require(t.count("@@PAYLOAD@@") == 1, "wrong template")
    return t.replace(
        "@@PAYLOAD@@",
        json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).replace(
            "<", "\\u003c"
        ),
    ).encode()


if __name__ == "__main__":
    if len(sys.argv) == 1:
        require(PAGE.read_bytes() == render(), "wrong view")
    else:
        Path(sys.argv[1]).write_bytes(render())
