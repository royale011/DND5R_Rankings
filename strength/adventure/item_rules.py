"""Source-pinned item budget facts and bounded planning validators.

This module does not award loot, pay an Actor action, operate a market or certify
an adventure result. Native execution receipts must be supplied by their actual
authorities when these records are later attached to a scene.
"""
from __future__ import annotations
import hashlib
import json
import math
from pathlib import Path
import re
import subprocess
from datetime import date

RARITIES=("common","uncommon","rare","very rare","legendary")
HERE=Path(__file__).resolve().parent
class Invalid(ValueError): pass
class Gap(ValueError): pass

def canonical(x):
    return json.dumps(x,sort_keys=True,ensure_ascii=False,separators=(",",":"),allow_nan=False).encode()

def read_sources(root, index=None):
    root=Path(root).resolve();trusted=json.loads((HERE/"item_source_index.json").read_bytes())
    index=trusted if index is None else index
    if set(index.get("records",{}))!=set(trusted["records"]):raise Invalid("unreviewed source index membership")
    for k,r in index["records"].items():
        if any(r.get(f)!=trusted["records"][k][f] for f in ("path","pointer")):raise Invalid("unreviewed source locator")
    source_root=(root/"5etools-src").resolve()
    head=subprocess.run(["git","-C",str(source_root),"rev-parse","HEAD"],text=True,capture_output=True,check=True).stdout.strip()
    if head!=trusted["source_gitlink"]:raise Invalid("source gitlink requires renewed review")
    documents={}
    out={}
    for key,r in index["records"].items():
        path=root/r["path"]
        if not path.resolve().is_relative_to((root/"5etools-src/data").resolve()):
            raise Invalid("source outside public data boundary: "+key)
        if r["path"] not in documents:
            raw=path.read_bytes();relative=str(path.relative_to(root/"5etools-src"))
            committed=subprocess.run(["git","-C",str(source_root),"rev-parse","HEAD:"+relative],text=True,capture_output=True,check=True).stdout.strip()
            blob=hashlib.sha1(b"blob "+str(len(raw)).encode()+b"\0"+raw).hexdigest()
            if blob!=committed:raise Invalid("uncommitted public source blob: "+key)
            documents[r["path"]]=json.loads(raw)
        x=documents[r["path"]]
        for k in r["pointer"].split("/")[1:]:x=x[int(k)] if isinstance(x,list) else x[k]
        if hashlib.sha256(canonical(x)).hexdigest()!=r["sha256"]:
            raise Invalid("unreviewed item source: "+key)
        out[key]=x
    return out,index

def table(obj, caption):
    if isinstance(obj,dict):
        if obj.get("caption")==caption:return obj
        values=obj.values()
    elif isinstance(obj,list):values=obj
    else:return None
    for v in values:
        hit=table(v,caption)
        if hit:return hit
    return None

def number(text):return int(re.search(r"[\d,]+",str(text))[0].replace(",",""))

