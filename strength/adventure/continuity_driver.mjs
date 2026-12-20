import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {openOutlook} from './outlook.mjs';
import {room,shelf} from './outlook_geometry.mjs';
import {face} from './outpost_gate.mjs';
import {envelope,traverse} from './continuity_field.mjs';

const spec=JSON.parse(readFileSync(new URL('./continuity.json',import.meta.url)));
const {rules}=JSON.parse(readFileSync(new URL('./outlook-ridge-rules.json',import.meta.url)));
const ridge='Carapace-Ridge',base='west-descent';
const general=JSON.parse(readFileSync(new URL("./outlook-rules.json",import.meta.url))).rules;
const src=k=>(rules[k]??general[k]).ref.sourceId;
const sig=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
const yes=()=>({ok:true,apply:true});
const ticket='P2:outlook-origin';
const ids=['Rogue','Wizard',...(spec.cohort==='same'?['Cleric','Fighter']:['Bard','Sorcerer'])];

const portal=[
  [[-1,-1],[0,-1],[0,0]],[[0,0]],[[-1,1],[0,1],[0,0]],[[-3,-1],[-2,-1],[-1,-1],[0,-1],[0,0]]
];

function run(q){
  assert.ok(Number.isInteger(q.phase)&&q.phase>=0&&q.phase<5&&
    [q.care,q.rest,q.dash].every(v=>typeof v==='boolean'));
  const line=[...ids];
  assert.ok([1,2,3].includes(q.second));
  [line[1],line[q.second]]=[line[q.second],line[1]];
  const mode=spec.grid,e=envelope(mode);
  let heading=false,expires=null,entryAt=null,finished=null;
  const hidden={},attempts={},arrived=[],damage=[];
  const h=openOutlook({seed:q.seed,extraSeconds:q.rest?3600:0},w=>{
    const {clock,pos,coords,member,observe,need,plan,transfer,observed,note,able}=w;
    const seen=id=>hidden[id]>=15;
    const adapters=[];
    function add(id,k,methods){
      adapters.push({id,sourceRef:src(k),edition:'outlook-origin',testRefs:['tests/adventure-continuity.test.mjs'],
        propose:()=>[],begin:()=>({ok:true}),resolve:yes,...methods});
    }
    add('cast-veil','47a',{
      precheck(o){
        need(o.actorId==='Wizard'&&expires===null&&ids.every(k=>able(k)&&pos(k)===room),'unavailable veil');
        const m=member('Wizard');
        for(const g of m.access().grants.filter(x=>x.resource==='Invisibility'&&x.acquisition!=='eligible')){
          try{return {...m.io.plan(o,{spell:'Invisibility',rank:5,route:'slot',grantId:g.id}),channel:'exclusive'};}
          catch(e){if(e.message!=='no current casting path')throw e;}
        }
        need(false,'no source-qualified casting');
      },apply(ctx){
        need(ctx.paid&&member('Wizard').actor.con==='Invisibility','unpaid group');
        expires=clock()+3600;
      }
    });
    add('conceal','479',{
      precheck(o){
        need(pos(o.actorId)===room&&expires>clock()&&!seen(o.actorId),'not behind the sanctum wall');
        return plan(6);
      },apply(ctx){
        const id=ctx.actorId,a=member(id).actor;
        const n=(attempts[id]??0)+1;
        const d=face(q.seed,20,'outlook-hide',id,n);
        const result=Math.max(d,a.p.floor.Stealth??1)+a.p.mod.Stealth;
        attempts[id]=n;
        hidden[id]=result;
      }
    });
    add('seek-direction','47d',{
      precheck(o){
        need(o.actorId==='Rogue'&&pos('Rogue')===shelf&&w.canHear('Rogue')&&!heading,'wrong post');
        return plan(6);
      },apply(ctx){
        const a=member('Rogue').actor;
        const d=face(q.seed,20,'outlook-heading');
        const result=Math.max(d,a.p.floor.Perception??1)+a.p.mod.Perception;
        note('listen',{d,result});
        if(result>=20){
          heading=true;
          observe('Rogue',[{subject:'Kas-trail',predicate:'heading',value:'battle to the northwest',sense:'hearing'}],ctx.actionId);
        }
      }
    });
    // The party leaves its four different lip cells. Body positions during
    // these actions live in the field ledger. Crossing is never an automatic
    // combat win, and no inactive creature can be carried by this route.
    add('start-descent','47a',{
      precheck(o){
        const id=o.actorId;
        need(pos(id)===shelf&&seen(id)&&heading&&expires>clock()&&able(id)
          &&coords(id)[0]===line.indexOf(id)-3&&coords(id)[1]===1,'no departure');
        return plan(6*Math.ceil(e.front/member(id).actor.p.speed));
      },resolve(ctx){return {ok:true,apply:true,effects:[transfer(ctx.actorId,shelf,base)]};},
      apply(){entryAt=clock();}
    });
    add('walk-ridge','480',{
      precheck(o){
        need(pos(o.actorId)===base && finished?.through && heading && able(o.actorId)
          && clock()+120<expires,'no continuous path');
        return plan(120);
      },resolve(ctx){return {ok:true,apply:true,effects:[transfer(ctx.actorId,base,ridge)]};},
      apply(ctx){arrived.push([ctx.actorId,clock(),ctx.actionId]);}
    });
    return {adapters,zones:[base,ridge].map(id=>({id,sourceRef:src('480')})),
      edges:[[shelf,base],[base,ridge]].map(([from,to])=>({id:from+'>'+to,from,to,feet:from===base?600:e.front,sourceRef:src('480')})),
      deadline:{at:7200,sourceRef:ticket},worldEvents:[],
      canDeclare:id=>adapters.some(a=>a.id===id),committed(){},guard(){},reserves:()=>false,
      position:id=>[base,ridge].includes(pos(id))?{zone:pos(id)}:null,
      visible:id=>({covered:seen(id),concealedSince:expires===null?null:expires-3600}),
      missing:()=>arrived.length===4?[]:[{part:'pursuit',sourceRef:src('47b'),reason:'Open tactical response before the ridge'}],
      report:()=>({arrived})};
  });
  const actor=id=>h.party.actors.find(k=>k.id===id).actor;
  const original=ids.map(actor);
  const view=id=>h.seat(id).view();
  function snapshot(){
    return Object.fromEntries(ids.map(id=>{
      const a=actor(id);
      return [id,{hp:a.hp,max:a.p.hp,dice:a.hd,wind:a.wind,song:a.inspire,
        slots:a.slots.slice(),used:[...a.used].sort(),con:a.con||'',level:a.p.level,
        temporary:a.temp,fallen:!!a.dead,prepared:[...a.prepared].sort()}];
    }));
  }
  function start(id,adapterId,args={}){
    const s=h.seat(id);return s.start(s.quote({adapterId,...args})).due;
  }
  const act=(id,op,args)=>h.advance(start(id,op,args));
  function group(k,team=ids){
    const due=team.map(id=>start(id,k));
    assert.equal(new Set(due).size,1);
    h.advance(due[0]);
  }
  const initial=snapshot();
  if(q.rest)group('short-rest');
  const rested=snapshot();
  if(spec.cohort!=='history')act('Wizard','actual-armor');
  act(ids[2],'ask');h.advance(h.now()+12);
  // Gather in touch range on the same side of the portal. Then return to
  // starting cells before taking cover, without gaining any free movement.
  const detour=[[-3,-1],[-3,-2],[-2,-2],[-1,-2],[-1,-1]];
  for(const to of detour)act(ids[3],'step',{to});
  for(const other of ids)assert.ok(view(other).visible.position.cell.every((v,i)=>Math.abs(v-[-1,0][i])<=1));
  if(spec.cohort!=="history"){
    assert.ok(h.now()>=(q.rest?3600:0)+12);
    actor("Wizard").slotTurn=false; // the conversation alone took more than a full turn
  }
  act('Wizard','cast-veil');
  for(const to of [...detour.slice(0,-1).reverse(),[-3,0]])act(ids[3],'step',{to});
  for(let n=0;n<100;n++){
    const waiting=ids.filter(id=>!view(id).visible.covered);
    if(!waiting.length)break;
    group('conceal',waiting);
  }
  const departed=snapshot();
  if(!ids.every(id=>hidden[id]>=15))throw Error('no witness within observation limit');
  for(const [i,id] of line.entries()){
    for(const to of portal[ids.indexOf(id)])act(id,'step',{to});
    act(id,'cross');act(id,'land');
    for(let x=0;x>=i-3;x--)act(id,'step',{to:[x,1]});
    if(!i)act(id,'seek-direction');
  }
  assert.ok(heading && view('Rogue').facts.some(f=>f.subject==='Kas-trail'));
  group('start-descent');
  const field=line.map(id=>{
    const a=actor(id);
    return {id,dex:a.p.stat[1],speed:a.p.speed,save:a.p.save[1],take(amount,k){
      const before=a.hp,con=a.con||'',rolls=[];
      a.hit(amount,{die(n){assert.equal(n,20);const x=face(q.seed,n,'outlook-concentration',k,id,rolls.length);rolls.push(x);return x;}});
      damage.push([k,id,before,amount,a.hp,rolls,con,a.con||'',h.now()]);
      return a.hp===0||!actor('Wizard').con;
    }};
  });
  finished=traverse({...q,mode},field,k=>{h.advance(entryAt+6*k);});
  h.advance(entryAt+finished.seconds);
  if(finished.through){
    group('walk-ridge');
    assert.equal(actor('Wizard').con,'Invisibility');
    actor('Wizard').con='';
  }
  const end=snapshot(),r=h.report();
  assert.ok(original.every((a,i)=>a===actor(ids[i])));
  assert.deepEqual(r.objectives.executionFaults,[]);
  const reached=arrived.length===4;
  const kits={};
  if(spec.cohort==='same'){
    for(const id of ids){
      const g=h.inventory.inspect('goggles:'+id);
      assert.ok(g.worn && g.holder===id);
      const rapier=['Rogue','Fighter'].includes(id)?h.inventory.inspect('rapier:'+id):null;
      if(rapier)assert.ok(rapier.holder===id && !rapier.held);
      kits[id]=[g.uid,rapier?.uid??null];
    }
  }
  const scoreAt=h.now();
  const trace={q,spec,line,kits,initial,rested,departed,end,entryAt,expires,scoreAt,damage,arrived,reached,attempts,hidden,
    ...finished,listen:r.notes.find(n=>n.kind==='listen'),armor:r.notes.find(n=>n.kind==='worn')?.until??null,
    costs:r.costs.filter(x=>x.payment).map(x=>[x.actor,x.action,x.startedAt,x.endedAt]),
    secret:ids.filter(id=>r.party[id].knowledge.some(v=>v.subject==='Malaina-secret')),
    hours:r.rests.filter(e=>e.type==='recovery-applied').map(e=>[e.actorId,e.at]),
    digest:sig([r.costs,r.notes,r.party]),rankEligible:false};
  assert.deepEqual(Object.keys(trace.end).sort(),[...ids].sort());
  assert.equal(new Set(trace.indices).size,4);
  assert.ok(ids.every(id=>trace.end[id].slots.every((v,k)=>v===departed[id].slots[k])));
  // Close only the observation copy. The continuation consumes the actual
  // arrival balance and arrival clock above, never a technical deadline.
  h.advance(7200);
  const endResult=h.report().objectives;
  return {...trace,objective:endResult.value,progress:endResult.progress};
}
for(const q of JSON.parse(process.argv[2]))console.log(JSON.stringify(run(q)));
