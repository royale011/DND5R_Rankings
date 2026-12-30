"""Audit the fixed two-team comparison with PHB group Initiative and separate turns."""

import json
import sys
import tempfile
from collections import Counter
from pathlib import Path

from strength.storage import ROOT

from . import captive_initiative as execution
from . import captive_report as table
from . import captive_sentries as sentries
from . import captive_signal as signal
from . import grid_policy as grid
from .chain_catalog import require
from .chapter_trials import save
from .cordon_grants import roll
from .live_pilot import sha
from .margin_review import LABELS
from .ritual_trials import load
from .validation import digest, verify_bundle

trial = execution.trial
ALERT = tuple(a for a in signal.ARMS if a not in signal.action.PARENTS)
ARMS = (*execution.ARMS, *("group-" + a for a in (*execution.ARMS, *ALERT)))
PAIRS = (
    *((a, "group-" + a) for a in execution.ARMS),
    ("group-blunt", "group-ordinary"),
    ("group-ordinary", "group-able"),
    ("group-blunt", "group-adapt"),
    ("group-adapt", "group-ordinary"),
    ("group-ordinary", "group-close"),
    ("group-unguided", "group-ordinary"),
    *(("group-" + a, "group-" + b) for a, b in signal.PAIRS if (a, b) != ("ordinary", "able")),
)


def identify(who):
    if who in ("Errk", "Yeemik"):
        return "Goblin Boss"
    if who == "Ripper":
        return "Wolf"
    if who == "Klarg":
        return "Bugbear"
    if who == "guide":
        return "guide"
    require(who.startswith(("guard-", "road-goblin-", "den-goblin-")), "unknown actor")
    return "Goblin"


def audit_initiative(x):
    c = x["checkpoint"]
    q = x["q"]
    groups = {}
    rooms = {}
    reused = 0
    for v in c["initiative"]:
        room = v["room"]
        actor = v["who"]
        current = rooms.setdefault(room, set())
        require(actor not in current and identify(actor) == v["type"], "wrong group")
        current.add(actor)
        key = room, v["type"], v["penalty"]
        first, faces = groups.setdefault(key, (actor, v["faces"]))
        require(
            v["source"] == first and faces == v["faces"] and len(faces) == 1 + int(v["penalty"]),
            "regrouped after seeing a roll",
        )
        reused += actor != first
        if room == "h8":
            expected = [
                roll(q["seed"], 20, "den", "h8", 1, "initiative", first, j) for j in range(len(faces))
            ]
            require(faces == expected, "wrong H8 initiative")
        else:
            require(room in ("road", "h6") and not v["penalty"], "unbound roll")
    require(rooms.get("road") == {f"road-goblin-{i}" for i in range(1, 5)}, "missing ambusher")
    den = {"Errk", "Yeemik", "guide", *c["goers"], *(f"den-goblin-{j}" for j in range(1, 6))}
    require(rooms.get("h6", set()) == (den if c["openH6"] else set()), "missing captor")
    require(
        rooms.get("h8", set())
        == (
            {"Klarg", "Ripper", "guard-a", "guard-b"}
            if any(t["type"] == "breach" for t in x["log"])
            else set()
        ),
        "missing defenders",
    )
    expected = {(room, who): values[0] for (room, _, _), (who, values) in groups.items() if room != "h8"}
    initiative = [e for e in x["addressed"] if e[9] == "initiative"]
    actual = [(e[6], e[8], e[5]) for e in initiative if e[0] == "shared"]
    require(
        len(actual) == len(expected) and {(r, w): f for r, w, f in actual} == expected,
        "extra initiative draw",
    )
    players = Counter((e[6], e[0]) for e in initiative if e[0] != "shared")
    require(
        all(players["road", p] == 2 and players["h6", p] == int(c["openH6"]) for p in table.audit.PEOPLE),
        "merged player initiative",
    )
    return reused


def basis(out):
    return {
        p.name: sha(p.read_bytes())
        for p in [Path(__file__), Path(execution.__file__), Path(sentries.__file__), out / "runner.json"]
    }


