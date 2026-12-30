"""Same scene, distinct questions: foot delivery, visual information and a living scout."""

import argparse
import csv as reader
import json
from collections import Counter, defaultdict
from pathlib import Path

from . import backup_paths
from . import dens_audit as audit
from . import dens_grid as board
from . import dens_ledger as ledger
from . import dens_survey as survey
from . import grasp_report as previous
from . import grid_policy as grid
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .receipt_report import csv
from .validation import digest, encode

PUBLIC = ledger.PUBLIC
ORIGIN = ledger.lanes.ORIGIN
HOME = {"cove", "square", "vane"}


def sources():
    pins = {
        "chapter": board.cove_routes.source(),
        "observer": board.sight.lane.rules(),
        "grasp": previous.sources(),
        "scout": backup_paths.rules(),
        "map": board.MAP["sha256"],
    }
    for lang in ("src", "cn"):
        base = ROOT / ("5etools-" + lang) / "data"
        monsters = json.loads((base / "bestiary/bestiary-xmm.json").read_bytes())[
            "monster"
        ]
        torch = json.loads((base / "items.json").read_bytes())["item"][2416]
        primal = json.loads((base / "class/class-barbarian.json").read_bytes())[
            "classFeature"
        ][31]
        if lang == "src":
            require(
                [monsters[i]["name"] for i in [40, 114, 283]]
                == ["Assassin", "Darkmantle", "Mage"]
                and torch["name"] == "Torch"
                and primal["name"] == "Primal Knowledge",
                "different observers or light",
            )
        pins[lang] = [
            digest(t) for t in [torch, primal, *(monsters[i] for i in (40, 114, 283))]
        ]
    return pins


def team(group):
    require(len(group) == 4 and len({t[0] for t in group}) == 4, "wrong party")
    safe = sum(v[1] in HOME and not v[3] for v in group)
    dead = sum(v[3] for v in group)
    return {"safe": safe, "dead": dead, "inside": 4 - safe - dead}


def walk(z):
    pre = z.get("previous", z)["after"]
    route = z.get("route")
    if not route:
        return {
            "active": 0,
            "fellBeforeTurn": 1,
            "B12": 0,
            "passed": 0,
            "B9": 0,
            "B6": 0,
            "B2": 0,
            "installed": 0,
            "died": 0,
            "stable": 0,
            "dark": 0,
            "pilotInside": 0,
            "safe": 0,
            "dead": 0,
            "inside": 0,
        }
    i = route["index"]
    reason = route["reason"]
    people = route["party"]
    require(pre["grasp"]["rider"] in {v[0] for v in people}, "lost role")
    return dict(
        active=1,
        fellBeforeTurn=0,
        B12=int(bool(route["watch"]["activation"])),
        passed=int(i > board.END),
        B9=int(i >= 32),
        B6=int(i >= 51),
        B2=int(i >= 80),
        installed=int(reason == "installed"),
        died=int(reason == "dead"),
        stable=int(reason == "stable"),
        dark=int(reason == "dark"),
        pilotInside=int(people[2][1] not in HOME and not people[2][3]),
        **team(people)
    )


def message(r):
    first = r.get("first", r)
    prior = first["prior"]
    pilot = first.get("after")
    after = r["after"] if "first" in r else None
    outcome = (
        after["stage"]
        if after
        else (
            "first-" + pilot["stage"]
            if pilot
            else prior.get("last", prior.get("next", {})).get("stage", prior["stop"])
        )
    )
    people = after["end"]["people"] if after else None
    sight = after["ready"]["sight"] if after else None
    events = after["events"] if after else []
    stats = dict(
        firstInstalled=int(outcome == "first-installed"),
        attempt=int(bool(after)),
        visible=int(bool(sight and sight["reason"] in ("shared", "withheld"))),
        reported=int(bool(sight and sight["message"])),
        west=int(bool(after and after["departed"]["points"][1][0] == 145)),
        reacted=int(any(x.get("reaction") for x in events)),
        taken=int(any(x["op"] == "check" and x["passed"] for x in events)),
        installed=int(outcome == "installed"),
        **(team(people) if people else {"safe": 0, "dead": 0, "inside": 0})
    )
    return outcome, stats


