"""Reproducible child of the verified 1E continuation, without touching its measurements."""

import tempfile
from pathlib import Path

from . import expedition_supply as supply
from . import stone_tooth_edition as parent
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, ROOT, sha, write
from .validation import encode, verify_bundle

BASE = "af63bdad2bc992b44f6db9ef48d4f949c2233bac815952d5fa9ac8b404269fad"
FILES = (
    "expedition_pack.mjs",
    "expedition_policy.mjs",
    "expedition_alarm.mjs",
    "expedition_interception.mjs",
)


def between(files, name, start, end, new):
    text = files[name].decode()
    require(
        text.count(start) == text.count(end) == 1
        and text.index(start) < text.index(end),
        "parent route changed",
    )
    install(files, name, [(text[text.index(start) : text.index(end)], new)])


def extend(files):
    catalog = supply.catalog()
    files["adventure/trail_rules.json"] = encode(
        {
            **parent.sources(),
            **{
                k: {"ref": "5etools-src/data/" + n + "#" + p, "sha256": h}
                for k, (n, p, h) in catalog["sources"].items()
            },
        }
    )
    files["adventure/expedition_stock.json"] = encode(
        {"catalog": catalog, "policies": supply.study(catalog)["plans"]}
    )
    for name in FILES:
        files["adventure/" + name] = (HERE / name).read_bytes()
    name = "adventure/stone_tooth.mjs"
    between(
        files,
        name,
        "export const plans =",
        "for (const o of Object.values(plans))",
        """import {plans, equipAtRim} from './expedition_policy.mjs';
import {provision, roadZones, roadEdges} from './expedition_pack.mjs';
import {response,contactClock} from './expedition_alarm.mjs';
export {plans};
""",
    )
    between(
        files,
        name,
        "  const ropes = opts.rope",
        "  const known =",
        """  const field = provision({env,opts,io});

  zones.push(...roadZones);
  edges.push(...roadEdges,{id:'cave5>kitchen7',from:'cave5',to:'kitchen7',feet:opts.distance,sourceRef:source('east')});
""",
    )
    install(
        files,
        name,
        [
            (
                "  let active = false,",
                """  zones.push('away');
  const patrols=['room14','cave5'].map((to,index)=>{
    edges.push({id:'away>'+to,from:'away',to,sourceRef:source('returns')});
    const ids=Array.from({length:4},(_,j)=>'patrol-'+(index+1)+'-'+(j+1));
    for(const id of ids)entities.push({kind:'passenger',id,zone:'away'});
    return {kind:'transfer',mode:'movement',edgeId:'away>'+to,from:'away',to,capacity:4,ids,
      loads:ids.map(id=>({id,units:1}))};
  });
  let active = false,""",
            ),
            (
                "      return { ok: true, apply: true };",
                "      return {ok:true,apply:true,effects:cut===ctx.now?[]:[patrols[ctx.attempt.index]]};",
            ),
        ],
    )
    between(
        files,
        name,
        "    const nights = opts.nights",
        "    report.approach = s.now",
        """    if(opts.revisit||opts.rest||opts.wait){
      trip('forest',HOUR,'backtrack');
      if(opts.revisit){
        const stopped=field.shop(known.get('rogue'),report);
        if(stopped)return finish(stopped);
      } else if(opts.rest==='short')report.rests.push(io.rest('short',cut,false));
      else {
        s.advanceTo(16*HOUR);
        const change=opts.prepare&&known.get('cleric').has('shaft')?opts.prepare:false;
        report.rests.push(io.rest('long',cut,change));
        field.startDay(1);
      }
      trip('lip',HOUR,'retrace-observed-route');
    }
    const access=equipAtRim({io,s,field,report,opts,draw});
    if(access.stop)return finish(access.stop);
""",
    )
    between(
        files,
        name,
        "    const stop = climb(",
        "    trip('forest', HOUR, 'withdraw-via-slope');",
        """    const alarm=response({s,io,opts,draw,report,env,defense,field,incident});
    const stop=climb({s,io,draw,opts,report,ropes:access.lines,ids,dice:env.day.rd,alarm});
    if(stop)return finish(stop);
    if(report.quiet && io.state('cleric').con==='Silence'){
      io.step(['cleric'],'end-silence',0,source('Silence'),null,()=>{io.member('cleric').actor.con='';},'free');
      report.quiet.ended=s.now;
    }
""",
    )
    install(
        files,
        name,
        [
            (
                "  const calendar = {",
                "  const incident=contactClock(env);\n  const calendar = {",
            ),
            (
                "[...io.adapters, calendar]",
                "[...io.adapters, calendar,incident.adapter]",
            ),
            ("plan = 'immediate'", "plan = 'outfitted'"),
            (
                "    const finish = (stop) => {",
                """    field.open(report);
    const finish = (stop) => {
      field.signOff();""",
            ),
            (
                "cache: { items: ropes, prepaidCp: ropes.length * gear.itemCp, lb: ropes.length * gear.itemLb, knots: [] }",
                "cache: {knots:[]}",
            ),
            (
                "    const nav = io.state",
                """    field.collect();
    const nav = io.state""",
            ),
        ],
    )
    install(
        files,
        "adventure/stone_clock.mjs",
        [
            (
                "return { admit, summary, moves, passed,",
                """return { admit, summary, moves, passed,
        arrive:id=>{const n=roster.get(id);assert.ok(n&&n.station==='cave5'&&n.hp!==0);n.station='kitchen7';},
        stationed:()=>[...roster.values()].filter(n=>n.station==='cave5'&&n.hp!==0).map(n=>({...n})),""",
            )
        ],
    )
    install(
        files,
        "adventure/stone_party.mjs",
        [
            (
                "function cast(spell, target) {",
                "function cast(spell, target, applyAid=null, ritual=false) {",
            ),
            ("'cantrip' : 'slot';", "'cantrip' : ritual?'ritual':'slot';"),
            ("!names.includes('Enhance Ability')", "!names.includes(replace)"),
            (
                "x === 'Command' ? 'Enhance Ability' : x",
                "x === 'Command' ? replace : x",
            ),
            (
                "m.access().ordinaryPrepared.includes('Enhance Ability')",
                "m.access().ordinaryPrepared.includes(replace)",
            ),
            (
                "        ready: x.prepared.includes('Enhance Ability'),",
                "        ready: x.prepared.includes('Silence'),",
            ),
            ("if (rank > 0)", "if (rank > 0&&!ritual)"),
            (
                "at: event.at, event: event.id, rank",
                "at: event.at, event: event.id, rank,route",
            ),
            (
                "assert.ok(ids.includes(target) && state(target).hp > 0);",
                """const aid=spell==='Healing Word'||spell==='Cure Wounds';
    const hush=spell==='Silence';
    const command=spell==='Command';
    assert.ok(hush?target==='kitchen7'&&at(id)==='lip':command?at(id)==='kitchen7'&&at(target)==='kitchen7':ids.includes(target)&&(aid?!state(target).dead:state(target).hp>0));""",
            ),
            (
                "          offer,",
                "          offer, commit:aid||command?ctx=>applyAid(ctx,rank):null,",
            ),
            (
                "at(id) === 'forest' && state(id).hp",
                "['forest','road1','road2','town'].includes(at(id)) && state(id).hp",
            ),
            (
                "assert.ok(['Guidance', 'Enhance Ability'].includes(spell) && at(id) === at(target));",
                "assert.ok(hush||command||(aid||['Guidance', 'Enhance Ability'].includes(spell)) && at(id)===at(target));",
            ),
            (
                "assert.equal(channel, reaction ? 'reaction' : 'main');",
                "assert.equal(channel, reaction ? 'reaction' : ritual?'exclusive':spell==='Healing Word'?'bonus':'main');",
            ),
            (
                "else assert.equal(after.con, spell);",
                "else if(!aid&&!command)assert.equal(after.con, spell);",
            ),
            (
                "        con: x.con,",
                "        con: x.con,stable:!!x.stable,failures:x.failures??0,successes:x.successes??0,prone:!!x.prone,",
            ),
        ],
    )
    install(
        files,
        "adventure/stone_reentry.mjs",
        [
            (
                "export function checkClimb",
                "import {catchHook,treatOwnInjury} from './expedition_policy.mjs';\nimport {healAmount} from './native-battle.mjs';\nexport function checkClimb",
            ),
            (
                "    report.cache.secured = s.now;",
                """    if(opts.anchor==='ledge'){
      const stopped=catchHook({io,s,report,draw});
      if(stopped)return stopped;
    }
    report.cache.secured = s.now;""",
            ),
            (
                "    for (const id of order) {",
                """    const team=opts.earlyCleric&&down?['cleric','warlock','rogue','wizard']:order;
    for (const id of team) {""",
            ),
            (
                ": opts.guide && (down || !opts.upQuiet)",
                ": opts.guide && io.at('cleric')===from && (down || !opts.upQuiet)",
            ),
            (
                "  function receipt(e) {",
                """  if(opts.prepare==='Silence'&&opts.clearPath){
    assert.ok(!opts.guide&&opts.rest==='long'&&io.state('cleric').prepared.includes('Silence'));
    const start=s.now;
    const paid=io.cast('Silence',kitchen,null,opts.ritual);
    assert.ok(paid&&paid.at-start===(opts.ritual?606:6));
    report.casts.push(paid);
    report.quiet={start,from:paid.at,until:paid.at+600};
  }
  const hush=()=>report.quiet&&s.now<report.quiet.until&&io.state('cleric').con==='Silence';
  function receipt(e) {""",
            ),
            (
                "if (spell && (!buff || s.now + 6 >= buff.until))",
                "if(spell&&(!buff||io.state(cleric).con!==buff.spell||s.now+6>=buff.until))",
            ),
            ("    if (actor.con)", "    if (actor.con&&actor.con!=='Silence')"),
            (
                "const ff = opts.react ?",
                "const ff = opts.react&&!(hush()&&io.at('wizard')===kitchen) ?",
            ),
            (
                "    const impact = ff",
                "    const stamp=report.falls?.length?'repeat/'+report.falls.length+'/':'';\n    const impact = ff",
            ),
            ("draw('impact/' + i, 6)", "draw(stamp+'impact/' + i,6)"),
            ("draw('coals', 6)", "draw(stamp+'coals',6)"),
            ("    report.fall = {", "    const landing=report.fall = {"),
            (
                "    return 'fall-alert';",
                """    (report.falls??=[]).push(landing);
    if((hush()&&!opts.watchFire||alarm.vacant())&&actor.hp>0){
      landing.suppressed=hush()===true;landing.empty=alarm.vacant();
      io.step([id],'clear-coals',6,source('kitchen'),null,()=>{actor.prone=false;});
      treatOwnInjury({id,io,opts,draw,report,healAmount});
      return null;
    }
    if(hush()&&!opts.watchFire||alarm.vacant())return alarm('isolated-injury',id);
    return alarm('fall',id);""",
            ),
            (
                "        if (outcome.result === 'fell') return fall(id, down);",
                """        if(outcome.result==='fell'){
          const stop=fall(id,down);
          if(stop)return stop;
          if(down)break;
          continue;
        }""",
            ),
            (
                "        if (i >= 32) return 'search-budget';\n        assert.equal(io.at(id), from);",
                """        if (i>=32)return 'search-budget';
        if(report.quiet && s.now+36>=report.quiet.until)return 'ward-expiring';
        assert.equal(io.at(id), from);""",
            ),
            ("ropes, ids, dice })", "ropes, ids, dice, alarm })"),
            (
                "          if (!down && opts.hearing === 'voice') return 'voice-contact-unbound';",
                """          if (!down) {
            const stop=alarm('voice',id);
            if(stop)return stop;
          }""",
            ),
            (
                "          if (down && opts.hearing === 'arrival') return 'arrival-contact-unbound';",
                """          if(down&&!hush()){
            const stop=alarm('landing',id);
            if(stop)return stop;
          }""",
            ),
        ],
    )


