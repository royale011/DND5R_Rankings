"""Actual no-slot actions on a fixed published sheet for independent creature tests."""
from functools import lru_cache


@lru_cache(maxsize=32768)
def cantrip_attacks(card, near):
    from character_spells import db
    from characters import weapon_sheet
    from mechanics import ENEMY, F, check, compress, dice, hit, plus
    from spell_actions import for_spell
    source = db(card.key, card.related)
    choices = card.sheet_data[5] | {n for n in card.extra[0] if n in source and source[n]["level"] == 0}
    output = []
    scale = 1 + sum(card.lv >= gate for gate in (5, 11, 17))
    for name in sorted(choices):
        spell = source.get(name)
        if not spell:
            continue
        if name == "True Strike" and not card.core:
            weapon = weapon_sheet(card, near)
            if weapon["name"] == "Unarmed Strike" or not near and weapon.get("longRange", weapon["range"]) < 60:
                continue
            edge = int(not near and weapon["range"] < 60)
            chance, crit = hit(card, card.prime + card.prof, -edge)
            normal = plus(dice(weapon["dice"], weapon["die"], card.prime), dice(scale - 1, 6))
            critical = plus(dice(2 * weapon["dice"], weapon["die"], card.prime), dice(2 * (scale - 1), 6))
            result = [(0, 1 - chance), *((x,p*(chance-crit)) for x,p in normal),
                      *((x,p*crit) for x,p in critical)]
            output.append((compress(result), 1, name))
            continue
        action = for_spell(name, spell["source"])
        if not action or action["action"] != "action" or action["rank"] != 0 or action["reach"] < (5 if near else 60):
            continue
        if action.get("allowedTypes"):
            continue
        gates = [(int(level), count) for level,count in action["levelDice"].items() if int(level) <= card.lv]
        number = max(gates)[1] if gates else action["dice"]
        faces = action["faces"]
        flat = card.prime if card.cls == "Spellcaster Sidekick" and card.lv >= 6 else 0
        beams = scale if name == "Eldritch Blast" else 1
        if beams > 1:
            number = 1
        normal = dice(number, faces, flat)
        if action["stat"] == "attack":
            chance, crit = hit(card, card.prime + card.prof, -int(near and not action["close"]))
            rolls = [(0,1-chance), *((x,p*(chance-crit)) for x,p in normal),
                     *((x,p*crit) for x,p in dice(2*number,faces,flat))]
        else:
            save = check(card.dc, ENEMY[card.t-1])
            rolls = [(x,p*(1-save)) for x,p in normal]
            rolls.extend((x//2 if action["half"] else 0,p*save) for x,p in normal)
        output.append((compress(rolls), beams, name))
    return tuple(output)