def build_catalog(root):
    raw,index=read_sources(root)
    award_rows=table(raw["awards"],"Magic Items Awarded by Level")["rows"][:4]
    awards={str(i+1):dict(zip(RARITIES,map(number,row[1:6]))) for i,row in enumerate(award_rows)}
    assert [sum(x.values()) for x in awards.values()]==[11,34,30,25]
    starts=[]
    for row in table(raw["high_level_start"],"Starting Equipment at Higher Levels")["rows"]:
        levels=list(map(int,re.findall(r"\d+",row[0])))
        money=re.match(r"([\d,]+) [gG][pP]",row[1]);die=re.search(r"1d10 × (\d+)",row[1])
        starts.append(dict(levels=levels,base_gp=number(money[1]) if money else 0,die_multiplier_gp=int(die[1]) if die else 0,
            items={rarity.lower():int(n) for n,rarity in re.findall(r"(\d+) \{@filter ([^|}]+)",row[2])},per="character",status="DM guide, not automatic grant"))
    craft={row[0].lower():dict(days=number(row[1]),gp=number(row[2])) for row in table(raw["ordinary_magic_craft"],"Magic Item Crafting Time and Cost")["rows"]}
    scrolls={str(i):dict(days=number(row[1]),gp=number(row[2])) for i,row in enumerate(table(raw["phb_craft"],"Spell Scroll Costs")["rows"])}
    plans=[]
    for level in [2,6,10,14]:
        t=table(raw["artificer_replicate"],f"Magic Item Plans (Artificer Level {level}+)")
        for cell,attune in t["rows"]:
            item=re.search(r"\{@item ([^|}]+)\|([^|}]+)",cell)
            if item:
                uid=item[1]+"|"+item[2]
                plans.append(dict(id=uid,min_level=level,kind="specific",attunement_hint=attune,effects_reviewed=uid in raw))
            else:
                rarity="common" if level==2 else "uncommon" if level==10 else "rare"
                plans.append(dict(id="wildcard:"+rarity,min_level=level,kind="wildcard",rarity=rarity,wondrous_only=level!=2,
                    excluded_categories=["potion","scroll"] if level==2 else [],exclude_cursed=True,each_item_is_separate_plan=True,
                    source_scope="explicit scenario item-book whitelist required",effects_reviewed=False))
    counts={str(i+1):dict(known=0 if row[0]=="—" else row[0],active=0 if row[1]=="—" else row[1]) for i,row in enumerate(raw["artificer_table"]["rows"])}
    items={}
    for key,x in raw.items():
        if "|" not in key:continue
        inherited=x.get("inherits",x)
        items[key]=dict(name=x["name"],source=inherited.get("source",x.get("source")),rarity=inherited["rarity"],
            category="wondrous" if inherited.get("wondrous") else {"P":"potion","SC":"scroll","WD":"wand","RG":"ring","GV":"variant"}.get(x.get("type","").split("|")[0],"other"),
            attunement=inherited.get("reqAttune",False),charges=inherited.get("charges"),recharge=inherited.get("recharge"),
            consumable="CNS" in inherited.get("miscTags",[]),cursed=bool(inherited.get("curse")),source_key=key,
            effect_binding="catalog only; no native combat effect",fingerprint=index["records"][key]["sha256"])
    values={row[0].lower():number(row[1]) for row in table(raw["magic_values"],"Magic Item Rarities and Values")["rows"] if row[0]!="Artifact"}
    publications={k.removeprefix("publication_"):v['published'] for k,v in raw.items() if k.startswith('publication_')}
    frequencies={
        'rmi_plans':{'initial_level':2,'initial_count':4,'replace_on':'Artificer level gain','replace_count':1,'extra_known_levels':[6,10,14,18],'not_on_long_rest':True,'source':'artificer_replicate'},
        'rmi_creation':{'when':'Long Rest finish','tool':'Tinker tools in hand','plans':'actually known','counts_by_level':counts,'oldest_vanishes_before_new_item':'yes','container_vanish':'contents harmlessly appear in/around its current space','creator_death_delay':'1d4 days','source':'artificer_replicate',
            'action_required':False,'instant_attunement_action_required':False,
            'incapacitated_boundary':'generic Incapacitated alone does not prohibit creation or instant attunement; require known conscious state and actual held tools; dead/unconscious excluded',
            'condition_sources':['incapacitated','unconscious'],
            'ordinary_attunement_while_incapacitated':'sustained focus/contact/rest unbound, not a generic rules prohibition'},
        'tinker_charge':{'level':6,'channel':'bonus','range_feet':5,'own_rmi_only':True,'requires_charges':True,'cost':'one actual level 1+ spell slot','regained_charges':'slot rank capped by item maximum','casting_a_spell':False,'source':'artificer_tinker'},
        'tinker_drain':{'level':6,'channel':'bonus','range_feet':5,'uses_per_long_rest':1,'own_rmi_only':True,'item_vanishes':True,'created_slot':{'common':1,'uncommon':2,'rare':2},'slot_expires':'next Long Rest finish','source':'artificer_tinker'},
        'tinker_transmute':{'level':6,'channel':'magic','range_feet':5,'uses_per_long_rest':1,'own_rmi_only':True,'new_item':'different and based on an already known plan','not_new_plan_learning':True,'source':'artificer_tinker'},
        'tinkers_magic':{'level':1,'channel':'magic','range_feet':5,'uses':'Int modifier, minimum one','reset':'Long Rest','expires':'Long Rest','mending':'separate grant','binding':'catalog only','source':'artificer_tinkers_magic'},
        'spell_storing':{'level':11,'when':'Long Rest finish','spell_base_levels':[1,2,3],'casting_time':'action','consumed_materials_allowed':False,'prepared_required':False,'uses':'twice Int modifier, minimum two','concentration':'actual user','lock':'the whole object until the previous user starts its next turn','old_overlay_ends':'when this feature stores again in any object','ordinary_object_does_not_become_rmi':True,'binding':'catalog/protocol only','source':'artificer_spell_storing'},
        'soul':{'level':20,'trigger':'reduced to 0 HP, not killed outright','eligible':'own RMI Uncommon/Rare items','hp_instead':'20 times items disintegrated','action_cost':'none specified','binding':'not executed; nonempty-container disintegration requires its own effect ruling','source':'artificer_soul'},
        'magic_initiate':{'free_cast_reset':'Long Rest','spell_change':'one chosen spell of the same level on character level gain, from the same selected list','not_daily_spell_reselection':True,'source':'Magic Initiate'},
        'crafter':{'proficiencies':'three different tools from its table, not three free tool kits','fast_item':'one listed mundane item at Long Rest finish, associated actual tools/proficiency required','expires':'next Long Rest finish','discount':'20 percent on purchased nonmagical items only','binding':'catalog only','source':'Crafter'},
        'wizard_book':{'initial_spells':6,'level_gain':'two per Wizard level after 1, eligible spell levels','new_copy_hours_per_level':2,'new_copy_gp_per_level':50,'own_copy_hours_per_level':1,'own_copy_gp_per_level':10,'preparation':'separate Long Rest change or actually acquired source exception','memorize_level5':'one prepared spell from book after Short Rest','source':'wizard_spellbook'}
    }
    backgrounds={name+'|XPHB':{k:raw[name][k] for k in ['ability','feats','skillProficiencies','toolProficiencies','startingEquipment']} for name in ['Artisan','Hermit','Sage']}
    return dict(schema="dnd-item-calibration-v1",sources=index,frequencies=frequencies,background_examples=backgrounds,publications=publications,market_reference_values=values,party_tier_awards=awards,starting_characters=starts,ordinary_craft=craft,
        scroll_craft=scrolls,artificer_counts=counts,plan_options=plans,reviewed_items=items,
        authority="planning and ledger audit only; cannot mint grants or action payments",species="unchanged; no species operation",
        model=dict(external_reward_count="module/DM awards; own build grants and class RMI are separate",
            ordinary_craft="separate paid acquisition; expose total permanent acquisitions as a sensitivity view",
            duplicate_plan="primary: one active item per known plan; explicit interpretive condition, not an asserted official ruling",
            transmute="same physical object ID and age, new magical generation; primary current-generation plan governs plan-replacement disappearance; original-created-plan is a stamped alternative; normal attunement required for new definition",
            oldest_tie="recorded creation order within a batch; explicit model tie-break",
            partial_rules="unresolved item effects/market/access/geometry are gaps, never zero"))

