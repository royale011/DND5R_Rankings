"""Proof of handoffs, gear collection, event ordering and bounded retreat."""

import json
from collections import Counter

from . import duty_calendar as gate
from . import duty_check as proof
from . import duty_exit as exit0
from . import duty_pick as pickup
from . import duty_relay as relay
from . import fork_collect as shared
from . import fork_report as prev
from . import grid_policy as grid
from .chain_catalog import require
from .ritual_trials import load
from .validation import digest, verify_bundle

visit = gate.trial
move = pickup.group
gear = gate.kit
f = gate.f
audit = gate.audit
v = gate.v


def pairkey(x):
    a = x["q"]
    return a["level"], a["seed"], a["grid"], a.get("d4", 0)


class Input:
    def __init__(self, home, root):
        previous = prev.public()
        codes = {}
        for parent in ("care", "night", "return"):
            require(
                load(home / parent, "links")
                == (previous["programs"]["extra"] if parent == "night" else previous["programs"])[parent],
                "different fork parent",
            )
        codes["times"] = visit.binding(home, root / "times")
        codes["care"] = move.binding(root / "times", root / "care")
        codes["relay"] = relay.binding(root / "care", root / "relay")
        codes["pick"] = pickup.bind(root, root / "pick")
        codes["gear"] = gear.binding(root, root / "gear")
        codes["bankv"] = exit0.binding(home, root / "bankv")
        for prefix, programs in codes.items():
            for h in programs.values():
                verify_bundle(root / prefix / "programs" / h, h)
        source = (
            root / "times" / "programs" / codes["times"]["split-aid-main"] / "adventure/ambush-binding.json"
        )
        self.area = {tuple(p) for p in json.loads(source.read_text())["floor"]["h8"]}
        self.home = home
        self.root = root
        self.previous = previous
        self.meta = {"programs": codes, "batches": {}, "geometry": {}}

    def check(self, folder, tag, data, asked, bank=False):
        key = folder + "/" + tag
        require(
            [r["q"] for r in data] == asked and key not in self.meta["batches"],
            "unmatched or duplicate " + key,
        )
        self.meta["batches"][key] = [len(data), digest(data)]
        if not data:
            return
        masks = {m: {} for m in grid.MODES}
        for x in data:
            q = x["q"]
            i = (
                q["posture"],
                q["level"],
                q["seed"],
                q.get("d4", 0),
                q.get("edge"),
                q.get("pursuit"),
                q.get("assist"),
            )
            require(i not in masks[q["grid"]], "duplicate response")
            masks[q["grid"]][i] = x
            if not bank and "open" not in x:
                audit.basic(x)
        keys = sorted(set.union(*(set(t) for t in masks.values())))

        def check(m, i, x):
            if bank:
                proof.outside(m, i, x)
            else:
                proof.route(m, self.area, x)

        self.meta["geometry"][key] = grid.choose(
            {m: {i: t.get(i) for i in keys} for m, t in masks.items()}, check
        )


def row(x, y, arm, s):
    q = y["q"]
    if "open" in y:
        receipt = y["open"]
        paid = [t for t in receipt["receipts"] if t["id"] == "hand-over"]
        require(
            len(paid) <= 1 and all(e["at"] == x["cargo"] <= receipt["at"] for e in paid), "earlier delivery"
        )
        return {
            "level": q["level"],
            "grid": q["grid"],
            "side": s,
            "case": q["posture"],
            "arm": arm,
            "seed": q["seed"],
            "face": v.wave(x)["asked"],
            "roll": v.wave(x).get("rolled", v.wave(x)["asked"]),
            "trace": digest(y),
            "reason": "contact-open",
            "cut": receipt["at"],
            "life": "????",
            "hostage": None,
            "cargo": 1 if paid else None,
            "chief": None,
            "den": None,
        }
    data = shared.record(y, (arm, q["posture"], s, q["level"]), digest(x))
    return data


def results(x, y, arm, s):
    value = row(x, y, arm, s)
    keys = (
        "level",
        "grid",
        "side",
        "case",
        "arm",
        "seed",
        "face",
        "roll",
        "trace",
        "reason",
        "cut",
        "life",
        "hostage",
        "cargo",
        "chief",
        "den",
    )
    return {k: value[k] for k in keys} | {
        "basis": digest(x),
        "oldLife": audit.status(x),
        "oldHostage": int(x["delivered"]),
        "oldCargo": int(bool(x["cargo"])),
        "oldReason": audit.outcome(x),
    }


