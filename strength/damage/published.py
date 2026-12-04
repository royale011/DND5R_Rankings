"""Distinct, source-purchased branch actions alongside the inherited official fixed menu."""
from dataclasses import replace
from functools import cache
from itertools import product
from .cards import (Build,branch_sheet,native,published_spec,official_card_inputs,same_actions,sheet_metadata)
from .store import LANES
from dpr.resource_matrix.model import Access,Route,attack,auto,dice,save,targets


def amount(sheet,ef):
    from extension_damage_weapons import amount as breakdown
    term=ef.get("amount","");stat=sheet.stat
    if term=="3*bardDie":
        face=12 if sheet.lv>=15 else 10 if sheet.lv>=10 else 8 if sheet.lv>=5 else 6
        return dice(3,face),0
    if term=="pb":return [],sheet.pb
    if term=="level":return [],sheet.lv
    if isinstance(term,str) and "+level" in term:
        pool,flat=breakdown(sheet,term.replace("+level",""));return pool,flat+sheet.lv
    return breakdown(sheet,term)


def subset_portfolio(sheet,cas):
    from official_damage_barbs_actions import spell
    names=sheet.known
    # On a core branch the same original career is an available combat loadout.
    # Do not inject every native spell into that character's separate book shelf.
    return {lane:list(rows) for lane,rows in cas.items()}


def rider_alternatives(sheet,lane,rows):
    from extension_damage_weapons import rider
    from .printed_combat import HITS,SPELL_RIDERS
    extra=[]
    for f in sheet.effects:
        if f["name"] in HITS or f["name"] in SPELL_RIDERS:continue
        if f.get("kind")!="rider" or f.get("action") not in ("passive",None,""):continue
        on=f.get("on");condition=f.get("condition")
        if condition or f.get("resource") or "die" not in f and not f.get("amount"):continue
        if on not in ("weaponHit","attackHit","slottedSpellDamage","cantripWeaponOrUnarmedDamage","dealDamage","spellDamagesEachTarget"):continue
        dd,flat=amount(sheet,f)
        if not dd and not flat:continue
        for r in rows:
            seq=[]
            for t in r.turns:
                changed=[]
                for e in t:
                    own=not any(e.get(z) for z in ("pet","simulacrumActor","deployedActor","offTurn"))
                    if e.get("kind")=="attack" and own and (
                        on=="attackHit" or on=="weaponHit" and e.get("weapon") or on=="cantripWeaponOrUnarmedDamage" and e.get("cantrip") or
                        on=="slottedSpellDamage" and e.get("castSlot",0)>0 or on=="dealDamage"):
                        e=rider(e,f["name"],dd,flat=flat,crit=bool(e.get("weapon")) or on=="attackHit")
                    elif e.get("kind")=="save" and own and on=="spellDamagesEachTarget" and e.get("castSpell"):
                        e=dict(e,dice=e["dice"]+dd,flat=e.get("flat",0)+flat)
                    changed.append(e)
                seq.append(changed)
            if seq!=r.turns:
                extra.append(r.variant(name=r.name+"／"+f["name"],turns=seq,ledger=(r.ledger+" 命中与子职附伤共用同一掷骰；"+f["name"])))
    return extra


def fixed_choices(subject,lv,shelf,*,paid_parent=False):
    from characters import cards
    from dpr.resource_matrix.subclasses.adoption import probabilities
    spec=published_spec(subject);cls=subject.cls
    physical=cards(subject.key,lv,shelf=="related")
    if paid_parent:
        from characters import paid_options
        physical=[(base*fraction,paid) for base,normal in physical for fraction,paid in paid_options(normal)]
    from dpr.resource_matrix.subclasses.paladin_paths import split_build
    priors=probabilities(cls,lv,spec)
    def compatible(printed,career):
        picked,weapon=split_build(career);general=picked.split("+",1)[0]
        paid=getattr(printed,"paid","")
        if general in ("shadow_pact","fey_pact"):
            return paid.casefold().replace(" ","_")==general
        if printed.feat_at:
            return general=="evocation"
        if general=="evocation":return False
        if printed.book_feat and general not in ("ordinary","shadow_pact","fey_pact"):return False
        return True
    presplit=[]
    for w,pc in physical:
        valid={c:p for c,p in priors.items() if compatible(pc,c) and p}
        if not valid:
            # Their actual source may grant Evocation on a career not separately
            # proposed on the generic class chart. Keep its genuinely paid option.
            valid={"evocation" if pc.feat_at else "ordinary":1.}
        total=sum(valid.values())
        if subject.key in ("Bard/College of Cuisine/HelianasGuidetoMonsterHunting","Wizard/School of Biomancy/HelianasGuidetoMonsterHunting"):
            from .printed_choices import variants as printed_choices,at_acquisition
            options=printed_choices(subject.key,lv,at_acquisition(pc))
        else:options=(("",1.,()),)
        for pick,fraction,spells in options:
            presplit.append((w*float(fraction),pc,{c:p/total for c,p in valid.items()},pick,spells))
    careers=sorted(set().union(*(v.keys() for _,_,v,_,_ in presplit)))
    return spec,presplit,careers


