"""Build 1E retreat as an addressed child of the original Mountain Door edition."""
import argparse
import json
from pathlib import Path
import shutil
import tempfile

from . import mountain_edition as parent, mountain_return_rules as rules
from .live_pilot import HERE, ROOT, encode, sha, tree
from .native_edition import once


def patch(path, edits):
    code = path.read_bytes()
    for old, new in edits:
        code = once(code, old.encode(), new.encode())
    path.write_bytes(code)


def install(adv):
    # Opt-in seams on the child copy only. No edits to Combat, Actor, IO or Session.
    patch(adv/'mountain.mjs', [
        ("export function openMountain({seed=1,variant=", "export function openMountain({gridDoor=true,returnFixture='expedition',seed=1,variant="),
        ("!Object.keys(extra).length&&Number.isSafeInteger(seed)", "typeof gridDoor==='boolean'&&!Object.keys(extra).length&&Number.isSafeInteger(seed)"),
        ("['card','book'].includes(variant)", "['card','book','early'].includes(variant)"),
        ("const free=id=>2-", "const free=id=>npc?.holding(id)?0:2-"),
        ("const gear={", "const gear={free,weight:id=>loans.filter(q=>owner(q.id)===id).reduce((n,q)=>n+q.lb,0)+(owner('spellbook')===id?3:0),"),
        ("variant,gear,orders,lightUntil", "variant,gear,orders,gridDoor,returnFixture,lightUntil"),
        ("    if(state.started&&!allOutside&&h.party.actors.some(m=>!m.actor.dead&&m.actor.hp===0))material.push({reason:'Living incapacitated member remains: carrying/dragging route and actual body load are unbound',sourceRef:ref('Carrying Capacity')});\n", ""),
        ("if(allOutside)finishedAt??=s.now;", "finishedAt=allOutside&&state.finished?Math.max(...Object.values(state.departed)):null;"),
        ("return {at:s.now,finishedAt,runState:", "return {at:s.now,finishedAt,fixture:{variant,returnFixture,gridDoor},runState:"),
        ("executionFaults:faults,limits,", "executionFaults:faults,limits:limits.filter((_,i)=>![4,5,8].includes(i)),"),
        ("'nonambulatory party transport',", "'transport outside the declared two-hand geometry','Yarrack potion/retreat, Ulfe and wolves','rests and enemy redeployment',"),
        ("!['Light','Healing Word','Magic Missile'", "!['Light','Healing Word','Cure Wounds','Magic Missile'"),
    ])
    turns = adv/'mountain_turns.mjs'
    # Physical position and the existing movement ledger serve both movers.
    patch(turns, [
        ("import {chooseMountainAction} from './mountain_policy.mjs';", "import {chooseMountainReturn as chooseMountainAction} from './mountain_return_policy.mjs';\nimport {bindReturn} from './mountain_return.mjs';"),
        ("project:1E-front-door-west-hall-v1',TEST=['tests/adventure_mountain.mjs']", "project:1E-front-door-return-v2',TEST=['tests/adventure_mountain_return.mjs']"),
        ("gear,orders,lightUntil,clock", "gear,orders,gridDoor,returnFixture,lightUntil,clock"),
        ("  const pcPoint=i=>point(pc[i],lanes[i])", "  const lane=lanes.slice(),floorPoint=i=>point(pc[i],lane[i]);\n  const pcPoint=i=>floorPoint(rescue.carrier(i)??i)"),
        ("portal(r.point,point(x,lanes[i])", "portal(r.point,point(x,lane[i])"),
        ("distance(point(x,lanes[i]),r.point)", "distance(point(x,lane[i]),r.point)"),
        ("const p=point(nx,lanes[i]),length=distance(point(dest,lanes[i]),p);", "const p=point(nx,lane[i]),length=distance(point(dest,lane[i]),p);"),
        ("pcOverlaps(j,point(dest,lanes[i])", "rescue.carrier(j)!==i&&pcOverlaps(j,point(dest,lane[i])"),
        ("p=point(nx,lanes[i]),length=distance(point(x,lanes[i]),p);", "p=point(nx,lane[i]),length=distance(point(x,lane[i]),p);"),
        ("point(x,lanes[i]),newPoint=point(nx,lanes[i])", "point(x,lane[i]),newPoint=point(nx,lane[i])"),
        ("p=point(nx,lanes[i]),d=distance(point(x,lanes[i]),p);", "p=point(nx,lane[i]),d=distance(point(x,lane[i]),p);"),
        ("const loads=projected.filter", "const movers=[id,...rescue.followers(id)];\n    const loads=projected.filter"),
        ("return root.id===id;", "return movers.includes(root.id);"),
        ("ids:[id],capacity:1,loads", "ids:movers,capacity:movers.length,loads"),
        ("pc[i]=dest;\n  }\n  function movePC", "pc[i]=dest;rescue.sync(i);\n  }\n  function movePC"),
        ("const from=pc[i],sign=Math.sign(to-from);", "const from=pc[i],sign=Math.sign(to-from),rate=rescue.moveRate(i),passengers=rescue.passengers(i);"),
        ("const cost=length;", "const cost=length*rate;"),
        ("spent+=length;feet+=length;x=nx;", "spent+=length*rate;feet+=length;x=nx;"),
        ("if(from<90&&dest>=90){crossed.set(ids[i],frame.now);entryClock??=frame.now;record({action:'passed-door',id:ids[i],widthFeet:8,sourceRef:ref('door')});}\n    if(dest===100&&!reached.has(ids[i])){reached.set(ids[i],frame.now);rememberArrival(i,i,frame.now,'own-experience');record({action:'reached-west-hall',id:ids[i]});}", """for(const j of [i,...passengers]){
      if(from<90&&pc[j]>=90){crossed.set(ids[j],frame.now);entryClock??=frame.now;record({action:'passed-door',id:ids[j],widthFeet:8,sourceRef:ref('door')});}
      if(pc[j]===100&&!reached.has(ids[j])){reached.set(ids[j],frame.now);
        if(aware(j))rememberArrival(j,j,frame.now,'own-experience');record({action:'reached-west-hall',id:ids[j]});}
    }"""),
        ("if(reached.has(ids[i])&&dest<=20&&!departed.has(ids[i])){departed.set(ids[i],frame.now);record({action:'withdrew',id:ids[i]});}", "rescue.returned(i,from,dest);"),
        ("feet+=d;spent+=d;x=nx;", "feet+=d;spent+=d*rate;x=nx;"),
        ("point:pcPoint(i),feet,cost:spent,budget", "point:pcPoint(i),passengers:passengers.map(j=>ids[j]),feet,cost:spent,budget"),
        ("return Math.abs(dest-from);", "if(dest<=20)rescue.drop(i);\n    return Math.abs(dest-from);"),
    ])
    # Support and healing use native owner-turn channels and the inherited life path.
    patch(turns, [
        ("""function actorMain(i,name,sourceRef,apply){
    need(frame.boundary.kind==='turn'&&frame.boundary.index===i&&!frame.main,'duplicate/foreign mountain main');frame.main=true;
    const detail=apply()??{};frame.events.push({adapterId:'mountain-source',actorId:ids[i]??rows[i-16]?.id,
      payment:{paid:true,claim:name,path:sourceRef,timing:'native-own-turn',cost:{main:1}},effects:[],detail:{action:name,sourceRef,...detail}});
    history.push({at:frame.now,action:name,actorId:ids[i]??rows[i-16]?.id,...structuredClone(detail)});
  }""", """function spendMain(i,name,sourceRef){
    need(frame.boundary.kind==='turn'&&frame.boundary.index===i&&!frame.main,'duplicate/foreign mountain main');frame.main=true;
    if(name)recordMain(i,name,sourceRef,{});
  }
  function recordMain(i,name,sourceRef,fields){
    const actorId=ids[i]??rows[i-16]?.id;
    const detail={...fields,action:name,actorId,sourceRef,main:1};
    frame.events.push({adapterId:'mountain-source',actorId,effects:[],detail,
      payment:{paid:true,claim:name,path:sourceRef,timing:'native-own-turn',cost:{main:1}}});
    history.push({at:frame.now,...structuredClone(detail)});
  }
  function actorMain(i,name,sourceRef,apply){
    spendMain(i);
    recordMain(i,name,sourceRef,apply()??{});
  }"""),
        ("recoveries.delete(ids[i]);}\n    }\n    record({action:'injury'", "recoveries.delete(ids[i]);rescue.drop(i,true);}\n    }\n    record({action:'injury'"),
        ("function heal(i,points){", "function heal(i,points,spell='Healing Word'){"),
        ("dodgeAfter:!!day.party[i].mountainDodging,sourceRef:ref('Healing Word')});", "dodgeAfter:!!day.party[i].mountainDodging,sourceRef:ref(spell),spell});rescue.checkLoads();"),
        ("down:!day.party[j].dead&&day.party[j].hp===0,dead:", "...rescue.observeAlly(i,j),down:!day.party[j].dead&&!able(day.party[j]),dead:"),
        ("own:{able:able(a)", "rescue:rescue.observeOwn(i),own:{able:able(a)"),
        ("bonus:a.bonus,speed:a.p.speed", "bonus:a.bonus,speed:rescue.speed(i)"),
        ("function pcTurn(_,i){", "function pcTurn(_,i){\n    rescue.checkLoads();"),
        ("let budget=a.p.speed;\n    if(a.prone&&a.p.speed>0){budget-=Math.floor(a.p.speed/2);a.prone=false;record({action:'stand',id:ids[i],spent:Math.floor(a.p.speed/2),sourceRef:ref('Prone')});}", "let budget=rescue.speed(i);const stand=a.prone?budget/2:0;\n    if(stand>0){budget-=stand;a.prone=false;record({action:'stand',id:ids[i],spent:stand,sourceRef:ref('Prone')});}"),
        ("if(j>=0&&!day.party[j].dead", "if(j>=0&&day.party[j].hp===0&&!day.party[j].dead"),
        ("a.bonus=false;budget+=a.p.speed", "a.bonus=false;budget+=rescue.speed(i)"),
        ("if(choice.main==='Dash')actorMain(i,'Dash',ref('Dash'),()=>{budget+=a.p.speed;return {movement:a.p.speed};});", "const support=rescue.support(i,choice);\n    if(support)budget=Math.max(0,Math.min(budget,rescue.speed(i)-stand));\n    else if(choice.main==='Dash')actorMain(i,'Dash',ref('Dash'),()=>{const speed=rescue.speed(i);budget+=speed;return {movement:speed};});"),
        ("const adapter={id:'mountain-source'", "const rescue=bindReturn({ids,pc,lane,day,gear,returnFixture,binding,ref,need,able,health,\n    point,pcPoint,pcHeight,pcOverlaps,portal,zone,distance,door,rows,reached,departed,record,spendMain,\n    medicine:i=>roster[i].io.snapshot().state.mod.Medicine,\n    cast,heal,attackPC,npcMain,missing,now:()=>frame.now});\n  const adapter={id:'mountain-source'"),
        ("if(departed.size===4&&ids.every((id,i)=>zone(pc[i])==='outside'&&!day.party[i].dead))", "if(departed.size===4&&ids.every((id,i)=>zone(pc[i])==='outside'&&!day.party[i].dead&&(day.party[i].hp>0||day.party[i].stable)))"),
        ("return Object.freeze({actors:rows.map", "return Object.freeze({holding:id=>rescue.hasLoad(ids.indexOf(id)),actors:rows.map"),
        ("projected=structuredClone(positions);observeArrivals(at);", "projected=structuredClone(positions);rescue.checkLoads();observeArrivals(at);"),
    ])
    # Only the 5-foot vs 5-foot case has an unambiguous single target square.
    # Keep the parent's solid-wall and body-height proofs. Only after at least
    # one line can reach the target do we adjudicate partially clipped shots.
    patch(turns, [
        ("toWidth=5,open=true){", "toWidth=5,open=true,gridDoor=false){"),
        ("return {visibility:clear?", """let grid=null;
  if(gridDoor&&open&&!clear&&possible&&fromWidth===5&&toWidth===5){
    const far=corners(to,toWidth,toHeight,true);
    const blockedByOrigin=corners(from,fromWidth,fromHeight,true).map(a=>far.filter(b=>!ray(a,b)).length);
    const blocked=Math.min(...blockedByOrigin);
    grid={blockedByOrigin,blocked,bonus:blocked>=3?5:blocked?2:0,sourceRef:ref('Cover on squares')};
  }
  return {grid,visibility:clear?"""),
        ("fromWidth,toWidth,door.open);", "fromWidth,toWidth,door.open,gridDoor);"),
        ("if(doorway.visibility!=='clear'){if(doorway.visibility==='partial')", "if(!doorway.grid&&doorway.visibility!=='clear'){if(doorway.visibility==='partial')"),
        ("const edge=Number(!!advantage)-Number(!!disadvantage),cover=bodyCover(r.point,pcPoint(i),[r.id,ids[i]],npcHeight(r),pcHeight(i)),q=",
         """const edge=Number(!!advantage)-Number(!!disadvantage),bodies=bodyCover(r.point,pcPoint(i),[r.id,ids[i]],npcHeight(r),pcHeight(i));
    const cover=doorway.grid?{...bodies,grid:doorway.grid,bonus:Math.max(bodies.bonus,doorway.grid.bonus)}:bodies,q="""),
        ("if(doorway.visibility==='partial'&&!['Magic Missile','Sacred Flame']", "if(!doorway.grid&&doorway.visibility==='partial'&&!['Magic Missile','Sacred Flame']"),
        ("r.zone==='east'?2:0,bodies.bonus);","r.zone==='east'?2:0,bodies.bonus,doorway.grid?.bonus??0);"),
        ("rank,cover,bodyCover:bodies,...q", "rank,cover,grid:doorway.grid,bodyCover:bodies,...q"),
    ])
    # The clock, march and attack are still handled on each actual NPC turn.
    patch(turns, [
        ("r.role==='reserve14'&&variant==='card'&&entryClock!==null?entryClock+24", "r.role==='reserve14'&&variant!=='book'?(entryClock??Infinity)+(variant==='early'?12:24)"),
        ("notBefore:release,condition:variant", "notBefore:Number.isFinite(release)?release:null,condition:variant"),
        ("(variant==='card'?60:120)", "(variant==='early'?30:variant==='card'?60:120)"),
        ("      if(pc.some((x,i)=>!day.party[i].dead&&x>20&&distance(r.point,pcPoint(i))<=120&&portal(r.point,pcPoint(i),npcHeight(r),pcHeight(i),npcWidth(r),5).visibility!=='none'))missing('Arrived area-5 reinforcement may make a ranged counterattack; its room/door/action continuation is unbound even if the bridge is cut');\n", ""),
        ("if(r.zone!=='cave5')reserveTurn(r);return true;", "if(r.zone!=='cave5')reserveTurn(r);else rescue.reserveAttack(r);return true;"),
        ("if(['reserve14','reserve11','ulfe'].includes(r.role)||r.zone==='cave5')return false;\n    if(r.zone==='secret-route'", "if(['reserve14','reserve11','ulfe'].includes(r.role)?!rescue.exposedReserve(r):r.zone==='cave5')return false;\n    if(r.zone==='secret-route'"),
        ("q=roll(day.r,bow?3:5,a.p.ac+cover.bonus,edge);", "strength=r.e.m.name==='Orog'?4:3,q=roll(day.r,bow?3:strength+2,a.p.ac+cover.bonus,edge);"),
        ("+(bow?1:3)", "+(bow?1:strength)"),
        ("bow?'archers':'Orc')", "bow?'archers':r.e.m.name)"),
    ])
    # Guards retain their post. They do not conjure replacement stock or
    # lose later reactions merely because a ranged attack was unaffordable.
    patch(turns, [
        ("  function npcTurn(_,e,round){", """  function guardAction(r,i,name,key){
    const range=distance(r.point,pcPoint(i)),ammo=r.archer?'arrows':'javelins';
    if(range<=5+1e-8||r.ammo[ammo]>0){
      npcMain(r,name,key,()=>{attackPC(r,i);return {target:ids[i],point:[...r.point]};});
      return;
    }
    npcMain(r,'Dodge','Dodge',()=>{
      r.dodging=r.e.hp>0&&r.e.m.speed>(r.slowedBy===null?0:10);
      return {reason:'projectile-stock-empty',ammo,remaining:r.ammo[ammo],benefits:r.dodging};
    });
  }
  function npcTurn(_,e,round){"""),
        ("r.lastTurn=round;r.react=true;", "r.lastTurn=round;r.react=true;r.dodging=false;"),
        ("npcMain(r,'attack','Orc',()=>{attackPC(r,target.i);});",
         "guardAction(r,target.i,'attack','Orc');"),
        ("npcMain(r,'blocked messenger attack','Orc',()=>attackPC(r,adjacent))",
         "guardAction(r,adjacent,'blocked messenger attack','Orc')"),
        ("npcMain(r,'contest doorway','archers',()=>{attackPC(r,blocking);return {blockedBy:ids[blocking],point:[...r.point],opening:[90,-4,4]};})",
         "guardAction(r,blocking,'contest doorway','archers')"),
        ("attackPC,npcMain,missing,now:()=>frame.now", "guardAction,missing,now:()=>frame.now"),
        ("const edge=a.prone||name!=='Rapier'", """const dodging=r.dodging===true&&r.e.hp>0&&r.e.m.speed>(r.slowedBy===null?0:10);
      const edge=dodging&&npcSees(r,i)||a.prone||name!=='Rapier'"""),
        ("if(name==='Sacred Flame')Object.assign(q,{hit:q.faces[0]+",
         """if(name==='Sacred Flame'&&dodging)q.faces.push(day.r.die(20));
      if(name==='Sacred Flame')Object.assign(q,{hit:Math.max(...q.faces)+"""),
    ])
    for name in ('mountain_return.mjs', 'mountain_return_policy.mjs'):
        shutil.copyfile(HERE/name, adv/name)


