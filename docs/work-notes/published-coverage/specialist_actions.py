"""The Splicer and Pathogenist on their real printed profiles, on a copy of f756531312ea179d91."""
import argparse, hashlib, json, shutil
from pathlib import Path
from ambuscade_turn import CONTROLS, ENTRY, ENGINE, PARITY, frozen, patch
from library import HERE, TMP, write, read, write_bytes
from run_trial import digest
from prepare import readzip, writezip

WORK=TMP/"specialist-actions"
SP="Tamer/Splicer/HelianasGuidetoMonsterHunting"
PA="Apothecary/Pathogenist/GuideDrakkenheim"
NAMES=(SP,PA)

def registered():
    return {lv:[SP]+([PA] if lv>=15 else []) for lv in range(7,21)}

def prepare_engine():
    src=frozen();rt=WORK/"engine";rt.mkdir(exist_ok=True,parents=True)
    expected=json.loads((PARITY/"manifests"/(ENGINE+".json")).read_text("utf8"))
    shutil.copytree(src,rt,dirs_exist_ok=True)
    assert all(digest(rt/n)==sha for n,sha in expected.items())
    from specialist_target_facts import build
    build()
    for n in ("specialist_site.mjs","specialist_disease.mjs","specialist_splicer.mjs","specialist_facts.mjs","specialist-target-facts.json"):
        shutil.copyfile(HERE/n,rt/"published-coverage"/n)
    combat=rt/"tier-adventure-days/trial/combat.mjs"
    pet=rt/"published-coverage/commanded_turn.mjs"
    field=rt/"tier-adventure-days/field-trial/jobs.mjs"
    imp="import * as specialist from '../../published-coverage/specialist_site.mjs';"
    patch(combat,"import {clip} from './actors.mjs';","import {clip} from './actors.mjs';\n"+imp)
    patch(combat,"const factor=e.parityDay?.parityActive&&hp>0?parity.damageFactor(e,type,effect(e.m,type),flags):effect(e.m,type);",
          "const ordinary=e.parityDay?.parityActive&&hp>0?parity.damageFactor(e,type,effect(e.m,type),flags):effect(e.m,type);\n  const factor=e.specialistDisease?specialist.disease.physicalFactor(e,type,ordinary):ordinary;")
    patch(combat,"const initialPassed=n+e.m.save[attribute]>=dc;","const initialPassed=n+e.m.save[attribute]-specialist.disease.dicePenalty(e)>=dc;")
    patch(combat,"const opposite=maul||","""const diseaseEdges=specialist.checkUnderDisease(day,e,spell,owner);
  const magicEdge=magic&&e.m.mr||diseaseEdges.better;
  dc+=specialist.disease.dicePenalty(e);
  const opposite=diseaseEdges.worse||attribute===1&&e.specialistWeb||maul||""")
    patch(combat,"if(!(magic&&e.m.mr))n=Math.min","if(!magicEdge)n=Math.min")
    patch(combat,"else if(magic&&e.m.mr&&n+e.m.save[attribute]<dc)","else if(magicEdge&&n+e.m.save[attribute]<dc)")
    patch(combat,"!dread&&!opposite&&magic&&e.m.mr&&initialPassed","!dread&&!opposite&&magicEdge&&initialPassed")
    patch(combat,"return day.parityHandlers??={damage:reduceHP,estimate:", """return day.parityHandlers??={damage:reduceHP,bodyDamage,
    partySave:(j,dc,attr)=>partySave(day,j,day.rd[j],dc,day.party[j].p.save[attr],attr),
    check:(e,mod,dc)=>hostileCheck(day,e,day.r,mod-specialist.disease.dicePenalty(e),dc,{turnOwner:day.specialistActor}),
    estimate:""")
    patch(combat,"if(p.known.has('Psychic Scream')||", """if(p.publication?.form==='Pathogenist'&&p.level>=15&&['远征','压制'].includes(p.mode))
    p.offense=p.offense.filter(([name])=>!specialist.disease.isCarrier(name));
  if(p.known.has('Psychic Scream')||""")
    patch(combat,"const e=foes[0], opt={round:1,ally:true,...options};","""const e=foes[0], opt={round:1,ally:true,...options};
  if(specialist.disease.enrolled(a)&&day.specialistSite&&!opt.rod){
    const ordinary=chooseSpell(a,foes,near,opt.urgent,day.combatReach);
    const route=specialist.disease.choose(day,i,foes,near,opt,ordinary,parityHooks(day));
    if(route){specialist.disease.cast(day,i,route,parityHooks(day));classBonus(day,i,foes.find(z=>z.hp>0),near,opt.ally);return;}
  }""")
    patch(combat,"if(e.blind||e.prone&&near||e.unconscious)edge++;","""if(e.blind||e.prone&&near||e.unconscious||specialist.splicer.badAttack(e))edge++;
  if(specialist.blindActor(a))edge--;""")
    patch(combat,"if(hpBefore>e.hp){a.hits++;","if(e.specialistDisease&&e.hp>0)specialist.disease.wormHit(day,i,e,a,parityHooks(day));\n    if(hpBefore>e.hp){a.hits++;")
    patch(combat,"const warlordDisadvantage=parity.psi.hasForesight(a,day)","const warlordDisadvantage=specialist.splicer.badAttack(e)||specialist.disease.poisoned(e)||parity.psi.hasForesight(a,day)")
    patch(combat,"?Math.min(roll,d.die(20)):roll;\n    e.publicSap=false;","?(!specialist.blindActor(a)?Math.min(roll,d.die(20)):roll):specialist.blindActor(a)?Math.max(roll,d.die(20)):roll;\n    e.publicSap=false;")
    patch(combat,"if(!natHit(face,m.hit,ac)){if(day.warlordActive)","if(!natHit(face,m.hit-specialist.disease.dicePenalty(e),ac)){if(day.warlordActive)")
    patch(combat,"day.battleIds=o.ids;day.combatReach=o.reach;","day.battleIds=o.ids;day.combatReach=o.reach;specialist.setup(day,foes,o);")
    patch(combat,"for(const [index] of order){\n      o.phase", "for(const [index] of order){\n      if(day.specialistSite)specialist.start(day,index,foes,parityHooks(day));\n      o.phase")
    patch(combat,"if(e.stingSleep){denied++;continue;}","if(e.specialistEscaping){delete e.specialistEscaping;denied++;continue;}\n        if(e.stingSleep){denied++;continue;}")
    patch(combat,"const left=foes.filter(e=>e.hp>(o.until??0));","if(day.specialistSite)specialist.start(day,-1,foes,parityHooks(day));\n  const left=foes.filter(e=>e.hp>(o.until??0));")
    patch(combat,"if(day.sccDistances&&near)","if(day.specialistSite)specialist.updatePosition(day,index,near,alive[0]);\n      if(day.sccDistances&&near)")
    patch(combat,"endTurn(a);\n        for(const e of foes)","endTurn(a);specialist.endActor(a);\n        for(const e of foes)")
    actor=rt/"tier-adventure-days/trial/actors.mjs"
    patch(actor,"const [type,r]=payment;","""const [type,r]=payment;
    if(this.p.publication?.form==='Pathogenist'&&this.p.level>=15)
      this.special.lastSpecialistPayment={name:n,classSlot:type==='slot'||type==='arcanum'};""")
    # Two ordinary call sites use the same paid companion turn after its owner,
    # including when the owner is unconscious and the companion may act alone.
    call="finishCommandedTurn(day,index,foes,{attack:attackRoll,damage:bodyDamage});"
    text=combat.read_text("utf8");assert text.count(call)==2
    combat.write_text(text.replace(call,"finishCommandedTurn(day,index,foes,{attack:attackRoll,damage:bodyDamage,specialist:day.specialistSite?parityHooks(day):null});"),"utf8")
    patch(pet,"const defaultRange=", "import * as specialist from './specialist_splicer.mjs';\nconst defaultRange=")
    patch(pet,"const command=!!(canReach||secondReaches)&&(independent||main||a.bonus);","""const candidate=handlers.specialist&&(independent||main||a.bonus)&&primary&&
    specialist.choose(day,i,foes,m,gap,{n,die,flat,range});
  const command=!!(candidate||canReach||secondReaches)&&(independent||main||a.bonus);""")
    patch(pet,"let attacks=canReach&&command?", """if(candidate&&command){if(posture)posture.dodge=false;
    const actual=specialist.use(day,i,m,candidate,{...handlers.specialist,damage:handlers.damage});
    if(actual!==null){if(actual)day.assigned(i,'combat');return actual;}
  }
  let attacks=canReach&&command?""")
    patch(field,"import {mobileControl}","import * as specialistPet from '../../published-coverage/specialist_splicer.mjs';\nimport {mobileControl}")
    patch(field,"fresh(d);let stopped=false;","""fresh(d);let stopped=false;
      const web=specialistPet.fieldGround(d,q,approach,c,barbsFieldSave);
      if(web?.success)return turn?.5:1;
      if(web?.main)continue;""")
    patch(field,"const rank=scales(t,[1,3,5,8]);const pay=cast(d,'Dispel Magic');","""const rank=scales(t,[1,3,5,8]);
    const dispel=a.can('Dispel Magic');
    if(!dispel||dispel[1]<rank||a.special.summoned){
      const acoustic=specialistPet.fieldDisrupt(d,q,dist,c,barbsFieldSave);
      if(acoustic?.success)return 1;
      if(acoustic?.main)return 0;
    }
    const pay=cast(d,'Dispel Magic');""")
    for channel in ("day","field","harm"):
        r=rt/ENTRY[channel]
        patch(r,"import fs from 'node:fs';","""import fs from 'node:fs';
const specialistCounts=new Map();
globalThis.specialistEvent=(day,kind,seat,event,value=1)=>{
  const tag=[globalThis.specialistPhase||'confirm',day.lv,day.id,kind,seat,event].join('|');
  specialistCounts.set(tag,(specialistCounts.get(tag)||0)+value);
};
process.on('exit',code=>{if(!code&&process.env.DND5R_SPECIALIST_EVENTS)fs.writeFileSync(process.env.DND5R_SPECIALIST_EVENTS,JSON.stringify(Object.fromEntries(specialistCounts)));});""")
    roll=rt/ENTRY['day'];field=rt/ENTRY['field']
    patch(roll,"let s=0;for(const f of pilots)","globalThis.specialistPhase='screen';let s=0;for(const f of pilots)")
    patch(roll,"const f=confirm[j];const vals=sample","globalThis.specialistPhase='confirm';const f=confirm[j];const vals=sample")
    patch(field,"let sum=0,first,identical=true;","globalThis.specialistPhase=arr===paths[0]?'screen':arr===paths[1]?'confirm-A':'confirm-B';let sum=0,first,identical=true;")
    manifest={p.relative_to(rt).as_posix():digest(p) for p in rt.rglob('*') if p.is_file()}
    key=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]
    (WORK/"engine.json").write_text(json.dumps(manifest,sort_keys=True),"utf8")
    print(key,len(manifest),"frozen inputs",flush=True)
    return key

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("op",choices=("prepare","run","region","join","check"));p.add_argument("--jobs",type=int,default=5)
    p.add_argument("--levels",type=int,nargs="+",default=list(range(7,21)))
    args=p.parse_args()
    if args.op=="prepare":
        version=prepare_engine()
        import specialist_results
        specialist_results.prepare(args,version)
    else:
        import specialist_results
        getattr(specialist_results,args.op)(args)