def same_choice(m, rows):
    labels = (
        "ended",
        "silent",
        "share",
        "west",
        "other-east",
        "other-west",
        "other-share",
    )
    require(set(rows) == set(labels), "missing side control")
    before = rows["silent"]
    f = before["first"]["after"]
    x = before["after"]
    for label, r in rows.items():
        z = r["after"]
        grid.consistent(
            z["defender"]["turns"][0]["flight"]["feet"]
            == x["defender"]["turns"][0]["flight"]["feet"],
            "changed flight cost",
        )
        if label == "ended":
            require(
                all(x[k] == z[k] for k in ("departed", "events", "end", "stage")),
                "unused focus changed result",
            )
        else:
            require(
                r["first"]["after"] == f
                and z["shore"] == x["shore"]
                and z["briefing"] == x["briefing"],
                "changed departure",
            )
    out = {}
    for label, east, west, adaptive in (
        ("first", "silent", "west", "share"),
        ("reversed", "other-east", "other-west", "other-share"),
    ):
        a, b, z = [rows[v]["after"] for v in (east, west, adaptive)]
        require(
            a["defender"]["turns"][0]
            == b["defender"]["turns"][0]
            == z["defender"]["turns"][0],
            "party controlled enemy route",
        )
        selected = "west" if z["departed"]["points"][1][0] == 145 else "east"
        reference = b if selected == "west" else a
        require(
            {k: v for k, v in z.items() if k != "ready"}
            == {k: v for k, v in reference.items() if k != "ready"},
            "not the observed choice",
        )
        out[label] = dict(
            footCost=z["defender"]["turns"][0]["flight"]["feet"],
            report=z["ready"]["sight"]["reason"],
            selected=selected,
            **{
                k: int(v["stage"] == "installed")
                for k, v in zip(("east", "west", "observed"), (a, b, z), strict=True)
            },
            **team(z["end"]["people"])
        )
    return out


def flight(r):
    name = r.get("probe", {}).get("outcome", "earlier")
    return name, {
        k: int(k == name)
        for k in ("earlier", "declined", "B2", "B6", "no-light", "reverted", "view")
    }


def relative(probe):
    # Each seat has its own fire and action history. Keep both clocks in
    # the ledger. Compare only the scout's elapsed time and own receipts.
    if probe is None:
        return None
    t0 = probe["actions"][0][0]
    ids = {v[1]: n for n, v in enumerate(probe["actions"])}

    def trace(v):
        if not v:
            return v
        return {
            k: ids[x] if k == "id" else x - t0 if k in ("at", "until") else x
            for k, x in v.items()
        }

    return {
        **probe,
        "at": probe["at"] - t0,
        "join": trace(probe["join"]),
        "bomb": trace(probe["bomb"]),
        "reported": {k: trace(z) for k, z in probe["reported"].items()},
        "actions": [[t - t0, ids[key], *rest] for t, key, *rest in probe["actions"]],
        "hides": [[ids[key], t - t0, *rest] for key, t, *rest in probe["hides"]],
        "legs": [[i, t - t0, ids[key], *rest] for i, t, key, *rest in probe["legs"]],
        "turns": [[t - t0, *rest] for t, *rest in probe["turns"]],
    }


def compare_return(m, study):
    expected = set()
    for key in study:
        phase, seat, job, direction, plan, seed = key
        if phase != "entry" or plan != "owl":
            continue
        r = study[key][1]
        sibling = study["entry", "Ref", job, direction, plan, seed][1]
        require(
            relative(sibling.get("probe")) == relative(r.get("probe")),
            "unexplained difference in shared scout",
        )
        z = r.get("probe")
        if not z or not z["join"]:
            continue
        baseline = None
        for branch in ledger.home.ARMS:
            k = ("return", seat, job, direction, branch, seed)
            expected.add(k)
            v = study[k][1]
            require(survey.match_scout(v) == z, "changed pilot before crossing")
            w = v["retreat"]
            if branch == "follow":
                baseline = w
            if branch == "look":
                require(
                    all(
                        w[k] == baseline[k]
                        for k in ("at", "log", "hp", "after", "where")
                    ),
                    "unpaid observation",
                )
    require(expected == {k for k in study if k[0] == "return"}, "selected by outcome")
    return len(expected)


