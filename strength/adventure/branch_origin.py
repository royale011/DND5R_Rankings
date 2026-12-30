"""Prove the first H2 state against both sealed investigator-die editions.

The ordinary and exact-d4 executables identify themselves on all Session
events. Derive BOTH original checksums, editing only those identifiers and
the prefix of the corresponding source references in a fresh inspection.
"""

import json
import sys
from pathlib import Path

from strength.storage import ROOT

from . import branch_replay as replay
from .chain_catalog import require
from .continuity_edition import opened, seal
from .ritual_trials import load, record
from .validation import verify_bundle

f = replay.f

DIE = "      relief.asked=dice(4,'H3','investigators');"
EXACT = """      relief.rolled=dice(4,'H3','investigators');
      need([1,2,3,4].includes(deal.d4)&&deal.d4!==relief.rolled,'not a complement');
      relief.asked=deal.d4;"""

INSPECT = """  function stamped(edition){
    const events=snap.log.map(e=>{
      const rename=v=>{
        if(v.edition===here)v.edition=edition;
        if(typeof v.sourceRef==='string'&&v.sourceRef.startsWith(here+':'))
          v.sourceRef=edition+v.sourceRef.slice(here.length);
        return v;
      };
      const row=rename({...e});
      if(e.payments)row.payments=e.payments.map(x=>rename({...x}));
      return row;
    });
    return hash([{...snap,log:events},state.prefix]);
  }
  const seen={before:stamped(original),forced:stamped(forced),at:snap.at,rd:state.prefix.length};
  throw Object.assign(new Error('prefix complete'),{seen});"""


def bind(root, out):
    require(not out.resolve().is_relative_to(ROOT.resolve()), "external")
    dest = out / "programs"
    dest.mkdir(exist_ok=True, parents=True)
    programs = load(root / "pilot", "links")
    codes = {}
    for k in replay.roads.pool.KEYS:
        plain, fixed = [programs[i + "-" + k] for i in ("aid", "faces")]
        left, right = [root / "pilot" / "programs" / h for h in (plain, fixed)]
        verify_bundle(left, plain)
        verify_bundle(right, fixed)
        files = opened(left)
        counterpart = dict(files)
        f.change(counterpart, "adventure/ambush_turns.mjs", [(DIE, EXACT)])
        require(
            counterpart == opened(right),
            "d4 changes treatment outside the investigator draw",
        )
        path = "adventure/branch_random.mjs"
        files[path] = (
            b"import {basename} from 'node:path';\nimport {fileURLToPath} from 'node:url';\n"
            + b"const here=basename(fileURLToPath(new URL('../',import.meta.url)));\n"
            + ("const [original,forced]=" + json.dumps([plain, fixed]) + ";\n").encode()
            + files[path]
        )
        f.change(
            files, path, [("  const snap=read();", "  const snap=read();\n" + INSPECT)]
        )
        f.change(
            files,
            "adventure/well_practice.mjs",
            [
                (
                    "  }catch(e){throw Error(q.seed+",
                    """  }catch(e){
    if(e.seen){console.log(JSON.stringify(gzipSync(JSON.stringify({q,...e.seen})).toString('base64')));continue;}
    throw Error(q.seed+""",
                )
            ],
        )
        codes[k] = seal(dest, files).name
    if not (out / "links.gz").exists():
        record(out, "links", codes)
    require(load(out, "links") == codes, "changed cross-check")
    return codes


def questions(root, k):
    primary = load(root / "pilot", "post-aid-" + k)
    index = {}
    for x in primary:
        if replay.c.v.wave(x)["asked"]:
            q = x["q"]
            index[(q["level"], q["seed"], q["grid"])] = dict(q, trialCopy=0)
    return list(index.values())


def run(root, n, keys):
    require(1 <= n <= 16 and set(keys) <= set(replay.roads.pool.KEYS), "limits")
    out = root / "origins"
    codes = bind(root, out)
    for k in keys or replay.roads.pool.KEYS:
        replay.launch(out, k, codes[k], questions(root, k), n)


def proof(root, k):
    qs = questions(root, k)
    rows = load(root / "origins", k)
    require([r["q"] for r in rows] == qs, "different first visits")
    return {(r["q"]["level"], r["q"]["seed"], r["q"]["grid"]): r for r in rows}


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]), sys.argv[3:])