def build(work):
    work = Path(work).resolve()
    if work == ROOT or work.is_relative_to(ROOT):
        raise ValueError('use a workspace outside the source tree')
    base = parent.build(work)
    frozen = tree(base)
    manifest = (base/'manifest.json').read_bytes()
    if sha(manifest) != base.name or json.loads(manifest) != {k: v for k, v in frozen.items() if k != 'manifest.json'}:
        raise ValueError('invalid Mountain Door parent address')
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        child = Path(tmp)/'edition'
        shutil.copytree(base, child)
        (child/'manifest.json').unlink()
        adv = child/'adventure'
        bind = adv/'mountain-binding.json'
        data = rules.bind(json.loads(bind.read_bytes()))
        data['returnEdition'] = dict(parent=base.name, importer=sha(Path(__file__).read_bytes()))
        bind.write_bytes(encode(data))
        install(adv)
        manifest = encode(tree(child))
        out = work/sha(manifest)
        (child/'manifest.json').write_bytes(manifest)
        if tree(base) != frozen:
            raise RuntimeError('changed Mountain Door parent')
        if not out.exists():
            child.rename(out)
        elif tree(out) != tree(child):
            raise RuntimeError('changed addressed Mountain Door return edition')
    return out


if __name__ == '__main__':
    cli = argparse.ArgumentParser()
    cli.add_argument('--work', required=True)
    print(build(cli.parse_args().work))
