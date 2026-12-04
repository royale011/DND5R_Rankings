"""Use component class levels for a named multiclass career on the same encounter programs."""
from pathlib import Path
import re

CLASSES=r"Artificer|Barbarian|Bard|Cleric|Druid|Fighter|Monk|Paladin|Ranger|Rogue|Sorcerer|Warlock|Wizard"
SUB=r"Cartographer|Thief|Valor|Celestial|Diviner|Battle Master|Battle Smith|Hunter|Moon|Arcane Trickster|Illusionist"
ACTOR=r"(?<![\w\].])([\w$]+(?:\.p)?)"


def instal(bundle):
    base="tier-adventure-days/trial/";field="tier-adventure-days/field-trial/"
    helper=Path(__file__).with_name("named_runtime.mjs").read_text("utf8")
    for key,doc in list(bundle.items()):
        if not key.endswith(".mjs") or key=="function_vector_driver.mjs":continue
        doc=doc.replace("\r\n","\n")
        library="./named-runtime.mjs" if key.startswith(base) else "../trial/named-runtime.mjs" if key.startswith(field) else "../tier-adventure-days/trial/named-runtime.mjs"
        lines=[]
        for line in doc.splitlines(keepends=True):
            for prop,scope,owns,levels in (("cls",CLASSES,"has","level"),("short",SUB,"hasSub","subLevel")):
                pattern=ACTOR+rf"\.{prop}\s*={{{2},3}}\s*'({scope})'"
                hits=list(re.finditer(pattern,line))
                for p in set((m.group(1),m.group(2)) for m in hits):
                    pp,cl=p
                    if sum(m.group(1)==pp for m in hits)==1:
                        # A same-expression class feature uses its own class
                        # level, even when overall level unlocks a higher tier.
                        line=re.sub(r"(?<![\w.])"+re.escape(pp)+r"\.level\b",f"nv.{levels}({pp},'{cl}')",line)
                line=re.sub(pattern,lambda m:f"nv.{owns}({m[1]},'{m[2]}')",line)
                line=re.sub(ACTOR+rf"\.{prop}\s*!={{1,2}}\s*'({scope})'",lambda m:f"!nv.{owns}({m[1]},'{m[2]}')",line)
            line=re.sub(r"(\[(?:'[^']+'(?:,\s*)?)+\])\.includes\(([\w$]+(?:\.p)?)\.cls\)",lambda m:f"nv.any({m[2]},{m[1]})",line)
            line=re.sub(r"\b(FULL|casters)\.has\(([\w$]+(?:\.p)?)\.cls\)",lambda m:f"nv.any({m[2]},{m[1]})",line)
            lines.append(line)
        bundle[key]="import * as nv from '"+library+"';\n"+"".join(lines)
    bundle[base+"named-runtime.mjs"]=helper
    act=base+"actors.mjs"
    def hook(f,a,b):
        if bundle[f].count(a)!=1:raise ValueError(("unverified named physical hook",f,a))
        bundle[f]=bundle[f].replace(a,b)
    hook(act,"this.hp=p.hp;this.slots=p.slots.slice();","nv.setTable(this);this.hp=p.hp;this.slots=p.slots.slice();")
    hook(act,"this.bodies=[];this.gems=","nv.init(this);this.bodies=[];this.gems=")
    hook(act,"this.shortCount++;this.rageOn=false;","nv.short(this);this.shortCount++;this.rageOn=false;")
    hook(act,"const faces=this.p.hitDieFaces||","const faces=(this.p.named?this.namedHitDice.pop():0)||this.p.hitDieFaces||")
    hook("published-coverage/concentration.mjs","if(a.con&&!barbsTest(a,d,dc,a.p.save[2]))","if(a.con&&!barbsTest(a,d,dc,a.p.save[2],nv.conEdge(a.p)))")
    hook(act,"if(nv.has(this.p,'Warlock'))this.slots=this.p.slots.slice();","if(!this.p.named&&nv.has(this.p,'Warlock'))this.slots=this.p.slots.slice();")
    hook(act,"if(!payment)return false;","if(!payment)return false;if(nv.paid(this,n,payment))return true;")
    hook(act,"export function uniformProfile","""const ordinaryCan=Actor.prototype.can;
Actor.prototype.can=function(name,minimum=0,opt={}){return nv.choice(this,name,minimum,ordinaryCan.call(this,name,minimum,opt),opt);};
export function uniformProfile""")
    hit=base+"combat.mjs"
    hook(hit,"const currentDC=p.publication?spellDC(a,n,p.dc,","const currentDC=p.publication?spellDC(a,n,nv.spellDC(p,n),")
    hook(hit,"const e=foes[z],h=attackRoll(d,p.prime+p.pb,","const e=foes[z],h=attackRoll(d,p.named?nv.spellDC(p,n)-8:p.prime+p.pb,")
    hook(hit,"  if(p.known.has('Psychic Scream')","  nv.cantrips(p);\n  if(p.known.has('Psychic Scream')")
    hook(hit,"  const extraDarts=n===","""  if(p.named&&n==='Eldritch Blast'){
    const beams=1+[5,11,17].filter(v=>p.named.total>=v).length;
    for(let j=0;j<beams;j++){
      const e=foes.find(x=>x.hp>0);if(!e)break;
      const h=attackRoll(d,nv.spellDC(p,n)-8,e.m.ac,0,20,a,e);
      if(h){
        const plus=p.named.invocations.includes('Agonizing Blast (Eldritch Blast)')?p.stat[5]:0;
        reduceHP(e,d.sum(h,10)+plus,'force');
        if(e.hp>0){const rider=nv.cme(a,day.namedPosition?.[i]??false,day.combatReach??60,d,h);if(rider){
          const type=['acid','cold','fire','lightning'].reduce((x,y)=>effect(e.m,y)>effect(e.m,x)?y:x);reduceHP(e,rider,type);
        }}
        a.hits++;day.assigned(i,'combat');
      }
    }
    return;
  }
  const extraDarts=n===""")
    hook(hit,"function blastOrWeapon(day,i,e,near,opt){\n  const a=day.party[i],p=a.p;",
         """function blastOrWeapon(day,i,e,near,opt){
  const a=day.party[i],p=a.p;
  if(p.named){
    const choice=opt.rod?null:attackCantrip(day,i,[e],near);
    if(choice&&nv.expected(p,choice,e)>nv.ordinary(p,near,e)){
      (day.namedPosition??={})[i]=near;doAttackCantrip(day,i,[e],near,choice,opt.round??1);
    }else physical(day,i,e,near,opt);
    return;
  }""")
    hook(hit,"  const e=foes[0], opt={round:1,ally:true,...options};",
         "  const e=foes[0], opt={round:1,ally:true,...options};if(p.named)(day.namedPosition??={})[i]=near;if(nv.setupCME(a,e,opt,near,day.combatReach??60)){day.assigned(i,'combat');return;}")
    hook(hit,"  let extraCantrip=null;","""  if(p.named&&!extra&&!rod&&p.named.features.includes('Great Weapon Master')&&['Greatsword','Longbow'].includes(printed?.name))flat+=p.pb;
  let extraCantrip=null;""")
    hook(hit,"p.publication?.form==='Architect of Ruin'&&p.level>=7)){","p.publication?.form==='Architect of Ruin'&&p.level>=7||p.named?.economy.valor_cantrip_replacement)){")
    hook(hit,"    if(printed?.bonusDie&&!rod)","    if(p.named&&!rod){const n=nv.cme(a,near,day.combatReach??60,d,h);if(n)rider+=n*Math.max(...['acid','cold','fire','lightning'].map(t=>effect(m,t)));}\n    if(printed?.bonusDie&&!rod)")
    control="published-coverage/field_control.mjs"
    hook(control,"nv.has(p,'Warlock')&&nv.level(p,'Warlock')>=2&&gap<=120&&canHold",
         "nv.has(p,'Warlock')&&nv.level(p,'Warlock')>=2&&gap<=120&&canHold&&(!p.named||p.named.invocations.includes('Repelling Blast (Eldritch Blast)'))")
    return bundle
