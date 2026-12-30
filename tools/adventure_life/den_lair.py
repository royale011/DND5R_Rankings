"""Materialize the stair approach with the exact creature versions for this chapter."""

from functools import cache

from strength.adventure.chain_catalog import read, require
from strength.adventure.crag_records import shape
from strength.adventure.monster_editions import ordinary
from strength.adventure.validation import digest


@cache
def lair():
    source = read(
        "adventure/adventure-pabtso.json",
        "/adventureData/0/data/1/entries/7/entries/4/entries/9",
    )
    notes = {
        v["name"]: v["entries"]
        for v in source["entries"]
        if isinstance(v, dict) and v.get("name")
    }
    require(
        "14 or higher" in notes["Development"][0]
        and "dc 10" in notes["Development"][2]
        and "half cover" in notes["Supplies"][0]
        and "once per round" in notes["Fire Pit"][0],
        "changed room",
    )
    floor = [[x, y, 0] for x, y in shape()["h8"]]
    entry = [[22, 9, 0], [22, 8, 0]]
    # Like the older four-person case, the floor is printed and these
    # exact positions are explicit scenario assumptions.
    ranks = dict(
        Klarg=[24, 14, 0],
        Ripper=[23, 14, 0],
        panelA=[24, 15, 0],
        panelB=[25, 13, 0],
        courier=[26, 13, 0],
    )
    deploy = [[22, 11, 0], [22, 10, 0]] + entry
    pit = [23, 13, 0]
    crack = [19, 11, 0]
    require(
        len(floor) == 37
        and all(x in floor for x in [*ranks.values(), pit, crack, *deploy[:2]]),
        "wrong map",
    )
    bear = {}
    for edition in ("MM", "XMM"):
        x = ordinary("Bugbear", edition, source="MM", variant=False)
        new = edition == "XMM"
        require(
            x["dex"] == 14
            and x["speed"]["walk"] == 30
            and x["hp"]["average"] == (33 if new else 27)
            and (x["ac"][0] == 14 if new else x["ac"][0]["ac"] == 16),
            "changed Klarg",
        )
        require(
            [a["name"] for a in x["action"]]
            == (["Grab", "Light Hammer"] if new else ["Morningstar", "Javelin"]),
            "kit",
        )
        require(
            all("{@hit 4}" in str(k) for k in x["action"])
            and (
                all(
                    z in str(x["action"])
                    for z in ["2d6 + 2", "dc 12", "3d4 + 2", "reach 10"]
                )
                and x["gear"][-1]["quantity"] == 3
                if new
                else "2d8 + 2" in str(x["action"])
                and "Surprise Attack" in str(x["trait"])
            ),
            "changed attack",
        )
        bear[edition] = dict(
            version=digest(x),
            hp=x["hp"]["average"],
            armor=14 if new else 16,
            perception=(x["wis"] - 10) // 2,
            hammers=3 if new else 2,
        )
    return dict(
        area="chief",
        floor=floor,
        entry=entry,
        ranks=ranks,
        deploy=deploy,
        bear=bear,
        pit=pit,
        crack=crack,
        map=digest([floor, entry]),
        source=digest(source),
    )
