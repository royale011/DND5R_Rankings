"""Use the original observers and collect a separate record for the opportunity checks."""

import bridge
import paired
import quiet
from assemble import edit

EMIT = """
import {writeFileSync as store} from 'node:fs';
import {gzipSync as compress} from 'node:zlib';
const send=(file,payload)=>store(file,compress(JSON.stringify(payload),{level:2}),{flag:'wx'});
"""


def street(path):
    source = path.read_text()
    s = source[: source.index("for(const {where,input,policies}of JSON.parse(raw))")]
    return (
        EMIT
        + s
        + """
const delta=await load('adventure/choice');
process.env.RAID_POLICY='pass';
process.env.RAID_UNITS='units';
process.env.RAID_PATH='same';
process.env.STREET_AREA='same';
process.env.RAID_FOLLOW='continue';
for(const {mode,q,file} of JSON.parse(raw)){
    delta.begin(mode,q.seed);
    const record=await town(q);
    send(file,{q,record,journal:delta.close()});
}
"""
    )


def lab(path, dst):
    src = paired.memo_driver(path, dst).read_text()
    if path.name == "resume.mjs":
        src = edit(
            src,
            "assert.deepEqual(r.coverage.execution.executionFaults,[]);",
            """const faults=r.coverage.execution.executionFaults;
 if (faults.length===1&&faults[0].reason==='unearned escalation'&&q.returnGroup.kind==='link'){
    return {unbound:true,before:branch,trigger:faults[0].at,start};
 }
 assert.deepEqual(faults,[]);""",
        )
    return EMIT + edit(
        src,
        "for(const q of JSON.parse(raw))console.log(JSON.stringify(trial(q)));",
        """
const delta=await load('choice');
for(const {mode,q,file}of JSON.parse(raw)){
  delta.begin(mode,q.seed);
  let record=trial(q);
  let changed=null;
  if(record.unbound){
    assert(q.returnGroup.kind==='link'&&q.detail.kind==='Wight'&&q.seed===12&&q.level===9);
    const denied=record;
    const old=delta.close();
    delta.begin(mode,q.seed);
    record=trial({...q,returnGroup:q.detail});
    const encounter=record.boundary.find(v=>v.kind==='return-check');
    assert(encounter&&encounter.level<2&&encounter.at===denied.trigger);
    const before=rows=>rows.filter(z=>z.at<encounter.at);
    assert.deepEqual(before(record.branch),before(denied.before));
    changed={at:encounter.at,level:encounter.level,from:'link',to:'Wight',tests:old.tests};
  }
  send(file,{q,record,journal:delta.close(),changed});
}
""",
    )


def giant(merge=True):
    s = quiet.driver(True)
    s = edit(s, "spec=JSON.parse(raw);", "job=JSON.parse(raw)[0],spec=job.q;")
    s = edit(
        s,
        "const t=openSteadingGuide",
        """const delta=await load('choice');
delta.begin(job.mode,seed,12);
const t=openSteadingGuide""",
    )
    s = edit(s, "doctrine(spec.plan,", "doctrine(decision,")
    s = edit(
        s,
        "p.prepare(brief(spec.info));",
        """p.prepare(brief(spec.info));
const decision=delta.post(p,spec.plan);""",
    )
    s = edit(
        s,
        "console.log(JSON.stringify({spec,...evidence,examination,treatment,rankEligible:false}));",
        "const record={spec,...evidence,examination,treatment,rankEligible:false};",
    )
    s = edit(
        s,
        "console.log(JSON.stringify({count:records.length,encounterEvents,boundaryCount,",
        "const proof={count:records.length,encounterEvents,boundaryCount,",
    )
    s = edit(
        s,
        ".update(normalize(x)).digest('hex')}));",
        """.update(normalize(x)).digest('hex')};
send(job.file,{q:spec,record,proof,journal:delta.close()});""",
    )
    s = s[: s.index("const rewind=checkpoint(plan);")] + "finish(spec);"
    if not merge:
        s = edit(
            s,
            "const stats=waiting(t,plan,advance,splitAt,{shadow:false,verify:true});",
            "advance(splitAt);",
        )
    return EMIT + s


def column(root, dst):
    template = root / bridge.BASE["camp"]
    text = bridge.driver(dst / "original.mjs", template, True).read_text()
    text = edit(text, "const {term,spokesperson,feet,seed}=q;", "const {term,feet,seed}=q;")
    text = edit(text, "authorizer:spokesperson", "authorizer:'warlock'")
    text = edit(
        text,
        "const a=e.authority;",
        "const a=e.authority,spokesperson=e.control('warlock').view().briefing.authorizer;",
    )
    text = edit(
        text,
        "console.log(JSON.stringify([history.length,hash.digest('hex')]));",
        "proof=[history.length,hash.digest('hex')];",
    )
    return EMIT + edit(
        text,
        "for(const q of JSON.parse(process.argv[2]))console.log(JSON.stringify(replay(q)));",
        """
let proof;
const delta=await import(pathToFileURL(join(root,'..',JSON.parse(process.argv[4])[1],'choice.mjs')));
for(const {mode,q,file,die}of JSON.parse(process.argv[2])){
  delta.begin(mode,q.seed,12,die);
  const record=replay({term:'bargain',spokesperson:'warlock',feet:60,seed:q.seed});
  send(file,{q,record,proof,journal:delta.close()});
}""",
    ).replace(
        "spokesperson=e.control('warlock').view().briefing.authorizer;",
        """spokesperson=a.session.view('warlock').observation.briefing.authorizer;""",
    ).replace("return {q,order,t,price,", "return {q:{...q,spokesperson},order,t,price,")


def materialize(work):
    dst = work / "observers"
    dst.mkdir(exist_ok=True)
    for tag, p in [("s5", work / "cases/2A/s5/raid.mjs"), ("s1", work / "cases/2A/s1/raid.mjs")]:
        (dst / (tag + ".mjs")).write_text(street(p))
    for key, p in [("doors", work / "wider/2E/doors.mjs"), ("2E", work / "cases/2E/resume.mjs")]:
        (dst / (key + ".mjs")).write_text(lab(p, dst))
    (dst / "4C.mjs").write_text(column(work / "cases/4C", dst))
    (dst / "3A.mjs").write_text(giant())
    (dst / "turn.mjs").write_text(giant(False))