def tier(level):
    if type(level) is not int or not 1<=level<=20:raise Invalid("level must be 1..20")
    return 1 if level<=4 else 2 if level<=10 else 3 if level<=16 else 4

def party_guidance(catalog, level, *, module_ref=None):
    tier(level)
    if module_ref is not None and (not isinstance(module_ref,str) or not module_ref):raise Invalid("unknown module is not the same as no module")
    if module_ref:return {"mode":"module-first","module_ref":module_ref,"automatic_items":[],"generic_fallback":False}
    q=catalog["party_tier_awards"][str(tier(level))]
    return {"mode":"campaign-guide","per":"whole party over the whole tier","rarities":dict(q),"total":sum(q.values()),
        "overstock_placement":math.ceil(sum(q.values())*1.25),"discovery_probability":None,"automatic_items":[]}

def starting_guidance(catalog, level, *, die=None, new_campaign=False, dm_selected=False, module_initial=None):
    if module_initial is not None:return {"mode":"module-initial","items":module_initial,"generic_added":False}
    if not new_campaign or not dm_selected:return {"mode":"no-new-starting-grant","items":{},"gp":0}
    tier(level)
    if level==1:return {"mode":"normal-class-and-background","items":{},"gp":0}
    row=next(r for r in catalog["starting_characters"] if r["levels"][0]<=level<=r["levels"][1])
    if row["die_multiplier_gp"] and (type(die) is not int or not 1<=die<=10):raise Invalid("a real d10 result is required")
    return {"mode":"xphb-starting-guide","per":"character","items":dict(row["items"]),"gp":row["base_gp"]+(die or 0)*row["die_multiplier_gp"],"normal_equipment_additional":True}

