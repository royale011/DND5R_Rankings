// Extra turns only. They do not reset enemy slots, turn order, or PC reactions.
import assert from 'node:assert/strict';
import {face} from './outpost_gate.mjs';
import {advance,corner,destination,method,observe,panel,post,target} from './cordon_air.mjs';
import {injureAtZero} from './life_runtime.mjs';

export function pursuit(cfg,env){
  const {seed,grid,plan,version,flames}=cfg;
  const {actor,able,site,ward,support,drop,open}=env;
  assert.ok(['search','guard'].includes(plan)&&['spells','rays','darts'].includes(version));
  assert.ok(flames.length===7&&flames[6]===1&&flames.every(x=>x===0||x===1));
  const slots=flames.map(f=>[3,2,f]), history=[],casters=new Set();
  let place=0,seenLeaving=false,first=null;
  const ids=['wizard','cleric','warlock','rogue'];
  function witness(edge){
    if(edge.from==='passage-11c'&&place>=post)seenLeaving=true;
  }
  function view(){
    return ids.flatMap(id=>{
      const room=site(id),feet=observe(place,room,id,open(),grid);
      if(feet===null||actor(id).dead)return [];
      const p=actor(id);
      return [{id,room,feet,knownCaster:casters.has(id),standing:able(id),bloodied:p.hp*2<=p.p.hp}];
    });
  }
  function spot(id){return view().some(v=>v.id===id)}
  function mark(id){if(spot(id))casters.add(id)}
  function round(turn){
    assert.ok(turn>=1&&turn<=5&&(!history.length||history.at(-1).turn===turn-1));
    const spotted=view().some(v=>v.standing);
    // The lit opening off 11b is a separate affirmative clue. No enemy
    // learns about a door closure in an unobserved room from the player log.
    const to=destination({plan,place,seenLeaving,spotted:spotted&&place<=corner,room:'open'});
    const goal=place<post?post:to;
    const path=advance(grid,place,goal);
    place=path.place;
    const trace={turn,path,open:open(),seenLeaving,positions:ids.map(site),seen:view().map(v=>v.id),moves:[]};
    history.push(trace);
    if(trace.seen.length&&first===null)first=turn;
    const blocked=new Set();
    for(let i=0;i<7;i++){
      const aims=view(),victim=target(aims);
      if(!victim)break;
      const {id,room}=victim;
      const draw=(n,key,j=0)=>face(seed,n,'cordon',turn,i,key,j);
      const spell=method({rays:version==='rays',room,flames:slots[i][2],charges:slots[i][0],
                          ward:blocked.has(id),crowd:aims.filter(v=>v.standing).length});
      const summary={i,spell,id,react:[],hit:[],feet:victim.feet};
      trace.moves.push(summary);
      // An enemy's turn clears the per-turn slot marker only.
      for(const uid of ids)actor(uid).slotTurn=false;
      function apply(q,amount){
        const a=actor(q), hp=a.hp, temp=a.temp;
        assert.ok(!a.dead && !a.con && amount>=0);
        if(hp>0)support.hit(q,amount,false);
        else if(amount)injureAtZero(a,amount);
        drop();
        summary.hit.push([q,amount,hp,temp,a.hp,Number(a.dead),a.failures]);
      }
      function protect(k){
        if(!ward.up(k)){
          const fee=ward.cast(k);
          if(fee){summary.react.push([k,'Shield',fee]);mark(k)}
        }
        return ward.up(k);
      }
      if(spell==='Fire Ray'){
        summary.shots=[];
        for(let j=0;j<2;j++){
          const r=target(view());
          if(!r)break;
          const q=r.id,p=actor(q),ac=ward.ac(q),dis=support.evasive(q);
          const die=draw(20,'ray',2*j),other=dis?draw(20,'ray',2*j+1):die;
          const f=Math.min(die,other),lands=x=>f===20||f!==1&&f+5>=x;
          if(lands(ac))protect(q);
          const hit=lands(ward.ac(q));
          const halve=hit&&q==='rogue'&&able(q)&&p.react;
          if(halve){p.react=false;summary.react.push([q,'Uncanny Dodge',0]);}
          const dice=hit?Array.from({length:f===20?6:3},(_,z)=>draw(6,'fire'+j,z)):[];
          summary.shots.push([q,f,ward.ac(q),Number(hit),dice,Number(halve)]);
          if(hit)apply(q,Math.floor(dice.reduce((a,b)=>a+b,0)/(halve?2:1)));
        }
        continue;
      }
      // First visible spell after the earlier volley. No name or target
      // is used when deciding whether to Counterspell.
      const responders=['warlock','wizard'].filter(k=>aims.some(v=>v.id===k&&v.standing));
      let cancelled=false;
      for(const k of responders){
        const fee=ward.interrupt(k);
        if(!fee)continue;
        mark(k);
        const dc=actor(k).p.dc,rolls=[draw(20,'counter'),draw(20,'counter',1)];
        cancelled=Math.max(...rolls)+2<dc;
        summary.react.push([k,'Counterspell',fee,rolls,dc,Number(cancelled)]);
        break;
      }
      summary.cancelled=cancelled;
      if(cancelled)continue;
      const slot=spell==='Fireball'?2:0;
      assert.ok(slots[i][slot]-->0);
      if(spell==='Fireball'){
        // All four marked 11a positions are within ten feet. No target
        // behind the stair bend or through a closed panel is included.
        assert.ok(aims.every(v=>v.room==='11a'));
        const dice=Array.from({length:8},(_,j)=>draw(6,'ball',j));
        const total=dice.reduce((a,b)=>a+b);
        summary.dice=dice;
        summary.saves=[];
        for(const v of aims){
          const p=actor(v.id),evade=v.id==='rogue'&&able(v.id);
          const d=able(v.id)?draw(20,'dex/'+v.id):0;
          const other=d&&support.evasive(v.id)?draw(20,'dex/'+v.id,1):d;
          const ok=!!d&&Math.max(d,other)+p.p.save[1]>=13;
          summary.saves.push([v.id,d,other,Number(ok),Number(evade)]);
          apply(v.id,evade&&ok?0:evade||ok?Math.floor(total/2):total);
        }
      }else{
        assert.equal(spell,'Magic Missile');
        summary.protected=protect(id);
        if(summary.protected){blocked.add(id);continue;}
        const dice=Array.from({length:3},(_,j)=>1+draw(4,'dart',j));
        summary.dice=dice;
        if(version==='darts'){
          for(const d of dice)if(!actor(id).dead)apply(id,d);
        }else apply(id,dice.reduce((a,b)=>a+b));
      }
    }
    trace.after=ids.map(k=>actor(k).hp);
    return trace;
  }
  return {witness,mark,spot,round,read:()=>({first,place,history,slots})};
}
