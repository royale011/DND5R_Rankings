"""Book- and school-legal Wildemount spell choices, with paid level-up entries."""
from functools import cache
import re
from sourcebook import ROOT
from common import js
from recon_cards import wizard_book

@cache
def schools():
    def visit(node):
        if isinstance(node,list):
            for child in node:yield from visit(child)
        elif isinstance(node,dict):
            if node.get("name")=="Dunamancy Spell List":yield node
            else:
                for child in node.values():yield from visit(child)
    found=list(visit(js("book/book-egw.json")))
    assert len(found)==1
    items=next(e["items"] for e in found[0]["entries"] if isinstance(e,dict) and e.get("type")=="list")
    canonical={x["name"].lower():x["name"] for x in js("spells/spells-egw.json")["spell"]}
    allowed={"Chronurgy":set(),"Graviturgy":set()}
    for row in items:
        for text in row["entries"]:
            n,stars=re.search(r"\{@spell ([^|}]+)[^}]*\}(\*{0,2})",text).groups()
            for short in allowed:
                if not stars or short==("Chronurgy" if stars=="*" else "Graviturgy"):
                    allowed[short].add(canonical[n.lower()])
    assert len(set.union(*allowed.values()))==15
    return allowed

@cache
def choices(short,sheet,lv):
    if short not in ("Chronurgy","Graviturgy") or lv<3:return (),frozenset()
    scout=sheet=="侦察卡"
    # Learn the signature at L3. Misty Step is delayed one level and
    # consumes the place of a real L4 book addition. No free scroll copying.
    signed="Gift of Alacrity" if short=="Chronurgy" else "Magnify Gravity"
    assert signed in schools()[short]
    additions=[(signed,("Magic Missile","Comprehend Languages","Feather Fall"))]
    unavailable=set()
    if lv==3:unavailable.add("Misty Step")
    else:
        fourth=[s for s in wizard_book(4,sheet) if s not in wizard_book(3,sheet)]
        assert len(fourth)==2
        unavailable.add(fourth[-1])
    if short=="Chronurgy" and scout and lv>=9:
        assert "Temporal Shunt" in schools()[short]
        additions.append(("Temporal Shunt",("Teleportation Circle","Hypnotic Pattern")))
        unavailable.add("Teleportation Circle")
    if short=="Graviturgy" and not scout and lv>=7:
        assert "Gravity Sinkhole" in schools()[short]
        additions.append(("Gravity Sinkhole",("Arcane Eye","Shatter","Magic Missile","Hypnotic Pattern")))
        unavailable.add("Arcane Eye")
    return tuple(additions),frozenset(unavailable)

def prepared(short,sheet,lv,normal):
    additions,unavailable=choices(short,sheet,lv)
    out=list(normal)
    for spell,fallbacks in additions:
        if spell in out:continue
        lost=next((n for n in out if n in unavailable),None)
        lost=lost or next((n for n in fallbacks if n in out),None)
        if lost:out[out.index(lost)]=spell
    # A displaced book entry can no longer occupy a preparation slot.
    for i,n in enumerate(out):
        if n in unavailable:
            out[i]=next(x for x in wizard_book(lv,sheet) if x not in unavailable and x not in out)
    assert len(out)==len(normal)==len(set(out))
    return tuple(out)
