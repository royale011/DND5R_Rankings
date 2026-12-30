"""Recover a missing march only after a witnessed loss or an observed paralysis.
Preserve the original enemies, dialogue, rescue, elapsed time and resource payments.
"""

import json
import sys
from collections import defaultdict
from pathlib import Path

from strength.storage import ROOT

from . import bargain_probe as prior
from . import bargain_report
from . import handoff_audit as audit
from . import handoff_door as door
from .captive_report import data
from .chain_catalog import require
from .chapter_trials import save
from .continuity_edition import opened, seal
from .convoy_edition import change
from .handoff_study import full
from .live_pilot import sha
from .validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/urn-20261223"
STOP = "black gate approach"


def build(root):
    parent = prior.build(root)
    require(parent.name == bargain_report.CODE, "parent")
    files = opened(parent)
    change(
        files,
        "doomvault_approach.mjs",
        [
            (
                "  const hostile=new Map()",
                "  const ashes=new Map();\n  const hostile=new Map()",
            ),
            (
                "body(h.id).dead=true;note('urn-dust',{target:h.id,",
                """body(h.id).dead=true;
        const witnesses=pcIds.filter(i=>i!==h.id&&able(i)&&visible(i,h.id));
        ashes.set(h.id,witnesses);
        note('urn-dust',{target:h.id,witnesses,""",
            ),
            (
                "    paralyzed:paralyzed.has(id)",
                """    sawDust:[...ashes].filter(([,ids])=>ids.includes(id)).map(([t])=>t),
    waitingHere:pcIds.filter(t=>visible(id,t)&&paralyzed.has(t)),
    laboratoryCeasefire:area(id)==='31'&&cooperating()&&!visibleTargets(id).some(g=>g==='urn-wight'&&!pact),
    paralyzed:paralyzed.has(id)""",
            ),
        ],
    )
    change(
        files,
        "doomvault_approach_policy.mjs",
        [
            (
                "  if(!march(p,['area31','g31-rim']))return 'black gate approach';",
                """  if(!march(p,['area31','g31-rim'])){
    // Do not omit a missing ally. The custodian saw a specific death, or
    // remains in sight and waits through actual world events after the pact.
    const here=()=>p.view('wizard').visible;
    function safe(){
      return here().laboratoryCeasefire&&!here().enemies.some(e=>!e.down)&&p.view('wizard').own.state.hp>0;
    }
    if(!safe())return 'black gate approach';
    const delayed=party.filter(i=>where(p,i)!=='g31-rim'&&!here().sawDust.includes(i));
    if(!here().sawDust.length&&!delayed.length)return 'black gate approach';
    if(!delayed.every(i=>here().waitingHere.includes(i)))return 'black gate approach';
    for(let i=0;safe()&&here().waitingHere.length&&i<10&&p.result().at+6<28800;i++)p.waitRound();
    if(!safe()||here().waitingHere.length||!march(p,['area31','g31-rim'],delayed))return 'black gate approach';
  }""",
            ),
            (
                "return !!portal&&others.every(id=>moved(p,id,'cross-black'",
                """const living=others.filter(id=>!p.view('wizard').visible.sawDust.includes(id));
  return !!portal&&living.every(id=>moved(p,id,'cross-black'""",
            ),
        ],
    )
    return seal(root / "vault", files)


def driver():
    raw = prior.driver()
    before = "return {q,leverage,terms,start,"
    require(raw.count(before) == 1, "missing observer")
    return raw.replace(
        before,
        """const urn=r.history.filter(e=>['urn-dust','urn-paralysis-ended','urn-repeat'].includes(e.kind))
   .map(e=>[e.at,e.kind,e.target,e.witnesses??null,e.check?.passed??null]);
 return {q,urn,leverage,terms,start,""",
    )


