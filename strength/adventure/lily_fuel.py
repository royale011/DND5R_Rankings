"""Matched full T16 outcomes and a deliberately unpaid post-battle control, never eligible."""

import json
import sys
from collections import Counter
from itertools import product
from pathlib import Path

from strength.adventure import lily_rights
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import encode

if __package__:
    from . import lily_aim as study
    from . import lily_aim_report as former
else:
    import lily_aim as study
    import lily_aim_report as former

PUBLIC = ROOT / "docs/work-notes/lily-fuel-20261227"
ARMS = ("edge", "oneDie", "twoDice")
IDS = (0, 337)


def instrument(name):
    require(name in ARMS, "invalid comparison")

    def extend(volume, script, folder):
        dest, d = study.inputs(name)(volume, script, folder)
        patch = lily_rights.prior.sim.race.sim.patch
        patch(
            d,
            [
                (
                    "const output = [];",
                    """const output = [],links=[];let back=null,start=null,events=[],toll=0;""",
                ),
                (
                    "    const y = room.encounter(",
                    """    const clone=structuredClone(body);
    start=body.map(p=>[p.status??'alive',p.hp,p.dice?.length??0,p.slots??[],p.stock??{}]);
    const y = room.encounter(""",
                ),
                (
                    "    trail = trace(y, cards, ep, engine, seed, road);",
                    """    trail = trace(y, cards, ep, engine, seed, road);
    events=y.trace.filter(e=>e[1]==='backlash'||e[1]==='destroy').slice(0,5).map(e=>e.slice(1,5));
    let charged=0;
    for(const [j,q] of clone.entries()){
      if (q.status==='dead'||q.dice.length===cards[j].dice.length)continue;
      assert.ok(cards[j].levels.Artificer===5 && cards[j].proof==='8700614707cdbc2aa7a51ec18f6890be03991b62b7a02a0b2a4b183a3280dbdf');
      charged+=cards[j].dice.length-q.dice.length;
      q.dice=cards[j].dice.slice();
    }
    toll=charged;
    if(charged){
       const rec=room.encounter(cards,clone,{...site,policy:'cooperate'},seed,action,log);
       back=trace(rec,cards,ep,engine,seed,road);
    }else back=trail;""",
                ),
                (
                    "        ep = null;",
                    "        ep = null;back=null;start=null;events=[];toll=0;",
                ),
                (
                    "        const amount = trail?.equal ?? 0;",
                    """        const amount = trail?.equal ?? 0;
        const charge={};aim.finish(charge);
        const end=t=>[t?.equal??0,t?.fourth??0,t?.freed??0,t?.hitDice??0,t?.injury??0,t?.attempts??0,t?.spells??0];
        links.push({i,mode,wave,seed,who:entry.key,fuel:charge.fuel,arrived:charge.arrived,own:charge.selfBoosts,cast:charge.shatterSelf,
        entered:ep.entered,local:ep.local,dead:ep.dead,down:ep.down,rounds:ep.rounds,slots:ep.spent,missing:ep.hpLost??0,
        body:hash(start),arrivals:start?.map(z=>z[1])??[],events,toll,atDoor:ep.intro.at,after:end(trail),unpaid:end(back)});""",
                ),
                (
                    "writeFileSync(out, JSON.stringify(output)",
                    "writeFileSync(out+'.paired',JSON.stringify(links),{flag:'wx'});writeFileSync(out, JSON.stringify(output)",
                ),
            ],
        )
        return dest, d

    return extend


def run(people, volume, doses, work, n, name, seed=53000000):
    study.lily_deal.run(
        people,
        volume,
        doses,
        work,
        n,
        focus=IDS,
        seed=seed,
        sets=1,
        overlay=instrument(name),
    )


DIVERGENCES = 26


def load(folder, name):
    q = {}
    for f in sorted(folder.glob("*.part.paired")):
        for row in json.loads(f.read_bytes()):
            k = row["mode"], row["i"], row["who"], row["seed"]
            require(
                k not in q
                and row["arrived"] == row["toll"] <= row["fuel"]
                and row["own"] <= row["cast"],
                "bad recovery",
            )
            if not row["toll"]:
                require(row["after"] == row["unpaid"], "free change")
            for end in ("after", "unpaid"):
                score, cleared, freed, used, _damage, _tries, _slots = row[end]
                require(
                    0 <= freed <= cleared <= row["local"] <= row["entered"] <= 1
                    and 0 <= score <= 48
                    and score % 12 == (-9 * (cleared - freed)) % 12
                    and used + (row["fuel"] if end == "after" else 0) <= 20,
                    "bad end",
                )
            if name == "edge":
                require(not row["fuel"], "extra dice")
            q[k] = row
    require(len(q) == 3432, "wrong paired cohort")
    return q


