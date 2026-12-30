"""Disjoint CPU samples for the fixed roster, separate from elapsed-time trials."""

import json
from collections import Counter

from strength.adventure.chain_catalog import require

CATEGORIES = (
    "snapshot",
    "movement",
    "sensing",
    "pay",
    "policy",
    "resume",
    "verify",
    "settle",
    "setup",
    "runtime",
)


def bucket(stack):
    for file, fn in stack:
        # One charge per sample. The closest identifiable operation wins.
        if fn in ("(idle)", "(garbage collector)", "(program)"):
            return "runtime"
        if file == "session" and fn in (
            "#snapshot",
            "#all",
            "#positions",
            "position",
            "#place",
            "zoneOf",
        ):
            return "snapshot"
        if file == "native_payments" and fn == "snapshot" or file == "observe-guard":
            return "snapshot"
        if file in (
            "aftermath_street",
            "aftermath_distance",
            "afterguard_path",
            "steading_geometry",
            "giants_geometry",
            "raid_paths",
            "terrain",
        ) or fn in (
            "moveBody",
            "move",
            "route",
            "walkRoute",
            "planWalk",
            "currentSpeed",
            "reachDistance",
            "near",
            "combatRange",
            "zone",
            "position",
            "targetSpot",
        ):
            return "movement"
        if fn in (
            "sight",
            "observation",
            "readCover",
            "observe",
            "visible",
            "sense",
            "publicObserve",
            "structuralSight",
            "view",
            "illuminated",
            "creatureCover",
            "covers",
            "bodyCover",
            "light",
            "hypnotized",
        ) or file in ("damage_observation", "battle-observations", "aftermath_cover"):
            return "sensing"
        if file in (
            "native_payments",
            "casting_inventory",
            "casting",
            "live_actor",
            "capabilities",
            "warlock_cunning",
        ) or fn in (
            "enumerate",
            "commit",
            "wizardDefense",
            "can",
            "pay",
            "spellsAt",
            "spellReady",
            "nativePayments",
            "cast",
            "certifyParty",
            "offer",
            "#paths",
            "readableBook",
            "quote",
            "terms",
            "combatPrice",
        ):
            return "pay"
        if file in (
            "choice",
            "giants_policy",
            "steading_policy",
            "steading_guide_policy",
            "slot_policy",
            "aftermath_aid",
            "raid_orders",
        ) or fn in (
            "choose",
            "chooseGiantsAction",
            "chooseSteading",
            "order",
            "decide",
            "chooseArea",
            "propose",
            "regular",
            "pcTurn",
            "npcTurn",
        ):
            return "policy"
        if file in ("milestone", "idle") or fn in ("restore", "checkpoint", "restart"):
            return "resume"
        if (
            file in ("2A", "3A", "seat")
            and fn
            in (
                "send",
                "normalize",
                "digest",
                "hash",
                "mechanical",
                "road",
                "add",
                "finish",
                "audit",
                "compress",
            )
            or file == "session"
            and fn in ("#emit", "data", "normal", "audit")
        ):
            return "verify"
        if file in (
            "battle_clock",
            "combat",
            "steading_effects",
            "giants_riders",
            "party_battle",
            "steading_turns",
            "giants_turns",
            "march",
            "formation",
            "turn_tape",
            "slot_reaction",
            "draw_scopes",
            "session",
        ):
            return "settle"
        if fn in (
            "openSteading",
            "openGiants",
            "openSteadingGuide",
            "openParty",
            "prepare",
            "openPartyBattle",
            "attach",
            "loadEdition",
        ) or file in ("party_source", "native_source", "fort_cards", "preparation"):
            return "setup"
    return "runtime"


def collect(work):
    result = []
    for file in sorted(work.glob("*.cpuprofile")):
        data = json.loads(file.read_bytes())
        nodes = {q["id"]: q for q in data["nodes"]}
        parent = {c: i for i, v in nodes.items() for c in v.get("children", ())}

        def frame(i, nodes=nodes):
            n = nodes[i]["callFrame"]
            path = n["url"]
            module = (
                path.split("/")[-1][:-4]
                if path.startswith("file:") and path.endswith(".mjs")
                else "system"
            )
            return module, n["functionName"]

        counts = Counter()
        for n, c in Counter(data["samples"]).items():
            stack = []
            while n:
                stack.append(frame(n))
                n = parent.get(n)
            counts[bucket(stack)] += c
        require(sum(counts.values()) == len(data["samples"]) > 100, "sample loss")
        result.append([file.stem, dict(counts)])
    return result


def table(profiles):
    output = []
    require(set(profiles) == {"ref", "quick"}, "missing or unverified profile")
    for method in ("ref", "quick"):
        arms = profiles[method]
        for day in ("2A", "3A"):
            selected = [(key, s) for key, s in arms if key.startswith(day)]
            require(
                len(selected) == 4 and len({k for k, v in selected}) == 4,
                "sampling scope",
            )
            items = sum((Counter(s) for k, s in selected), Counter())
            require(
                not set(items) - set(CATEGORIES) and min(items.values()) > 0,
                "unassigned samples",
            )
            output.append(
                dict(
                    method=method,
                    day=day,
                    samples=sum(items.values()),
                    **{
                        tag: round(items[tag] * 100 / sum(items.values()), 3)
                        for tag in CATEGORIES
                    },
                    rankEligible=False,
                )
            )
    return output