def cases():
    controls = set()
    for r in data(bargain_report.PUBLIC / "receipts.csv.gz"):
        x = json.loads(r["payload"])
        require(r["key"] == digest(x["q"]) and r["stamp"] == digest(x), "tamper")
        q = x["q"]
        key = q["tactic"], q["plan"]
        paired = x["stop"] == STOP or key not in controls and full(x)
        if full(x):
            controls.add(key)
        yield x, paired


def run(root, n):
    door.execute(
        root, n, build(root), driver(), "urn", [v["q"] for v, use in cases() if use]
    )


CODE = "dfea26aceb866411a9f81910d3003382c317f5f128714431975a6305b91c31da"


def validate(x, y):
    require(
        y["code"] == CODE
        and y["driver"] == digest(driver())
        and y["q"] == x["q"]
        and not y["rankEligible"],
        "changed controller",
    )
    audit.gate(y)
    if x["stop"] != STOP:
        require(
            all(x[k] == y[k] for k in x if k not in ("code", "driver")),
            "untriggered drift",
        )
        return "control"
    require(
        all(
            x[k] == y[k]
            for k in ("terms", "leverage", "salvos", "care", "passage", "shots", "line")
        )
        and y["spells"][: len(x["spells"])] == x["spells"]
        and x["start"]["actors"] == y["start"]["actors"]
        and x["terms"][-1][2] == "phaia-bargain"
        and full(y),
        "different approach or missing result",
    )
    never = {e["id"] for e in x["final"] if e["dead"]}
    crossed = {
        e[1]
        for e in y["receipts"]
        if e[2] == "cross-black" and not e[1].startswith("follow-")
    }
    require(
        never == {e["id"] for e in y["final"] if e["dead"]}
        and crossed == {e["id"] for e in x["final"]} - never
        and all(e["hp"] > 0 for e in y["final"] if e["id"] in crossed),
        "lost or resurrected traveler",
    )
    if never:
        require(
            x["start"]["log"] == y["start"]["log"]
            and x["start"]["at"] == y["start"]["at"]
            and never
            == {
                who
                for at, tag, who, seen, ok in y["urn"]
                if tag == "urn-dust" and "wizard" in seen and at <= x["start"]["at"]
            },
            "unobserved loss",
        )
        return "dust"
    events = y["urn"]
    end = events[-1]
    require(
        x["start"]["at"] < end[0] <= y["start"]["at"] <= x["start"]["at"] + 60
        and end[1] == "urn-paralysis-ended"
        and events[-2] == [end[0], "urn-repeat", end[2], None, True]
        and all(b[0] == a[0] + 6 for a, b in zip(events[:-2], events[1:-1])),
        "no paid wait",
    )
    return "wait"


def rebuild(get):
    before = {digest(v["q"]): v for v in prior.subjects()}
    totals = defaultdict(dict)
    traces = []
    for x, use in cases():
        q = x["q"]
        pick = q["plan"]
        mode = q["tactic"]
        key = digest({k: a for k, a in q.items() if k != "plan"})
        ref = before[key]
        y = x
        if use:
            y = get(digest(q))
            label = validate(x, y)
            traces.append(
                dict(
                    tactic=mode,
                    plan=pick,
                    seed=q["seed"],
                    level=q["level"],
                    reason=label,
                    at=x["start"]["at"],
                    resumed=y["start"]["at"],
                    received=y["proof"]["at"],
                    dead=sum(z["dead"] for z in y["final"]),
                )
            )
        group = totals[q["seed"], q["level"], mode]
        group[pick] = y
        # A historical run is paired only when all resulting records agree
        # before this continuation. Never give prior parties another spell.
        if pick == "self":
            if ref["stop"] == STOP:
                require(
                    use
                    and all(
                        ref[k] == x[k] for k in ref if k not in ("q", "code", "driver")
                    ),
                    "different base route",
                )
                group["old"] = y
            else:
                group["old"] = ref
    require(
        len(traces) == 15
        and len(totals) == 256
        and all(set(g) == {"old", "self", "team"} for g in totals.values()),
        "wrong coverage",
    )
    out = []
    for m in ("chase", "defend-chase"):
        for tag in ("old", "self", "team"):
            for batch in ("both", "A", "B"):
                caseset = [
                    (k, g)
                    for k, g in totals.items()
                    if k[2] == m
                    and (batch == "both" or batch == ("A" if k[0] < 1000 else "B"))
                ]
                changes = [g[tag] for k, g in caseset]
                out.append(
                    dict(
                        tactic=m,
                        plan=tag,
                        batch=batch,
                        n=len(changes),
                        confirmed=sum(map(full, changes)),
                        addedVsSelf=sum(
                            full(g[tag]) and not full(g["self"]) for k, g in caseset
                        ),
                        lostVsSelf=sum(
                            not full(g[tag]) and full(g["self"]) for k, g in caseset
                        ),
                        onlyHere=sum(
                            full(g[tag])
                            and not full(
                                totals[
                                    k[0],
                                    k[1],
                                    "defend-chase" if m == "chase" else "chase",
                                ][tag]
                            )
                            for k, g in caseset
                        ),
                        followup=sum(z["passed"] for z in changes),
                        nodes=sum(len(z["halted"]) for z in changes),
                        deathsAtStop=sum(
                            e["dead"] for z in changes for e in z["final"]
                        ),
                        unconsciousAtStop=sum(
                            not e["dead"] and not e["hp"]
                            for z in changes
                            for e in z["final"]
                        ),
                    )
                )
    return traces, out