def report(parent, folder, extra, out):
    require(
        all(not p.resolve().is_relative_to(ROOT.resolve()) for p in (parent, folder, extra, out)),
        "external only",
    )
    previous = signal.public(out)
    first = json.loads((out / "proof.json").read_text())
    codes = load(folder, "links")
    require(
        load(parent, "links") == first["programs"] and codes.keys() == first["programs"].keys(),
        "different baseline",
    )
    with tempfile.TemporaryDirectory(dir=folder) as tmp:
        for k, v in first["programs"].items():
            verify_bundle(folder / "programs" / codes[k], codes[k])
            require(codes[k] == execution.build(Path(tmp), parent / "programs" / v).name, "different program")
    rows = [
        {k: int(v) if k in ("level", "seed", *table.NUMBERS) else v for k, v in r.items()}
        for r in table.data(out / "routes.csv.gz")
        if r["arm"] in execution.ARMS
    ]
    detail = []
    raw = {}
    checks = {name: {m: {} for m in grid.MODES} for name in execution.ARMS}
    for side in trial.SIDES:
        parents = {}
        summaries = {}
        for name in execution.ARMS:
            key = name + "-" + side
            trials = load(folder, key)
            prev = trial.POLICIES[name][0]
            baseline = parents.get(prev)
            data = trial.combine(side, name, baseline, trials)
            raw[key] = [len(trials), digest(trials)]
            if name in ("ordinary", "blunt"):
                parents[name] = data
            sums = {}
            for k, x in data.items():
                lv, s, m = k
                label = "group-" + name
                executed = x["q"]["captive"] == trial.expand(name)
                checks[name][m][side, lv, s] = x if executed else None
                if executed:
                    if prev:
                        table.common(baseline[k], x, name)
                    count = audit_initiative(x)
                    r = table.audit.inspect(x, side, label)
                    r.update(source=label)
                    detail.append(
                        {
                            a: r[a]
                            for a in (
                                "level",
                                "grid",
                                "seed",
                                "side",
                                "arm",
                                "roadWin",
                                "ko",
                                "custody",
                                "informed",
                                "agreed",
                                "h6",
                                "delivered",
                                "open",
                                "safe",
                                "dead",
                                "witness",
                            )
                        }
                        | {"shared": count}
                    )
                else:
                    r = {**summaries[prev][k], "arm": label}
                sums[k] = r
                rows.append(r)
            summaries[name] = sums
            print(key, len(trials), flush=True)

    def inspect(m, k, x):
        if x is not None:
            table.audit.geometry(m, k, x)

    geo = {name: grid.choose(d, inspect) for name, d in checks.items()}
    del checks
    more, messages, runners, additional, alerts = signal.collect(
        {"programs": codes, "inputs": raw}, folder, extra, audit_initiative
    )
    rows.extend({**r, "arm": "group-" + r["arm"]} for r in more if r["arm"] in ALERT)
    geo.update(alerts)
    teams, pairs, effects = table.summarize(rows, ARMS, PAIRS)
    mode = table.primary(previous, geo)
    history = table.data(out / "runner-history.csv")
    for col in ("direction", "withOpen"):
        t = Counter(e[col] for e in effects if e["grid"] == mode and e["part"] == "all")
        history.append({"scope": "turns-" + col, "n": sum(t.values()), **{k: t[k] for k in LABELS}})
    info = {
        "rankEligible": False,
        "primary": mode,
        "basis": basis(out),
        "geometry": geo,
        "programs": codes,
        "rules": execution.authority(),
        "sentries": sentries.inputs(),
        "executed": len(detail),
        "inputs": raw,
        "alerts": additional,
        "runners": runners,
        "dispatches": len(messages),
        "files": [
            save(out, "messages", messages, compress=True),
            save(out, "groups", detail, compress=True),
            save(out, "group-teams", teams),
            save(out, "group-paired", pairs),
            save(out, "group-effects", effects),
            save(out, "history-all", history),
            save(out, "sentries", sentries.report(folder, codes)),
        ],
    }
    (out / "order.json").write_text(json.dumps(info, indent=2, sort_keys=True) + "\n")
    public(out)


def public(out=table.PUBLIC):
    previous = signal.public(out)
    state = json.loads((out / "order.json").read_text())
    require(
        state["rankEligible"] is False
        and state["basis"] == basis(out)
        and state["rules"] == execution.authority()
        and state["sentries"] == sentries.inputs()
        and state["primary"] == table.primary(previous, state["geometry"])
        and set(state["geometry"])
        == set(execution.ARMS) | {s + "-" + k for s in trial.SIDES for k in signal.action.SIGNALS}
        and set(state["alerts"])
        == {
            s + "-" + k + "-" + v
            for s in trial.SIDES
            for k in signal.action.SIGNALS
            for v in ("living", "fighting")
        }
        and state["dispatches"] == sum(n for n, _ in state["alerts"].values())
        and set(state["inputs"]) == {a + "-" + s for a in execution.ARMS for s in trial.SIDES}
        and state["executed"] == sum(n for n, _ in state["inputs"].values()),
        "unverified initiative",
    )
    expected = {
        "messages.csv.gz": state["dispatches"],
        "group-teams.csv": 24 * len(ARMS),
        "group-paired.csv": 12 * len(ARMS),
        "group-effects.csv": 12 * len(PAIRS),
        "groups.csv.gz": state["executed"],
        "history-all.csv": len(table.data(out / "runner-history.csv")) + 2,
        "sentries.csv": 16,
    }
    require(
        len(state["files"]) == len(expected) and {k: n for k, n, h in state["files"]} == expected,
        "missing initiative",
    )
    for k, n, h in state["files"]:
        require(sha((out / k).read_bytes()) == h and len(table.data(out / k)) == n, "bad initiative data")
    return state


if __name__ == "__main__":
    report(*(Path(a) for a in sys.argv[1:]))