def branches(subject,lv,shelf,only=None,*,paid_parent=False):
    from dpr.resource_matrix.subclasses.deployment import preparation
    from official_damage_barbs_full import funded_scopes
    from extension_damage_spells import official_spells
    from barbs_profiles import normalize_profile
    from prepare import raw_profile
    cls=subject.cls;spec,presplit,careers=fixed_choices(subject,lv,shelf,paid_parent=paid_parent)
    for career in careers:
        career_weight=1.
        if not career_weight:continue
        # The parent's registered chassis competes with this book's source-specific
        # increments. Only the actual branch resolver may add its subclass features.
        root,_=official_card_inputs(cls,cls,lv,None,career)
        for original_share,printed,buy,pick,extra_spells in presplit:
            if career not in buy:continue
            probability=original_share*buy[career]
            if pick:
                from .printed_choices import selected_sheet
                sheet=selected_sheet(branch_sheet,printed,pick,extra_spells)
            else:sheet=branch_sheet(printed)
            label=f"{career}|{printed.mode}|{printed.variant}|{printed.branch}|{printed.invest!s}"
            # More than one published career may share a label but differ in equipped, learned, or unlocked resources.
            data,values,resources=sheet_metadata(sheet)
            data.update(already_purchased_feature=getattr(printed,"paid",""),source_feat=printed.book_feat,
                        modifiers=getattr(printed,"mods",()),feat_acquired_at=printed.feat_at)
            from .store import digest
            # Preserve the established identifier of the same purchased career,
            # while the exported resource list and 'has' obey its actual gates.
            legacy_names=getattr(sheet,"legacy_feature_names",resources["ongoing_sources"])
            label+="|"+digest((data,values,{**resources,"ongoing_sources":legacy_names}))[:14]
            if pick:
                label+="|printed="+pick
                data["exclusive_source_choice"]=pick
                data["source_choice_spells"]=list(extra_spells)
                data["choice_share_assumption"]="neutral project prior, not an observed player selection rate"
            if only and label!=only:continue
            real=normalize_profile(raw_profile(printed),"on")
            paid="Silvery Barbs" in real.get("known",());fee=""
            if paid:
                fee={"Bard":"Dissonant Whispers","Sorcerer":"Magic Missile","Wizard":"Feather Fall"}.get(cls,"")
            from .lorehold import scopes as statue_scopes
            scope=statue_scopes(sheet,funded_scopes(preparation(cls,lv,spec,career),cls,lv,spec,career))
            from .printed_choices import capsule_scopes
            scope=capsule_scopes(sheet,scope)
            from .paid_controls import paid_ability_cost
            from .printed_attacks import held_equipment
            ports=held_equipment(sheet,paid_ability_cost(subset_portfolio(sheet,root),sheet))
            source_spells=sheet.known
            for lane,t in ports.items():
                # The book-only selections compete in the same native menu and slot/hand budget as the base.
                from .published_actions import legitimate_rows,source_routes
                from .printed_combat import actions as combat_actions,hit_options,marked_attacks,foe_turn,spell_damage
                printed_actions=[*legitimate_rows(sheet,lane),*source_routes(sheet,lane,t),*combat_actions(sheet,lane,t)]
                added=[r for r in official_spells(sheet,lane) if any(
                    isinstance(e.get("castSpell"),str) and e["castSpell"] in source_spells
                    for turn in r.turns for e in turn)]
                from .printed_attacks import paths as printed_attack_paths
                native_menu=same_actions([*t,*printed_actions,*added,*printed_attack_paths(sheet,lane,[*t,*added])])
                all_actions=same_actions([*native_menu,*rider_alternatives(sheet,lane,t),*hit_options(sheet,lane,native_menu),
                                          *marked_attacks(sheet,lane,native_menu),*foe_turn(sheet,lane,native_menu),*spell_damage(sheet,lane,native_menu)])
                from .arcana_sources import arcana_modifications
                from .lorehold import routes as statue_routes
                ports[lane]=same_actions([*all_actions,*arcana_modifications(sheet,lane,all_actions),*statue_routes(sheet,lane,all_actions)])
            data.update(preparation_policy="source-paid-v2",scc_prepared=paid,scc_paid_slot=fee,book_features=[(level,f["name"]) for level,f in subject.features if level<=lv])
            resources["source_effects"]=sheet.effects
            yield Build(label,career_weight*probability,cls,lv,ports,scope,"published-branch",fee,paid,data,values,resources,sheet,spec)
