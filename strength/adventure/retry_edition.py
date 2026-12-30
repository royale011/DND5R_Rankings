"""Overlay paid retry decisions without changing any previously published runner."""

from . import placement_cover
from . import placement_edition as ed
from . import placement_exit as flight
from . import signal_ledger as store
from .cove_eye_edition import install
from .field_profiles import require
from .live_pilot import HERE, sha
from .validation import digest, encode, verify_bundle

SOURCE = HERE / "retry_parent.json"
IMPORT = "import {startRetry,attempts as retryLog,orderFor,issued,coverAt} from './retry_cove.mjs';\n"
RUN = "cove_west_run.mjs"


def names(tag):
    if tag == "foot":
        return (RUN, "courier_foot.mjs", "courier_room.mjs")
    if tag in ("air", "moon"):
        return (
            RUN,
            "wing_flight.mjs",
            "courier_room.mjs",
            "lookout_watch.mjs",
            "bearing_alarm.mjs",
        )
    if tag == "bard":
        return (RUN, "dens_inbound.mjs")
    return (RUN, "wing_flight.mjs", "bearing_alarm.mjs")


def export(inputs):
    data = {}
    for tag, m, p in inputs:
        data[tag + "/" + m] = [
            verify_bundle(p, p.name),
            {n: (p / n).read_text() for n in names(tag)},
        ]
    return store.block([encode(data)])


def guide(files):
    files[RUN] = IMPORT.encode() + files[RUN]
    install(
        files,
        RUN,
        [
            (
                "  const start = r.at;",
                "  const start = r.at;\n  startRetry(policy.patience,r.nightAt);",
            ),
            (
                "for (let n = 0; n < 120 && !stop; n++) {",
                "for (let n = 0; n < 120 + hides + locks && !stop; n++) {",
            ),
            (
                """        if (hides >= policy.hideLimit) {
          stop = 'hide-window';
          return null;
        }
        if (hides && !(view.lastCheck?.signal === 'failure' && view.lastCheck.action === 'hide'))
          return null;
        const d = call(v, 'hide');
        if (d) {
          hides++;
          acted = true;
        }
        return d;""",
                """        const d=call(v,'hide');
        if(!d && acted)return null;
        const choice=orderFor(view,G,'hide',zone,hides,s.session.now,!!d);
        if(choice==='wait' && acted)return null;
        if(choice==='leave'){stop='hide-window';return null;}
        if(!['first','retry'].includes(choice)){stop='hide-'+choice;return null;}
        issued(view,G,'hide',zone,++hides,s.session.now,choice);
        acted=true;
        return d;""",
            ),
            (
                """        if (locks >= policy.pickLimit) {
          stop = 'lock-window';
          return null;
        }
        if (attempt) return null;
        if (locks) assert.ok(view.sameAttempt && view.lastCheck.signal === 'failure');
        const d = pick('unlock');
        if (d) {
          locks++;
          attempt = true;
        }
        return d;""",
                """        if(attempt)return null;
        const d=pick('unlock');
        if(!d&&acted)return null;
        const choice=orderFor(view,G,'unlock',zone,locks,s.session.now,!!d);
        if(!['first','retry'].includes(choice)){stop='lock-'+choice;return null;}
        issued(view,G,'unlock',zone,++locks,s.session.now,choice);
        attempt=true;
        return d;""",
            ),
            (
                "console.log(JSON.stringify({",
                "console.log(JSON.stringify({retry:retryLog(),",
            ),
        ],
    )


def ground(files):
    name = "courier_foot.mjs"
    files[name] = IMPORT.encode() + files[name]
    install(
        files,
        RUN,
        [
            (
                "const route=s.league.walk.run(s);",
                "const route=first.stop==='returned'?s.league.walk.run(s):null;",
            )
        ],
    )
    install(
        files,
        name,
        [
            ("!hidden && hideLog.length < 2 &&", "!hidden &&"),
            (
                """    while (!hidden && hideLog.length < 2) use(id, hide.id);
    if (!hidden) stopped = 'not-hidden';""",
                """    const aim=coverAt(s,id,'foot',null,()=>i===cove && able(id) && !hidden,()=>{
      use(id,hide.id);
      const e=hideLog.at(-1);
      return {token:e.id,at:e.at,signal:hidden?'success':'failure'};
    });
    if (!hidden) stopped=aim==='leave'?'not-hidden':'foot-'+aim;""",
            ),
        ],
    )


