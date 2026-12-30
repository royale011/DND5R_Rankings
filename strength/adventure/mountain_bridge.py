"""Reviewed Area 3 additions; patch only the addressed return edition copy."""
import shutil

from .live_pilot import HERE, sha

# Byte pins for the generated parent engine and the two return-scene files
# immediately before these seams. A changed engine needs a fresh review.
ENGINE = {
    'adventure/mountain.mjs': '51d58a2f7f2f0979c59062112411a5c1c206a68e4d09d1666d1b02f782018af9',
    'adventure/mountain_turns.mjs': 'f246479dd73303e1a8fe55aa16459f6aaa7029e261eb971f4eaf7d3395297340',
    'adventure/battle_clock.mjs': 'b831bc9373a1c3a7333b35314fd17b6f3078c0c262660ca8e9e5e32ae7d5311c',
    'adventure/native-battle.mjs': '7bd15191a04c453811575ee57ff0b9dbb2447ab94cf423916b37ecab5819bd62',
    'adventure/session.mjs': '918767ecb36c29ac643df51b16747f8cbd005aca7e57d2ae6065a85ff6535c4d',
    'runtime/standard/tier-adventure-days/trial/combat.mjs': '6637cfdbc06fbbd1ec75bf61a98b8fb0adab0c0194e67743dd90bcba99b40ac4',
}


