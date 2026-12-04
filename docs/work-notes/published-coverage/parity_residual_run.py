"""Final sparse supplement for the individually adjudicated outstanding printed features."""
from pathlib import Path
import argparse,hashlib,json,shutil
from library import HERE,TMP,ROOT,read,write
from prepare import readzip,writezip
from run_trial import digest
from ambuscade_turn import patch,PARITY,ENTRY,CONTROLS
from specialist_actions import WORK as SPECIAL

WORK=TMP/'parity-residual'
PARENT="d27a6723140481b50f"

def engine():
    rt=WORK/'engine';rt.mkdir(exist_ok=True,parents=True)
    previous=json.loads((SPECIAL/'engine.json').read_text('utf8'))
    assert hashlib.sha256(json.dumps(previous,sort_keys=True).encode()).hexdigest()[:18]==PARENT
    shutil.copytree(SPECIAL/'engine',rt,dirs_exist_ok=True)
    for name in ('residual_site.mjs','residual_dread.mjs','residual_psion.mjs','residual_choices.mjs','residual_protection.mjs'):
        shutil.copyfile(HERE/name,rt/'published-coverage'/name)
    combo=rt/'tier-adventure-days/trial/combat.mjs';field=rt/'tier-adventure-days/field-trial/jobs.mjs'
    act=rt/'tier-adventure-days/trial/actions.mjs';ar=rt/'tier-adventure-days/trial/actors.mjs'
    pet=rt/'published-coverage/commanded_turn.mjs';shared=rt/'published-coverage/typed_actions.mjs'
    shield=rt/'published-coverage/concentration.mjs';ill=rt/'published-coverage/parity_illrigger.mjs'
    prefix="import * as remain from '../../published-coverage/residual_site.mjs';\n"
    ps=rt/'published-coverage/parity_psion.mjs'
    blood=rt/'published-coverage/parity_blood.mjs'
    patch(blood,"function setPotions(a,to){","export {setPotions as changePotions};\nfunction setPotions(a,to){")
    patch(blood,"speed:origin.speed+speed,","speed:origin.speed+speed-(to.includes('Reconstruction')?10:0),")
    pact=rt/'published-coverage/parity_actions.mjs'
    patch(pact,"const consumed=feature(a).mutagens??plan(a).mutagensPreActive??[];","const consumed=(feature(a).mutagens??plan(a).mutagensPreActive??[]).filter(n=>n!==feature(a).metabolicIgnore||(feature(a).metabolicUntil||0)<=ownerTurns(a));")
    patch(ps,"export const has=", "import {mutable as selectedMutable} from './residual_psion.mjs';\nexport const has=")
    patch(ps,"note(a,'Mutable Form');","if(l>=10&&a.p.publication.residual)selectedMutable(day,i,{type:e.m.printedType||e.m.attackType||'bludgeoning',dash:!near});\n   note(a,'Mutable Form');")
    for instance,mark in ((combo,"import {clip}"),(act,"export const all="),(field,"export const lockFields="),(ar,"export class Actor {")):
        patch(instance,mark,prefix+mark)
    patch(combo,"specialist.setup(day,foes,o);","specialist.setup(day,foes,o);remain.setup(day,foes,o);")
    patch(combo,"if(day.specialistSite)specialist.start(day,index,foes,parityHooks(day));",
                "if(day.residualSite)remain.start(day,index,foes,parityHooks(day),o);\n      if(day.specialistSite)specialist.start(day,index,foes,parityHooks(day));")
    patch(combo,"if(day.specialistSite)specialist.updatePosition(day,index,near,alive[0]);",
                "if(day.residualSite)remain.position(day,index,alive[0],near);\n      if(day.specialistSite)specialist.updatePosition(day,index,near,alive[0]);")
    patch(combo,"const e=foes[0], opt={round:1,ally:true,...options};","""const e=foes[0], opt={round:1,ally:true,...options};
  if(day.residualSite&&remain.enabled(a)){
    remain.afterReady(day,i,e,{near});const control=remain.beforeAction(day,i,foes,near,opt,{
      ...parityHooks(day),cantrip:attackCantrip,castCantrip:doAttackCantrip});
    if(control){day.assigned(i,'combat');return;}
    foes=foes.filter(f=>f.hp>0);if(!foes.length)return;
  }""")
    patch(combo,"if(hpBefore>e.hp){a.hits++;","if(a.p.publication?.residualDread)remain.dread.damage(day,i,e,h,parityHooks(day));\n    if(hpBefore>e.hp){a.hits++;")
    patch(combo,"const n=barbsFace(actor,d,adv);","""const gift=actor?.special?.parity?.devilDeal||actor?.special?.parity?.dealFailure||actor?.special?.parity?.haemalDie?remain.choices.beforeRoll(actor,d,{edge:adv}):null;
  if(gift)bonus+=gift.flat;
  const n=gift?.forced?Math.min(d.die(20),d.die(20)):barbsFace(actor,d,gift?.edge??adv);""")
    patch(combo,"if(!result&&actor)parity.kindred.failedTest(actor);return result;","if(gift)remain.choices.endRoll(actor,gift,!!result);\n  if(!result&&actor)parity.kindred.failedTest(actor);return result;")
    patch(combo,"const a=day.party[i];if(!day.parityActive)return barbsTest(a,d,dc,modifier);","""const a=day.party[i],promised=a.special?.parity?.devilDeal||a.special?.parity?.dealFailure||a.special?.parity?.haemalDie;
  if(promised){
    const b=remain.choices.beforeRoll(a,d,{edge:day.parityActive?parity.saveEdge(a,attribute,ctx):0});
    const n=b.forced?Math.min(d.die(20),d.die(20)):barbsFace(a,d,b.edge);
    const success=day.parityActive?parity.afterSave(day,i,n,modifier+b.flat,dc,{attribute,...ctx})>=dc:n+modifier+b.flat>=dc;
    remain.choices.endRoll(a,b,success);return success;
  }
  if(!day.parityActive)return barbsTest(a,d,dc,modifier);""")
    patch(combo,"const diseaseEdges=specialist.checkUnderDisease(day,e,spell,owner);","""const diseaseEdges=specialist.checkUnderDisease(day,e,spell,owner);
  if(day.residualSite&&e.paritySeals){
    dc+=remain.choices.haemal(day,e,{important:dc>=15&&e.m.cr>=day.lv/3});
    if(owner>=0&&spell&&remain.choices.submit(day,day.party[owner],e,spell))diseaseEdges.worse=true;
  }""")
    patch(combo,"const actualCount=day.publicParty&&min===0?","const actualCount=expanded?foes.length:day.publicParty&&min===0?")
    patch(combo,"a.pay(n,pay);const [min,k,die,up,flat,stat,ty,half,count]=s;","""a.pay(n,pay);const [min,k,die,up,flat,stat,ty,half,count]=s;
  const expanded=day.residualSite&&n==='Shatter'?remain.psi.shatter(day,i,foes[0],foes):null;
  if(expanded)foes=expanded;""")
    patch(combo,"if(p.short==='Evoker'&&p.level>=10","if(day.residualSite&&n==='Telekinetic Crush')dmg+=remain.psi.crush(day,i,n,foes);\n  if(p.short==='Evoker'&&p.level>=10")
    patch(combo,"const hpBefore=e.hp;reduceHP(e,raw,type);","const hpBefore=e.hp;if(e.residualCharm)delete e.residualCharm;reduceHP(e,raw,type);")
    patch(combo,"const a=day.party[i];\n  if(m.name==='Clockwork Observer')","let a=day.party[i];\n  if(m.name==='Clockwork Observer')")
    patch(combo,"for(let j=0;j<m.swings&&a.hp>0;j++){","""for(let j=0;j<m.swings&&a.hp>0;j++){
    if(day.residualSite&&remain.enabled(a)){
      i=remain.psi.swap(day,i,e,(i,j)=>remain.protection.distance(day,i,j));a=day.party[i];
    }""")
    patch(combo,"const warlordDisadvantage=specialist.splicer.badAttack(e)","""const warded=day.residualSite&&(remain.protection.presenceEdge(day,e)||e.residualCuss&&e.residualCuss.a!==a&&e.residualCuss.until>(e.residualCuss.a.special.ownerTurns||0));
    const warlordDisadvantage=warded||specialist.splicer.badAttack(e)""")
    patch(combo,"let ac=a.p.ac+(a.shieldRound===day.at?5:0)","""const screen=day.residualSite?remain.guardianStance(day,i,e):null;
    let ac=a.p.ac+remain.psi.ac(a)+(screen?.cover||0)+(a.shieldRound===day.at?5:0)""")
    patch(combo,"if(!natHit(face,m.hit-specialist.disease.dicePenalty(e),ac)){if(day.warlordActive)", """const swapBonus=day.residualSite&&e.paritySeals?remain.choices.haemal(day,e,{important:face===20||face+m.hit>=ac&&a.hp<a.p.hp*.5}):0;
    ac+=swapBonus;
    if(!natHit(face,m.hit-specialist.disease.dicePenalty(e),ac)){
      if(screen&&a.react&&a.special.pubUsed.moxie<(a.p.publication.chassis.moxie||0)){a.react=false;a.special.pubUsed.moxie=(a.special.pubUsed.moxie||0)+1;a.spent++;
        const again=attackRoll(d,m.hit,screen.held.m.ac);if(again)reduceHP(screen.held,m.dice.reduce((s,[k,n,f])=>s+d.sum(k*again,n)+f,0),m.printedType||'mundane');}
      if(day.warlordActive)""")
    patch(combo,"a.pay('Shield',pay);a.shieldRound=day.at;a.react=false;continue;","a.pay('Shield',pay);a.shieldRound=day.at;a.react=false;if(day.residualSite)remain.psi.rebound(day,i,e,face,m.hit,ac,parityHooks(day));continue;")
    patch(combo,"if(a.rageOn&&physical||grim)amount=Math.floor(amount/2);","""let alreadyResisted=a.rageOn&&physical||grim;
  if(alreadyResisted)amount=Math.floor(amount/2);
  if(day.residualSite){const packet=remain.protectedPacket(day,i,attacker,amount,dtype,physical,attack,alreadyResisted,parityHooks(day));
    amount=packet.value;alreadyResisted=packet.already;}""")
    patch(combo,"else a.hit(amount,d,a.rageOn&&physical||grim);","""else a.hit(amount,d,alreadyResisted);
  if(day.residualSite){
    if(attack&&attacker&&a.special.parityBloodShield)remain.protection.bloodstroke(day,a,attacker,parityHooks(day),
      !/bow|bolt|beam|ray|javelin|ranged/i.test(m.attack||'')&&(m.windowReach??day.combatReach??5)<=15,true,t0);
    remain.protection.allyDown(day,i,old);
  }""")
    patch(combo,"const living=day.choices(opt.windowReachable?opt.windowReachable(day,e,ids,round):ids);",
        "const living=day.choices(opt.windowReachable?opt.windowReachable(day,e,ids,round):ids).filter(j=>!e.residualCharm||day.party[j]!==e.residualCharm);")
    patch(combo,"if(dmg>0&&e.stingSleep)e.stingSleep=false;","if(dmg>0&&e.stingSleep)e.stingSleep=false;if(dmg>0&&e.residualCharm)delete e.residualCharm;")
    patch(pet,"if(posture&&canReach&&command)posture.dodge=false;","if(posture&&canReach&&command)posture.dodge=false;\n  if(day.residualSite)commandPresence(day,i,foes,primary,command,independent);")
    patch(pet,"const defaultRange=", "import {commandPresence} from './residual_protection.mjs';\nconst defaultRange=")
    pets=rt/'published-coverage/companions.mjs'
    patch(pets,"import {wolfTurn}","import {presenceEdge} from './residual_protection.mjs';\nimport {wolfTurn}")
    patch(pets,"if(pet.dodge||enemy.stingPoison","if(day.residualSite&&presenceEdge(day,enemy,pet)||pet.dodge||enemy.stingPoison")
    patch(act,"const dash=p.speed*(n===1","if(remain.enabled(a)&&remain.travel(this,i,dist,n,{ground:true})){this.assigned(i,job);return true;}\n        const dash=p.speed*(n===1")
    patch(act,"if(this.parityActive)mod+=expansionIll.vitalize(this,ids,i,dc,s);","if(remain.enabled(a))edge+=remain.socialPotion(this,a,s,before);\n    if(this.parityActive)mod+=expansionIll.vitalize(this,ids,i,dc,s);")
    patch(combo,"const p=day.party[i].p,rng=day.rd[i];const roll=barbsFace(day.party[i],rng,p.cls==='Barbarian'&&p.level>=7||p.short==='Assassin'||parity.other.initiativeEdge(day.party[i])?1:0);","""const p=day.party[i].p,rng=day.rd[i],actor=day.party[i];
    const hasEdge=p.cls==='Barbarian'&&p.level>=7||p.short==='Assassin'||parity.other.initiativeEdge(actor);
    const pot=actor.special?.parity,penalty=p.publication?.residual&&pot?.mutagens?.includes('Alluring')&&!(pot.metabolicIgnore==='Alluring'&&pot.metabolicUntil>(actor.special.ownerTurns||0));
    const roll=barbsFace(actor,rng,Number(!!hasEdge)-Number(!!penalty),!!penalty);""")
    patch(ar,"const {p,w}=this;const def=","const nativePsi=remain.enabled(this)&&remain.psi.offer(this,n);if(nativePsi)return nativePsi;\n    const {p,w}=this;const def=")
    patch(ar,"if(!payment)return false;","if(!payment)return false;\n    if(payment[0]==='psiMisty'||payment[0]==='psiTelekinesis')return remain.psi.payment(this,n,payment);")
    patch(ar,"const paidRule=this.w.spells[n]?.permissionBooks?","const previousCon=this.con;\n    const paidRule=this.w.spells[n]?.permissionBooks?")
    patch(ar,"if(this.p.publication?.parity)parityAfterSpell(this,n,payment);","if(this.p.publication?.residual&&n==='Detect Thoughts'&&this.p.publication.form==='Telepath')remain.psi.subtleThought(this,n,previousCon);\n    if(this.p.publication?.parity)parityAfterSpell(this,n,payment);")
    patch(ar,"if(p.publication)initPublished(this);","""if(p.publication)initPublished(this);
    if(p.cls==='Mystic'&&p.level>=4&&p.mode==='灵能支援'&&window>=2){
      const save=[...p.save];save[2]+=p.pb;save[4]-=p.pb;this.p={...p,save};
    }""")
    patch(ar,"this.shortCount++;","this.shortCount++;if(this.p.publication?.residualDread&&this.p.level>=6&&this.p.mode==='拳套进攻')this.used.delete('Misty Step');")
    patch(shared,"function psiBudget(a,ch){","import {rationPsi} from './residual_choices.mjs';\nfunction psiBudget(a,ch){")
    patch(shared,"return special>=ordinary?{available:special,spend(n)","return rationPsi(a,special>=ordinary?{available:special,spend(n)")
    patch(shared,"{available:ordinary,spend(n){return spend(a,'psi',ch.psi,n);}};","{available:ordinary,spend(n){return spend(a,'psi',ch.psi,n);}});")
    patch(shared,"const ch=open(a),p=a.p;if(!a.bonus)return [0,0];","""const ch=open(a),p=a.p;
  if(!a.bonus&&a.p.publication?.residual&&p.publication.form==='Pistolero'&&p.level>=18&&
     extraManeuver(a.sccDay,a,'Fan the Hammer'))return [2,-1];
  if(!a.bonus)return [0,0];""")
    patch(shared,"import {rationPsi} from './residual_choices.mjs';","import {rationPsi,maneuver as extraManeuver} from './residual_choices.mjs';")
    patch(shield,"import {barbsTest}","import {concentrationEdge} from './residual_psion.mjs';\nimport {barbsTest}")
    patch(shield,"if(a.con&&!barbsTest(a,d,dc,a.p.save[2]))a.con='';","if(a.con&&!barbsTest(a,d,dc,a.p.save[2],concentrationEdge(a)))a.con='';")
    patch(field,"let effective=pre?5:gap;","let effective=pre?5:gap;remain.fieldProtect(d,q,id,c,effective,pre);")
    patch(field,"dmg=damageAfterBarrier(patients[j],dmg);","""if(remain.protection.auraFactor(d,a,gap+j*10,external?q.attackType:q.saveType)<1)dmg=Math.floor(dmg/2);
      dmg=damageAfterBarrier(patients[j],dmg);""")
    patch(field,"if(hp[j]<=0){if(deathward&&j===0)","""if(hp[j]<=0&&beforeHit>0&&-hp[j]<caps[j]){
        if(remain.protection.rescue(d,a,patients[j],gap+j*10,{justDropped:true,killedOutright:false}))hp[j]=1;
      }
      if(hp[j]<=0){if(deathward&&j===0)""")
    patch(field,"if(!c&&p.flags.teamhit?.length)edge=true;","if(!c&&p.flags.teamhit?.length)edge=true;\n    if(remain.enabled(a)){const b=remain.fieldDeal(d,a,c,edge);edge=b.edge;plus+=b.plus;}")
    patch(field,"if(shield){defender.pay('Shield',shield);defender.react=false;return 0;}", """if(shield){defender.pay('Shield',shield);defender.react=false;
        if(remain.enabled(defender)&&defender.p.publication.form==='Psykinetic'&&defender.p.level>=6){
          const foe=fieldControlTarget(d,q);
          remain.psi.rebound(d,0,foe,b,q.hit,ac,{save:(e,dc,st)=>barbsFieldSave(d,e.m.save[st],dc,{urgent:true}),
            damage:(e,n,ty)=>{const value=e.m.immune?.includes(ty)?0:e.m.resist?.includes(ty)?Math.floor(n/2):n;e.hp=Math.max(0,e.hp-value);return value;}});
        }
        return 0;}""")
    patch(field,"amount=expansionInjury(d,0,external?foe:null,kind,amount,{attack:external},null);","""if(remain.enabled(a)){
          if(remain.choices.mutant(a,kind))amount=0;
          const mode=remain.psi.mutable(d,0,{type:kind,activate:r===0&&a.hp<a.p.hp*.65});
          if(mode?.name==='Stony Epidermis'&&remain.psi.resist(a,kind))amount=Math.floor(amount/2);
        }
        amount=expansionInjury(d,0,external?foe:null,kind,amount,{attack:external},null);""")
    for tag in ('day','field'):
        p=rt/ENTRY[tag];patch(p,"const specialistCounts=new Map();","""const specialistCounts=new Map();
const residualCounts=new Map();
globalThis.residualEvent=(d,a,what)=>{if(!d||!a)return;const k=[globalThis.specialistPhase||'confirm',d.lv,d.id,a.p.publication?.form||a.p.cls,what].join('|');residualCounts.set(k,(residualCounts.get(k)||0)+1);};
process.on('exit',code=>{if(!code&&process.env.DND5R_RESIDUAL_EVENTS)fs.writeFileSync(process.env.DND5R_RESIDUAL_EVENTS,JSON.stringify(Object.fromEntries(residualCounts)));});""")
    manifest={p.relative_to(rt).as_posix():digest(p) for p in rt.rglob('*') if p.is_file()}
    f=WORK/'engine.json';f.write_text(json.dumps(manifest,sort_keys=True),'utf8')
    version=hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]
    print(version,"event receipt",flush=True);return version

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('cmd',choices=('engine','cards','run','regions','compare','join','rules','check','panels','ward','legacy','manifest'))
    p.add_argument('--jobs',type=int,default=5);p.add_argument('--levels',type=int,nargs='+',default=list(range(1,21)))
    a=p.parse_args()
    if a.cmd=='engine':engine()
    else:
        import parity_residual_results as r
        getattr(r,a.cmd)(a)