REACTIVE = "f34156f6f24709d3abb7068424047101abf46867e47f6ef8001d0e52f7cec135"


def alternative(work):
    root = work / "reactive"
    encounter = parent.feedback.exits.mountain_return_edition.build(root)
    controllers = parent.feedback.exits.prepare(root, encounter.parent)
    waiting = parent.feedback.install(root, root / controllers["react"], "wait")
    new = parent.mountain_positions.revise(waiting, root / "actual", waiting.name)
    verify_bundle(new, REACTIVE)
    return new


def build(work, base=None, *, reactive=None):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT), "build outside checkout")
    work.mkdir(parents=True, exist_ok=True)
    parent_dir = (
        parent.build(work / "original") if base is None else Path(base).resolve()
    )
    files = {n: (parent_dir / n).read_bytes() for n in verify_bundle(parent_dir, BASE)}
    if reactive is not None:
        control = Path(reactive).resolve()
        incoming = verify_bundle(control, REACTIVE)
        # These are the only changed files of the reviewed reactive entry
        # policy. Source rules, party, settlement and dice stay paired.
        changed = {"adventure/before_feedback.mjs", "adventure/clear_exit.mjs"}
        for k in changed:
            files[k] = (control / k).read_bytes()
        require(set(files) >= set(incoming), "unrecognized controller change")
    extend(files)
    manifest = encode({n: sha(b) for n, b in files.items()})
    folder = work / sha(manifest)
    if not folder.exists():
        with tempfile.TemporaryDirectory(dir=work) as tmp:
            for name, b in files.items():
                write(Path(tmp) / "run" / name, b)
            write(Path(tmp) / "run/manifest.json", manifest)
            (Path(tmp) / "run").rename(folder)
    verify_bundle(folder, folder.name)
    return folder
