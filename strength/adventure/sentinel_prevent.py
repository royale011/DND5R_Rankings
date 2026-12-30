"""A visible, identified conduit and an informed dispel are distinct conditions."""

import sys
from pathlib import Path

from . import rejoin, roving, vault_confirm, vault_repeat
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode

HERE = Path(__file__).parent
PARENT = vault_confirm.PARENT


def build(root):
    prior = vault_confirm.build(root)
    require(prior.name == PARENT, "wrong guard shift")
    f = opened(prior)
    f["prevention.json"] = encode(
        [
            read(roving.BOOK, roving.ZONE + "/5/entries/6/entries/4"),
            read("spells/spells-xphb.json", "/spell/103"),
        ]
    )
    mark = "            notes('relay-briefing',{actor:id});"
    change(
        f,
        "doomvault.mjs",
        [
            (
                mark,
                mark
                + """
            if(proposal.lesson){
              observe(ctx,id,[{sense:'hearing',subject:'dread-warrior',predicate:'early-dispel',value:true}],ref('introduction'));
              notes('lesson',{actor:id,how:'additional information'});
            }""",
            )
        ],
    )
    a = "doomvault_approach.mjs"
    mark = "  function varWarning(){"
    change(
        f,
        a,
        [
            (mark, (HERE / "sentinel_prevent.js.inc").read_text() + "\n" + mark),
            (
                "    const live=incoming.filter(i=>kind(i)==='Dread Warrior'&&able(i));",
                """    const live=incoming.filter(i=>kind(i)==='Dread Warrior'&&able(i)&&!heldOff(i));""",
            ),
            (
                "    installSpread(adapters,mutation,yes);",
                "    installSpread(adapters,mutation,yes);\n    installPrevention(adapters,mutation,yes);",
            ),
            (
                "    relayThreat:w.known(id)",
                "    prevent:aware(id),\n    relayThreat:w.known(id)",
            ),
        ],
    )
    mark = "      const darts=a.find(is('cast-dart-spread'));"
    change(
        f,
        "doomvault_approach_policy.mjs",
        [
            (
                mark,
                """      if(id==='wizard'&&v.visible.prevent&&group.length===1){
        const block=a.find(is('cast-prevent',{target:group[0].id,rank:5,route:'slot'}));
        if(block)return block;
      }
"""
                + mark,
            )
        ],
    )
    return seal(root / "vault", f)


def driver():
    return (
        vault_repeat.driver()
        .replace("proposal:{retry:q.retry", "proposal:{lesson:q.lesson,retry:q.retry")
        .replace(
            " return {q,darts,",
            """ const lessons=r.history.filter(e=>['lesson','precaution','covered-warrior'].includes(e.kind));
 return {q,lessons,darts,""",
        )
    )


def cases(records):
    from . import conduit_report

    _, _, s = conduit_report.source_records(records)
    selected = {(x["mode"], x["retry"]) for x in s if x["screen"]}
    require(len(selected) == 34, "wrong cohort")
    # The entire spectrum of prior results, including all nine deliveries.
    for gen in (vault_repeat, vault_confirm):
        for q in gen.cases(records):
            if q["chosen"] == "rested" and (q["lane"], q["retry"]) in selected:
                for informed in (False, True):
                    yield q | {"lesson": informed}


if __name__ == "__main__":
    work = Path(sys.argv[1])
    path = build(work)
    print(path.name, digest(driver()), flush=True)
    rejoin.execute(
        work,
        int(sys.argv[2]),
        path,
        driver(),
        "prevention",
        list(cases(rejoin.frozen())),
    )