def eligible_plan(catalog, item_id, level, allowed_item_sources, *, wildcard_item_sources=None):
    specific=next((p for p in catalog["plan_options"] if p["id"]==item_id and p["kind"]=="specific"),None)
    if specific:
        if item_id.rsplit("|",1)[1] not in allowed_item_sources:raise Invalid("item book is outside this scenario's whitelist")
        if level>=specific["min_level"]:return True
    item=catalog["reviewed_items"].get(item_id)
    if item is None:
        if specific:return False
        raise Gap("wildcard metadata/body not reviewed: "+item_id)
    if item["source"] not in allowed_item_sources:raise Invalid("item book is outside this scenario's whitelist")
    if item["source"] not in (allowed_item_sources if wildcard_item_sources is None else wildcard_item_sources):raise Invalid("item source outside this scenario wildcard-plan scope")
    return any(p["kind"]=="wildcard" and level>=p["min_level"] and item["rarity"]==p["rarity"] and
       (not p["wondrous_only"] or item["category"]=="wondrous") and item["category"] not in p["excluded_categories"] and not item["cursed"] for p in catalog["plan_options"])

def audit_plan_growth(catalog, history, allowed_item_sources, *, expected_level, wildcard_item_sources=None):
    known=[];previous=0;witness=[]
    for row in history:
        level=row["artificer_level"]
        if level!=previous+1:raise Invalid("Artificer progression must retain each actual class level")
        if row.get("character_level",level)<level:raise Invalid("class level exceeds character level")
        cap=catalog["artificer_counts"][str(level)]["known"];gain=cap-len(known)
        added=row.get("learn",[]);replace=row.get("replace",[])
        if len(added)!=gain or len(replace)>1 or level==1 and replace:raise Invalid("wrong plan gain or more than one replacement for one Artificer level")
        if level==2 and replace:raise Invalid("initial four plans are chosen once; no invented fifth initial choice")
        for old,new in replace:
            if old not in known:raise Invalid("replacement of an unknown plan")
            if not eligible_plan(catalog,new,level,allowed_item_sources,wildcard_item_sources=wildcard_item_sources):raise Invalid("new plan is not yet eligible")
            known[known.index(old)]=new
        for new in added:
            if not eligible_plan(catalog,new,level,allowed_item_sources,wildcard_item_sources=wildcard_item_sources):raise Invalid("new plan is not yet eligible")
            known.append(new)
        if len(set(known))!=len(known):raise Invalid("the same specific item is not two known plans")
        witness.append({"artificer_level":level,"known":list(known)})
        previous=level
    if previous!=expected_level:raise Gap("incomplete actual Artificer growth history")
    return {"level":previous,"known":known,"witness":witness}

def attunement_limit(artificer_level):return 6 if artificer_level>=18 else 5 if artificer_level>=14 else 4 if artificer_level>=10 else 3