def items(ledger):
    data = []
    for tag, g, code, before in gear.tasks(ledger.home):
        arm, _case, s, _l = g
        rows = load(ledger.root / "gear", tag)
        ledger.check("gear", tag, rows, [dict(x["q"], duty="plain") for x in before])
        for x, y in zip(before, rows, strict=True):
            gate.verify_order("plain", x, y)
            require(
                all(x[k] == y[k] for k in ("exit", "contact", "look", "road", "obstacles")), "changed patrol"
            )
            hold = set()
            cost = []
            for t in y["gears"]:
                key = t["who"], t["turn"]
                require(key not in hold and t["weapon"] and t["turn"], "second item on the same turn")
                hold.add(key)
            take = gear.during(y)
            for i, r in enumerate(take):
                for p in take[:i]:
                    if p["who"] == r["who"]:
                        require(r["weapon"] != p["weapon"] and r["at"] >= p["at"] + 6, "free pickup")
                        cost.append(r["at"] - p["at"])
            if not cost:
                require(gate.same_terms(x, y), "effects without another pickup")
            data.append(
                results(x, y, arm, s)
                | {
                    "second": int(bool(cost)),
                    "extra": sum(cost),
                    "weapons": " ".join(t["weapon"] for t in take),
                    "elapsed": y["cut"] - x["cut"],
                }
            )
    return data


def carry(ledger):
    data = []
    for tag, s, l, kind, k, mode, source in move.tasks(ledger.home):
        qs = [dict(x["q"], duty=mode) for x in source]
        layers = {}
        for folder in ("care", "relay", "pick"):
            label = ("relay-" + tag) if folder == "pick" else tag
            layers[folder] = load(ledger.root / folder, label)
            ledger.check(folder, label, layers[folder], qs)
        if mode == "plain":
            layers["times"] = load(ledger.root / "pick", "times-" + tag)
            ledger.check("pick", "times-" + tag, layers["times"], qs)
        for i, x in enumerate(source):
            first = layers["care"][i]
            extra = layers["relay"][i]
            final = layers["pick"][i]
            for y in (first, extra, final):
                gate.verify_order(mode, x, y)
                if "open" not in y:
                    proof.carry(x, y)
            require("open" not in final, "new contact outstanding")
            task = final.get("retiring") or {}
            if mode == "plain":
                owner = layers["times"][i]
                require(gate.observe(owner) == gate.observe(final), "care changed outcome after equal access")
            data.append(
                results(x, final, kind, s)
                | {
                    "mode": mode,
                    "oldCarry": digest(first),
                    "oldResult": gate.observe(first)[0],
                    "oldPeople": gate.observe(first)[2],
                    "withGear": digest(extra),
                    "owner": len(layers["times"][i]["pickups"]) if mode == "plain" else None,
                    "arrived": task.get("at"),
                    "delay": task.get("at", 0) - task.get("ordered", 0),
                    "n": len(task.get("pairs", [])),
                    "relay": int(bool(task.get("moves"))),
                    "legs": len(task.get("moves", [])),
                    "items": len(task.get("equipment", [])),
                    "wake": task.get("complete"),
                    "reported": final["checks"][0]["reported"] if final["checks"] else None,
                }
            )
    return data


