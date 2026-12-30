"""Offline scenario comparison. No link to the official rating inputs or ranking policy."""

import csv
import io
import json
from pathlib import Path

from .adventure.field_profiles import require
from .adventure.live_pilot import sha

PANEL = (
    Path(__file__).resolve().parents[1]
    / "docs/work-notes/adventure-policy-evidence/tabletop-20261216"
)
PROFILES = ["standard", "private", "open", "extended", "careful", "bold"]
KEY = ("grid", "split", "team", "seat", "plan", "style")


def dataset(root=PANEL):
    header = json.loads((root / "summary.json").read_bytes())
    require(
        not header["rankEligible"] and header["styles"] == PROFILES, "unknown pilot"
    )

    def read(name):
        raw = (root / name).read_bytes()
        require(sha(raw) == header["files"][name], "changed comparison inputs")
        rows = {}
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            if r["style"] not in PROFILES:
                continue
            k = tuple(r[x] for x in KEY)
            require(k not in rows and r["n"] == "64", "unpaired table")
            rows[k] = r
        return rows

    totals = read("conditions.csv")
    pairs = read("comparisons.csv")
    require(totals.keys() == pairs.keys(), "unmatched panel")
    data = {}
    for (grid, split, team, seat, plan, style), r in totals.items():
        if seat == "Ref":
            continue
        role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[seat]
        fixed = team == "fixed"
        scope = "installed" if fixed else "first"
        key = (grid, split, team, seat, plan, style)
        peer = totals[grid, split, team, "Ref", "owl" if fixed else "plain", style]
        a = pairs[key]
        require(
            r[scope] == a["own"]
            and a["scope"] == scope
            and peer[scope] == a["reference"]
            and (fixed or r["installed"] == "")
            and int(a["own"]) - int(a["reference"])
            == int(a["net"])
            == int(a["gain"]) - int(a["loss"])
            and int(a["net"]) - int(a["base"]) == int(a["shift"]),
            "wrong end point",
        )
        plan_id = {
            "survey": "direct",
            "plain": "direct",
            "quiet": "aura",
            "aura": "aura",
        }[plan]
        target = data.setdefault(f"{grid}/{split}/{team}/{role}/{plan_id}", {})
        require(style not in target, "duplicate choice")
        target[style] = {
            **{k: int(a[k]) for k in ("own", "reference", "net", "shift", "different")},
            **{
                k: int(r[k])
                for k in (
                    "alert",
                    "left",
                    "lost",
                    "risk",
                    "paid",
                    "died",
                    "deepDown",
                    "information",
                    "renewed",
                )
            },
        }
    require(
        len(data) == 32 and all(set(v) == set(PROFILES) for v in data.values()),
        "missing panel",
    )
    active = scout_results(data, root.with_name("cavern-20261217"))
    relay = latest(
        active, root.with_name("harbour-20261217"), root.with_name("courier-20261217")
    )
    routes = recognition(root.with_name("recognition-20261217"), active, relay)
    return {
        "groups": data,
        "primary": header["grid"]["primary"],
        "scout": active,
        "courier": relay,
        "recognition": routes,
        "threshold": threshold(root.with_name("threshold-20261217"), routes),
        "placement": placement(root.with_name("placement-20261217"), routes),
        "retry": retry_results(root.with_name("retry-20261217"), data),
    }


