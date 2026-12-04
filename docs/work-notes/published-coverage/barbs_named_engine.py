"""Pin the additional actual d20 sites using source-checked replacements on an immutable engine."""
from pathlib import Path
import hashlib
import json
import shutil
import tempfile
import csv
import os
from barbs_inputs import WORK
from library import TMP, write_bytes

HERE=Path(__file__).parent
BASIC=TMP/'parity/engines/f756531312ea179d91'
PUB='published-coverage/'
TRIAL='tier-adventure-days/trial/'

def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()

def finish_snapshot(temp,dest,marker):
    """Publish a content-addressed directory, allowing Windows scanners to finish opening its files."""
    import time
    for attempt in range(6):
        try:os.rename(temp,dest);return
        except OSError:
            if (dest/marker).is_file():break
            if attempt<5:time.sleep(.1*(attempt+1));continue
            dest.mkdir(parents=True,exist_ok=True)
            for p in sorted(temp.rglob('*')):
                if not p.is_file() or p==temp/marker:continue
                target=dest/p.relative_to(temp);target.parent.mkdir(parents=True,exist_ok=True)
                if target.exists() and sha(p)!=sha(target):raise ValueError(('快照文件内容不一致',target))
                if not target.exists():write_bytes(target,p.read_bytes())
            write_bytes(dest/marker,(temp/marker).read_bytes())
    if not (dest/marker).is_file() or not temp.resolve().is_relative_to(dest.parent.resolve()):raise ValueError(temp)
    shutil.rmtree(temp)