def watches(ledger):
    out = []
    runs = ledger.root
    for tag, s, l, kind, k, data, new in gate.pairs(ledger.home, runs):
        old = load(ledger.home / "patrol", tag)
        earlier = ledger.previous["batches"]["watch-" + tag]
        require(earlier == [len(old), digest(old)], "previous watch")
        live = {}
        for mode in visit.MODES:
            subset = visit.choose(data, mode)
            name = mode + "-" + tag
            play = load(runs / "times", name)
            ledger.check("times", name, play, [dict(x["q"], duty=mode) for x in subset])
            for x, y in zip(subset, play, strict=True):
                gate.verify_order(mode, x, y)
                if mode == "plain":
                    require(gate.same_terms(x, y), "unassigned activity")
                live[mode, pairkey(x)] = y
            if mode == "plain":
                continue
            targets = gate.additional(visit.choose(new, mode))
            adjusted = load(runs / "renewed", name)
            ledger.check("renewed", name, adjusted, [dict(x["q"], duty=mode) for x in targets])
            for x, y in zip(targets, adjusted, strict=True):
                gate.verify_order(mode, x, y)
                live[mode, pairkey(x)] = y
            if mode == "handover":
                for x, y in zip(old, play, strict=True):
                    require(
                        all(x[k] == y[k] for k in y if k not in ("q", "checks")),
                        "new roster changed old pressure",
                    )
        rescue = {
            pairkey(y): y
            for mode in ("plain", "quarter")
            for y in load(runs / "pick", "relay-" + mode + "-" + tag)
        }
        for x, y in zip(data, new, strict=True):
            idx = pairkey(x)
            require(not y["checks"] and idx == pairkey(y), "unpaid check")
            for policy in gate.CLOCKS:
                actual = "quarter" if policy == "carried" else policy
                z = y if policy == "plain" else live.get((actual, idx), y)
                if policy == "carried" and idx in rescue:
                    z = rescue[idx]
                if z is y and policy != "plain":
                    require(not v.wave(x)["plan"], "lost investigation")
                checks = z["open"]["evidence"] if "open" in z else z["checks"]
                last = checks[-1] if checks else {}
                act = last.get("order", {})
                if checks and "open" not in z and (y["chiefState"]["warned"] or not y["chief"]):
                    require(gate.observe(y) == gate.observe(z), "warning to an already alerted room")
                out.append(
                    results(y, z, kind, s)
                    | {
                        "policy": policy,
                        "count": len(checks),
                        "normal": sum(t["status"] == "unconfirmed" for t in checks),
                        "reasonType": act.get("kind", ""),
                        "source": last.get("from", ""),
                        "expected": act.get("expected"),
                        "who": act.get("observer"),
                        "issued": act.get("issued"),
                        "due": act.get("due"),
                        "inspected": last.get("checked"),
                        "told": last.get("reported"),
                        "first": last.get("first"),
                        "prior": int(y["chiefState"]["warned"]),
                        "effect": last.get("status", "none"),
                    }
                )
    return out


def retreats(ledger):
    rows = []
    for s, l, k, before in exit0.groups(ledger.home):
        key = f"{s}-{l}"
        data = load(ledger.root / "bankv", key)
        ledger.check(
            "bankv",
            key,
            data,
            [dict(x["q"], edge=d, pursuit=p, assist=a) for d, p, a in exit0.SCENES for x in before],
            True,
        )
        for i, y in enumerate(data):
            x = before[i % len(before)]
            proof.back(x, y)
            t = v.op(y)["breakAway"]
            q = y["q"]
            after = v.op(y)["log"][t["logSize"] :]
            counts = Counter(z["type"] for z in after)
            reached = y["meeting"] is not None
            deaths = sum(t["dead"] for t in t["checkpoint"]["players"])
            later = sum(int(v[1]) for v in audit.mark(y, "horizon")["body"])
            rows.append(
                {
                    "side": s,
                    "case": q["posture"],
                    "level": l,
                    "grid": q["grid"],
                    "seed": q["seed"],
                    "edge": q["edge"],
                    "stance": q["pursuit"],
                    "assist": int(q["assist"]),
                    "driver": q["driver"],
                    "rally": t["at"],
                    "stop": y["exit"]["at"],
                    "holding": counts["leave-post"],
                    "stepped": sum(t.get("leave", False) for t in after),
                    "close": sum(t.get("why") == "close" for t in after),
                    "attacks": counts["attack"],
                    "help": counts["aid"],
                    "magic": counts["heal"],
                    "grips": len(t["grips"]),
                    "carried": counts["carried"],
                    "lostSight": len(t["covered"]),
                    "status": y["exit"]["stop"],
                    "earlier": deaths,
                    "deaths": later,
                    "confirmed": int(reached),
                    "complete": int(reached and not later),
                    "joined": 4 - later if reached else 0,
                    "meeting": y["meeting"]["at"] if reached else None,
                    "dutyEnd": y["meeting"]["campEnd"] if reached else None,
                    "cargo": y["cargo"],
                    "trace": digest(y),
                    "basis": digest(x),
                }
            )
    return rows
