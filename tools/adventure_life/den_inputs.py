"""The H6 floor comes from the chapter. The stair and starting cells are trial choices."""

from strength.adventure.chain_catalog import read, require
from strength.adventure.crag_records import inside
from strength.adventure.monster_editions import ordinary
from strength.adventure.validation import digest


def floor():
    source = "adventure/adventure-pabtso.json"
    head = read(source, "/adventureData/0/data/1/entries/7")
    site = head["entries"][4]["entries"]
    room = site[7]
    m = site[1]["images"][0]
    printed = room["entries"]
    require(
        room["id"] == "04f"
        and "Five" in printed[2]
        and "two" in printed[2]
        and "1 hit point" in printed[3]
        and "truce" in printed[4].lower()
        and "Yeemik" in printed[5]
        and "1d6" in printed[6],
        "changed den",
    )
    require(
        "muffles" in str(head["entries"][3]) and "dark" in str(head["entries"][3]),
        "sight and hearing",
    )
    (guide,) = [
        g
        for g in read("bestiary/bestiary-pabtso.json", "/monster")
        if g["name"] == "Sildar Hallwinter"
    ]
    require(
        guide["hp"]["average"] == 27
        and guide["dex"] == 10
        and "any weapons or armor" in str(printed[-2]),
        "wrong captive",
    )
    (area,) = [g["points"] for g in m["mapRegions"] if g["area"] == room["id"]]
    grid = m["grid"]
    unit = grid["size"] / grid["scale"]
    cells = [
        [x, y]
        for y in range(21)
        for x in range(30)
        if inside(
            grid["offsetX"] % unit + (x + 0.5) * unit,
            grid["offsetY"] % unit + (y + 0.5) * unit,
            area,
        )
    ]
    # Northern floor and upper southern ledge. The intermediate step is
    # the only place where the party can walk up or down in this trial.
    tiles = [[x, y, 1 if [x, y] == [3, 7] else 2 if y >= 8 else 0] for x, y in cells]
    require(
        all([x, 5, 0] in tiles for x in range(1, 6))
        and [3, 6, 0] in tiles
        and [3, 7, 1] in tiles
        and [3, 8, 2] in tiles,
        "disconnected stair",
    )
    ranks = [[5, 5, 0], [4, 5, 0], [3, 5, 0], [2, 5, 0], [1, 5, 0]]
    bosses = [[3, 8, 2], [5, 8, 2]]
    runner = [2, 4, 0]
    hostage = [5, 9, 2]
    require(
        all(p in tiles for p in [*ranks, *bosses, runner, hostage]),
        "position outside printed floor",
    )
    guards = {}
    for edition in ("XMM", "MM"):
        guards[edition] = {}
        for tag in ("Goblin", "Goblin Boss"):
            mob = ordinary(tag, edition, source="MM", variant=False)
            require(
                "Common" in mob["languages"] and "Goblin" in mob["languages"],
                "lost shared language",
            )
            if tag == "Goblin Boss":
                require(mob["int"] <= 15, "unreviewed Influence DC")
            guards[edition][tag] = digest(mob)
    (action,) = [
        q
        for q in read("actions.json", "/action")
        if q.get("source") == "XPHB" and q["name"] == "Influence"
    ]
    (hostile,) = [
        q
        for q in read("variantrules.json", "/variantrule")
        if q.get("source") == "XPHB" and q["name"] == "Hostile [Attitude]"
    ]
    require(
        "default DC equal to 15" in str(action) and "Disadvantage" in str(hostile),
        "changed request",
    )
    return dict(
        action=digest(action),
        attitude=digest(hostile),
        source=digest(room),
        features=digest(head["entries"][3]),
        map=digest(m),
        guide=digest(guide),
        foes=guards,
        floor=tiles,
        lower=ranks,
        bosses=bosses,
        runner=runner,
        guideAt=hostage,
        entry=[[x, 5, 0] for x in range(6, 10)],
        witness="authored-west-approach-v1",
    )