def bard(files):
    name = "dens_inbound.mjs"
    files[name] = IMPORT.encode() + files[name]
    install(
        files,
        name,
        [
            ("!dc &&\n      hides.length < 2", "!dc"),
            (
                """    while (!dc && hides.length < 2) use('dens-cover');
    if (!dc) outcome = 'declined';""",
                """    const agree=s.session.audit().findLast(e=>e.type==='completion'&&e.adapterId==='signal-agree');
    assert.ok(agree);
    const aim=coverAt(s,B,'probe',agree.at+300,()=>active&&at(B)==='cove'&&h.able(B)&&!dc,()=>{
      use('dens-cover');
      const [token,at]=hides.at(-1);
      return {token,at,signal:dc?'success':'failure'};
    });
    if (!dc) {assert.equal(aim,'leave');outcome='declined';}""",
            ),
        ],
    )


def bird(files, fixed):
    name = "wing_flight.mjs"
    files[name] = IMPORT.encode() + files[name]
    install(
        files,
        name,
        [
            (
                """    for (let n = 0; n < 2 && !dc; n++) assert.ok(use(hide.id));
    if (!dc) return finish('declined');""",
                """    const agreement=relief.mail().order;
    assert.ok(agreement.party.includes(W));
    const aim=coverAt(s,W,'probe',agreement.limit,()=>seenNow()&&i===cove&&!dc,()=>{
      assert.ok(use(hide.id));
      const e=hides.at(-1);
      return {token:e.id,at:e.at,signal:dc?'success':'failure'};
    });
    if(!dc)return finish(aim==='leave'?'declined':'probe-'+aim);""",
            )
        ],
    )
    if fixed:
        ed.cut(
            files,
            name,
            "      for (let n = 0; n < 2 && !dc; n++) assert.ok(use(hide.id));",
            "      relief.approach(s,mind.call());fly(cove, false);",
            """      const before=legs.slice(0,legs.findIndex(x=>x[0]===45)+1);
      assert.equal(before.length,cove-45);
      const by=agreement.limit-6*Math.ceil(before.reduce((n,x)=>n+x[3],0)/60);
"""
            + (HERE / "retry_bank.js.inc").read_text()
            + "\n      if(!dc)return finish('outside-cover');\n",
        )
    else:
        ed.cut(
            files,
            name,
            "      for(let n=0;n<limit&&!dc;n++){",
            "      if(!dc)dashInSight=true;",
            "      const by=agreed.limit-reserve;\n"
            + (HERE / "retry_bank.js.inc").read_text()
            + "\n",
        )


def adapt(files, tag):
    fixed = tag in ("scout", "bard")
    if not fixed:
        ed.adapt(files, tag)
    if tag in ("air", "moon"):
        flight.window(files)
    elif tag == "scout":
        placement_cover.apply(files)
    for name in ("retry_rules.mjs", "retry_cove.mjs"):
        files[name] = (HERE / name).read_bytes()
    guide(files)
    if tag == "foot":
        ground(files)
    elif tag == "bard":
        bard(files)
    else:
        bird(files, fixed)
    return files


def engine(tag, m, uid):
    (all_,) = store.values(SOURCE.read_bytes())
    key = ("air" if tag == "moon" else tag) + "/" + m
    manifest, source = all_[key]
    files = {n: v.encode() for n, v in source.items()}
    require(
        digest(manifest) == uid
        and set(files) == set(names(tag))
        and all(sha(b) == manifest[n] for n, b in files.items()),
        "foreign retry engine",
    )
    return digest({**manifest, **{n: sha(b) for n, b in adapt(files, tag).items()}})