def on_foot(result):
    with (ORIGIN / "motion.csv").open(encoding="utf-8-sig") as f:
        old = list(reader.DictReader(f))
    out = []
    for v in old:
        for side, code in [("east", "foot"), ("west", "west")]:
            key = (v["grid"], v["seat"], v["rider"], code, "walk", int(v["seed"]))
            w = result.get(key)
            if w is None:
                continue
            require(int(v[side + "Possession"]), "never acquired")
            out.append(
                dict(
                    grid=key[0],
                    seat=key[1],
                    rider=key[2],
                    side=side,
                    seed=v["seed"],
                    usualInstalled=v[side + "Installed"],
                    footResult=w["stage"],
                    footInstalled=w["installed"] if w["active"] else "",
                    **{
                        k: w[k] if w["active"] else ""
                        for k in ("safe", "dead", "inside", "pilotInside")
                    }
                )
            )
    require(len(out) == sum(k[4] == "walk" for k in result), "missing paired opening")
    return csv(out)


def assignment(r):
    pre = r.get("previous", r)
    if "first" not in pre:
        source = pre["prior"]
        stage = "first-" + (
            pre["after"]["stage"]
            if pre.get("after")
            else source.get("last", {}).get("stage", source["stop"])
        )
        return stage, {
            "firstInstalled": int(stage == "first-installed"),
            "second": 0,
            "choice": 0,
            "walked": 0,
            "installed": 0,
            "openDrop": 0,
            "safe": 0,
            "dead": 0,
            "inside": 0,
        }
    after = pre["after"]
    decision = after["division"]
    z = r.get("route")
    finish = z["reason"] if z else after["stage"]
    return finish, {
        "firstInstalled": 0,
        "second": 1,
        "choice": int(bool(decision)),
        "walked": int(bool(z)),
        "installed": int(finish == "installed"),
        "openDrop": int(finish in ("loose", "dark")),
        **team(z["party"] if z else after["end"]["people"]),
    }


def contrast(m, study):
    rows = []
    for start in ledger.split.STARTS:
        for seed in range(start, start + 32):
            by_arm = defaultdict(dict)
            for seat, member in (("Barbarian", "guest"), ("Ref", "guard")):
                stay, walk, rule = [
                    study["split", seat, member, "east", plan, seed][1]
                    for plan in ledger.split.ARMS
                ]
                observed = None
                if "first" in stay and stay["after"]["division"]:
                    other = walk["previous"]
                    first = stay["after"]
                    second = other["after"]
                    observed = first["division"]["observed"]
                    require(
                        stay["first"] == other["first"]
                        and first["division"] == {**second["division"], "leave": False}
                        and all(
                            first[k] == second[k]
                            for k in ("departed", "defender", "ready", "shore")
                        ),
                        "changed preconditions",
                    )
                    require(
                        rule == (walk if all(observed.values()) else stay),
                        "oracle split",
                    )
                else:
                    require(stay == walk == rule, "different unchanged branch")
                for arm, v in zip(ledger.split.ARMS, [stay, walk, rule], strict=True):
                    stage, bits = assignment(v)
                    by_arm[arm][seat] = dict(
                        stage=stage,
                        saw=int(all(observed.values())) if observed else "",
                        **bits
                    )
            for arm, (a, b) in (
                (k, (v["Barbarian"], v["Ref"])) for k, v in by_arm.items()
            ):
                require(
                    all(a[f] == b[f] for f in ("second", "firstInstalled")),
                    "asymmetric first leg",
                )
                rows.append(
                    {
                        "grid": m,
                        "wave": start,
                        "seed": seed,
                        "plan": arm,
                        "barbarian": a["stage"],
                        "guard": b["stage"],
                        "sawBard": a["saw"],
                        "guardSawBard": b["saw"],
                        "installedNet": a["installed"] - b["installed"],
                        "safeNet": a["safe"] - b["safe"],
                        "deadNet": a["dead"] - b["dead"],
                        "open": a["inside"] + b["inside"],
                        "openDrop": a["openDrop"] + b["openDrop"],
                    }
                )
    return rows


