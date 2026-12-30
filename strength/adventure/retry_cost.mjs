// Failing at the rim or at the rod can injure the user. No abstract success
// roll, repeated free action or shared knowledge, even if the intended PC is unchanged.
import {bind} from './retry_days.mjs';
import {decide} from './retry_rules.mjs';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';

const [root,what,spec]=process.argv.slice(2);
const load=name=>import(pathToFileURL(resolve(root,name+'.mjs')));
const hash=x=>createHash('sha256').update(JSON.stringify(x)).digest('hex');
function action(rule,mode,action,target,who,place){
  let last=null,worst=0;
  const rows=[];
  return {rows,
    choice(now,current,hp,available){
      // A bounded counterfactual, never choose a limit from the later rolls.
      if(mode==='previous'&&rows.length>=(action==='disrupt'?4:3))return 'old-stop';
      return rule(last,{action,target,who,place,now,next:last?last.at+6:now,cost:6,
        same:current===place,mode:mode==='short'?'short':'usual',pressure:'live',
        count:rows.length,changed:false,available,renew:hp>0&&(mode==='previous'||hp>worst)});
    },
    done(at,before,after,signal){
      worst=Math.max(worst,before-after);
      rows.push([at,before,after,signal]);
      last={action,target,who,place,at,signal,sequence:rows.length};
    }
  };
}

async function gates(input){
  const {openDoomvault}=await load('doomvault');
  const {chooseOne}=await load('doomvault_policy');
  const {reachLaboratory,returnToOutpost,deliverRoute}=await load('doomvault_approach_policy');
  const day=openDoomvault({approach:'full',seed:input.seed,level:9});
  const p=day.player,actor='wizard';
  const view=()=>p.view(actor),hp=()=>view().own.state.hp;
  const phases=[];
  function node(gate){
    const confirms=()=>view().facts.some(x=>x.subject===gate&&x.predicate==='disrupted');
    const spent=input.dispel&&chooseOne(p,'cleric',d=>d.adapterId==='cast-dispel-magic'&&d.target===gate&&d.route==='slot'&&d.rank===3);
    const chain=action(bind('2E','nodes','disrupt'),input.mode,'disrupt',gate,actor,view().visible.at);
    const phase={gate,spent:!!spent,rows:chain.rows};
    phases.push(phase);
    while(!confirms()){
      let t,before,used;
      if(chain.rows.length && input.mode==='hurt'){
        const own=view().own.state;
        assert.ok(own.maxHp>0);
        if(own.hp*2<=own.maxHp){phase.stop='bloodied';return;}
      }
      if (chain.rows.length && ((input.mode==='short'&&chain.rows.length>=2)||
          (input.mode==='previous'&&chain.rows.length>=4))){
        phase.stop=input.mode==='short'?'leave':'old-stop';return;
      }
      p.turn(actor,v=>{
        if(used)return null;
        t=v.now;
        before=v.own.state.hp;
        const d=v.attempts.find(o=>o.adapterId==='disrupt'&&o.gate===gate);
        const choice=chain.choice(t,v.visible.at,before,!!d&&before>0);
        if(!['first','retry'].includes(choice)){phase.stop=choice;return null;}
        used=d;return d;
      });
      if(!used){phase.stop??='no-offer';return;}
      const after=hp();
      chain.done(t,before,after,confirms()?'success':after<before?'failure':'undisclosed');
      assert.equal(p.result().at,t);
      if(!confirms()&&after>=before){phase.stop='undisclosed';return;}
    }
    phase.stop='complete';
  }
  let stop=reachLaboratory(p);
  if(!stop){
    node('g31');
    if(returnToOutpost(p)){node('g33');stop=deliverRoute(p);}
    else stop='return to outpost';
  }
  const r=day.result();
  assert.deepEqual(r.coverage.execution.executionFaults,[]);
  const checks=r.checks.filter(c=>c.operation==='disrupt').map(c=>[c.gate,c.at,c.faces,c.floor,c.modifier,c.total,c.advantage]);
  const paid=day.session.audit().filter(e=>e.type==='completion'&&e.adapterId==='disrupt').map(e=>[e.at,e.actorId,e.actionId,e.channel]);
  assert.equal(paid.length,checks.length);
  return {phases,stop,checks,paid,at:r.at,alert:r.alerts,activated:r.nodes,accepted:!!r.approachEvidence.receipt,
      reusable:r.reusable,health:r.positions.map(x=>[x.id,x.hp]),trace:hash(day.session.audit())};
}

async function rod(input){
  const {openReseal}=await load('adventure/reseal');
  const {perform,walkTogether,enterPrison,prepareCollapse}=await load('adventure/reseal_policy');
  const party=['Fighter','Rogue','Cleric','Wizard'],scene=openReseal({seed:input.seed});
  const seat=scene.seat('Fighter');
  const hp=()=>seat.view().own.state.hp;
  perform(scene,'Rogue','ask-Vaeve');
  const rests=party.map(id=>{
    const who=scene.seat(id);
    return who.start(who.quote({adapterId:'short-rest'}));
  });
  scene.advance(rests[0].due);
  walkTogether(scene,'Approach');
  if(input.tower){prepareCollapse(scene);scene.advance(scene.now()+60);}
  enterPrison(scene,{dispel:true});
  const chain=action(decide,input.mode,'pull-rod','rod','Fighter','Y7');
  let stop=null;
  while(seat.view().visible.portal==='wedged open'){
    const v=seat.view(),now=scene.now(),before=hp();
    if(v.visible.target){stop='contact';break;}
    if(input.mode==='hurt'&&chain.rows.length){
      assert.ok(v.own.state.maxHp>0);
      if(before*2<=v.own.state.maxHp){stop='bloodied';break;}
    }
    const choice=chain.choice(now,v.visible.zone,before,!v.own.state.incapacitated&&before>0&&v.own.state.inventory.freeHand);
    if(!['first','retry'].includes(choice)){stop=choice;break;}
    perform(scene,'Fighter','pull-rod',{tacticalMind:true});
    assert.equal(scene.now(),now+6);
    chain.done(now,before,hp(),seat.view().visible.portal==='closed'?'success':'failure');
  }
  const r=scene.report();
  const actionReceipts=scene.audit().filter(e=>e.type==='completion'&&e.adapterId==='pull-rod').map(e=>[e.at,e.actorId,e.actionId,e.channel]);
  const checks=r.notes.filter(e=>e.kind==='check'&&e.id==='Fighter'&&e.skill==='Athletics'&&e.at>=chain.rows[0]?.[0]+6)
    .map(c=>[c.at,c.dc,c.rolls,c.natural,c.modifier,c.floor,c.penalty,c.base,c.extra,c.total,c.spent,c.success]);
  const howls=r.notes.filter(e=>e.kind==='Miska-Howl').map(c=>[c.at,c.roll,c.total,c.amount]);
  return {actions:actionReceipts,stop,at:r.now,attempts:chain.rows,checks,howls,
    holder:r.prison.rod.holder,sealed:r.prison.sealedAt,impact:r.tower.impactAt,trace:hash(scene.audit())};
}
for(const input of JSON.parse(spec)){
 const row=what==='2E'?await gates(input):await rod(input);
 console.log(JSON.stringify({...input,...row,rankEligible:false}));
}
