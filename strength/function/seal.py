"""Write one discoverable manifest for the actual immutable numerical function shards."""
import argparse
from contextlib import closing
from pathlib import Path
import json
import sqlite3
from .core import sha,VERSION
from .build import verify
from strength.storage import write_json

EVIDENCE=("function-current-verification.json","function-scenario-controls.json","function-scene-revision.json","function-routes.json","function-civil-witnesses.json","function-within-day-controls.json","function-resource-controls.json",
          "function-causal-shards.json","function-counterfactual.json","function-builds-verification.json","function-builds-reconciliation.json","function-builds-stability.json",
          "function-regional-scc-hunt-3.json","function-biomancy-windows.json","function-damage-gates.json","function-damage-gates-migration.json",
          "function-13-base-gates.json","damage-13-base-ready.json","damage-13-base-personal.csv.gz","damage-13-base-fixed.csv.gz","function-builds-steel-verification.json","function-build-gates.json")

def seal(root):
    root=Path(root)
    current=json.loads((root/"function-current-verification.json").read_bytes())
    if not current.get("complete") or current["sha256"]!=sha(root/"function-current.sqlite3"):
        raise ValueError("current qualifications or score file are missing or mismatched")
    paths=[p for p in sorted(root.glob("function*.sqlite3")) if "partial" not in p.name]
    scores=verify(root)
    for path in paths:
        with closing(sqlite3.connect(path.resolve().as_uri()+"?mode=ro",uri=True)) as db:
            if db.execute("PRAGMA quick_check").fetchone()!=("ok",):
                raise ValueError(("functional database integrity",path.name))
    prior=json.loads((root/"function-manifest.json").read_bytes()) if (root/"function-manifest.json").is_file() else {}
    signed=prior.get("signed_encounters") or json.loads((Path(__file__).resolve().parents[2]/"docs/work-notes/published-coverage/overall-score-preview/personal-score-run.json").read_bytes())["encounters"]
    receipt={"schema":VERSION,"signed_encounters":signed,"edition":"current","checks":scores,
             "files":{p.name:sha(p) for p in paths},"current_verification":sha(root/"function-current-verification.json"),
             "evidence_files":{n:sha(root/n) for n in EVIDENCE if (root/n).is_file()},
             "physical_scc_counterfactual":"complete" if (root/"function-counterfactual.sqlite3").is_file() else "whole encounters recorded; independent paid panels separately signing"}
    write_json(root/"function-manifest.json",receipt)
    return receipt


if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("root",type=Path);r=seal(p.parse_args().root);print({"committed_databases":len(r["files"]),"checks":r["checks"]})
