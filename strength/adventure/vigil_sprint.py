"""One prearranged call and the reserve's next turn, irrespective of initiative."""

import argparse
import json
from pathlib import Path

from . import vigil_trials as main
from .aid_edition import seal
from .cove_eye_edition import install
from .field_profiles import require
from .harbor_trials import clone
from .live_pilot import HERE, ROOT, sha, write
from .validation import digest, encode, verify_bundle

EXTRA = ("vigil_sprint.mjs",)
CHANGES = ("vigil_sequence.mjs", "vigil_relay.mjs", "contest_rounds.mjs")


def version():
    return digest(
        {n: sha((HERE / n).read_bytes()) for n in (*EXTRA, "vigil_sprint.py")}
    )


def choose(cases):
    for arm, mode, q, r in main.batch(cases):
        prior = r["after"]
        hand = prior["reach"]["hand"]
        if (
            mode == "secure"
            and hand
            and not hand.get("control")
            and not prior["aid"]
            and prior["end"]["at"] == prior["record"]["ending"]["at"]
        ):
            yield arm, mode, q, r


def build(src, out, uid):
    files = {n: (src / uid / n).read_bytes() for n in verify_bundle(src / uid, uid)}
    files.update({n: (HERE / n).read_bytes() for n in EXTRA})
    install(
        files,
        "contest_rounds.mjs",
        [
            (
                "      offTurn(v.id, 'Shield')",
                "      !(owner===v.id && tape.some(([n,who,op])=>n===round && who===v.id && op==='return-to-room')) && offTurn(v.id, 'Shield')",
            )
        ],
    )
    a = files["vigil_sequence.mjs"].decode()
    install(
        files,
        "vigil_sequence.mjs",
        [
            (
                "import assert",
                "import {interval} from './vigil_sprint.mjs';\nimport assert",
            ),
            (
                "  d.advance();\n  const aid",
                """  const sequence=interval(d.release().order);
  v.call(s,first);
  const aid""",
            ),
            ("        exitRound:", "        sequence,exitRound:"),
            (
                a[a.index("  function tick()") : a.index("  b.addWizard")],
                """  assert.ok(!aid.length&&ready.at===start&&s.session.nextOwnTurnAt(W)<=start);
  if(!sequence.first){
    d.advance();
    if(sequence.dragonNext){s.session.advanceTo(start+6);d.advance();}
  }
  if(sequence.nextRound)s.session.advanceTo(start+6);
  const round=turn.round+Number(sequence.nextRound);
""",
            ),
        ],
    )
    a = files["vigil_relay.mjs"].decode()
    install(
        files,
        "vigil_relay.mjs",
        [
            (
                "import assert",
                "import {rush} from './vigil_sprint.mjs';\nimport assert",
            ),
            (
                a[a.index("  const enough") : a.index("    const claim = quotes(id)")],
                """  const {signal,call,stride}=rush(h,b,()=>local,()=>departed&&!back&&clock()===departed.at,events,x=>{ready=x;});
  function offers(o) {
    const id=o.actorId;
    if(!ready||back||collision||local!==W||id!==W||!available(W)||!channelFree(W,'main'))return [];
    const inward=!departed,solo=true,friend=null;
    if(inward?at(W)!==home:at(W)===home||!b().breathing(b().by(W))||b().attached(b().by(W)).length)return [];
""",
            ),
            (
                "inside ? places[to] : list.map((who) => places[home][party.indexOf(who)])",
                "inside ? [places[gate][1]] : [places[home][0]]",
            ),
            (
                "if (!departed) return id === B ? find(v, jump.id) : null;",
                "if (!departed) return find(v,jump.id);\n      const step=find(v,stride.id);if(step)return step;",
            ),
            (
                "      world(() => b().next(turn));",
                "      if(turn!==b().round)world(() => b().next(turn));",
            ),
            ("!departed && u.id !== B", "!departed && u.id !== W"),
            (
                "adapters: [defender.claim, consent, jump, lift, aid]",
                "adapters:[defender.claim,signal,stride,jump,lift,aid]",
            ),
            ("    eligible,", "    call,"),
        ],
    )
    return seal(out, files)


def run(src, out, workers):
    require(not out.exists() and not out.is_relative_to(ROOT), "new output")
    out.mkdir(parents=True)
    headers = json.loads((src / "complete.json").read_bytes())[1]
    native = next(main.parent.edge.study.run.parent.batches(False))[3]
    clone(src, out, native)
    heads = []
    for (m, u, cases), (g, up, uid, stamps) in zip(main.groups(), headers, strict=True):
        require((m, u) == (g, up), "wrong actors")
        engine = build(src, out, uid)
        jobs = [q for _, _, q, _ in choose(cases)]
        pins = []
        for i in range(0, len(jobs), 60):
            part = jobs[i : i + 60]
            rows = main.parent.transport.jobs(engine, part, workers)
            verify_bundle(engine, engine.name)
            a, b = digest(part), digest(rows)
            write(out / f"{engine.name}-{i}.json", encode([a, b, rows]))
            pins.append([a, b])
        heads.append([m, uid, engine.name, pins])
        print(m, len(jobs), flush=True)
    write(out / "complete.json", encode([version(), heads]))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("dest", type=Path)
    p.add_argument("--workers", type=int, default=1)
    a = p.parse_args()
    run(a.source.resolve(), a.dest.resolve(), a.workers)
