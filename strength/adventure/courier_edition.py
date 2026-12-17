"""Reuse the live mixed roster at the first sapphire. No free landing or fresh sheet."""

from . import harbour_trials as posts
from . import signal_ledger as frames
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

EXISTING = (
    "wing_flight.mjs",
    "storm.mjs",
    "cove_west_run.mjs",
    "contest_rounds.mjs",
    "bearing_alarm.mjs",
    "signal_scene.mjs",
    "signal_party.mjs",
)
PARENT = HERE / "courier_parent.json"


def export(folder):
    return frames.block(
        [encode({n: (folder / n).read_text(encoding="utf8") for n in EXISTING})]
    )


def install_flight(files):
    files["courier_optics.mjs"] = (HERE / "courier_optics.mjs").read_bytes()
    files["courier_room.mjs"] = (HERE / "courier_room.mjs").read_bytes()
    install(
        files,
        "storm.mjs",
        [
            ("'perch-agree','vigil-lift'", "'perch-agree','vigil-lift','haul-pick'"),
            (
                "  function notice(id,zone){",
                """  function notice(id,zone){
    if(situation.haul&&id==='wizard'&&zone.includes('B13-'))return;""",
            ),
            (
                "league.wingFlight.observedMove(session,id,d.adapterId);",
                "league.wingFlight.observedMove(session,id,d.adapterId);league.wingFlight.enter?.();",
            ),
        ],
    )
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "import {sequence}",
                "import {view as exposure} from './courier_optics.mjs';\nimport {sequence}",
            ),
            (
                "    if (!u.pc && distance(u, v) <= 60)",
                """    if(!u.pc&&v.inTunnel){
      if(!exposure(u,v).through)return false;
    }
    if (!u.pc && distance(u, v) <= 60)""",
            ),
            (
                "    const mod = u.save[index] - tired(u);",
                """    const cover = index===1&&u.inTunnel?exposure(boss,u).bonus:0;
    if(index===1&&u.inTunnel)record('cover',source,exposure(boss,u));
    const mod = u.save[index] - tired(u)+cover;""",
            ),
            (
                "      const ray = geometry.ray(boss, target, 60);",
                """      const source = target.inTunnel ? exposure(boss,target) : null;
      if(source && (!source.center||rule.distance(source.start,target.point)>60))continue;
      const ray = source?{start:source.start,cells:line(source.start,target.point).slice(1),origin:source.from,center:target.point.slice()}:geometry.ray(boss,target,60);""",
            ),
            ("  if(group.guide.invisible()){", "  if(group.guide?.invisible()){"),
            (
                "return this.form ? 12 :",
                "if(u.flying?.())return u.moon?13+actor.p.stat[4]:11;return this.form ? 12 :",
            ),
            (
                "return this.form ? [6, 2, 4,",
                "if(u.flying?.())return [-4,1,-1+(u.moon?actor.p.stat[4]:0),...actor.p.save.slice(3)];return this.form ? [6, 2, 4,",
            ),
            (
                "          record('concentration',",
                "          if(crew.courier?.flying?.())mod=u.save[2];record('concentration',",
            ),
        ],
    )
    install(
        files,
        "wing_flight.mjs",
        [
            (
                "import {response}",
                "import {chamber} from './courier_room.mjs';\nimport {response}",
            ),
            ("  const upper=[];", "  const upper=[];let haul;"),
            (
                "    const pt=lower(j,bird);",
                "    if(haul?.inside()&&j===2)return haul.point();\n    const pt=lower(j,bird);",
            ),
            (
                "  const seenNow =",
                """  haul=chamber(h,world,W,form,()=>{direction=1;});
  function enter(){if(join&&i===2&&direction<0&&!haul.started()&&at(W)==='B13-entry')haul.enter(join);}
  const seenNow =""",
            ),
            (
                "    for (const t of way.slice(1)) assert.ok(use('move', (v) => v.to === t));",
                "    assert.ok(use('stow',d=>d.item===W+'-crowbar'&&d.channel==='free'));assert.ok(use('haul-sample'));\n    for (const t of way.slice(1)) assert.ok(use('move', (v) => v.to === t));",
            ),
            (
                "      while(!reason&&form.active()&&++k<=5){",
                "      while(!reason&&form.active()&&++k<=9){",
            ),
            (
                "            if(i===2&&marks.cells.length===4){",
                """            if(haul.inside())return haul.choose(v,join);
            if(i===2&&marks.cells.length===4){""",
            ),
            (
                "            return course.choose(v)??v.attempts.find(x=>x.adapterId===marks.step.id)??",
                "            return course.choose(v)??",
            ),
            (
                "         assert.ok(rec.moved>0&&clock()<first.night);",
                """         assert.ok(clock()<first.night);
         if(haul.stopped())return finish(haul.stopped());
""",
            ),
            (
                "         if(!join.first)s.session.advanceTo(s.session.nextOwnTurnAt(W));\n         watch.act(i,k);",
                """         haul.opposition(s,join,i,pointAt(i,true),()=>watch.act(i,k));
         if(haul.stopped())return finish(haul.stopped());""",
            ),
            (
                "      if(a.hp&&form.active())assert.equal(marks.cells.length,picture?4:0);",
                "      if(a.hp&&form.active()&&i!==45)return finish('interrupted');",
            ),
            (
                "    if (!picture) return finish('back-without-view');",
                "    return finish('landed');",
            ),
            (
                "  if (!picture) return finish('unmeasured');",
                "  return finish('landed');",
            ),
            (
                "  return {later,relief,observedMove:course.moved,adapters: [",
                "  return {enter,haul,later,relief,observedMove:course.moved,adapters: [...haul.adapters,",
            ),
        ],
    )
    k = "cove_west_run.mjs"
    p = files[k].decode()
    p = p[: p.index("  const later=rescue")].replace(
        "  const route=first.stop",
        "  const marker=s.session.audit().length;\n  const route=first.stop",
    )
    p = p.replace(
        "  const rescue=s.league.wingFlight.relief.settle(s,escape);",
        """  s.league.wingFlight.haul.loss();
  const rescue=s.league.wingFlight.relief.settle(s,escape);
  s.league.wingFlight.haul.loss();
  const takeout=s.league.wingFlight.haul.snapshot();""",
    )
    files[k] = (p + (HERE / "courier_end.js.inc").read_text()).encode()
    return files


def apply(files):
    return install_flight(posts.apply(files, "corner"))


def manifest(before):
    (raw,) = frames.values(PARENT.read_bytes())
    require(
        set(raw) == set(EXISTING)
        and all(sha(t.encode()) == before[n] for n, t in raw.items()),
        "source drift",
    )
    return {
        **before,
        **{
            n: sha(v) for n, v in apply({k: v.encode() for k, v in raw.items()}).items()
        },
    }


def build(source, out, uid):
    parent = verify_bundle(source / uid, uid)
    app = seal(out, apply({k: (source / uid / k).read_bytes() for k in parent}))
    require(app.name == digest(manifest(parent)), "wrong courier")
    return app
