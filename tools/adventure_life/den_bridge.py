"""The two chambers use separate alarms. The printed footprint is not a statement of positions."""

from strength.adventure.chain_catalog import read, require
from strength.adventure.crag_records import shape
from strength.adventure.monster_editions import ordinary
from strength.adventure.validation import digest


def bridge():
    label = "adventure/adventure-pabtso.json"
    root = "/adventureData/0/data/1/entries/7/entries/4/entries/"
    rooms = shape()
    require(len(rooms["h7"]) == 42 and len(rooms["h8"]) == 37, "binding")
    print7 = read(label, root + "8")
    print5 = read(label, root + "6")
    print8 = read(label, root + "9")
    require(
        "Three" in print7["entries"][2]
        and "warn Klarg" in print7["entries"][2]
        and "waterfall" in print7["entries"][2],
        "warning",
    )
    path = [
        [6, 5],
        [6, 4],
        [7, 3],
        [8, 2],
        [8, 1],
        [9, 1],
        [10, 1],
        [11, 1],
        [11, 2],
        [12, 2],
        [13, 3],
        [14, 4],
        [15, 5],
        [16, 6],
        [17, 6],
        [18, 7],
        [19, 7],
    ]
    # The west queue, upper bridge and the adjacent pool surroundings share
    # local positions. Never place a character in the lower stream here.
    link = path[:-1] + [
        [7, 4],
        [6, 3],
        [8, 3],
        [7, 2],
        [12, 3],
        [13, 2],
        [13, 4],
        [14, 3],
        [14, 5],
        [15, 4],
        [16, 5],
        [15, 6],
        [18, 6],
        [17, 7],
    ]
    tiles = [[x, y, 0] for x, y in link + rooms["h7"]]
    require(len(set(map(tuple, tiles))) == len(tiles), "duplicate")
    ranks = {
        "courier": [23, 6, 0],
        "pool-a": [24, 7, 0],
        "pool-b": [22, 4, 0],
        "pool-wolf-a": [22, 7, 0],
        "pool-wolf-b": [21, 5, 0],
    }
    sentry = [14, 4, 0]
    stairs = [22, 9, 0]
    require(all(p in tiles for p in [*ranks.values(), sentry, stairs]), "positions")
    records = {}
    for edition in ("MM", "XMM"):
        m = ordinary("Wolf", edition, source="MM", variant=False)
        require(
            m["hp"]["average"] == 11
            and m["dex"] == 15
            and "Pack Tactics" in str(m)
            and "Prone" in str(m["action"]).title(),
            "changed wolf",
        )
        records[edition] = digest(m)
    return dict(
        rooms={
            name: digest(x)
            for name, x in zip(
                ("bridge", "pools", "chief"), (print5, print7, print8), strict=True
            )
        },
        floor=tiles,
        entry=[],
        lane=[[*q, 0] for q in path],
        ranks=ranks,
        sentry=sentry,
        stairs=stairs,
        wolves=records,
        area="pool",
        map=digest(tiles),
    )