def scout_results(groups, folder):
    """Expose only the fixed B12 orders. The six post policies are a separate run."""
    header = json.loads((folder / "summary.json").read_bytes())
    require(
        header["rankEligible"] is False and not header["grid"]["quarantined"],
        "unverified observation grid",
    )

    def read(name):
        content = (folder / name).read_bytes()
        require(sha(content) == header["files"][name], "changed cave summary")
        yield from csv.DictReader(io.StringIO(content.decode("utf-8-sig")))

    net = {}
    for row in read("net.csv"):
        key = tuple(row[k] for k in ("grid", "batch", "seat", "plan"))
        require(key not in net and int(row["n"]) == 64, "unpaired delivery")
        net[key] = row
    output = {}
    totals = list(read("totals.csv"))
    quiet = {}
    for row in totals:
        if row["arm"] != "quiet":
            continue
        key = tuple(row[n] for n in ("grid", "batch", "team", "seat", "plan"))
        require(
            key not in quiet and row["called"] == "0" and row["n"] == "64",
            "unpaired signal",
        )
        quiet[key] = row
    for r in totals:
        if r["arm"] != "ordinary":
            continue
        g, b, t, s, p = (r[k] for k in ("grid", "batch", "team", "seat", "plan"))
        role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[s]
        plan = {"survey": "direct", "plain": "direct", "quiet": "aura", "aura": "aura"}[
            p
        ]
        idx = f"{g}/{b}/{t}/{role}/{plan}"
        prior = groups[idx]["standard"]
        silent = quiet.pop((g, b, t, s, p))
        require(
            all(r[c] == silent[c] for c in ("entered", "refresh", "down", "retreat")),
            "different exposure",
        )
        rec = {
            k: int(r[k])
            for k in (
                "n",
                "entered",
                "retreat",
                "refresh",
                "called",
                "heard",
                "vaultOnly",
                "reported",
                "down",
                "slots",
                "early",
                "earlyDoor",
                "alert",
            )
        }
        require(
            idx not in output
            and rec["n"] == 64
            and all(value >= 0 for value in rec.values())
            and rec["heard"] + rec["vaultOnly"] <= rec["called"] <= rec["entered"] <= 64
            and rec["down"] + rec["reported"] <= rec["entered"]
            and rec["earlyDoor"] <= rec["early"] <= rec["heard"],
            "invalid scout timing",
        )
        rec["quietReport"] = int(silent["reported"])
        rec["quietAlert"] = int(silent["alert"])
        require(
            0 <= rec["quietReport"] <= rec["entered"] and 0 <= rec["quietAlert"] <= 64,
            "unknown check",
        )
        if t == "fixed":
            a = net.pop((g, b, s, p))
            for k in (
                "reference",
                "original",
                "corrected",
                "quiet",
                "ordinary",
                "net",
                "motionChange",
                "decisionChange",
            ):
                rec[k] = int(a[k])
            require(
                prior["reference"] == rec["reference"]
                and prior["own"] == rec["original"]
                and rec["ordinary"]
                == int(r["installed"])
                == rec["reference"] + rec["net"]
                and rec["original"] + rec["motionChange"] == rec["corrected"]
                and rec["corrected"] + rec["decisionChange"] == rec["ordinary"]
                and 0 <= rec["ordinary"] <= rec["reported"]
                and rec["quiet"] == int(silent["installed"]) <= rec["quietReport"],
                "cove outcome mismatch",
            )
        else:
            require(r["installed"] == silent["installed"] == "", "unmeasured transport")
        output[idx] = rec
    require(
        not net and not quiet and groups.keys() == output.keys(),
        "partial scouting report",
    )
    return output


def latest(scout, harbour, transport):
    def read(folder):
        manifest = json.loads((folder / "summary.json").read_bytes())
        raw = (folder / "groups.csv").read_bytes()
        require(
            not manifest["rankEligible"]
            and manifest["grid"] == {"primary": "square", "quarantined": {}}
            and sha(raw) == manifest["files"]["groups.csv"],
            "incorrect delivery inputs",
        )
        return list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))))

    def key(r):
        role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[r["seat"]]
        plan = "direct" if r["plan"] in ("survey", "plain") else "aura"
        return f"{r['grid']}/{r['batch']}/{r.get('team', 'mixed')}/{role}/{plan}"

    used = set()
    for row in read(harbour):
        if row["policy"] != "corner" or row["arm"] not in ("ordinary", "quiet"):
            continue
        code = key(row)
        token = (code, row["arm"])
        require(token not in used and row["n"] == "64", "unpaired post")
        used.add(token)
        standard = row["arm"] == "ordinary"
        item = scout[code]
        require(
            item["alert" if standard else "quietAlert"] == int(row["alert"]),
            "earlier conflict changed",
        )
        item["reported" if standard else "quietReport"] = int(row["reported"])
        if row["team"] == "fixed":
            item[row["arm"]] = int(row["installed"])
            if standard:
                item["net"] = item["ordinary"] - item["reference"]
        else:
            require(row["installed"] == "", "borrowed flight")
        if standard:
            for n in ("lostAtPost", "postDeaths", "slots"):
                item[n] = int(row[n])
    require(len(used) == 2 * len(scout), "incomplete relief")
    if len(scout) != 32:
        raise ValueError("incomplete table")
    records = read(transport)
    refs = {}
    for r in records:
        if r["seat"] != "Ref":
            continue
        id_ = (r["grid"], r["batch"], r["order"])
        require(id_ not in refs and r["n"] == "64", "incomplete reference")
        refs[id_] = int(r["installed"])
    result = {}
    for r in records:
        if r["seat"] == "Ref":
            continue
        name = r["order"]
        suffix = "match" if name == "match" else "bank"
        method = result.setdefault(key(r), {})
        require(
            name not in method and name in ("search", "match") and r["n"] == "64",
            "mixed orders",
        )
        a = {
            k: int(r[k])
            for k in ("first", "arrived", "took", "atCove", "installed", "dropped")
        }
        require(
            64
            >= a["first"]
            >= a["arrived"]
            >= a["took"]
            >= a["atCove"]
            >= a["installed"]
            >= 0
            and a["atCove"] + a["dropped"] <= a["took"],
            "missing item",
        )
        a["guide"] = refs[r["grid"], r["batch"], "rogue-" + suffix]
        a["guard"] = refs[r["grid"], r["batch"], "cleric-" + suffix]
        method[name] = a
    require(
        len(result) == 16
        and all(
            len(v) == 2 and v["search"]["arrived"] == v["match"]["arrived"]
            for v in result.values()
        ),
        "different exposure",
    )
    return result


