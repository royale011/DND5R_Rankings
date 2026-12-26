"""Materialise the frozen scenario executable and attach narrowly checked vector hooks."""
import hashlib
import json
import os
from pathlib import Path
import tempfile
import zlib
from .core import ROOT,packed,sha

HERE=Path(__file__).resolve().parent


def patch(files):
    prefix="tier-adventure-days/trial/"
    war="published-coverage/warlord_runtime.mjs"
    field="published-coverage/warlord_fields.mjs"
    combat=prefix+"combat.mjs"
    jobs="tier-adventure-days/field-trial/jobs.mjs"
    actions=prefix+"actions.mjs"
    files["published-coverage/banner_vector.mjs"]=(HERE/"banner_runtime.mjs").read_text("utf8")
    for f,rel in ((war,"./banner_vector.mjs"),(field,"./banner_vector.mjs"),(combat,"../../published-coverage/banner_vector.mjs"),(jobs,"../../published-coverage/banner_vector.mjs")):
        files[f]="import * as vb from '"+rel+"';\n"+files[f]
    def edit(f,old,new,n=1):
        if files[f].count(old)!=n:raise ValueError(("unexpected frozen scenario hook",f,old[:75],files[f].count(old),n))
        files[f]=files[f].replace(old,new)
    edit(war,"  const inReach=reach<=60,","  vb.combatAid(day,i,ids,c,distance,bannerAPI(a,c));\n  const inReach=reach<=vb.range(a,'bonus',60),")
    edit(war,"const j=bestHealPatient(day,i,ids,60,c)","const j=bestHealPatient(day,i,ids,vb.range(r.a,'reaction',60),c)")
    edit(war,"const range=has(b,'Expanded Dominion')?60:30;","const range=vb.range(b,'reaction',has(b,'Expanded Dominion')?60:30);")
    edit(war,"const range=has(a,'Expanded Dominion')?60:30;","const range=vb.range(a,'reaction',has(a,'Expanded Dominion')?60:30);")
    edit(war,"distance(day,i,targetIndex,rawCtx)<=15","distance(day,i,targetIndex,rawCtx)<=vb.range(day.party[i],'reaction',15)")
    edit(war,"export function fieldAid(a,dist,missing,main,bonus,d,ctx={}){","""export function bannerAPI(a,ctx){
  return {available:()=>available(a,ctx),spend:n=>spendLeadership(a,n,ctx),faces:pool(a).faces};
}
export function bannerStart(day,i,id){
  const a=day.party[i];if(!isWarlord(a))return 0;
  const c=turnContext(day,i,{turnId:id});const s=refresh(a,c),b=pool(a);
  return vb.turn(a,day.rd[i]??day.r,c,b.total-s.used,n=>{s.used-=n;(a.special.pubUsed??={}).lead=s.used;});
}
export function fieldAid(a,dist,missing,main,bonus,d,ctx={}){""")
    edit(field,"enemyDist<=30","enemyDist<=vb.range(a,'bonus',30)")
    edit(field,"const reach=maxReach??(feature(a,'Booming Shout')?120:60);","const reach=maxReach??vb.range(a,'bonus',feature(a,'Booming Shout')?120:60);")
    edit(field,"distance>15","distance>vb.range(a,'reaction',15)")
    edit(combat,"const a=day.party[index],p=a.p;a.deathSave(day.rd[index]);",
         "const a=day.party[index],p=a.p;if(day.warlordActive)wl.bannerStart(day,index,day.warlordTurnId);a.deathSave(day.rd[index]);")
    edit(combat,"const weaponDice=parity.pug.rolledWeapon(","const weaponDice=printed?.bannerUnarmed?0:parity.pug.rolledWeapon(")
    edit(combat,"if(printed&&!rod){if(!printed.range)return;","if(printed&&!rod){if(!printed.range||p.publication?.bannerChoice&&!near&&(day.combatReach??30)>(printed.longRange??printed.range))return;")
    edit(combat,"{actual:hpBefore-e.hp,type,weapon:true,critical:h===2","{actual:hpBefore-e.hp,type,weapon:!printed?.bannerUnarmed,critical:h===2")
    edit(combat,"if(p.publication?.warlordPack?.kit==='shield'&&!near","if((p.publication?.warlordPack?.kit==='shield'||p.publication?.bannerChoice?.weapon_mode==='flag-weapon')&&!near")
    edit(jobs,"[healChoice(a,printedDistance,missing,main,bonus,d.r,cap,h),wl.isWarlord(a)?",
         "[healChoice(a,printedDistance,missing,main,bonus,d.r,cap,h),vb.offer(a,printedDistance,missing,bonus,d.r,wl.bannerAPI(a,{turnId:'field/'+(a.special.ownerTurns??0),seconds:0}),{target:'field patient'}),wl.isWarlord(a)?")
    edit(jobs,"    a.round();let main=pre||!locked;","    a.round();if(!pre&&d.warlordActive)wl.bannerStart(d,0,'field/'+a.special.ownerTurns);let main=pre||!locked;")
    edit(jobs,"if(warEdges[j]||will||speech","if(vb.fearEdge(a,{dead:false},dist,{frightened:q.condition==='frightened'})||warEdges[j]||will||speech")
    files[actions]="import * as vbf from '../../published-coverage/banner_vector.mjs';\nimport * as vectorWL from '../../published-coverage/warlord_runtime.mjs';\n"+files[actions]
    edit(actions,"for(const a of this.party)a.rest(true,this.r);","for(const a of this.party){a.rest(true,this.r);vbf.dawn(a,this.sccDawns,this.r);}")
    edit(actions,"const route=healChoice(a,5,patient.p.hp-patient.hp,true,a.bonus,this.rd[i],patient.p.hp,patient.hp);",
         """const printed=healChoice(a,5,patient.p.hp-patient.hp,true,a.bonus,this.rd[i],patient.p.hp,patient.hp);
      const ctx={turnId:'care/'+this.at+'/'+i,seconds:(this.hours??0)*3600+this.at*6};
      const banner=vbf.offer(a,5,patient.p.hp-patient.hp,a.bonus,this.rd[i],vectorWL.bannerAPI(a,ctx),{target:patient.vectorActor??String(target),turnId:ctx.turnId});
      const route=banner&&(!printed||banner.value>printed.value)?banner:printed;""")
    return files


