"""A single able participant can maintain contact while spending a real charge.
The control still takes two distinct turns. A departing incapacitated companion
is never granted the ability to walk, cast or attend the subsequent battle.
"""

import json
import os
import sys
from pathlib import Path

from strength.adventure.chain_catalog import read, require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.cove_eye_edition import install
from strength.adventure.validation import encode


def extend(parent, target):
    q = read(
        "adventure/adventure-veor.json",
        "/adventureData/0/data/11/entries/4/entries/1/entries/3/entries",
    )
    require(
        "same or a different character" in q[0] and "teleported to the mouth" in q[3],
        "contact source changed",
    )
    files = opened(parent)
    core = "adventure/dismantle.mjs"
    install(
        files,
        core,
        [
            (
                "       if(others.length<2||!fit())return null;",
                "       if(!others.length||!fit())return null;",
            ),
            (
                """          return {touch:k,payer};
       return null;""",
                """          return {touch:k,payer};
       // Keep the two-person handoff if available. The same-turn
       // extension is available only to someone still to act.
       const one=others.find(k=>hands(k)<2&&canPay(k));
       return one?{touch:one,payer:one,single:true}:null;""",
            ),
            (
                "e.at<e.contactAt&&e.contactAt<e.payAt&&e.payAt<e.deadline",
                "e.at<e.contactAt&&(e.single?e.contactAt===e.payAt&&e.touch===e.payer:e.contactAt<e.payAt)&&e.payAt<e.deadline",
            ),
            (
                "'touch turn');return plan(1);",
                "'touch turn');return e.single?plan(0,'free'):plan(1);",
            ),
            (
                "    effect.last=tally();effect.obtained=usable&&fit();",
                """    effect.last=tally();
    // The party does not have to leave a stable ally on the balcony.
    // Never use an absent or unconscious owner's spell slots or attunement.
    const carriers=ids.filter(id=>able(id)&&hands(id)<2);
    const payer=carriers.find(id=>pc(id).slots.slice(6).some(Boolean))??
       carriers.find(id=>id===attuned&&held(id,'rod')&&rod>0);
    const seated=ids.filter(id=>!able(id));
    const still=usable&&!stunned&&payer&&seated.length&&seated.every(id=>pc(id).hp===0&&pc(id).stable&&!pc(id).dead);
    if(still)effect.stableReturn={payer,passengers:seated};
    effect.obtained=!!(usable&&(fit()||still));""",
            ),
            (
                "    if(!effect.obtained)return {halt:true};",
                """    if(!effect.obtained)return {halt:true};
    if(still)return {stable:effect.stableReturn};""",
            ),
            (
                "    for(const id of ids)local.set(id,'entry');note('unreality-ejected',{plane:i,tunnelMouth:`mouth${i}`});",
                """    for(const id of ids)local.set(id,'entry');
    if(i===2&&windowResult?.stableReturn){
      need(ids.every(k=>zone(k)==='mouth2'),'missing traveler');
      for(const k of windowResult.stableReturn.passengers)need(!pc(k).dead&&pc(k).stable&&!pc(k).hp,'unearned recovery');
      note('safe-transfer',{members:ids,party:windowResult.stableReturn});
    }
    note('unreality-ejected',{plane:i,tunnelMouth:`mouth${i}`});""",
            ),
        ],
    )
    install(
        files,
        "adventure/dismantle_policy.mjs",
        [
            (
                "          if(answer.touch){",
                """          if(answer.stable){
            const id=answer.stable.payer;
            if(!tryAction(s,id,'touch'))return 'crown-not-touched';
            const ok=id===rod?tryAction(s,id,'dismantle',{payment:'rod-charge'}):
                [7,8,9].some(rank=>tryAction(s,id,'dismantle',{payment:'eligible-slot',rank}));
            return ok?'waiting-at-mouth':'balcony-payment-unresolved';
          }
          if(answer.touch){""",
            )
        ],
    )
    install(
        files,
        "adventure/field_run.mjs",
        [("'unreality-ejected'", "'unreality-ejected','safe-transfer'")],
    )
    return seal(target, files)


if __name__ == "__main__":
    root = Path(os.environ["PHASE"])
    base = root / "check-g"
    target = root / sys.argv[1]
    target.mkdir()
    addr = json.loads((base / "made.json").read_bytes())
    result = {k: extend(base / v, target).name for k, v in addr.items()}
    print(result)
    (target / "made.json").write_bytes(encode(result))
