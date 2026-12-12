"""Bind the optional rider rules at the 2A edition's existing execution points."""
from .native_edition import once

BOOK = 'book/book-xphb.json'
MOUNT = '/bookData/0/data/1/entries/16/entries/8/entries/'
RIDER_RECORDS = {
    'SKT riders': ('adventure/adventure-skt.json', '/adventureData/0/data/2/entries/5/entries/5/entries/3/entries/3',
                   '606800f0beda48913b1618d246a7e274707fe2ed840a20216b03a3bfb3b72cf5'),
    'rider dismount': (BOOK, MOUNT+'2', 'a4f33133fd196cab50758e21372fcda69df5c6fd46e701890c3968790d2e8acb'),
    'mount control': (BOOK, MOUNT+'3', '56bfc8710874b022c4ea32443fa1434bef77276fb293b3ee4bc240c339e182bf'),
    'rider falls': (BOOK, MOUNT+'4', '9562eb388b624e8f459da46f90105aefefec9691966346f69fe6b4c4ba846ce3'),
}


def entry(b):
    b = once(b, b"seed=1,source='verified',...extra", b"seed=1,source='verified',riderRules='baseline',...extra")
    b = once(b, b'need(!Object.keys(extra).length', b"need(['baseline','continue'].includes(riderRules)&&!Object.keys(extra).length")
    b = once(b, b'giants:{edition,gear,', b"giants:{edition,gear,rideOn:riderRules==='continue',")
    b = once(b, b'\n function result(){', b'''\n const riderLimits=riderRules==='baseline'?limits:limits.map((line,i)=>i===2?
  '2A rider continuation: half-speed dismount or actual mount loss changes the original bodies. A released living mount keeps its initiative and can first act separately next round. See giants_riders.md.':i===6?
  'Printed NPC ammunition and authored javelin stock remain finite. Dismount does not give the rider extra movement, a replacement mount or fragment capacity.':line);
 function result(){''')
    b = once(b, b'executionFaults:faults,limits,', b'executionFaults:faults,riderRules,limits:riderLimits,')
    return once(b, b"'independent mounts and loss of rider control',", b"riderRules==='baseline'?'independent mounts and loss of rider control':'forced movement, other knockdowns, remounting and other mount-control branches',")


