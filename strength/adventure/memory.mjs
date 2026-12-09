// Source-effect integration, not the complete 2C city or a character score.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {AdventureSession} from './session.mjs';
const root=new URL('./',import.meta.url),read=n=>readFileSync(new URL(n,root));
const sha=b=>createHash('sha256').update(b).digest('hex'),check=(v,m)=>{if(!v)throw Error(m);};
const manifest=read('manifest.json'),edition=sha(manifest);
check(edition===basename(fileURLToPath(root)),'wrong memory edition');
for(const [p,h] of Object.entries(JSON.parse(manifest)))check(sha(read(p))===h,'changed memory member '+p);
const {native,rules}=JSON.parse(read('memory.json'));
check(/^[a-f0-9]{64}$/.test(native),'invalid native address');
const lib=n=>import(new URL(`../${native}/adventure/${n}.mjs`,root));
const [{openParty},{Dice},{createInformationState,createInformationResolver,bindMemoryEffects}]=
  await Promise.all(['party_source','native','information'].map(lib));
const ref=k=>rules[k].ref.sourceId,observer='city-witness',protectedObserver='Ahn-Jun';
const sharedCurse='Dae Won-Ha:Faded Memories';
const testRefs=['tests/adventure_memory.mjs'];
const observed=(subject,field,value)=>({kind:'observed',subject,field,value});
const spellNames=['Remove Curse','Greater Restoration'];