def build(base=BASIC):
    source={}
    def edit(file,old,new,expected=1):
        text=source.get(file)
        if text is None:text=(base/file).read_text(encoding='utf8')
        if text.count(old)!=expected:raise ValueError((file,old,text.count(old),expected))
        source[file]=text.replace(old,new)
    def imports(file,names,local=False):
        mod=('../../published-coverage/' if local else './')+'barbs_named_runtime.mjs'
        current=source.get(file)
        if current is None:current=(base/file).read_text(encoding='utf8')
        source[file]="import {"+names+"} from '"+mod+"';\n"+current
    fn=PUB+'source_actions_runtime.mjs'
    edit(fn,'let result=face+e.m.save[j]>=dc;', 'let result=savedAfter(day,e,face,e.m.save[j],dc);')
    edit(fn,'if(!result&&e.lr&&worth>=e.hp*.35){e.lr--;result=true;}','if(!result&&e.lr&&worth>=e.hp*.35){e.lr--;leg(day,e);result=true;}')
    imports(fn,'savedAfter,leg')
    fn=PUB+'source_actions_delta.mjs'
    edit(fn,'return d.die(20)+e.m.save[4]>=dc;', 'return savedAfter(day,e,d.die(20),e.m.save[4],dc);')
    imports(fn,'savedAfter')
    fn=PUB+'source_actions_delta2.mjs'
    edit(fn,'let passed=face+e.m.save[4]>=c.owner.p.dc;', 'let passed=savedAfter(day,e,face,e.m.save[4],c.owner.p.dc,{turnOwner:-1});')
    edit(fn,"if(!passed&&e.lr&&has(c.owner,'Death Hex')&&e.hp>60){e.lr--;passed=true;}","if(!passed&&e.lr&&has(c.owner,'Death Hex')&&e.hp>60){e.lr--;leg(day,e);passed=true;}")
    imports(fn,'savedAfter,leg')
    fn=PUB+'warlord_runtime.mjs'
    edit(fn,'const test=d.die(20)+(p.mod?.Investigation??p.stat[3]),opposed=day.r.die(20)+(e.m.deception??e.m.save[5]);\n    if(test>opposed)', 'if(opposed(day,a,e,d,p.mod?.Investigation??p.stat[3],e.m.deception??e.m.save[5]))')
    imports(fn,'opposed')
    fn=PUB+'companions.mjs'
    edit(fn,'if(n===1||n!==20&&m.hit+n<pet.ac)continue;', 'n=attackPet(day,enemy,pet,n,ids);\n    if(n===1||n!==20&&m.hit+n<pet.ac)continue;')
    imports(fn,'attackPet')
    fn=PUB+'tamer_commands.mjs'
    edit(fn,'if(d.die(20)+(foe.m.save?.[2]??0)>=dc)return 0;', 'if(savedAfter(day,foe,d.die(20),foe.m.save?.[2]??0,dc,{turnOwner:-2}))return 0;')
    edit(fn,'if(foe.lr>0){foe.lr--;return 0;}','if(foe.lr>0){foe.lr--;leg(day,foe);return 0;}')
    imports(fn,'savedAfter,leg')
    fn=PUB+'typed_actions.mjs'
    edit(fn,'const pass=d.test(p.dc,f.m.save[3]);','const pass=savedAfter(a.sccDay,f,d.die(20),f.m.save[3],p.dc);')
    imports(fn,'savedAfter')
    fn=PUB+'parity_kindred.mjs'
    edit(fn,"has(a,'Daywalker')&&d.die(20)+a.p.save[2]>=12","has(a,'Daywalker')&&ownFace(a,d)+a.p.save[2]>=12")
    edit(fn,'if(day.r.die(20)+mod<dc){st.hungryHold', 'if(!(prey.target.m?savedAfter(day,prey.target,day.r.die(20),mod,dc):ownFace(prey.target,day.r)+mod>=dc)){st.hungryHold')
    imports(fn,'ownFace,savedAfter')
    fn=PUB+'parity_blood.mjs'
    edit(fn,'const first=day.rd[i].die(20),face=a.p.level>=15?Math.max(first,day.rd[i].die(20)):first;', 'const face=ownFace(a,day.rd[i],a.p.level>=15?1:0);')
    imports(fn,'ownFace')
    fn=PUB+'official_feat_runtime.mjs'
    edit(fn,'const total=dice.die(20)+modifier;', 'const total=ownFace(a,dice)+modifier;')
    imports(fn,'ownFace')
    fn=TRIAL+'barbs.mjs'
    edit(fn,'const face=e.face;\n  if(barbsMode','e=scopedEvent(day,e);\n  const face=e.face;\n  if(barbsMode')
    edit(fn,'export function simpleEnemySave(day,target,dc,stat,owner=-1,magic=false,options={}){','export function simpleEnemySave(day,target,dc,stat,owner=-1,magic=false,options={}){\n  if(target.unconscious&&(stat===0||stat===1))return false;')
    imports(fn,'scopedEvent',True)
    fn=TRIAL+'combat.mjs'
    edit(fn,'if(e.parityScream&&(attribute===0||attribute===1))return false;','if((e.parityScream||e.unconscious)&&(attribute===0||attribute===1))return false;')
    edit(fn,"turnOwner:day.sccTurn??owner,test:face=>face+e.m.save[attribute]>=dc});", "turnOwner:day.sccTurn??owner,authenticatedRange:guaranteedRange[spell],test:face=>face+e.m.save[attribute]>=dc});")
    edit(fn,"Number(!simpleEnemySave(day,e,p.dc,statIndex[kind],i))","Number(!simpleEnemySave(day,e,p.dc,statIndex[kind],i,false,{authenticatedRange:60}))")
    edit(fn,"simpleEnemySave(day,foe,p.dc,4,i,true);","simpleEnemySave(day,foe,p.dc,4,i,true,{authenticatedRange:15});")
    imports(fn,'guaranteedRange',True)
    fn=TRIAL+'scenes.mjs'
    edit(fn,'d.tick();const alive=mages.filter','encounterTick(d);const alive=mages.filter')
    edit(fn,'control(d,i,local,{choke:false})','inReach(d,i,[i],undefined,()=>control(d,i,local,{choke:false}))')
    edit(fn,'offense(d,i,local,false,{round:turn+1,urgent:true});','inReach(d,i,[i],undefined,()=>offense(d,i,local,false,{round:turn+1,urgent:true}));')
    imports(fn,'inReach,encounterTick',True)
    fn=TRIAL+'high.mjs'
    edit(fn,'for(let r=1;r<=5;r++){\n    d.tick();\n    for(const i of d.choices(body))','for(let r=1;r<=5;r++){\n    encounterTick(d);\n    for(const i of d.choices(body))')
    for target,group in [('b','body'),('pillar','front'),('golem','front')]:
        orig='offense(d,i,['+target+'],true,{round:r,urgent:r>=4,'+('ally:false,' if target!='golem' else '')+'present:'+group+'})'
        edit(fn,orig,'inReach(d,i,'+group+',30,()=>'+orig+')')
    imports(fn,'inReach,encounterTick',True)
    fn=TRIAL+'roll.mjs'
    edit(fn,"const condition=args.condition||'center';","""const condition=args.condition||'center';
const nova=process.env.DND5R_NAMED_NOVA||'original';
if(nova!=='original')w.novaMode=nova;
if(nova==='off'){w.spells={...w.spells};delete w.spells['Holy Nova'];w.clericSet.delete('Holy Nova');}
const coords=args.coords?new Set(JSON.parse(fs.readFileSync(args.coords,'utf8'))):null;""")
    edit(fn,"const data=read('level-'+lv+'.json.gz');bindShelves","""const data=read('level-'+lv+'.json.gz');
 if(nova==='off')for(const v of data.profiles){
   const refund=v.cls==='Cleric'&&v.releasable.includes('Holy Nova');
   for(const f of ['known','releasable','flex','longBook','shortBook','free','arcanum','mastery']){
     v[f]=v[f].filter(n=>n!=='Holy Nova');
     if(refund&&(f==='known'||f==='releasable')&&!v[f].includes('Banishment'))v[f].push('Banishment');
   }
 }
 bindShelves""")
    edit(fn,"const same=available.get(key);","if(key!=='Ref'&&coords&&!coords.has([key,di,shell].join('|')))continue;\n       const same=available.get(key);")
    edit(fn,"if(same!==key){results.push({...saved.get(same),key,inherit:same});continue;}","if(same!==key&&saved.has(same)){results.push({...saved.get(same),key,inherit:same});continue;}")
    edit(fn,"const keyset=args.keys?args.keys.split('|'):Object.keys(data.families);","const keyset=args.keysfile?JSON.parse(fs.readFileSync(args.keysfile,'utf8')):args.keys?args.keys.split('|'):Object.keys(data.families);")
    edit(fn,"path.join(cache,args.run||'central')","path.resolve(cache,args.run||'central')")
    edit(fn,"path.join(cache,args.policies,'level-'+lv+'.json.gz')","path.resolve(cache,args.policies,'level-'+lv+'.json.gz')")
    fn=TRIAL+'barbs.mjs'
    edit(fn,"q.target===e.target||q.target?.dead", "q.target===e.target||q.within&&!q.within(from)||q.target?.dead")
    fn=TRIAL+'high.mjs'
    edit(fn,"if(!best)return 0;\n  if(best.name==='Holy Nova')","""if(!best)return 0;
  if(['Power Word Heal','Mass Heal','Heal','Cure Wounds','Healing Word','lay','potion','Holy Nova'].includes(best.name)){
    patient.sccNear??=new Map();patient.sccNear.set(i,d.sccTime??0);
  }
  if(best.name==='Holy Nova')""")
    edit(fn,"const face=day.r.die(20);if(face===20||face!==1&&face+15>=target.m.ac)",
        "const face=ownFace(dragon,day.r);if(face===20||face!==1&&face+15>=target.m.ac)")
    edit(fn,"if(!simpleEnemySave(day,e,a.p.dc,2,-1,false,{urgent:true}))",
        """if(!simpleEnemySave(day,e,a.p.dc,2,-1,false,{urgent:true,otherRecipients:dragon.hp>0&&!freed?[{
            target:dragon,distance:60,visible:true,nextTest:true,within:j=>!day.party[j].away&&
              dragon.sccNear?.has(j)&&(day.sccTime??0)-dragon.sccNear.get(j)<60}]:[]}))""")
    edit(fn,"dealt=day.r.test(20,8)?Math.floor(dam/2):dam","dealt=ownFace(dragon,day.r)+8>=20?Math.floor(dam/2):dam")
    imports(fn,'ownFace',True)
    fn=TRIAL+'roll.mjs'
    edit(fn,"const condition=args.condition||'center';","""let sccCounts=null;
w.barbsTrace=(kind,e)=>{
 if(!sccCounts)return;
 if(kind==='cast'){
   sccCounts[e.caster===0?0:1]++;sccCounts[{attack:2,check:3,save:4}[e.kind]]++;
   if(e.changed)sccCounts[5]++;if(e.kind==='attack'&&e.before===20&&e.after<20)sccCounts[6]++;
   sccCounts[e.payment==='slot'?7:8]++;
 }else if(kind==='granted-advantage')sccCounts[9]++;
 else if(kind==='spent-advantage')sccCounts[10]++;
 else if(kind==='legendary-spent')sccCounts[11]++;
};
const condition=args.condition||'center';""")
    edit(fn,"let sums=new Array(args.usage","const useTally=new Array(12).fill(0);sccCounts=useTally;\n       let sums=new Array(args.usage")
    edit(fn,"const means=sums.map(x=>x/n);","sccCounts=null;const means=sums.map(x=>x/n);")
    edit(fn,"blocks:Array.from(bins,x=>x/(n/8))};","blocks:Array.from(bins,x=>x/(n/8)),observedSCC:useTally,draws:Array.from(refvalues)};")
    source[PUB+'barbs_named_runtime.mjs']=(HERE/'barbs_named_runtime.mjs').read_text('utf8')
    basefiles={p.relative_to(base).as_posix():sha(p) for p in sorted(base.rglob('*')) if p.is_file()}
    h=hashlib.sha256()
    for k,v in basefiles.items():h.update(k.encode()+v.encode())
    for k,v in source.items():h.update(k.encode()+v.encode())
    version=h.hexdigest()[:20]
    out=WORK/'named-engines'/version
    if not (out/'engine.json').is_file():
        out.parent.mkdir(exist_ok=True,parents=True)
        temp=Path(tempfile.mkdtemp(dir=out.parent));shutil.copytree(base,temp,dirs_exist_ok=True)
        for k,v in source.items():(temp/k).write_text(v,encoding='utf8')
        files={p.relative_to(temp).as_posix():sha(p) for p in sorted(temp.rglob('*')) if p.is_file()}
        (temp/'engine.json').write_text(json.dumps(dict(version=version,base=str(base),files=files),sort_keys=True),encoding='utf8')
        finish_snapshot(temp,out,'engine.json')
    return out

if __name__=='__main__':
    print(build())
