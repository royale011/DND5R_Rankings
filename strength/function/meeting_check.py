"""True within-day task ordering and score projection on the signed central Warlord career."""
import argparse
from pathlib import Path
import math
from .store import FunctionStore
from strength.storage import write_json


def run(stage):
    key="base:Warlord/KT-CLL";snapshots=[]
    with FunctionStore(stage) as s:
        for team in ("mixed","bard"):
            old=s.current_score_terms(key,12,"standard",team)
            for sequence,rest in ((["arcane_council","harbour"],"printed"),(["harbour","arcane_council"],"printed"),(["harbour","arcane_council"],"none"),
                                  (["arcane_council","harbour"],"long"),(["harbour","arcane_council"],"long")):
                change={"scenes":[{"op":"order","id":"day.12","parameters":{"encounters":sequence,"rest_between":rest}}]}
                r=s.replay(change,identity=key,level=12,environment="standard",team=team)
                if r["status"]!="complete" or len(r["score_terms"])!=109:raise ValueError(("within-day replay did not close",r["missing"]))
                by={k["term_id"]:k for k in r["score_terms"]}
                d={k["term_id"]:by[k["term_id"]]["raw_seat_pp"]-k["raw_seat_pp"] for k in old}
                if any(abs(x)>2e-8 for kind,x in d.items() if kind!="day.12"):raise ValueError("unrelated goal moved")
                if sequence[0]=="arcane_council" and rest=="printed" and max(map(abs,d.values()))>2e-8:raise ValueError("published encounter order did not reproduce")
                snapshots.append({"team":team,"order":sequence,"rest_between":rest,"change":change,"observations":r["outcomes"],
                                  "task_pp":by["day.12"]["raw_seat_pp"],"difference_pp":d["day.12"],
                                  "total_function_pp":math.fsum(x["contribution_pp"] for x in r["score_terms"]),
                                  "cap_start":r["tier_gates"][0]["cap_start_score"],"other_terms_unchanged":108})
    write_json(Path(stage)/"function-within-day-controls.json",{"identity":key,"level":12,"confirmations":[870251,431887],"each":512,"measurements":snapshots})
    print([(x["team"],x["order"][0],x["rest_between"],x["difference_pp"]) for x in snapshots])


if __name__=="__main__":
    ap=argparse.ArgumentParser();ap.add_argument("stage",type=Path);run(ap.parse_args().stage)