def recognition(folder, scout, courier):
    """Whole routes for this room only. The table has no per-roll optimizer."""
    meta = json.loads((folder / "summary.json").read_bytes())
    require(
        meta["rankEligible"] is False
        and meta["grid"] == {"primary": "square", "quarantined": {}},
        "unresolved trial",
    )

    def read(name):
        raw = (folder / name).read_bytes()
        require(sha(raw) == meta["files"][name], "altered trial")
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[
                r["seat"]
            ]
            plan = {
                "survey": "direct",
                "plain": "direct",
                "quiet": "aura",
                "aura": "aura",
            }[r["plan"]]
            require(r["n"] == "64", "different sample")
            yield "/".join([r["grid"], r["batch"], r["team"], role, plan]), r

    result = {}
    for key, r in read("fixed-groups.csv"):
        route = r["route"]
        trial = result.setdefault(key, {})
        tag = route + "-" + r["appearance"]
        require(tag not in trial and "/fixed/" in key, "duplicate fixed trial")
        a = {
            k: int(r[k])
            for k in ("entered", "referenceEntered", "installed", "reference", "net")
        }
        require(
            0 <= a["installed"] <= a["entered"] <= 64
            and 0 <= a["reference"] <= a["referenceEntered"] <= 64
            and a["installed"] - a["reference"] == a["net"],
            "unknown reference",
        )
        if tag == "hand-compare":
            require(
                a["installed"] == scout[key]["ordinary"]
                and a["reference"] == scout[key]["reference"],
                "baseline changed",
            )
        trial[tag] = a
    require(
        len(result) == 16
        and all(
            set(rows)
            == {
                way + "-" + method
                for way in ("hand", "walk")
                for method in ("compare", "obvious")
            }
            for rows in result.values()
        ),
        "unmatched routes",
    )
    for key, r in read("hands-groups.csv"):
        require(key not in result and key in courier, "wrong courier")
        prior = courier[key]["search"]
        require(
            int(r["first"]) == prior["first"]
            and int(r["owl_installed"]) == prior["installed"],
            "different launch",
        )
        result[key] = {}
        for label, prefix in (("hands", ""), ("aware", "aware_")):
            a = {
                n: int(r[prefix + n])
                for n in (
                    "arrived",
                    "took",
                    "atCove",
                    "installed",
                    "shapeUses",
                    "gained",
                    "lost",
                )
            }
            require(
                a["arrived"] == prior["arrived"]
                and a["arrived"] >= a["took"] >= a["atCove"] >= a["installed"] >= 0
                and a["installed"] == prior["installed"] + a["gained"] - a["lost"],
                "different outcome",
            )
            result[key][label] = a
    require(result.keys() == scout.keys(), "unpaired room")
    return result