def craft_quote(catalog, *, rarity=None, category=None, route="xdmg", base_item_gp=None, consumable=False, spell_level=None,
                assistants=0, extra_assistants_authorized=False, special_recipe_assistance=None, subclass=None):
    if type(assistants) is not int:raise Invalid("assistant count must be an integer")
    if assistants<0 or assistants>1 and not extra_assistants_authorized:raise Invalid("extra assistants need an explicit DM condition")
    if route in ["healing-potion","spell-scroll"] and assistants and (not isinstance(special_recipe_assistance,str) or not special_recipe_assistance.strip()):raise Gap("assistant reduction for this separate PHB recipe needs an explicit model condition")
    if base_item_gp is not None and base_item_gp<0:raise Invalid("negative base-item cost")
    if subclass is not None and subclass not in [n+"|EFA" for n in ("Alchemist","Armorer","Artillerist","Battle Smith","Cartographer")]:raise Gap("source-qualified EFA crafting feature required")
    subclass=subclass.split("|")[0] if subclass else None
    time_factor=1;notes=[]
    if special_recipe_assistance:notes.append("Explicit project assistance condition: "+special_recipe_assistance)
    if route=="healing-potion":
        base_item_gp=0
        days,gp,requirements=1,25,["Herbalism Kit proficiency and use"]
        if subclass=="Alchemist":notes.append("EFA bonus names DMG potion crafting; its application to the PHB special recipe needs a declared interpretation. This quote retains the guaranteed 8-hour route.")
    elif route=="spell-scroll":
        base_item_gp=0
        if str(spell_level) not in catalog["scroll_craft"]:raise Invalid("spell level must be 0..9")
        q=catalog["scroll_craft"][str(spell_level)];days,gp=q["days"],q["gp"]
        requirements=["spellcaster","Arcana OR Calligrapher's Supplies proficiency","spell prepared each working day","required Material components at hand; consumed components paid on completion"]
        if subclass=="Cartographer":time_factor=.5;notes.append("Declared EFA/current-core pairing resolves the class record's PHB link to the XPHB scroll rules; raw link retained in provenance.")
    elif route=="xdmg":
        if rarity not in catalog["ordinary_craft"]:raise Invalid("unbound rarity")
        q=catalog["ordinary_craft"][rarity];factor=.5 if consumable and category!="scroll" else 1
        if category=="scroll":raise Invalid("Spell Scrolls use the PHB special recipe")
        days,gp=q["days"]*factor,q["gp"]*factor
        requirements=["Arcana proficiency for maker and assistants","category tool use and proficiency for maker and assistants","all spells cast from this item prepared on every working day","actual raw materials available"]
        if (subclass,category) in {("Alchemist","potion"),("Armorer","armor"),("Artillerist","wand"),("Battle Smith","weapon")}:time_factor=.5
    else:raise Gap("craft route not bound")
    return {"route":route,"work_hours":days*8*time_factor/(1+assistants),"raw_material_gp":gp,"base_item_gp":base_item_gp,
        "total_gp":None if base_item_gp is None else gp+base_item_gp,"requirements":requirements,"spell_slots_per_day":0,"consecutive_days_required":False,
        "not_automatic":True,"notes":notes,"source_kind":"ordinary-craft, not RMI"}


def require_book_access(source, *, sample_date, allowed_sources, publications, early_access=None):
    if source not in allowed_sources:raise Invalid("source not allowed in this sample")
    if source not in publications:raise Gap("publication metadata unreviewed")
    observed=date.fromisoformat(sample_date);published=date.fromisoformat(publications[source])
    if observed>=published:return {"source":source,"basis":"general publication","available_from":published.isoformat()}
    early=(early_access or {}).get(source)
    if not early or not early.get("source_ref") or observed<date.fromisoformat(early["available_from"]):raise Gap("sample predates general publication; actual early-access condition missing")
    return {"source":source,"basis":"declared evidenced early access","available_from":early["available_from"],"source_ref":early["source_ref"]}


def market_reference(catalog, *, rarity, consumable=False, spell_level=None, base_item_gp=None):
    if spell_level is not None:
        if str(spell_level) not in catalog['scroll_craft']:raise Invalid('unbound scroll level')
        value=catalog['scroll_craft'][str(spell_level)]['gp']*2
    elif rarity=='artifact':value=None
    elif rarity in catalog['market_reference_values']:value=catalog['market_reference_values'][rarity]*(.5 if consumable else 1)
    else:raise Gap('unknown item rarity')
    return {'reference_gp':value,'base_item_gp':base_item_gp,'total_reference_gp':None if value is None or base_item_gp is None else value+base_item_gp,
            'availability':'unresolved','purchase_authorized':False,'source':'magic_values','not_a_stock_or_price_guarantee':True}

def wizard_copy_quote(spell_level, *, can_prepare_level, already_own=False, source_is_scroll=False):
    if already_own and source_is_scroll:raise Invalid("own-book backup and scroll-copying are different source routes")
    if type(spell_level) is not int or not 1<=spell_level<=9:raise Invalid('a level 1+ spell is required')
    if not can_prepare_level:raise Invalid('spell is above the Wizard level that can be prepared')
    return {'hours':spell_level*(1 if already_own else 2),'gp':spell_level*(10 if already_own else 50),
            'new_spellbook_entry':'only after successful actual copying','automatically_prepared':False,
            'scroll_destroyed_on_attempt':source_is_scroll,'scroll_check':'item-specific Intelligence (Arcana) check; reviewed level-1 item DC 11' if source_is_scroll else None,
            'source':'wizard_spellbook','subclass_modifiers':'separate source binding required'}


