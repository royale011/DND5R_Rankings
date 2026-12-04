"""核对已审互动的规则对象，或从指定扩展找新增线索。"""
import argparse
import csv
import hashlib
import io
import json
import re
from functools import lru_cache
from pathlib import Path

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[2] / "5etools-src" / "data"

# 同一对象可被若干已审互动引用。法表映射与普通法术条文分别留指纹。
GROUPS = {
    "D20的天然骰与指定结果": [
        ("book/book-xphb.json", "section", "XPHB", "Rolling 20 or 1"),
        ("book/book-xphb.json", "section", "XPHB", "Rolling a 1 or 20"),
        ("book/book-xdmg.json", "section", "XDMG", "Critical Success or Failure"),
        ("class/class-rogue.json", "classFeature", "XPHB", "Stroke of Luck"),
        ("spells/spells-au.json", "spell", "AU", "Moment of Prescience"),
    ],
    "圣盾取得与预算": [
        ("spells/spells-wow.json", "spell", "WoW", "Divine Shield"),
        ("spells/sources.json", "list", "WoW", "Divine Shield"),
        ("feats.json", "feat", "AU", "Boon of Magic School Mastery"),
        ("class/class-paladin.json", "class", "XPHB", "Paladin"),
        ("class/class-wizard.json", "class", "XPHB", "Wizard"),
        ("class/class-bard.json", "classFeature", "XPHB", "Magical Secrets"),
        ("class/class-warlock.json", "classFeature", "XPHB", "Pact Magic"),
        ("magicvariants.json", "magicvariant", "XDMG", "Enspelled Armor (Level 4)"),
        ("magicvariants.json", "magicvariant", "XDMG", "Enspelled Weapon (Level 4)"),
        ("items.json", "item", "XDMG", "Enspelled Staff (Level 4)"),
        ("items.json", "item", "XDMG", "Ring of Spell Storing"),
        ("items.json", "item", "GGR", "Mizzium Apparatus"),
        ("class/class-wizard.json", "classFeature", "XPHB", "Arcane Recovery"),
        ("spells/spells-au.json", "spell", "AU", "Invulnerability"),
        ("variantrules.json", "variantrule", "XPHB", "Reaction"),
        ("book/book-xphb.json", "section", "XPHB", "One Spell with a Spell Slot per Turn"),
    ],
    "力竭产生前阻止": [
        ("class/class-wizard.json", "subclassFeature", "EGW", "Convergent Future"),
        ("spells/spells-au.json", "spell", "AU", "Iron Body"),
        ("spells/sources.json", "list", "AU", "Iron Body"),
        ("items.json", "item", "XDMG", "Book of Vile Darkness"),
        ("items.json", "item", "MOT", "Akmon, Hammer of Purphoros"),
        ("class/class-ranger.json", "subclassFeature", "RHW", "Ancient Might"),
        ("races.json", "race", "WoW", "Mechagnome"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Greater Restoration"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Magic Jar"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Shapechange"),
        ("spells/spells-xphb.json", "spell", "XPHB", "True Polymorph"),
        ("conditionsdiseases.json", "condition", "XPHB", "Exhaustion"),
        ("variantrules.json", "variantrule", "XPHB", "Immunity"),
        ("magicvariants.json", "magicvariant", "XDMG", "Enspelled Weapon (Level 8)"),
    ],
    "复制身体与专注": [
        ("spells/spells-xphb.json", "spell", "XPHB", "Simulacrum"),
        ("class/class-wizard.json", "subclassFeature", "EGW", "Convergent Future"),
        ("class/class-wizard.json", "subclassFeature", "EGW", "Arcane Abeyance"),
        ("spells/spells-au.json", "spell", "AU", "Iron Body"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Wish"),
    ],
    "固定刻纹与复数专注": [
        ("spells/spells-xphb.json", "spell", "XPHB", "Glyph of Warding"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Protection from Evil and Good"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Enhance Ability"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Demiplane"),
        ("class/class-cleric.json", "classFeature", "XPHB", "Divine Intervention"),
        ("feats.json", "feat", "WoW", "Inscription Adept"),
    ],
    "法术位转移与恢复": [
        ("spells/spells-wow.json", "spell", "WoW", "Innervate"),
        ("spells/spells-au.json", "spell", "AU", "Mordenkainen's Lucubration"),
        ("spells/sources.json", "list", "AU", "Mordenkainen's Lucubration"),
        ("class/class-sorcerer.json", "classFeature", "XPHB", "Font of Magic"),
        ("class/class-wizard.json", "subclassFeature", "XPHB", "Expert Divination"),
        ("class/class-druid.json", "classFeature", "XPHB", "Wild Resurgence"),
        ("class/class-druid.json", "classFeature", "XPHB", "Archdruid"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Prayer of Healing"),
        ("items.json", "item", "XDMG", "Enspelled Staff (Level 5)"),
    ],
    "常备免槽与必须用位": [
        ("feats.json", "feat", "AU", "Boon of Magic School Mastery"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Goodberry"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Cure Wounds"),
        ("feats.json", "feat", "AU", "Enchantment Adept"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Suggestion"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Counterspell"),
        ("class/class-wizard.json", "classFeature", "XPHB", "Spell Mastery"),
    ],
    "侦察社交与投送范围": [
        ("spells/spells-au.json", "spell", "AU", "Hindsight"),
        ("spells/spells-au.json", "spell", "AU", "Zone of Amicability"),
        ("spells/spells-au.json", "spell", "AU", "Moment of Prescience"),
        ("spells/spells-wow.json", "spell", "WoW", "Rescue"),
        ("spells/spells-wow.json", "spell", "WoW", "Time Dilation"),
        ("items.json", "item", "AU", "Scholar's Anchoring Bangle"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Clairvoyance"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Pass without Trace"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Dimension Door"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Knock"),
        ("spells/spells-xphb.json", "spell", "XPHB", "Silence"),
        ("class/class-monk.json", "classFeature", "XPHB", "Heightened Focus"),
    ],
    "控场任务的动作与后备": [
        ("variantrules.json","variantrule","XPHB","Unarmed Strike"),
        ("variantrules.json","variantrule","XPHB","Grappling"),
        ("class/class-monk.json","classFeature","XPHB","Dexterous Attacks"),
        ("class/class-monk.json","classFeature","XPHB","Stunning Strike"),
        ("class/class-rogue.json","classFeature","XPHB","Poison (Cost: 1d6)"),
        ("class/class-wizard.json","subclassFeature","EGW","Gravity Well"),
        ("spells/spells-wow.json","spell","WoW","Psychic Horror"),
        ("spells/sources.json","list","WoW","Psychic Horror"),
        *(("spells/spells-xphb.json","spell","XPHB",name) for name in
          ("Hypnotic Pattern","Web","Wall of Force","Banishment","Command","Counterspell","Hallow","Silence","Cure Wounds","Healing Word","Insect Plague")),
    ],
    "完整席位的T2行动与资源": [
        *(("class/class-paladin.json","classFeature","XPHB",name) for name in
          ("Lay on Hands","Paladin's Smite","Faithful Steed","Aura of Protection","Abjure Foes","Aura of Courage")),
        *(("class/class-cleric.json","classFeature","XPHB",name) for name in
          ("Divine Spark","Channel Divinity","Potent Spellcasting","Divine Intervention")),
        *(("class/class-rogue.json","classFeature","XPHB",name) for name in
          ("Uncanny Dodge","Evasion","Reliable Talent","Sneak Attack","Trip (Cost: 1d6)")),
        ("bestiary/bestiary-xphb.json","monster","XPHB","Otherworldly Steed"),
        ("items.json","item","XPHB","Healer's Kit"),
        ("items.json","item","XDMG","Potion of Healing"),
        *(("spells/spells-xphb.json","spell","XPHB",name) for name in
          ("Aid","Warding Bond","Death Ward","Lesser Restoration","Guidance","Bless","Healing Word","Zone of Truth",
           "Tongues","Create Food and Water","Create or Destroy Water","Purify Food and Drink","Mending","Water Walk",
           "Sending","Raise Dead","Teleportation Circle","Shatter","Magic Missile","Spirit Guardians","Divine Smite","Shining Smite")),
        *(("items-base.json","baseitem","XPHB",name) for name in ("Javelin","Light Crossbow","Warhammer")),
    ],
    "六类九环席位的情报准备": [
        *(("class/class-"+cls.lower()+".json","class","XPHB",cls) for cls in ("Bard","Cleric","Druid","Sorcerer","Warlock","Wizard")),
        *(("class/class-"+cls+".json","classFeature","XPHB",name) for cls,name in (
          ("wizard","Memorize Spell"),("wizard","Ritual Adept"),("wizard","Spell Mastery"),("wizard","Signature Spells"),
          ("warlock","Contact Patron"),("warlock","Mystic Arcanum"),("bard","Magical Secrets"),("bard","Bardic Inspiration"),
          ("druid","Wild Companion"),("cleric","Divine Intervention"),("cleric","Greater Divine Intervention"))),
        *(("optionalfeatures.json","optionalfeature","XPHB",name) for name in ("Pact of the Tome","Whispers of the Grave","Extended Spell")),
        ("feats.json","feat","XPHB","Ritual Caster"),
        *(("spells/spells-xphb.json","spell","XPHB",name) for name in
          ("Find Familiar","Guidance","Comprehend Languages","Clairvoyance","Speak with Dead","Commune with Nature",
           "Commune","Contact Other Plane","Divination","Scrying","Foresight","Wish","Enhance Ability","Polymorph")),
        *(("spells/sources.json","list","AU",name) for name in ("Moment of Prescience","Hindsight")),
        ("spells/spells-xge.json","spell","XGE","Skill Empowerment"),
        *(("bestiary/bestiary-xmm.json","monster","XMM",name) for name in ("Owl","Hawk")),
    ],
}

@lru_cache(maxsize=None)
def load_json(path):
    return json.loads((DATA / path).read_text(encoding="utf-8-sig"))


def digest(objects):
    value = json.dumps(objects, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(value.encode()).hexdigest()


def sections(obj, name):
    if isinstance(obj, dict):
        if obj.get("name") == name:
            yield obj
        for value in obj.values():
            yield from sections(value, name)
    elif isinstance(obj, list):
        for value in obj:
            yield from sections(value, name)


def manifest():
    rows = []
    for group, refs in GROUPS.items():
        for path, kind, source, name in refs:
            data = load_json(path)
            if kind == "list":
                found = data.get(source, {}).get(name)
            elif kind == "section":
                found = list(sections(data, name))
            else:
                found = [r for r in data[kind] if r.get("name") == name and
                         r.get("source", r.get("inherits", {}).get("source")) == source]
            rows.append((group, path, kind, source, name, digest(found) if found else "MISSING"))
    return rows


def render(rows):
    stream = io.StringIO()
    writer = csv.writer(stream, lineterminator="\n")
    writer.writerow(("互动", "文件", "对象类型", "来源", "名称", "对象SHA256"))
    writer.writerows(rows)
    return stream.getvalue()


def scan(source):
    files = ([(p.relative_to(DATA), "spell") for p in (DATA / "spells").glob("spells-*.json")]
             + [(p.relative_to(DATA), k) for p in (DATA / "class").glob("class-*.json")
                for k in ("classFeature", "subclassFeature")]
             + [(Path(f), k) for f, k in (("feats.json", "feat"), ("items.json", "item"),
                                         ("magicvariants.json", "magicvariant"), ("races.json", "race"),
                                         ("rewards.json", "reward"), ("optionalfeatures.json", "optionalfeature"))])
    patterns = {
        "资源取得与转移": r"spell slot|regain an? expended|without expending|additional reaction|separate turn",
        "判定与免疫": r"exhaustion|immunity to all damage|turn the roll|roll of 9 or lower|succeed instead",
        "持续或储存": r"without.{0,24}concentration|until dispelled|until.{0,12}long rest|stored spell",
        "信息与隐蔽": r"past \d+ years|pause, rewind|without any verbal|secret information",
    }
    for path, kind in sorted(files):
        for obj in load_json(path).get(kind, []):
            actual = obj.get("inherits", obj)
            if actual.get("source") != source:
                continue
            words = re.sub(r"\{@[^ ]+ ([^}|]+)(?:\|[^}]*)?\}", r"\1", str(actual.get("entries", [])))
            tags = [key for key, pattern in patterns.items() if re.search(pattern, words, re.I)]
            if tags:
                print(f"{kind}\t{obj['name']}\t{', '.join(tags)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--scan", metavar="SOURCE")
    parser.add_argument("--write", action="store_true", help="人工核对变更后刷新指纹")
    args = parser.parse_args()
    if args.scan:
        scan(args.scan)
        return
    rows = manifest()
    missing = [r[4] for r in rows if r[-1] == "MISSING"]
    if missing:
        raise SystemExit(f"找不到规则对象 {missing}")
    path = HERE / "rule-index.csv"
    if args.write:
        path.write_bytes(render(rows).encode())
    with path.open(encoding="utf-8", newline="") as stream:
        existing = {tuple(row[:-1]): row[-1] for row in list(csv.reader(stream))[1:]}
    current = {tuple(row[:-1]): row[-1] for row in rows}
    changed = sorted(k for k in existing.keys() | current.keys() if existing.get(k) != current.get(k))
    if changed:
        for group, _, _, source, name in changed:
            print(f"复核 {group} | {source} {name}")
        raise SystemExit(1)
    print(f"{len(GROUPS)} 组互动，{len(rows)} 条来源引用与已核版本一致")


if __name__ == "__main__":
    main()