def threshold(folder, previous):
    """Read the movement trials without giving any variant a ranking weight."""
    header = json.loads((folder / "summary.json").read_bytes())
    raw = (folder / "groups.csv").read_bytes()
    require(
        header["rankEligible"] is False
        and header["grid"] == {"primary": "square", "quarantined": {}}
        and sha(raw) == header["files"]["groups.csv"],
        "unconfirmed waiting trial",
    )
    out = {}
    for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        if r["order"] in ("evade", "idle", "assess", "middle-pass", "middle-wait"):
            require(r["n"] == "8", "bad alarm cohort")
            continue
        role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[r["seat"]]
        plan = {"plain": "direct", "aura": "aura"}[r["plan"]]
        k = "/".join([r["grid"], r["batch"], r["team"], role, plan])
        rows = out.setdefault(k, {})
        require(
            r["n"] == "64"
            and k in previous
            and "/mixed/" in k
            and r["order"] not in rows,
            "unpaired waiting group",
        )
        v = {
            s: int(r[s])
            for s in (
                "arrived",
                "firstWindow",
                "reachedBeforeReply",
                "installed",
                "down",
                "shapeUses",
                "gain",
                "loss",
            )
        }
        require(
            0 <= v["installed"] <= v["arrived"] <= 64
            and 0 <= v["reachedBeforeReply"] <= v["firstWindow"] <= v["arrived"],
            "unexplained exit",
        )
        if r["order"] in ("through", "wait", "dodge", "edge"):
            for label in ("guide", "guard"):
                v[label] = int(r[label])
                require(
                    0 <= v[label] <= 64
                    and int(r["net" + label.title()]) == v["installed"] - v[label],
                    "wrong walking comparison",
                )
        rows[r["order"]] = v
    require(
        set(out) == {k for k in previous if "/mixed/" in k}, "missing waiting trial"
    )
    for k, rows in out.items():
        base = previous[k]["aware"]
        require(
            set(rows)
            == {"through", "wait", "dodge", "edge", "paired-wait", "paired-edge"}
            and rows["through"]["installed"] == base["installed"]
            and rows["through"]["shapeUses"] == base["shapeUses"]
            and all(
                value == rows["dodge"][name]
                for name, value in rows["wait"].items()
                if name not in ("guide", "guard")
            )
            and all(
                v["installed"] == base["installed"] + v["gain"] - v["loss"]
                and v["arrived"] == base["arrived"]
                for v in rows.values()
            ),
            "different timing basis",
        )
    return out


def placement(folder, previous):
    """Location and reaction controls matched to the mixed team's actual openings."""
    report = json.loads((folder / "summary.json").read_bytes())
    raw = (folder / "groups.csv").read_bytes()
    require(
        report["rankEligible"] is False
        and report["grid"] == {"primary": "square", "quarantined": {}}
        and sha(raw) == report["files"]["groups.csv"],
        "unconfirmed positions",
    )

    def identify(row):
        role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[row["seat"]]
        plan = {"plain": "direct", "aura": "aura"}[row["plan"]]
        return "/".join((row["grid"], row["batch"], row["team"], role, plan))

    episodes = (folder / "episodes.csv").read_bytes()
    require(
        sha(episodes) == report["files"]["episodes.csv"], "missing opening receipts"
    )
    openings = {}
    for row in csv.DictReader(io.StringIO(episodes.decode("utf-8-sig"))):
        if row["site"] != "center":
            continue
        block = openings.setdefault(identify(row), {})
        require(row["seed"] not in block, "duplicate opening in placement preview")
        block[row["seed"]] = row["end"]
    out = {}
    for row in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
        key = identify(row)
        arm = row["site"]
        table = out.setdefault(key, {})
        require(
            key in previous
            and "/mixed/" in key
            and arm not in table
            and row["n"] == "64",
            "unexpected opening",
        )
        a = {
            k: int(row[k])
            for k in (
                "arrived",
                "miss",
                "early",
                "paid",
                "jump",
                "installed",
                "outside",
                "timed",
                "noticed",
                "watched",
                "timedDown",
                "watchedDown",
                "sightGain",
                "sightLoss",
            )
        }
        require(
            a["arrived"] == previous[key]["aware"]["arrived"]
            and 0
            <= a["installed"]
            <= a["timed"]
            <= a["installed"] + a["outside"]
            <= a["arrived"]
            <= 64
            and 0
            <= a["watched"]
            == a["timed"] + a["sightGain"] - a["sightLoss"]
            <= a["arrived"]
            and 0 <= a["sightGain"] + a["sightLoss"] <= a["noticed"] <= a["arrived"]
            and 0 <= a["miss"] <= a["early"] <= a["arrived"]
            and a["paid"] == a["arrived"] + a["miss"]
            and a["jump"] == (a["arrived"] if arm in ("in", "out") else 0)
            and all(0 <= a[n] <= 64 for n in ("timedDown", "watchedDown")),
            "unmatched cargo",
        )
        require(len(openings[key]) == 64, "incomplete opening comparison")
        a["limited"] = sum(
            v in {"first-hide-window", "declined"} for v in openings[key].values()
        )
        require(a["limited"] + a["arrived"] <= 64, "overlapping early stops")
        table[arm] = a
    require(
        set(openings) == set(out) == {k for k in previous if "/mixed/" in k},
        "missing comparison",
    )
    for key, items in out.items():
        require(
            set(items)
            == (
                {"center", "edge", "in", "out"}
                if "/moon/" in key
                else {"center", "edge"}
            )
            and len({v["early"] for v in items.values()}) == 1,
            "missing or informed decision",
        )
    return out


