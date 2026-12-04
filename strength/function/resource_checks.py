"""Read the entire score vector after real equipment and reaction changes on the same funded character."""
import argparse
from pathlib import Path
from math import fsum
from .rules import BANNERS,SCC
from .arcana import THEURGY
from .store import FunctionStore
from strength.storage import write_json


def run(stage):
    out=[];w="base:Warlord/KT-CLL"
    with FunctionStore(stage) as store:
        for label,key,lv,ids in (("all four",w,12,list(BANNERS.values())),("life",w,12,[BANNERS["life"]]),
                ("life and SCC",w,12,[BANNERS["life"],SCC]),("paid Arcana and SCC",THEURGY,5,[SCC])):
            spec={"resources":[{"op":"ban","id":k} for k in ids]}
            for team in ("mixed","bard"):
                source=store.current_score_terms(key,lv,"standard",team)
                revised=store.replay(spec,identity=key,level=lv,environment="standard",team=team)
                if revised["missing"] or len(revised.get("score_terms",()))!=109:raise ValueError((label,team,revised["missing"]))
                physical={r["term_id"]:r for r in revised["score_terms"]}
                if physical.keys()!={r["term_id"] for r in source}:raise ValueError(("task suite",label))
                cells={r["term_id"]:physical[r["term_id"]]["raw_seat_pp"]-r["raw_seat_pp"] for r in source}
                out.append({"case":label,"identity":key,"level":lv,"team":team,"intervention":spec,"terms":len(source),
                            "current_function_pp":fsum(r["contribution_pp"] for r in source),
                            "variant_function_pp":fsum(r["contribution_pp"] for r in revised["score_terms"]),
                            "differing_tasks":{k:v for k,v in cells.items() if abs(v)>1e-10},"gate_replay_required":bool(revised.get("gate_replay_required")),
                            "gate":revised.get("tier_gates",[{}])[0].get("cap_start_score"),
                            "evidence":revised.get("evidence",[])})
    write_json(Path(stage)/"function-resource-controls.json",{"complete_function_vectors":True,"cases":out})
    print([(x["case"],x["team"],round(x["variant_function_pp"]-x["current_function_pp"],5)) for x in out])


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("stage",type=Path);run(ap.parse_args().stage)