def tables(work, choice):
    walks = {}
    report = defaultdict(dict)
    rows = defaultdict(list)
    counts = defaultdict(Counter)
    paired = []
    go = 0
    for m, study in work.items():
        if m in choice["quarantined"]:
            continue
        paired.extend(contrast(m, study))
        go += compare_return(m, study)
        for (phase, seat, rider, direction, plan, seed), (_, r, _) in study.items():
            base = {
                "grid": m,
                "seat": seat,
                "rider": rider,
                "side": direction,
                "plan": plan,
            }
            extra = {}
            if phase == "trail":
                extra["carrier"] = r.get("previous", r)["after"]["grasp"]["role"]
                stage = r.get("route", {}).get("reason", "no-turn")
                stats = walk(r)
                walks[m, seat, rider, direction, plan, seed] = dict(
                    stage=stage, **stats
                )
            elif phase == "split":
                stage, stats = assignment(r)
            elif phase in ("news", "mirror"):
                stage, stats = message(r)
                if "first" in r:
                    report[m, rider, seed][plan] = r
            elif phase == "repair":
                stage = r["next"]["stage"]
                stats = {"actions": len(r["next"]["eye"]["log"])}
            elif phase == "entry":
                stage, stats = flight(r)
            else:
                v = r["retreat"]
                stage = "back" if v["jump"] else "down"
                stats = {
                    "seen": int(v["seen"]),
                    "jump": int(bool(v["jump"])),
                    "returnedWithView": int(v["seen"] and bool(v["jump"])),
                    "center": int(bool(v["moves"])),
                    "hit": sum(x["hit"] is not None for x in v["log"]),
                    "hp": v["hp"],
                }
                extra = {"feet": v["jump"]["feet"] if v["jump"] else ""}
            rows[phase].append(
                dict(**base, seed=seed, stage=stage, **stats, **extra, proof=digest(r))
            )
            counts[phase, m, seat, rider, direction, plan].update(cases=1, **stats)
    choices = []
    for (m, rider, seed), panels in report.items():
        for order, result in same_choice(m, panels).items():
            choices.append(dict(grid=m, rider=rider, seed=seed, order=order, **result))
    for (phase, m, seat, rider, direction, plan), values in counts.items():
        rows[phase + "-summary"].append(
            dict(grid=m, seat=seat, rider=rider, side=direction, plan=plan, **values)
        )
    return {
        "division.csv": csv(paired),
        "landing.csv": csv(choices),
        "paired.csv": on_foot(walks),
        **{n + ".csv": csv(v) for n, v in rows.items()},
    }, go


def render(index, batches):
    work = {m: {} for m in grid.MODES}
    for m, key, q, r, prev in ledger.unpack(index, batches):
        require(key not in work[m], "duplicate opening")
        work[m][key] = q, r, prev
    keys = sorted(set().union(*work.values()))

    def verify_case(m, key, value):
        if key == "map":
            board.chart(m)
            board.course(m)
        elif value is not None:
            audit.check(m, key, *value)

    selected = grid.choose(
        {m: {"map": True, **{k: v.get(k) for k in keys}} for m, v in work.items()},
        verify_case,
    )
    reports, returned = tables(work, selected)
    active = [m for m in grid.MODES if m not in selected["quarantined"]]
    out = {
        **ledger.files(index, batches),
        **reports,
        "chart.csv": csv([z for m in active for z in board.chart(m)]),
        "corrected.json": encode({m: board.course(m) for m in active}),
    }
    out["summary.json"] = encode(
        {
            "grid": selected,
            "sources": sources(),
            "rankEligible": False,
            "scope": "2D-local-conditions",
            "cases": {k: len(t[0]) for k, t in batches.items()},
            "retreatPairs": returned,
            "programs": {k: digest(v.protocol()) for k, v in ledger.PHASES.items()},
            "checkers": {
                n: sha((HERE / n).read_bytes())
                for n in (
                    "dens_ledger.py",
                    "dens_grid.py",
                    "dens_survey.py",
                    "dens_audit.py",
                    "dens_report.py",
                    "grid_policy.py",
                    "grid_audit.py",
                    "grasp_audit.py",
                    "vigil_audit.py",
                    "treasury_sight.py",
                    "treasury_lane.py",
                    "perch_audit.py",
                )
            },
            "files": {k: sha(v) for k, v in out.items()},
        }
    )
    return out


def verify(path=PUBLIC):
    out = render(*ledger.parse(path))
    require(
        set(out) == {p.name for p in path.iterdir()}
        and all((path / n).read_bytes() == v for n, v in out.items()),
        "changed evidence",
    )
    return json.loads(out["summary.json"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--generate", type=Path, nargs=2)
    a = parser.parse_args()
    if a.generate:
        src, dest = a.generate
        require(
            not dest.exists() and not dest.resolve().is_relative_to(ROOT),
            "new external destination",
        )
        result = render(*ledger.read(src))
        for k, v in result.items():
            write(dest / k, v)
        final = json.loads(result["summary.json"])
    else:
        final = verify()
    print(final["grid"], final["cases"], final["retreatPairs"])
