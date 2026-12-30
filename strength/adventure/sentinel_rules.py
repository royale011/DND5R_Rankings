"""Hold the patrol fixed, vary precisely one ruling or response at a time."""

import json
import sys
from pathlib import Path

from . import conduit_report, rejoin, sentinel_follow, sentinel_prevent
from . import sentinel_channel as contact
from .chain_catalog import read, require
from .continuity_edition import opened, seal
from .convoy_edition import change
from .validation import digest, encode


def build(work):
    original = sentinel_follow.build(work)
    require(
        original.name
        == "86d53aca3665945269556315d05201f9c4e9585226b426e0d70341ef2cad2027",
        "different follow-up",
    )
    f = opened(original)
    f["stability.json"] = encode(read("variantrules.json", "/variantrule/212"))
    change(
        f,
        "doomvault.mjs",
        [
            (
                "if(a.stable){a.stable=false;a.failures=0;a.successes=0;}",
                """if(a.stable){
            // A previous assessment and its scheduled wake no longer apply.
            // The new medical status must be checked in person.
            const oldDue=lifeRecovery.get(h.id)??null;
            lifeRecovery.delete(h.id);
            for(const history of examined.values())history.delete(h.id);
            notes('lost-stability',{actor:h.id,by:h.by,amount:h.amount,oldDue});
            a.stable=false;a.failures=0;a.successes=0;
          }""",
            ),
            (
                "lifeRecovery.set(id,due);",
                """lifeRecovery.set(id,due);
          if(clock()>=14436)notes('new-recovery',{actor:id,due});""",
            ),
        ],
    )
    return seal(work / "vault", f)


def driver():
    return contact.driver().replace(
        " return {q,contest,",
        """ const patients=r.history.filter(e=>['lost-stability','new-recovery'].includes(e.kind));
 return {q,patients,contest,""",
    )


def covered(v):
    # Alive at the instant after round three, before new damage could land.
    living = {"west-" + str(i) for i in range(1, 5)}
    for h in v["hitsWest"]:
        if h["at"] < 14436 and h["after"]["dead"]:
            living.discard(h["id"])
    return living


def cases(inputs, protected):
    # First replicate the competing reading of the chapter: a warrior
    # survives, even though access through that creature is temporarily blocked.
    for q in sentinel_prevent.cases(inputs):
        if q["lesson"] and covered(protected(digest(q))):
            yield contact.trials(q, "guard", True)
    for q in variations(inputs):
        if q["proxy"] != "one":
            yield q


def variations(inputs):
    _, _, cohort = conduit_report.source_records(inputs)
    sub = {(x["mode"], x["retry"]) for x in cohort if x["screen"] and x["observedLink"]}
    from . import vault_report
    from .captive_report import data

    multiple = {
        (e["mode"], int(e["retry"]))
        for e in data(vault_report.PUBLIC / "alarm.csv.gz")
        if e["group"] in ("repeats", "confirm")
        and e["chosen"] == "rested"
        and int(e["retry"]) > 0
        and int(e["linked"]) > 1
    }
    require(len(multiple) == 28, "changed multiple links")
    for q in contact.cases(inputs):
        if q["proxy"] != "guard":
            continue
        yield q | {"proxy": "expend"}
        if (q["lane"], q["retry"]) in multiple:
            yield q | {"proxy": "one"}
        if (q["lane"], q["retry"]) in sub:
            for option in ("remote", "resist", "once", "book"):
                yield q | {"proxy": option}


def run(work, n):
    path = build(work)

    def load(key):
        return json.loads((work / "prevention" / (key + ".json")).read_bytes())

    jobs = list(cases(rejoin.frozen(), load))
    print(path.name, len(jobs), flush=True)
    rejoin.execute(work, n, path, driver(), "responses", jobs)


if __name__ == "__main__":
    run(Path(sys.argv[1]), int(sys.argv[2]))
