"""4D: change only how the seven reinforcements break otherwise equal priorities."""

import gzip
import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import daystart_trials as source
from .chain_catalog import require
from .continuity_edition import install, opened, seal
from .validation import digest, encode, verify_bundle

HERE = Path(__file__).parent
SELECT = """      const draws=[];
      function select(rows,part){
        const candidates=rows.filter(v=>v.standing);
        const address=['4D','cordon',turn,i,part];
        const rank=v=>[Number(!v.knownCaster),Number(!v.bloodied),v.feet];
        const event=chooseTarget(seed,address,candidates.map(v=>({id:v.id,rank:rank(v)})));
        if(event.die!==null)draws.push({part,rows,...event});
        return candidates.find(v=>v.id===event.target);
      }
      const aims=view(),victim=select(aims,'start');"""


def alter(root, parent):
    files = opened(parent)
    files["target_draw.mjs"] = (HERE / "target_draw.mjs").read_bytes()
    install(
        files,
        "cordon_turns.mjs",
        [
            ("import {face}", "import {chooseTarget} from './target_draw.mjs';\nimport {face}"),
            ("const aims=view(),victim=target(aims);", SELECT),
            ("      trace.moves.push(summary);", "      summary.draws=draws;trace.moves.push(summary);"),
            ("const r=target(view());", "const r=j===0?victim:select(view(),'next');"),
        ],
    )
    return seal(root, files)


def run(base, out, n):
    require(
        not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (base, out)) and 1 <= n <= 16,
        "external folders",
    )
    out.mkdir()
    program = source.driver(out)
    pins = json.loads((source.HERE / "daystart_sources.json").read_bytes())
    require(program.parent.name == pins["driver"], "different driver")
    for who, p in source.relief_workshop.actors(base).items():
        orig = source.edition(p)
        require(orig.name == pins["versions"][who], "different team")
        new = alter(base, orig)
        qs = source.prepare(who, "march")
        data = source.old.trial.execute(program, new, qs, n)
        verify_bundle(new, new.name)
        (out / (who + ".gz")).write_bytes(
            gzip.compress(encode({"program": new.name, "rows": data}), compresslevel=3, mtime=0)
        )
        print(who, len(data), digest(data), flush=True)
    verify_bundle(program.parent, program.parent.name)


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]), int(sys.argv[3]))