def materialize(store,label, *, historical_named=False):
    ordered=label.endswith(":meetings")
    if ordered:label=label.removesuffix(":meetings")
    steel=label.endswith(":steel")
    if steel:label=label.removesuffix(":steel")
    missile=label.endswith(":missiles")
    if missile:label=label.removesuffix(":missiles")
    heliana=label.endswith(":heliana")
    if heliana:label=label.removesuffix(":heliana")
    base_label="standard" if label=="named" else label
    rows=store.meta.execute("SELECT filename,sha256,compressed FROM executable WHERE id=?",(base_label,)).fetchall()
    src={r[0]:zlib.decompress(r[2]) for r in rows}
    if not src or any(hashlib.sha256(src[r[0]]).hexdigest()!=r[1] for r in rows):raise ValueError(("invalid scenario bundle",label))
    files={k:v.decode("utf8") for k,v in src.items()}
    if label=="warlord316":files=patch(files)
    f="tier-adventure-days/trial/barbs.mjs"
    from .arcana import patch as patch_arcana
    if label=="standard":files=patch_arcana(files)
    if label=="named":
        from .named_kernel import instal
        files=instal(files)
    if steel:
        from .steel import patch as apply_steel
        files=apply_steel(files)
    if ordered:
        from .encounter_order import patch as reorder
        files=reorder(files)
    if heliana:
        from .heliana_kernel import patch as apply_heliana
        files=apply_heliana(files)
    if missile:
        from .missiles import patch as apply_missiles
        files=apply_missiles(files)
    for a,b in (("Math.abs(e.board.pos[i]-e.board.x)<=60","Math.abs(e.board.pos[i]-e.board.x)<=(day.w.vectorSccRange??60)"),
                ("distance<=60","distance<=(day.w.vectorSccRange??60)"),("q.distance>60","q.distance>(day.w.vectorSccRange??60)"),
                ("allyDistance(day,e,from,n)>60","allyDistance(day,e,from,n)>(day.w.vectorSccRange??60)")):
        if files[f].count(a)!=1:raise ValueError(("changed SCC target range",a))
        files[f]=files[f].replace(a,b)
    files["function_vector_driver.mjs"]=(HERE/"driver.mjs").read_text("utf8")
    if label=="named":files["function_vector_driver.mjs"]=files["function_vector_driver.mjs"].replace("a.magicPrimary=enchant;setup(a);","a.magicPrimary=!a.p.named&&enchant;setup(a);")
    if heliana:
        driver=files["function_vector_driver.mjs"]
        files["function_vector_driver.mjs"]="import {metrics as helianaMetrics} from './tier-adventure-days/trial/heliana-vector.mjs';\n"+driver.replace("Number(d.ring||0)];","Number(d.ring||0),...helianaMetrics(d.party[0])];")
    if getattr(store, 'scene_revision', False) or hasattr(store, 'workspace'):
        from .scene_revision import install
        files=install(files)
    if getattr(store, 'route_revision', False) or hasattr(store, 'workspace'):
        from .route_revision import install
        files=install(files)
    if label=='named' and not historical_named:
        from .career_rules import install as paid_turns
        paid_turns(files,named=True)
    file_hash={k:hashlib.sha256(v.encode()).hexdigest() for k,v in files.items()}
    version=hashlib.sha256(packed(sorted(file_hash.items())).encode()).hexdigest()
    cache=Path(getattr(store,"runtime_cache",ROOT/"tmp/strength-vectors/runtime"))/version
    manifest=cache/"function-engine.json"
    if not manifest.is_file():
        cache.parent.mkdir(parents=True,exist_ok=True)
        with tempfile.TemporaryDirectory(dir=cache.parent) as folder:
            temp=Path(folder)/"src";temp.mkdir()
            for k,v in files.items():
                dest=(temp/k).resolve()
                if not dest.is_relative_to(temp.resolve()):raise ValueError("invalid scenario module path")
                dest.parent.mkdir(parents=True,exist_ok=True);dest.write_bytes(v.encode())
            (temp/"function-engine.json").write_text(json.dumps(file_hash,sort_keys=True),encoding="utf8")
            import time
            for attempt in range(7):
                try:temp.rename(cache);break
                except OSError:
                    if manifest.is_file():break
                    if attempt==6:raise
                    time.sleep(.05*2**attempt)
    return cache