def install(adv, patch):
    for path, expected in ENGINE.items():
        if sha((adv.parent / path).read_bytes()) != expected:
            raise ValueError(f'unreviewed Mountain Door bridge engine: {path}')
    shutil.copyfile(HERE/'mountain_bridge.mjs', adv/'mountain_bridge.mjs')
    patch(adv/'mountain.mjs', [
        ("'bridge crossing and falling recovery'", "'PC bridge crossing/tethers and ally rescue','downstream survival after a nonfatal bridge fall'"),
    ])
    patch(adv/'mountain_turns.mjs', [
        ("import {bindReturn} from './mountain_return.mjs';", "import {bindReturn} from './mountain_return.mjs';\nimport {bindBridge} from './mountain_bridge.mjs';"),
        ("TEST=['tests/adventure_mountain_return.mjs']", "TEST=['tests/adventure_mountain_return.mjs','tests/adventure_mountain_bridge.mjs']"),
        ("function missing(reason){gaps.set(reason,{reason,sourceRef:REF});}",
         "function missing(reason,sourceRef=REF){gaps.set(reason,{reason,sourceRef});}"),
        ("r.e.hp<=0?1:r.role==='ulfe'?10:6", "r.e.hp<=0||r.prone?1:bridge.state(r)==='hanging'?5:r.role==='ulfe'?10:6"),
        ("function damage(r,amount){", "function damage(r,amount,cause,sourceRef){"),
        ("after:r.e.hp,amount});", "after:r.e.hp,amount,...(cause&&{cause,sourceRef})});"),
        ("if(r.e.hp<=0||!aware(i)||pc[i]<=20||r.zone==='river')", "if(r.e.hp<=0||!aware(i)||pc[i]<=20||bridge.state(r))"),
        ("&&r.react&&!r.zone.startsWith('archers')", "&&r.react&&!bridge.state(r)&&!r.zone.startsWith('archers')"),
        ("const before=r.x,s=Math.sign(to-before);let dest=before,d=0;", """const before=r.x,s=Math.sign(to-before);let dest=before,d=0,crossing=null;
    const terrain=(a,b)=>bridge.deckStep(a,b)?crossing?.cost??1:1;"""),
        ("      const paid=cost*(incapacitatedEnemy?2:1);if(d+paid>budget+1e-8)break;", """      const base=cost*(incapacitatedEnemy?2:1);
      if(d+base>budget+1e-8)break;
      if(bridge.deckStep(dest,nx)){
        if(bridge.closed()){
          record({action:'bridge-route-blocked',id:r.id,from:before,to,bank:dest,attempted:nx,sourceRef:ref('rift')});
          break;
        }
        crossing??=bridge.crossing(r);
        if(crossing.blocked)break;
      }
      const paid=base*terrain(dest,nx);if(d+paid>budget+1e-8)break;"""),
        ("    while(dest!==before&&rows.some", "    if(bridge.state(r)==='river')return 0;\n    while(dest!==before&&rows.some"),
        ("feet+=n;d+=n*(pc.some", "feet+=n;d+=n*terrain(x,nx)*(pc.some"),
        ("    for(const mark of marks)if(s>0?mark>at&&mark<=dest:mark<at&&mark>=dest){",
         """    // 110 belongs to the west bank; the other marks belong to the east side.
    // A stop on a bank is not a crossing, but a move starting there can be.
    const crossedMark=mark=>{
      const low=Math.min(before,dest),high=Math.max(before,dest);
      return mark===110?low<=mark&&mark<high:low<mark&&mark<=high;
    };
    for(const mark of marks.filter(crossedMark)){"""),
        ("    if(e.hp<=0)return true;", "    if(e.hp<=0){r.react=false;return true;}"),
        ("    if(['reserve14','reserve11','ulfe'].includes(r.role)){", "    if(bridge.onTurn(r,speed))return true;\n    if(['reserve14','reserve11','ulfe'].includes(r.role)){"),
        ("        if(distance(r.point,anchor)<=5)npcMain(r,'cut-support-rope','rift',()=>{equipNPC(r,'Greataxe');const q=roll(day.r,5,11),raw=q.hit?day.r.sum(q.critical?2:1,12)+3:0,before=ropes[index];\n          ropes[index]=Math.max(0,before-raw);if(before>0&&ropes[index]===0&&rows.some(n=>n.e.hp>0&&n.zone==='bridge'))missing('A living NPC occupies the damaged bridge: fall/clinging/rescue lifetime is unbound; this run is not certifiable');return {actorId:r.id,rope:index,anchor,reach:distance(r.point,anchor),before,after:ropes[index],...q,raw,sourceRef:ref('rift')};});",
         """        if(!gaps.size&&r.e.hp>0&&r.zone!=='river'&&distance(r.point,anchor)<=5){
          const before=ropes[index];
          npcMain(r,'cut-support-rope','rift',()=>{
            equipNPC(r,'Greataxe');
            const q=roll(day.r,5,11),raw=q.hit?day.r.sum(q.critical?2:1,12)+3:0;
            ropes[index]=Math.max(0,before-raw);
            return {actorId:r.id,rope:index,anchor,reach:distance(r.point,anchor),before,after:ropes[index],...q,raw,sourceRef:ref('rift')};
          });
          bridge.cut(r,index,before);
        }"""),
        ("if(r.step===4){relayAlarm(r);", "if(r.e.hp>0&&r.zone==='cave5'&&r.step===4){relayAlarm(r);"),
        ("    actorMain(i,name,ref(name),()=>{\n      const bodies=", "    let attackHit=false;\n    actorMain(i,name,ref(name),()=>{\n      const bodies="),
        ("if(q.hit){damage(r,raw);if(name==='Ray of Frost')", "attackHit=q.hit&&name!=='Sacred Flame';\n       if(q.hit){damage(r,raw);if(name==='Ray of Frost')"),
        ("    if(r.role==='sentry'&&r.e.hp>0)r.attacked=true;", "    bridge.attacked(r,{hit:attackHit});\n    if(r.role==='sentry'&&r.e.hp>0)r.attacked=true;"),
        ("  const adapter={id:'mountain-source'", """  const bridge=bindBridge({rows,ropes,ref,record,missing,damage,npcMain,die:sides=>day.r.die(sides),
    round:()=>frame.boundary.round,
    place(r,to,p,detail,mode='movement'){
      const from=r.zone;
      r.x=p[0];r.point=p;r.zone=to;
      record({...detail,mode},from===to?[]:[transfer(r.id,from,to)]);
    },
    overlaps:(r,p)=>pc.some((_,i)=>pcOverlaps(i,p,npcHeight(r),npcWidth(r)))||
      rows.some(o=>o!==r&&o.e.hp>0&&npcOverlaps(o,p,npcHeight(r),npcWidth(r))),
  });
  const adapter={id:'mountain-source'"""),
        ("point:[...r.point],progress:r.progress,heldWeapon:r.weapon,ammunition:{...r.ammo},reactionAvailable:r.react,",
         "point:[...r.point],progress:r.progress,heldWeapon:r.weapon,ammunition:{...r.ammo},bridgeState:bridge.state(r),prone:!!r.prone,reactionAvailable:r.react&&r.e.hp>0,"),
        ("point:[...r.point],hp:r.e.hp,progress:r.progress,heldWeapon:r.weapon,", "point:[...r.point],hp:r.e.hp,bridgeState:bridge.state(r),prone:!!r.prone,progress:r.progress,heldWeapon:r.weapon,"),
    ])
