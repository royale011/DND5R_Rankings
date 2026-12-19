"""Narrow, single-match seams on the authenticated 2D grid program."""

from .cove_eye_edition import install


def bind(f):
    install(
        f,
        "storm.mjs",
        [
            (
                "import {rule}",
                "import {piece,lane} from './reach_scene.mjs';\nimport {rule}",
            ),
            (
                "openStorm({subject,partner,seed=",
                "openStorm({subject,partner,situation,seed=",
            ),
            (
                "day=extension?.bind({store,",
                """day=extension?.bind({reachInput:{situation,seed,rule,lookouts,b13Cover,
      coords:new Proxy(coords,{get:(map,k)=>map[k]??cuts.lookup(k)?.point})},store,""",
            ),
            (
                "gems.filter(g=>holder(g)===id).length",
                "gems.filter(g=>holder(g)===id).reduce((sum,g)=>sum+day.reach.mass(g),0)",
            ),
            (
                "day.canLoad(id))).flatMap(target",
                "day.canLoad(id,item))).flatMap(target",
            ),
            ("const entities=[...equipment,", "const entities=[piece,...equipment,"),
            ("edges:[...links,...cuts.edges,", "edges:[...links,lane,...cuts.edges,"),
            (
                "if(!d.contacts.length)return;",
                "if(!d.contacts.length)return; if(!d.seen&&!d.uncertain)day?.reach.arrived(id,zone);",
            ),
            (
                "if(d.seen){alarm=true;hidden.delete(id);",
                """if(d.seen&&day?.reach.encounter(id,zone,d)){hidden.delete(id);return;}
    if(d.seen){alarm=true;hidden.delete(id);""",
            ),
            (
                "session.advanceTo(q.at+q.duration);notice(id,at(id));",
                "session.advanceTo(q.at+q.duration);day?.reach.after(session);notice(id,at(id));",
            ),
            (
                "if(after.at>before.at||alarm||sensingGap)break;",
                "if(after.at>before.at||alarm||sensingGap||day?.reach.lock())break;",
            ),
            (
                "const view=session.view(id),d=policy(view);",
                """const view=session.view(id),d=policy(view);
          if(day?.reach.lock()&&d)check(d.adapterId==='cast:Dimension Door'&&day.reach.escape(id),'only first retreat available');""",
            ),
        ],
    )
    install(
        f,
        "storm_cove.mjs",
        [
            (
                "const canLoad=id=>able(id)&&load(id)+1<=strength(id)*15;",
                "const canLoad=(id,item)=>able(id)&&load(id)+reach.mass(item)<=strength(id)*15;",
            ),
            (
                "const canTake=(id,item)=>canLoad(id)&&",
                "const canTake=(id,item)=>canLoad(id,item)&&",
            ),
            (
                "import {rule}",
                "import {bindReach} from './reach_scene.mjs';\nimport {rule}",
            ),
            (
                "const briefings=new Map(), agreements=new Map();",
                """const briefings=new Map(), agreements=new Map();
    const reach=bindReach(h,{...h.reachInput,briefings,agreements});""",
            ),
            (
                "(item==='B13-gem'&&at(id)==='B13-hoard')",
                "(item==='B13-gem'&&(reach.canCollect(id)||at(id)==='B13-hoard'&&reach.canTake()))",
            ),
            ("agreements.delete(id);", "if(!reach.preserve(id))agreements.delete(id);"),
            (
                "if(!doorZone(here)||!itinerary",
                "if(!reach.escape(id)||!doorZone(here)||!itinerary",
            ),
            (
                "const companions=[null,...pcIds.filter",
                "const companions=[...(reach.lock()?[]:[null]),...pcIds.filter",
            ),
            (
                "at(p)===here&&able(p)&&load(p)",
                "(at(p)===here||reach.beside(id,p))&&able(p)&&load(p)",
            ),
            (
                "at(companion)===from&&able(companion)",
                "(at(companion)===from||reach.beside(id,companion))&&able(companion)",
            ),
            (
                "effects:occupied?[]:[{...moveEffect(ids,from,to),mode:'teleport'}]",
                """effects:occupied?[]:[...ids.map(who=>({...moveEffect([who],at(who),to),mode:'teleport'})),...(to==='cove'?reach.leaveEffects(id):[])]""",
            ),
            (
                "hidden.delete(ctx.actorId); // The spell's verbal component",
                """if(!occupied&&to==='cove')reach.returned(ctx.actorId);
        hidden.delete(ctx.actorId); // The spell's verbal component""",
            ),
            (
                "pour,adapters:[shop.sale,",
                "reach,pour,adapters:[...reach.adapters,shop.sale,",
            ),
            (
                "view:id=>({purse:shop.view(id)",
                "view:id=>({reach:reach.view(id),purse:shop.view(id)",
            ),
            (
                "report:()=>structuredClone({purchase:shop.report()",
                "report:()=>structuredClone({reach:reach.report(),purchase:shop.report()",
            ),
        ],
    )
    install(
        f,
        "storm_cove_policy.mjs",
        [
            ("playCove(s,{rest=true", "playCove(s,{method='consider',rest=true"),
            ("scout,intent,caster,perform});", "scout,intent,caster,perform,method});"),
        ],
    )
    install(
        f,
        "respite_watch.mjs",
        [
            (
                "export function retrieve(s,",
                "import {finishTrip} from './reach_policy.mjs';\nexport function retrieve(s,",
            ),
            ("scout,intent,caster,perform})", "scout,intent,caster,perform,method})"),
            (
                """  if(!perform(scout,'hide','main'))return false;
  if(!path(scout,'B13-cover','B13-hoard'))return false;
  turn(scout,when('take',d=>d.item==='B13-gem'&&d.channel==='free'));
  if(!path(scout,'B13-cover','B13-entry')||!jump('cove',selected.pay[1]))return false;
  return owns(scout,'B13-gem');""",
                """  return finishTrip(s,{id,at,turn,when,path,action,owns,pending,perform,rank:selected.pay[1],method});""",
            ),
        ],
    )
    install(
        f,
        "harbor_check.mjs",
        [
            (
                "assert.ok(mounted !== null || party.includes(hold));",
                """if (mounted===null&&!party.includes(hold)) {
          assert.equal(id,'B13-gem');
          if(e.adapterId==='cast:Mage Hand')assert.deepEqual([place,hold],['B13-hoard','sapphire-hand']);
          else if(e.adapterId==='draw-sapphire')assert.deepEqual([place,hold],['B13-entry',null]);
          else {
            assert.ok(['end-sapphire-hand','cast:Dimension Door'].includes(e.adapterId));
            assert.deepEqual([place,hold],['B13-hoard',null]);
          }
        }""",
            ),
        ],
    )
    install(
        f,
        "grid_witness.mjs",
        [
            (
                "assert.equal(game.session.position(e.actorId).at, actual);",
                """if(game.session.position(e.actorId).at!==actual){
        assert.ok(actions('cast:Dimension Door').some(t=>t.at>=e.at&&t.changes.some(c=>c.id===e.actorId&&c.from===actual&&c.at==='cove')));
      }""",
            ),
        ],
    )
    install(
        f,
        "verify.mjs",
        [
            (
                "import {gridWitness}",
                "import {witness} from './reach_witness.mjs';\nimport {gridWitness}",
            ),
            (
                "assert.ok(e.payment.paid&&e.payment.claim.spell===name&&e.before[role].state.prepared.includes(name));",
                """if(name==='Mage Hand'){
      assert.equal(e.payment.claim.route,'cantrip');assert.ok(e.payment.paid&&e.payment.claim.rank===0);
      assert.deepEqual(paid[0].before[role].state.slots,paid[0].after[role].state.slots);
      return [role,name,0,e.at];
    }
    assert.ok(e.payment.paid&&e.payment.claim.spell===name&&e.before[role].state.prepared.includes(name));""",
            ),
            (
                "grid:gridWitness(",
                "reach:witness({game,world,r,actions,events,hash}),grid:gridWitness(",
            ),
        ],
    )
    install(
        f,
        "feedback_checks.mjs",
        [
            (
                "assert.ok(transfer.ids.includes(id)&&e.changes.some(c=>c.id===id&&c.from===from&&c.at===to));",
                """const member=e.effects.find(x=>x.kind==='transfer'&&x.ids.includes(id));
        assert.ok(member&&member.mode==='teleport'&&member.to===to&&
          e.changes.some(c=>c.id===id&&c.from===member.from&&c.at===to));
        if(member.from!==from){
          const relief=r.coveDay.reach.alert;
          assert.ok(i===1&&id==='rogue'&&relief?.trigger==='guide'&&relief.distance<=5&&relief.consent&&relief.departed===e.at);
        }""",
            ),
        ],
    )