def scroll_disposition(operation,result):
    if operation=='copy' and result in ['success','failed-check']:return {'magic_expended':True,'physical':'destroyed','book_entry':result=='success'}
    if operation=='cast' and result=='completed':return {'magic_expended':True,'physical':'crumbles-to-dust','book_entry':False}
    if operation=='cast' and result=='interrupted':return {'magic_expended':False,'physical':'retained','book_entry':False}
    if operation=='cast' and result=='failed-higher-level-check':return {'magic_expended':True,'physical':'spell-disappears; physical destruction not stated','book_entry':False}
    raise Gap('scroll outcome not source-bound')


def audit_configuration(catalog,spec):
    if spec['species_fingerprint']!=spec['fixed_species_fingerprint']:raise Invalid('species must remain fixed')
    if spec['class_source']!='EFA':raise Gap('this plan-growth audit is the EFA printing only')
    source_books=set(spec['allowed_class_sources']);item_books=set(spec['allowed_item_sources'])
    require_book_access('EFA',sample_date=spec['sample_date'],allowed_sources=source_books,publications=catalog['publications'],early_access=spec.get('early_access'))
    mode=spec['selection_mode']
    if mode not in ['new-character-reconstruction','actual-campaign-history']:raise Invalid('selection time mode missing')
    for row in spec['plan_history']:
        at=spec['sample_date'] if mode=='new-character-reconstruction' else row.get('selected_on')
        if not at:raise Gap('actual campaign choice date missing')
        if date.fromisoformat(at)>date.fromisoformat(spec['sample_date']):raise Invalid('future choice is not a current resource')
        require_book_access('EFA',sample_date=at,allowed_sources=source_books,publications=catalog['publications'],early_access=spec.get('early_access'))
        for plan in [*row.get('learn',[]),*(new for old,new in row.get('replace',[]))]:
            require_book_access(plan.rsplit('|',1)[1],sample_date=at,allowed_sources=item_books,publications=catalog['publications'],early_access=spec.get('early_access'))
    growth=audit_plan_growth(catalog,spec['plan_history'],item_books,expected_level=spec['artificer_level'],wildcard_item_sources=spec.get('allowed_wildcard_item_sources'))
    return {'audit_only':True,'native_execution_bound':False,'growth':growth,'items_granted':[],
            'effect_gaps':[p for p in growth['known'] if p not in catalog['reviewed_items'] or catalog['reviewed_items'][p]['category']=='variant' or p.startswith('Spellwrought Tattoo')]}

class AwardTracker:
    """Cumulative external-acquisition accounting under the named model policy."""
    def __init__(self,catalog,*,module_ref=None):
        self.catalog=catalog;self.module_ref=module_ref;self.entries={};self.used={t:{r:0 for r in RARITIES} for t in range(1,5)}
    def record(self,item_id,*,rarity,level,creation_origin,acquisition_channel,source_ref):
        if item_id in self.entries:return {'new_award':False,'original':self.entries[item_id]}
        if not source_ref:raise Invalid('actual acquisition source missing')
        external=acquisition_channel in ['module-loot','dm-award','external-npc-gift']
        if acquisition_channel not in ['module-loot','dm-award','external-npc-gift','self-rmi','ordinary-craft','background-grant','feat-grant','purchase']:raise Invalid('unclassified acquisition channel')
        if rarity not in RARITIES and rarity!='artifact':raise Gap('unknown rarity must not be filled as zero or Artifact')
        row={'item_id':item_id,'creation_origin':creation_origin,'acquisition_channel':acquisition_channel,'source_ref':source_ref,'rarity':rarity,
             'external_award':external,'allocated_tier':None,'model_policy':'own party features separate from external awards'}
        if external and rarity!='artifact':
            t=tier(level)
            if self.module_ref:row['allocated_tier']=t;row['allocation_basis']='actual module acquisition, no added generic grant'
            else:
                options=[t,*range(t-1,0,-1),*range(t+1,5)]
                selected=next((v for v in options if self.used[v][rarity]<self.catalog['party_tier_awards'][str(v)][rarity]),None)
                row['allocated_tier']=selected
                if selected is None:row['gap']='guidance exhausted; actual extra reward needs explicit model treatment, not a RAW prohibition'
                else:self.used[selected][rarity]+=1
        self.entries[item_id]=row;return {'new_award':external,'record':row}

if __name__=="__main__":
    import argparse
    p=argparse.ArgumentParser();p.add_argument("--root",required=True);p.add_argument("--out",required=True);args=p.parse_args()
    Path(args.out).write_text(json.dumps(build_catalog(args.root),ensure_ascii=False,indent=2)+"\n")
