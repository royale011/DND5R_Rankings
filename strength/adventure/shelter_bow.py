"""Re-use the two actual archery kits. No free projectile, feat or movement."""

import json

from . import shelter_breach as hit
from .cove_eye_edition import install
from .field_profiles import require
from .validation import digest, encode

BOWS = {"Fighter": (115, "Longbow", 8, 2), "Ref": (177, "Shortbow", 6, 5)}


def child(parent, who):
    item, name, die, slot = BOWS[who]
    stem = hit.child(parent, who)
    files = hit.LAB.base.files(stem)
    cfg = json.loads(files["workshop.json"])
    raw = hit.core.prior.field.burden_sheets.read("items-base.json")["baseitem"][item]
    stock = cfg["stock"]["cleric"]["inventory"]
    require(
        raw["name"] == name
        and raw["ammoType"] == "arrow|xphb"
        and raw["dmg1"] == f"1d{die}"
        and stock[slot]["name"] == name
        and stock[0]["name"] == "Arrows (20)"
        and stock[0]["hundredths"] == 100
        and any(r["name"] == "Quiver" for r in stock),
        "illegal starting kit",
    )
    gear = cfg["rules"]["Pillar Gear"]
    gear["row"].update(
        item="cleric-" + str(slot),
        weapon=name,
        die=die,
        type="piercing",
        ability=1,
        hands=2,
        weaponSha=digest(raw),
        archery=who == "Fighter",
    )
    gear.update(
        ref=f"5etools-src/data/items-base.json#/baseitem/{item}",
        sha256=digest(gear["row"]),
    )
    files["workshop.json"] = encode(cfg)
    install(
        files,
        "workshop_exit.mjs",
        [
            (
                "      const hits=[];\n      for(let n=0;n<kit.count&&column().hp>0;n++){",
                """      const hits=[];
      const inSight=visible(activeShell()?MAGE:SHELL).includes(seat);
      const distanceToFoe=distance(activeShell()?MAGE:SHELL,seat);
      const near=inSight && distanceToFoe<=5;
      const accuracy=kit.archery?2:0;
      const quiver=c.stock[seat].inventory[0];
      need(quiver.name==='Arrows (20)'&&(!kit.archery||a.p.stat[1]>=2),'bow requirement');
      for(let n=0;n<kit.count&&column().hp>0;n++){
        need(quiver.hundredths>=5,'out of arrows');
        quiver.hundredths-=5;""",
            ),
            ("        if(reckless&&!brutal)faces.push(", "        if(near)faces.push("),
            (
                "const natural=Math.max(...faces),total=natural+mod+prof;",
                "const natural=Math.min(...faces),total=natural+mod+prof+accuracy;",
            ),
            (
                "weapon:kit.weapon,hand:kit.item,mod,prof,",
                "weapon:kit.weapon,hand:kit.item,mod,prof,inSight,distanceToFoe,accuracy,near,stock:quiver.hundredths/5,",
            ),
        ],
    )
    return hit.LAB.base.seal(parent.parent, files)


def sample(who, gate, method, opt, n=hit.core.prior.field.N):
    return [
        {**r, "bow": True, "item": "cleric-" + str(BOWS[who][-1])}
        for r in hit.sample(who, gate, method, opt, n)
    ]


schedule = hit.purchases
driver = hit.driver