def data_tables(paths, old):
    totals = []
    changed = []
    initial = set()
    for v in data(old / "cards.csv.gz"):
        if int(v["i"]) in IDS and v["policy"] in ARMS:
            initial.add(
                (
                    v["policy"],
                    v["mode"],
                    v["card"],
                    int(v["batch"]),
                    int(v["equal"]),
                    int(v["dead"]),
                    int(v["healingDice"]),
                    int(v["fuel"]),
                    int(v["freed"]),
                )
            )
    seen = set()
    for start in (53000000, 56000000):
        groups = {name: load(paths[start, name], name) for name in ARMS}
        origin = groups["edge"]
        require(
            all(t.keys() == origin.keys() for t in groups.values())
            and not seen.intersection(origin),
            "unpaired or overlapping",
        )
        seen.update(origin)
        for name, group in groups.items():
            output = {}
            for key, x in sorted(group.items()):
                m, i, proof, seed = key
                b = x["wave"]
                y = origin[key]
                require(
                    seed - start - b * 100000 in range(286)
                    and b in (1, 2)
                    and y["atDoor"] == x["atDoor"]
                    and y["entered"] == x["entered"]
                    and y["local"] == x["local"],
                    "different door",
                )
                for wave in (0, b):
                    tag = (m, i, proof, wave)
                    count = output.setdefault(tag, Counter())
                    left = y["after"]
                    before = x["unpaid"]
                    paid = x["after"]
                    count.update(
                        {
                            "n": 1,
                            "entered": x["entered"],
                            "dead": x["dead"],
                            "down": x["down"],
                            "fuel": x["fuel"],
                            "paid": x["toll"],
                            "personal": x["own"],
                            "hits": x["cast"],
                            "healing": paid[3],
                            "missing": x["missing"],
                            "rounds": x["rounds"],
                            "slower": int(x["rounds"] > y["rounds"]),
                            "quicker": int(x["rounds"] < y["rounds"]),
                            "equal": paid[0],
                            "freed": paid[2],
                            "better": int(paid[0] > left[0]),
                            "worse": int(paid[0] < left[0]),
                            "feeChanged": int(before != paid),
                            "feeChangedScore": int(before[0] != paid[0]),
                            "fightOnly": before[0] - left[0],
                            "feeOnly": paid[0] - before[0],
                            "total": paid[0] - left[0],
                        }
                    )
                if len({left[0], before[0], paid[0]}) > 1 or y["dead"] != x["dead"]:
                    changed.append(
                        {
                            "start": start,
                            "seed": seed,
                            "mode": m,
                            "i": i,
                            "card": proof,
                            "arm": name,
                            "base": left[0],
                            "unpaid": before[0],
                            "paid": paid[0],
                            "beforeRounds": y["rounds"],
                            "afterRounds": x["rounds"],
                            "deadChange": x["dead"] - y["dead"],
                            "beforeHP": str(y["arrivals"]),
                            "afterHP": str(x["arrivals"]),
                            "prior": str(y["events"]),
                            "later": str(x["events"]),
                            "rankEligible": False,
                        }
                    )
            for (m, i, proof, b), t in sorted(output.items()):
                require(
                    t["n"] == (286 if b else 572)
                    and t["total"] == t["fightOnly"] + t["feeOnly"],
                    "missing episode",
                )
                if start == 53000000 and b:
                    initial.remove(
                        (
                            name,
                            m,
                            proof,
                            b,
                            t["equal"],
                            t["dead"],
                            t["healing"],
                            t["fuel"],
                            t["freed"],
                        )
                    )
                totals.append(
                    dict(
                        start=start,
                        arm=name,
                        mode=m,
                        i=i,
                        card=proof,
                        batch=b,
                        **t,
                        rankEligible=False,
                    )
                )
    require(not initial, "not reproduced")
    return {"costs": totals, "differences": changed}


def witness(old):
    return {
        "rankEligible": False,
        "input": sha((old / "evidence.json").read_bytes()),
        "source": sha(Path(__file__).read_bytes()),
    }


def build(paths, out, old):
    require(
        not out.exists()
        and all(
            not v.resolve().is_relative_to(ROOT.resolve())
            for v in (*paths.values(), out)
        ),
        "new output",
    )
    parts = data_tables(paths, old)
    out.mkdir()
    meta = witness(old)
    meta["tables"] = [save(out, k, v) for k, v in parts.items()]
    (out / "evidence.json").write_bytes(encode(meta))
    print([len(x) for x in parts.values()])


def verify():
    former.verify()
    meta = json.loads((PUBLIC / "evidence.json").read_bytes())
    items = meta.pop("tables")
    require(
        meta == witness(former.PUBLIC)
        and [t[:2] for t in items]
        == [["costs.csv", 108], ["differences.csv", DIVERGENCES]],
        "invalid amount",
    )
    for f, n, h in items:
        require(
            n == len(data(PUBLIC / f)) and sha((PUBLIC / f).read_bytes()) == h,
            "wrong observations",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, work, out = map(Path, sys.argv[1:6])
        require(
            not work.exists() and not work.resolve().is_relative_to(ROOT.resolve()),
            "external runs only",
        )
        work.mkdir()
        folders = {}
        for start, k in product((53000000, 56000000), ARMS):
            target = work / (str(start) + "-" + k)
            run(people, volume, doses, target, int(sys.argv[6]), k, start)
            folders[start, k] = target
        build(folders, out, former.PUBLIC)
