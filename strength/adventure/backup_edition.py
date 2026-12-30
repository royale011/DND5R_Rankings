"""Bounded reinforcement from the original position and the original spell ledger."""

from . import attempt_follow as parent
from .aid_edition import seal
from .cove_eye_edition import install
from .harbor_trials import clone
from .live_pilot import HERE
from .validation import verify_bundle

FILES = ("backup_order.mjs",)


def bind(body):
    for file in FILES:
        body[file] = (HERE / file).read_bytes()
    install(
        body,
        "cove_eye.mjs",
        [
            (
                "      finish('visualized');",
                """      if(['observe','standard'].includes(h.reachInput.situation.backup)) sensor.status='watching';
      else finish('visualized');""",
            ),
            (
                "    visit,adapters:",
                """    watching:()=>sensor?.status==='watching' && caster.con===eye && able(actor) &&
      clock()<sensor.until && at(actor)==='cove' && !!picture,
    dismiss:()=>{ if(sensor?.status==='watching') finish('watch-ended'); },
    visit,adapters:""",
            ),
        ],
    )
    install(
        body,
        "storm_cove.mjs",
        [("      reach,pour,adapters:", "      watch:vision,reach,pour,adapters:")],
    )
    install(
        body,
        "contest_rounds.mjs",
        [
            ("      escaped: false,", "      escaped: !!u.outside,"),
            ("    eyes,", "    eyes, dark,"),
            (
                "    if (u !== boss) legendary();",
                "    if (u !== boss && !(u.pc && u.escaped && !u.wasInside)) legendary();",
            ),
            (
                "    owner = u.id;",
                "    owner = u.id; if (u.pc) u.wasInside=!u.escaped;",
            ),
        ],
    )
    install(
        body,
        "contest_day.mjs",
        [
            (
                "import {bindReturn}",
                "import {watch} from './backup_order.mjs';\nimport {bindReturn}",
            ),
            (
                "  const rally=bindRally(h,()=>party);",
                """  const roster=['wizard','cleric','warlock','rogue'].map(id=>({id}));
  const rally=bindRally(h,()=>roster);
  const watchLog=[];
  let signal=null;
  const backup=()=>situation.backup;
  const standby=()=>!plus && pilot==='warlock' && member('wizard').actor.p.cls==='Wizard';
  function observe(b,n) {
    if(!standby() || !watch(backup()) || signal!==null || !day.watch.watching())return;
    const tape=b.reveal().tape;
    for(let i=n;i<tape.length;i++){
      const [,,kind,id,,amount]=tape[i];
      if(kind!=='hit'||![pilot,scout].includes(id)||amount<=0)continue;
      const ally=b.by(id);
      if(ally.escaped || !here(id))continue;
      // The lookout is fixed at the sheltered entry. Both landing squares
      // occupy one small, open patch. It cannot see through magical darkness.
      const origin=PAD.pilot;
      const feet=rule.distance(origin,ally.point);
      const clear=feet<=5&&!b.dark(origin)&&!b.dark(ally.point);
      const shadows=b.foes.filter(f=>f.dark&&f.hp>0).map(f=>[f.id,...f.point]);
      watchLog.push({at:clock(),index:i,id,feet,clear,shadows,point:[...ally.point],observedThrough:tape.length});
      if(clear){signal=clock();break;}
    }
  }""",
            ),
            (
                "const relief=bindReturn(h,rally,{step,",
                """const relief=bindReturn(h,rally,{step,
      departing:()=>arrival[0]?.at,standby,signal:()=>signal,
      dismiss:()=>day.watch.dismiss(),""",
            ),
            ("      people:party.map", "      people:roster.map"),
            (
                "    const time = Math.max(clock(), ...party.map",
                """    if(standby())crew.second={actor:member('wizard').actor,id:'wizard',point:PAD.second,sheltered:true,outside:true};
    const time = Math.max(clock(), ...party.map""",
            ),
            (
                "        world(() => b.start(u));",
                """        const cursor=b.reveal().tape.length;
        world(() => b.start(u));""",
            ),
            (
                "        world(() => b.end(u));",
                """        world(() => b.end(u));
        observe(b,cursor);""",
            ),
            (
                "    report,rally,relief,checkpoints",
                "    report,rally,relief,observer:()=>({watchLog,signal}),checkpoints",
            ),
            (
                "    if (travellers(party.map((p) => p.id)).some((id) => at(id) !== 'cove'))",
                """    if (travellers(roster.map((p) => p.id)).some((id) => at(id) !== 'cove'))""",
            ),
        ],
    )
    install(
        body,
        "split_return.mjs",
        [
            (
                "import { dispatch, command }",
                "import { dispatch as decide } from './backup_order.mjs';\nimport { dispatch, command }",
            ),
            (
                "  function waiting() {",
                """  function waiting() {
    if(access.standby()){
      if(mission || rally.first)return false;
      return access.signal()!==null||['overdue','standard','cover'].includes(h.situation.backup);
    }""",
            ),
            (
                "  function start(s, u) {",
                """  function start(s, u) {
    if(access.standby()) {
      if(u.id!=='wizard'||mission||rally.first)return false;
      const view=s.view(u.id).observation;
      const sensed=access.signal();
      const inputs={order:h.situation.backup,now:clock(),departed:access.departing(),
        firstBack:!!rally.first,sawHarm:sensed!==null&&sensed<=clock(),
        route:!!view.visible.coveDay.survey,ready:able(u.id)&&view.own.state.prepared.includes(dd),
        slots:view.own.state.slots.slice(3).reduce((a,b)=>a+b,0)};
      const reason=decide(inputs);
      log('decision',{inputs,reason});
      if(!['signal','missed','advance'].includes(reason))return false;
      mission={id:u.id,state:'outbound',to:anchor,point:[...PAD.second],decided:clock(),reason};
      return true;
    }""",
            ),
            (
                "      if (v.to !== 'cove') {",
                """      if (v.to !== 'cove') {
        if(access.standby())access.dismiss();""",
            ),
            (
                "      if (!act(o) || !['aid', 'risk'].includes(plan) || mission.helped",
                "      if (!act(o) || (!access.standby()&&!['aid', 'risk'].includes(plan)) || mission.helped",
            ),
            (
                "      if (!act(o) || plan !== 'fetch' || !h.freeHand(current))",
                "      if (!act(o) || (!access.standby()&&plan !== 'fetch') || !h.freeHand(current))",
            ),
            (
                "      const move = command({",
                """      if (access.standby() && !inward && willing && meet(willing)) {
        const leave=opts.find(x=>x.adapterId==='split-jump'&&x.friend===willing);
        if(leave){returning=true;return leave;}
      }
      const move = command({""",
            ),
        ],
    )
    install(
        body,
        "contest_observer.mjs",
        [
            (
                "    victims,",
                """    victims,
    backup:{...game.league.observer(),order:world.situation.backup,
      sensor:journal.sensor,picture:journal.picture,
      route:game.view('wizard').observation.visible.coveDay.survey??null,
      policyAtStart:world.situation.formation,originalPlans:r.coveDay.plans,
      departure:events.filter(e=>e.type==='start'&&e.adapterId==='journey'&&e.declaration.to==='square'&&e.before[e.actorId]?.state).map(e=>[e.at,e.actorId,e.actionId]),
      briefing:actions('mayor').map(e=>[e.at,e.actorId,e.information.filter(v=>v.offset).map(v=>v.offset)]),
      activated:game.league.report().arrival[0]?.at??null,
      gone:game.league.report().combat?.initial.filter(t=>t[4]).map(t=>t[0])??[],
      readyAtEnd:game.party.actors.map(m=>[m.id,m.actor.hp,!!m.actor.dead,!!m.actor.stable,game.session.position(m.id).at,m.actor.con??null])},""",
            )
        ],
    )


def build(engines, work, uid, native):
    verify_bundle(engines / uid, uid)
    clone(engines, work, native)
    body = parent.first.parent.reach_edition.load(engines / uid)
    bind(body)
    return seal(work, body)
