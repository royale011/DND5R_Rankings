"""Charge or return the actual SCC preparation without mutating the supplied character card."""
SPELL = "Silvery Barbs"
ORIGINAL = {"Bard": "Dissonant Whispers", "Sorcerer": "Magic Missile", "Wizard": "Feather Fall"}
ALTERNATE = {
    "Bard": ("Comprehend Languages", "Detect Magic", "Faerie Fire", "Healing Word"),
    "Sorcerer": ("Comprehend Languages", "Chromatic Orb", "Mage Armor", "Shield"),
    "Wizard": ("Magic Missile", "Detect Magic", "Mage Armor", "Shield"),
}
FIELDS = ("known","releasable","free","arcanum","mastery","shortBook","longBook","flex","ritual")


def receipt(raw):
    if "barbsPayment" in raw:
        return raw["barbsPayment"]
    is_known = SPELL in raw.get("known", ())
    cls = raw["cls"]
    old = ORIGINAL.get(cls)
    fee = set(raw.get("releasable", ()))
    independent = SPELL in raw.get("free", ()) or SPELL in raw.get("arcanum", ()) or SPELL in raw.get("mastery", ())
    source = (raw.get("publication") or {}).get("innateKnown", ())
    if not is_known or independent or not old:
        return {"policy":"distinct" if independent or is_known else "absent","payer":""}
    if SPELL in fee:
        # The official reconstruction explicitly replaced this base spell.
        return {"policy":"paid","payer":old if not old in raw.get("known", ()) else ""}
    if raw.get("publication") and SPELL not in source:
        payer = old if old in fee else next((n for n in ALTERNATE[cls] if n in fee), "")
        return {"policy":"inherited","payer":payer}
    return {"policy":"distinct","payer":""}


def normalize_profile(raw, mode="on"):
    """Supports on, off and legacy. A normalized card retains enough original material to recover legacy."""
    if mode not in ("on","off","legacy"):
        raise ValueError(mode)
    former=raw.get("barbsSource")
    if former:
        raw={**raw,**{k:v for k,v in former.items() if k!="innateKnown"}}
        raw.pop("barbsSource",None);raw.pop("barbsPayment",None)
        if "innateKnown" in former:raw["publication"]={**raw["publication"],"innateKnown":former["innateKnown"]}
    if mode=="legacy":return raw
    rec=receipt(raw);payer=rec["payer"];kind=rec["policy"];changes={};saved={}
    def revise(field, old, new):
        values=raw.get(field)
        if values is None or old not in values:return
        target=list(dict.fromkeys(new if x==old else x for x in values if x!=old or new))
        if target!=values:saved[field]=values;changes[field]=target
    if mode=="off":
        for field in FIELDS:
            replacement=payer if kind=="paid" and (field in ("known","releasable") or
                                raw["cls"]=="Wizard" and field in ("shortBook","longBook","flex")) else ""
            revise(field,SPELL,replacement)
    elif kind=="inherited":
        if not payer:
            revise("known",SPELL,"")
        else:
            revise("known",payer,SPELL);revise("releasable",payer,SPELL)
            if raw["cls"]=="Wizard":
                for field in ("shortBook","longBook","flex"):revise(field,payer,"")
    pub=raw.get("publication")
    if pub and "innateKnown" in pub:
        before=pub["innateKnown"];after=before
        if mode=="on" and kind=="inherited" and payer:
            after=list(dict.fromkeys(SPELL if n==payer else n for n in before))
        if mode=="off" and SPELL in before:
            after=list(dict.fromkeys(payer if n==SPELL else n for n in before if n!=SPELL or kind=="paid" and payer))
        if after!=before:saved["innateKnown"]=before;changes["publication"]={**pub,"innateKnown":after}
    if not changes:return raw
    return {**raw,**changes,"barbsSource":saved,"barbsPayment":rec}


def choice_receipt(cls, level, sheet, ordinary, granted=(), *, inherited=False):
    """No character property reads: safe inside Card.known, PublishedCard.sheet_data or a proxy."""
    normal=tuple(ordinary);bonus=frozenset(granted);old=ORIGINAL.get(cls)
    if not old or sheet!="侦察卡" or level<(2 if cls=="Wizard" else 1) or SPELL in bonus:
        return {"policy":"distinct" if SPELL in normal or SPELL in bonus else "absent","payer":""}
    if SPELL in normal:
        return {"policy":"paid","payer":old if old not in normal and old not in bonus else ""}
    # An ordinary official sheet only paid when the original preparation was genuinely available.
    if old in normal and old not in bonus:return {"policy":"paid","payer":old}
    if inherited:
        eligible=set(normal)-bonus
        payer=next((n for n in ALTERNATE[cls] if n in eligible),"")
        return {"policy":"inherited","payer":payer}
    return {"policy":"absent","payer":""}


def prepared_choices(cls, level, sheet, ordinary, granted=(), *, inherited=False, mode="on"):
    """Return the ordinary tuple only. Independent grants are supplied by the caller, never deducted twice."""
    if mode not in ("legacy","on","off"):raise ValueError(mode)
    base=tuple(ordinary);bonus=frozenset(granted)
    if mode=="legacy":return base
    r=choice_receipt(cls,level,sheet,base,bonus,inherited=inherited)
    if mode=="off":
        if SPELL not in base:return base
        target=r["payer"]
        return tuple(dict.fromkeys(target if n==SPELL else n for n in base if n!=SPELL or target))
    if SPELL in base or SPELL in bonus or not r["payer"]:return base
    return tuple(SPELL if n==r["payer"] else n for n in base)


def prepared_book(cls, level, sheet, book, ordinary, granted=(), *, inherited=False, mode="on"):
    """Adjust a Wizard's permanent book, including the short/long-rest pool, independently of today's preparation."""
    former=frozenset(book)
    if cls!="Wizard" or mode=="legacy" or sheet!="侦察卡" or level<2:return former
    r=choice_receipt(cls,level,sheet,ordinary,granted,inherited=inherited)
    lost=r["payer"]
    if mode=="off":
        return (former-{SPELL})|({lost} if SPELL in former and lost else set())
    if not lost or lost not in former:return former
    return (former-{lost})|{SPELL}


def normalize_sheet_data(card, raw_sheet, mode="on"):
    """A seven-tuple in the original loadout format. Never call card.known/base_access/sheet_data."""
    ordinary,always,free,expanded,book,cantrips,once=raw_sheet
    grants=frozenset(always)|frozenset(free)|frozenset(once)
    inherited=bool(getattr(card,"core",False))
    new=prepared_choices(card.cls,card.lv,card.sheet,ordinary,grants,inherited=inherited,mode=mode)
    book=prepared_book(card.cls,card.lv,card.sheet,book,ordinary,grants,inherited=inherited,mode=mode)
    if mode=="off":
        always,free,once=(frozenset(s)-{SPELL} for s in (always,free,once))
    return new,always,free,expanded,book,cantrips,once