def turns(b):
    b = once(b, b'import {readFileSync}', b"import {bindRiders,combatRange} from './giants_riders.mjs';\nimport {readFileSync}")
    b = once(b, b'overlap,range,routeDistance', b'overlap,range as gridRange,routeDistance')
    b = once(b, b'const near=(a,b,n=5)=>range(a,b)<=n+1e-8;\n', b'')
    b = once(b, b'sourceStatus,orders,clock}){', b'''sourceStatus,orders,clock,rideOn}){
 const range=rideOn?combatRange:gridRange,near=(a,b,n=5)=>range(a,b)<=n+1e-8;''')
    b = once(b, b'\n function save(r,index', b'''\n const riders=bindRiders({byId,blockAt,visible,structureSight,relocate,provoke,save,note,missing,ref});
 function save(r,index''')
    b = once(b, b"if((target.mount||target.rider)&&a.hp===0)missing('Mounted rider/mount loss needs the reviewed fall, dismount and independent-lifetime continuation');", b'''if((target.mount||target.rider)&&a.hp===0){
   if(!rideOn)missing('Mounted rider/mount loss needs the reviewed fall, dismount and independent-lifetime continuation');
   else if(before.hp>0)riders.loss(target);
  }''')
    b = once(b, b'\n function move(r,to', b'''\n function provoke(r,future){
  for(const enemy of bodies().filter(b=>hostile(r,b)&&able(b.actor)&&!b.departed&&b.react!==false)){
   if(!near(r,enemy,hostileReach(enemy))||near(future,enemy,hostileReach(enemy))||!visible(enemy,r))continue;
   if(enemy.pc!==undefined||['civilian','uncommitted-mount'].includes(enemy.job))continue; // Existing reaction policy.
   if(enemy.job==='loose-mount'&&['civilian','uncommitted-mount'].includes(r.job))continue;
   enemy.react=false;strike(enemy,r,{opportunity:true});
   if(!able(r.actor)||gaps.size)return false;
  }
  return true;
 }
 function move(r,to''')
    b = once(b, b'''   if(!disengage)for(const enemy of bodies().filter(b=>hostile(r,b)&&able(b.actor)&&!b.departed&&b.react!==false)){
    if(near(r,enemy,hostileReach(enemy))&&!near(future,enemy,hostileReach(enemy))&&visible(enemy,r)){
     if(enemy.pc!==undefined||['civilian','uncommitted-mount'].includes(enemy.job))continue; // Declared evacuation reaction policy; Uncanny Dodge is separate.
     enemy.react=false;strike(enemy,r,{opportunity:true});if(!able(r.actor)||gaps.size)break;
    }
   }''', b'''   // Moving the mount uses its speed, not the carried rider's.
   if(!disengage&&!provoke(r,future))break;''')
    b = once(b, b'''   relocate(r,q.p);for(const pc of pcs)if(isEnemy(r)&&visible(pc,{...r,xy:previous})&&visible(pc,r))knowledge.get(pc.id).motion.set(r.id,{at:frame.now,from:previous,to:[...r.xy]});actualPath.push([...q.p]);stepCosts.push(cost);walked+=5;spent+=cost;''', b'''   const carried=rideOn&&r.rider?byId.get(r.rider):null,carriedFrom=carried&&[...carried.xy];
   relocate(r,q.p);
   observeMotion(r,previous);if(carried)observeMotion(carried,carriedFrom);
   actualPath.push([...q.p]);stepCosts.push(cost);walked+=5;spent+=cost;''')
    b = once(b, b'\n function markOrigin(r,from,to){', b'''\n function observeMotion(r,from){
  for(const pc of pcs)if(isEnemy(r)&&visible(pc,{...r,xy:from})&&visible(pc,r))knowledge.get(pc.id).motion.set(r.id,{at:frame.now,from,to:[...r.xy]});
 }
 function markOrigin(r,from,to){''')
    b = once(b, b'&&r.id!==from.mount&&r.id!==to.mount&&r.id!==from.rider&&r.id!==to.rider&&rayThroughBox',
             b'&&(rideOn||r.id!==from.mount&&r.id!==to.mount&&r.id!==from.rider&&r.id!==to.rider)&&rayThroughBox')
    b = once(b, b'\n function npcAttack(r,target){', b'''\n function canStrike(r,target,w){
  return w&&range(r,target)<=(w.long??w.reach)&&structureSight(r,target)==='clear';
 }
 function npcAttack(r,target){''')
    b = once(b, b'const selected=melee?w.melee:w.ranged;if(!selected)return false;',
             b"const selected=melee?w.melee:w.ranged;if(!selected||rideOn&&r.job==='rider'&&!canStrike(r,target,selected))return false;")
    b = once(b, b"\n  if(r.job==='controlled-mount')return true;", b'''\n  if(r.job==='controlled-mount')return true;
  if(r.job==='loose-mount'){
   const threat=bodies().find(t=>hostile(r,t)&&t.job!=='civilian'&&t.job!=='uncommitted-mount'&&
     !t.actor.dead&&t.actor.hp>0&&visible(r,t)&&canStrike(r,t,attacks[r.kind].melee));
   if(threat&&npcAttack(r,threat))return true;
   npcMain(r,'Dash','Dash',()=>({extraMovement:speed,tactic:'loose mount withdraws'}));
   move(r,exit,r.moveBudget+speed);return true;
  }''')
    b = once(b, b"\n  if(r.mount){mountedMove(r,target,false);if(!frame.paid&&able(r.actor)&&!npcAttack(r,target))npcMain(r,'Dodge','Dodge',()=>{r.dodging=true;return {tactic:'mounted rider holds position when its declared ranged ammunition is unavailable; alternate dismount remains a candidate'};});return true;}", b'''\n  if(r.mount){
   mountedMove(r,target,false);
   if(!rideOn){if(!frame.paid&&able(r.actor)&&!npcAttack(r,target))npcMain(r,'Dodge','Dodge',()=>{r.dodging=true;return {tactic:'mounted rider holds position when its declared ranged ammunition is unavailable; alternate dismount remains a candidate'};});return true;}
   if(frame.paid||gaps.size||!able(r.actor)||r.departed)return true;
   if(npcAttack(r,target))return true;
   const known=new Set(bodies().filter(b=>visible(r,b)).map(b=>b.id));
   const remaining=riders.dismount(r,target,r.moveBudget,speed,known);
   if(remaining===null){if(able(r.actor)&&!gaps.size)npcMain(r,'Dodge','Dodge',()=>{r.dodging=true;return {tactic:'no available attack or known useful landing'};});return true;}
   r.moveBudget=remaining;
  }''')
    b = once(b, b"const action=leaving?'Dash':'Disengage';mount.react=true;", b"const action=leaving?'Dash':'Disengage';mount.react=true;if(rideOn)frame.actingMount=mount;")
    b = once(b, b'\n  const foes=rows.filter', b'''\n  const seenLink=id=>id&&visible(pc,byId.get(id))?id:null;
  const foes=rows.filter''')
    b = once(b, b'\n   holdingFragment:r.held.includes', b'''\n   ...(rideOn?{mountedOn:seenLink(r.mount),rider:seenLink(r.rider),elevation:r.z}:{}),
   holdingFragment:r.held.includes''')
    b = once(b, b'{burnEnd(r);if(r.mount)burnEnd(byId.get(r.mount));}', b'''{
     const mount=rideOn?(frame.actingMount??byId.get(r.mount)):null;
     burnEnd(r);if(rideOn?mount:r.mount)burnEnd(rideOn?mount:byId.get(r.mount));
    }''')
    return b


def initiative(b):
    # The order is built anew at each native round boundary. A release only
    # removes the control link; the pre-existing initiative and actor slot stay.
    return once(b, b'const e=foes[i];if(o.sceneInitiative&&e.controlledBy!==undefined)',
                b'const e=foes[i];if(o.sceneInitiative&&e.sceneRiderReleased&&(e.hp<=0||e.sceneDeparted))continue;if(o.sceneInitiative&&e.controlledBy!==undefined)')
