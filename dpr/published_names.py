"""Verified local CHM names for newly indexed published options."""
SPELL_NAMES={
    "Astral Flood":"星界之潮","Searing Orb":"炽耀珠","Sticks to Snakes":"化杖为蛇","Void Star":"虚无星辰",
    "Jim's Magic Missile":"吉姆的魔法飞弹","Spray of Cards":"卡牌喷射","Frost Fingers":"冷冻一指",
    "Antagonize":"敌意术","Spirit of Death":"死神灵魄","Create Magen":"创造魔卫",
    "Tether Essence":"系结本源","Reality Break":"崩坏现实","Ravenous Void":"饕餮虚空","Silvery Barbs":"银光锐语",
    "圣光新星":"神圣新星","移位战斗士":"移形斗士","协同战斗":"集群战斗","配重链":"加重锁链","死神灵体":"死神灵魄",
    "闪电魔艺生物":"电魔卫","恐惧显形":"可怖面相","哀击":"绝望打击",
}
def visible(text):
    if not isinstance(text,str):return text
    for old,new in SPELL_NAMES.items():text=text.replace(old,new)
    return text