def retry_results(folder, groups):
    """Expose only matched rows. Neither encounter is a scoring input."""
    meta = json.loads((folder / "summary.json").read_bytes())
    require(
        meta["rankEligible"] is False
        and meta["grid"] == {"primary": "square", "quarantined": {}},
        "unresolved retry policy",
    )

    def table(name):
        b = (folder / name).read_bytes()
        require(sha(b) == meta["files"][name], "unverified retry group")
        return csv.DictReader(io.StringIO(b.decode("utf-8-sig")))

    out = {}
    reference = {}
    for row in table("groups.csv"):
        m, b, team, arm, mode = (
            row[x] for x in ("grid", "batch", "team", "kind", "mode")
        )
        require(row["n"] == "64" and mode in ("short", "usual"), "mixed observations")
        v = {
            n: int(row[n])
            for n in ("first", "reached", "fork", "afterRelay", "relay", "extraSeconds")
        }
        require(
            0 <= v["relay"] <= v["afterRelay"] <= v["reached"] <= v["first"] <= 64
            and 0 <= v["fork"] <= 64,
            "unearned delivery",
        )
        if row["seat"] == "Ref":
            k = m, b, team, row["plan"], mode
            require(k not in reference, "duplicate substitute")
            reference[k] = v
            continue
        role = {"Druid": "druid", "Druid/Circle of the Moon/XPHB": "moon"}[row["seat"]]
        plan = {"plain": "direct", "aura": "aura", "survey": "direct", "quiet": "aura"}[
            row["plan"]
        ]
        key = f"{m}/{b}/{team}/{role}/{plan}"
        family = {"air": "base", "scout": "base", "moon": "step"}[arm]
        choices = out.setdefault(key, {}).setdefault(family, {})
        require(key in groups and mode not in choices, "unmatched group")
        choices[mode] = v
    require(
        out.keys() == groups.keys() and len(reference) == 24,
        "missing retry comparisons",
    )
    for k, item in out.items():
        m, b, team, role, _ = k.split("/")
        require(
            set(item)
            == ({"base", "step"} if team == "mixed" and role == "moon" else {"base"}),
            "borrowed jump",
        )
        for arm, choices in item.items():
            require(
                set(choices) == {"usual", "short"}
                and choices["usual"]["fork"] == choices["short"]["fork"],
                "unmatched short patience",
            )
            for mode, v in choices.items():
                v["ref"] = [
                    reference[m, b, team, p, mode]["afterRelay"]
                    for p in (("owl",) if team == "fixed" else ("rogue", "cleric"))
                ]
    results = {}
    seen = set()
    for row in table("workshop.csv"):
        if row["policy"] == "short":
            continue
        name, layout, team = (
            row["policy"],
            row["layout"],
            {"True": "ref", "False": "cleric"}[row["control"]],
        )
        k = (row["seed"], team, layout, row["plan"], name)
        require(k not in seen, "duplicate workshop")
        seen.add(k)
        for room in (layout, "all"):
            v = (
                results.setdefault(name, {})
                .setdefault(room, {})
                .setdefault(team, {"n": 0})
            )
            v["n"] += 1
            for n in ("disabled", "moved", "proof", "mage", "dead", "slots"):
                v[n] = v.get(n, 0) + int(row[n])
            expected = 42.5 * (
                int(row["disabled"]) + int(row["moved"]) + int(row["proof"])
            ) + 15 * int(row["mage"])
            require(
                expected == float(row["verified"]) and 0 <= expected <= 100,
                "invalid workshop credit",
            )
            v["points"] = v.get("points", 0) + expected
    require(
        set(results)
        == {"move-wounded", "move-usual", "move-short", "move-third", "usual"},
        "missing workshop plan",
    )
    for profiles in results.values():
        require(set(profiles) == {"all", "near", "apart"}, "missing position")
        for room, teams in profiles.items():
            require(
                set(teams) == {"ref", "cleric"}
                and all(
                    v["n"] == (384 if room == "all" else 192) for v in teams.values()
                ),
                "incomplete teams",
            )
    return {"cove": out, "shop": results}
