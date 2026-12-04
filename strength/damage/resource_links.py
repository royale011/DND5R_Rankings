"""Keep a source-qualified rules ID distinct from other publications with the same display name."""
from functools import lru_cache
from dataclasses import replace
from pathlib import Path
from .store import ROOT

def spell_source(card,name):
    if card.sheet is not None:
        found=card.sheet.spells.get(name)
        if isinstance(found,dict) and found.get("source"):return found["source"]
    from dpr.resource_matrix.model import spell_data
    row=spell_data().get(name)
    return row[0].get("source") if row else None

def actual_version(card,resource):
    name=resource.get("name","");kind=resource.get("kind");book=resource.get("source")
    if not book:return True
    if kind=="spell":
        original=spell_source(card,name)
        return original is None or original==book
    if kind=="feat" and card.sheet is not None and name==getattr(card.sheet.person,"source_feat",""):
        if getattr(card.sheet.subject,"book","")=="KibblesWarlordPlayerPack" and name in ("Helping Hand","Synchronized Combatant","Tactical Combatant"):
            return book=="KibblesWarlordPlayerPack"
    return True

def forgo_book_feat(card,rule):
    """A fixed buyer of a source-316 feat returns to the already measured same-weapon ASI setup."""
    if rule.get("kind")!="feat" or rule.get("source")!="KibblesWarlordPlayerPack" or card.sheet is None:return card
    name=rule.get("name");sheet=card.sheet
    if name!=getattr(sheet.person,"source_feat","") or sheet.subject.book!="KibblesWarlordPlayerPack":return card
    prior=card.label;replacement=prior.replace("|316="+name+"|","|316=ASI|")
    if prior==replacement:raise ValueError(("source-funded Warlord feat has no public same-weapon career",prior))
    from .cards import all_builds
    shelf="related" if sheet.person.related else "same"
    new=next(iter(all_builds(sheet.key,sheet.lv,shelf,replacement)),None)
    if new is None:raise ValueError(("same-source/same-weapon ASI alternative absent",sheet.key,sheet.lv,replacement))
    return replace(new,label=prior,weight=card.weight,choices={**new.choices,"source_replacement":{"forgone_id":rule["id"],
                         "actual_choice":"ASI","career":replacement,"same_weapon_kit":sheet.person.kit}})

def links(folder,identity,shelf,level,selectors):
    from strength.resources import Catalog
    base=Path(folder)
    with Catalog(base) as cat:
        real=identity.removesuffix(" [已付款本职]")
        ids={r[0] for r in cat.conn.execute("SELECT resource_id FROM feature_gate WHERE identity=? AND level<=?",(real,level))}
        sources={r["source"] for r in cat.shelf(real,level,shelf) if r["permission"] in ("full","official_pool")}
        result={}
        for selector,kind in selectors:
            types={"castSpell":"spell","spell":"spell","conditional reaction":"spell","deployment":"spell","weaponType":"baseitem"}
            options=cat.find(selector,kind=types.get(kind))
            matched=[r for r in options if r["id"] in ids or r["source"] in sources and r["kind"] not in ("classFeature","subclassFeature")]
            if kind in ("castSpell","spell","conditional reaction","deployment"):
                from dpr.resource_matrix.model import spell_data
                current=spell_data().get(selector)
                selected=[r for r in matched if current and r["source"]==current[0].get("source")]
                if selected:matched=selected
            result[selector,kind]=[{"id":r["id"],"source":r["source"],"kind":r["kind"],"name":r["name"]} for r in matched]
    return result