def pins():
    return dict(
        source=sha(Path(__file__).read_bytes()),
        parent=sha((bargain_report.PUBLIC / "evidence.json").read_bytes()),
        code=CODE,
        driver=digest(driver()),
        schema="gate-after-urn-v1",
        rankEligible=False,
        scoresWritten=False,
    )


def verify(out=PUBLIC):
    bargain_report.verify()
    header = json.loads((out / "evidence.json").read_bytes())
    tables = header.pop("tables")
    require(
        header == pins()
        and [f[0] for f in tables]
        == ["receipts.csv.gz", "continuations.csv", "outcomes.csv"]
        and all(
            sha((out / file).read_bytes()) == stamp and len(data(out / file)) == n
            for file, n, stamp in tables
        ),
        "changed evidence",
    )
    rows = iter(data(out / tables[0][0]))

    def get(k):
        row = next(rows, None)
        require(
            row
            and row["key"] == k
            and row["stamp"] == digest(json.loads(row["payload"])),
            "wrong replay",
        )
        return json.loads(row["payload"])

    parts = rebuild(get)
    for (f, _, _), table in zip(tables[1:], parts, strict=True):
        require(
            data(out / f) == [{k: str(v) for k, v in r.items()} for r in table],
            "different results",
        )
    require(next(rows, None) is None, "duplicate")
    return parts


def publish(root, out):
    require(
        not root.resolve().is_relative_to(ROOT.resolve())
        and not out.resolve().is_relative_to(ROOT.resolve())
        and not out.exists(),
        "external",
    )
    require(build(root).name == CODE, "wrong edition")
    rows = []

    def get(key):
        raw = (root / "urn" / (key + ".json")).read_bytes()
        v = json.loads(raw)
        require(
            raw == encode(v) and b"/home/" not in raw and b"/tmp/" not in raw,
            "unsafe publication",
        )
        rows.append(dict(key=key, stamp=digest(v), payload=raw.decode()))
        return v

    caseset, results = rebuild(get)
    out.mkdir(parents=True)
    meta = pins() | dict(
        tables=[
            save(out, "receipts", rows, compress=True),
            save(out, "continuations", caseset),
            save(out, "outcomes", results),
        ]
    )
    (out / "evidence.json").write_text(
        json.dumps(meta, indent=2, sort_keys=True) + "\n"
    )
    verify(out)


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    elif sys.argv[1] == "run":
        run(Path(sys.argv[2]), int(sys.argv[3]))
    elif sys.argv[1] == "publish":
        publish(Path(sys.argv[2]), Path(sys.argv[3]))
    else:
        raise ValueError("expected run or publish")