export function openMemoryScene({level=6,seed=1,selected=true,dust=1,distance=5}={}){
  check([6,9].includes(level)&&typeof selected==='boolean'&&[0,1].includes(dust)&&[5,10].includes(distance),'unsupported memory case');
  let session,info,permit=null,serial=0,dustCount=dust,dustRevision=0;
  const clock=()=>session?.now??0,dice=new Dice(seed),issued=new WeakSet();
  const inventory={read:()=>({revision:dustRevision,canSpeak:true,freeHand:true,
    held:dustCount?[{id:'diamond-dust',valueCp:10000,quantity:dustCount}]:[]}),
    allows:(n,c)=>c.materials.every(m=>n==='Greater Restoration'&&m.consumed&&m.minCp===10000&&dustCount===1),
    spend(req,pay){if(req.expectedRevision!==dustRevision||req.spell!=='Greater Restoration'||dustCount!==1)return false;
      if(!pay())return false;dustCount--;dustRevision++;return true;}};
  const party=openParty({clock,dice,members:[{id:'cleric',pick:`Cleric:${level}:0:0:0:0`,zone:'clinic',lastLongRestFinished:null,inventory}],
    createInformationState,bindInformation:state=>info=createInformationResolver({state,adapters:{
      now:clock,
      quote:()=>({ok:permit!==null,token:{worldEvent:permit?.actionId}}),
      pay:()=>({ok:permit!==null,costs:[]}),
      time:(_req,charge)=>permit&&charge({worldEvent:permit.actionId})?{status:'completed'}:{status:'denied'},
      geometry:()=>({ok:permit!==null,scope:'source-fog-observation',senses:['sight']}),
      perceive:({observer:id})=>({observations:permit&&[observer,protectedObserver].includes(id)?[
        {sense:'sight',subject:'city-square',predicate:'fog-seen',value:true}]:[]})
    },opportunities:[{id:'observe',method:'observe',label:'观察实际出现的雾'}]})});
  const [caster]=party.actors;
  check(party.edition===native,'wrong memory native party');
  const memory=bindMemoryEffects({state:party.informationState,clock,verify:e=>issued.delete(e)});
  function apply(kind,target,at,from=0,through=300){
    const e=Object.freeze({id:`memory-${++serial}`,kind,actor:target,curse:sharedCurse,at,from,through,sourceRef:ref('memory')});
    issued.add(e);check(memory.accept(e).status==='accepted','source memory receipt refused');
  }
  const targets=[observer,protectedObserver];
  const make=(id,sourceRef,rest)=>({id,edition,sourceRef,testRefs,propose:()=>[],begin:()=>({ok:true}),...rest});
  const fog=make('fog-observed',ref('fog'),{world:()=>({ok:true,apply:true}),apply(ctx){
    permit=ctx;
    try{for(const actor of targets)check(info.resolve({actor,opportunity:'observe',args:{}}).status==='resolved','source observation failed');}
    finally{permit=null;}
  }});
  const end=make('fog-ended',ref('memory'),{observes:['fog'],world(ctx){
    const face=selected?dice.die(20):null,modifier=(rules.commoner.row.wis-10)/2;
    const failed=selected&&face+modifier<16;
    return {ok:true,apply:true,payload:{failed},information:[
      {target:observer,selected,ability:'Wisdom',dc:16,face,modifier,failed,sourceRef:ref('memory')},
      {target:protectedObserver,immune:true,sourceRef:ref('magistrate')}],
      effects:[observed('square','fog','ended')]};
  },apply(ctx,{payload}){if(payload.failed)apply('forget',observer,ctx.now);}});
  const casts=spellNames.map(spell=>{
    const source=rules[spell];
    const grants=caster.sourceInventory.filter(g=>g.resource===spell&&g.families?.includes('slot'));
    const inReach=()=>distance<=5 && !party.rests.state('cleric').active;
    const offers=o=>!inReach()?[]:grants.flatMap(g=>caster.io.enumerate({actorId:'cleric',claim:{spell,grantId:g.grantId,route:'slot'}},caster.io.snapshot())
      .filter(q=>q.cost.duration===6&&q.cost.channel==='main').flatMap(q=>targets.map(target=>({spell,grantId:g.grantId,route:'slot',rank:q.cost.rank,target}))));
    return make('memory:'+spell,source.ref.sourceId,{propose:offers,
      precheck(o,d){check(offers(o).some(x=>equal(x,(({adapterId,...x})=>x)(d))),'no owned prepared restoration');
        return caster.io.plan(o,d);},
      resolve(ctx){check(ctx.paid,'unpaid restoration effect');
        check(distance<=5&&targets.includes(ctx.attempt.target)&&ctx.positions.find(p=>p.id===ctx.attempt.target).at===ctx.positions.find(p=>p.id===ctx.actorId).at,'target not within declared touch alcove');
        return {ok:true,apply:true,information:[{spell,target:ctx.attempt.target,sourceRef:source.ref.sourceId}]};},
      apply(ctx){apply('restore',ctx.attempt.target,ctx.now);}});
  });
  session=new AdventureSession({sourceSnapshot:party.sourceSnapshot,verification:{sourceRef:ref('memory'),times:{'fog-end':300}},actors:[{id:'cleric',identity:'Cleric',zone:'clinic',io:caster.io}],
    entities:targets.map(id=>({id,kind:'passenger',zone:'clinic'})),zones:[{id:'clinic',sourceRef:'authored:2C-touch-alcove'}],
    adapters:[fog,end,...casts],worldEvents:[{at:10,adapterId:fog.id,sourceRef:fog.sourceRef},{at:300,adapterId:end.id,sourceRef:end.sourceRef}],
    geometry:{sense:()=>({people:targets.map(id=>({id,distanceFt:distance}))})},knowledgeView:id=>info.projectDecision(id).facts});
  // The alcove provides explicit adjacent positions (5 ft), or a visible
  // 10-ft comparison. Co-location alone is not a touch-range proof.
  for(const method of ['begin','resume','finish','apply']){
    const original=party.rests[method].bind(party.rests);
    Object.defineProperty(party.rests,method,{value:(...args)=>{
      check(session.permitsRest('cleric'),'rest overlaps active casting');return original(...args);
    }});
  }
  function prepare(spell){
    check(spellNames.includes(spell),'unsupported memory remedy');
    const rests=party.rests;rests.begin('cleric','long');session.advanceTo(rests.nextBoundary('cleric'));
    const r=rests.apply(rests.finish('cleric').recovery);check(r.status==='applied','real long rest unfinished');
    const old=caster.access().ordinaryPrepared;
    caster.prepare(r.event,old.includes(spell)?old:[spell,...old.slice(1)]);
    return r.event;
  }
  function cast(spell,target=observer){
    const d=session.view('cleric').attempts.find(d=>d.adapterId==='memory:'+spell&&d.target===target);
    check(d,'no current source remedy');const [q]=session.quotes('cleric',d);const id=session.start(q);session.advanceTo(q.at+q.duration);return id;
  }
  return Object.freeze({party,session,info,memory,prepare,cast,
    view:()=>session.view('cleric'),known:id=>info.projectDecision(id),dust:()=>dustCount,
    scope:'One source fog episode observed from a touch-distance sheltered alcove, native commoner save, protected named magistrate, and actual source Cleric remedy. Provided diamond dust is an explicit scenario resource. No city combat, written-note destruction, complete 2C score or automatic restored testimony delivery.',rankEligible:false});
}
