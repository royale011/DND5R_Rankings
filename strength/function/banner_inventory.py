"""The four source-validated fixed stock packages used by the portable Warlord interpreter."""
PRIMARY=("无相关配发","护卫物资","旅行物资","法术与工具物资")
BOOK="KibblesWarlordPlayerPack"
DATA={"potion":("common",False),"cloak":("uncommon",True),"ring":("rare",True),"gloves":("uncommon",False),
      "stones":("uncommon",False),"soft":("uncommon",False),"jug":("uncommon",False),"helm":("rare",True),
      "cape":("rare",False),"bangle":("rare",True),"cube":("rare",True),"crystal":("very rare",True)}


def item(key):
    rarity,attuned=DATA[key]
    return {"rarity":rarity,"reqAttune":attuned}


def attunement(cls,level):
    if cls!="Warlord":raise ValueError(cls)
    return 3


def occupied(keys):return sum(DATA[k][1] for k in keys)


def package(cls,level,stock):
    if cls!="Warlord" or stock not in PRIMARY:raise ValueError((cls,level,stock))
    index=PRIMARY.index(stock)
    if index==0 or level<2:return frozenset()
    out={"potion"}
    if level>=5:out.add(("cloak","stones","gloves")[index-1])
    if level>=11:out.update((("ring","gloves"),("helm","soft","jug"),("cube","jug"))[index-1])
    if level>=17:out.update((("bangle",),("cape","bangle"),("crystal","cape"))[index-1])
    return frozenset(out)
