"""Run the addressed 3A and 2A cases with other real preparations at their original level."""

import json
import sys
from functools import lru_cache
from pathlib import Path

import branch
import cases
import junction
import library
import play

from strength.adventure.chain_catalog import require
from strength.adventure.continuity_edition import opened, seal
from strength.adventure.validation import encode, verify_bundle
from strength.physical_workers import Job
from strength.storage import checksum

HERE = Path(__file__).parent
edit = junction.edit


def per_session(choice):
    """The strategy side-channel must not outlive an independent actor."""
    return edit(
        choice,
        "  run = { mode, key, initial,",
        "  extra=[];\n  run = { mode, key, initial,",
    )


def new_body(root, src, n):
    f = root / ("five" if n == 5 else "eleven")
    q = f / (f / "ref").read_text()
    verify_bundle(q, q.name)
    data = opened(src)
    prev = json.loads(data["packet.json"])
    v = json.loads((q / "packet.json").read_bytes())
    if "control" in prev:
        v["control"] = prev["control"]
    require(
        set(prev) == set(v)
        and all(
            prev[k] == v[k]
            for k in prev
            if k not in {"partyEdition", "selections", "sources"}
        ),
        "different runtime",
    )
    for key, sel in prev["selections"].items():
        require(v["selections"][key] == sel, "changed original seat")
    for key, sel in v["selections"].items():
        fields = key.split(":")
        old = prev["selections"][":".join([*fields[:4], "0", "0"])]
        p = sel["profile"]
        require(
            sel["identity"] == old["identity"]
            and sel["classFeatures"] == old["classFeatures"]
            and sel["level"] == n
            and not sel["paid"]
            and not sel["stock"]
            and all(
                p[k] == old["profile"][k]
                for k in ("cls", "level", "gear", "slots", "speed", "hp")
            )
            and p["stat"][0] == old["profile"]["stat"][0],
            "different equipment, strength or class",
        )
    if n == 11 or "control" in prev:
        require(
            all(item in prev["sources"] for item in v["sources"]), "unreviewed source"
        )
        v["sources"] = prev["sources"]
    data["packet.json"] = encode(v)
    battle = "adventure/battle-levels.json"
    levels = json.loads((q / battle).read_bytes())
    for k, x in json.loads(data[battle]).items():
        if k == "Ref:5:0:0:0:0":
            levels[k] = x
        require(levels[k] == x, "different battle rule")
    data[battle] = encode(levels)
    # The original four loan and class choices are per seat. Change only the
    # source selection in the membership declaration, before opening the session.
    site = "steading" if n == 11 else "giants"
    file = "adventure/" + site + ".mjs"
    s = (
        edit(
            data[file].decode(),
            "return {id,pick,zone:'town'",
            "return {id,pick:seat(pick,i),zone:'town'",
        )
        if n == 5
        else edit(
            data[file].decode(),
            "const members=data.picks.map((pick,i)=>({id:ids[i],pick,",
            "const members=data.picks.map((pick,i)=>({id:ids[i],pick:seat(pick,i),",
        )
    )
    s = """import {seat} from './seat.mjs';\n""" + s
    data[file] = s.encode()
    data["adventure/seat.mjs"] = (HERE / "seat.mjs").read_bytes()
    if n == 11:
        # The original driver was a single scenario per process. The
        # proposal journal is separate from the pool and the payment ledger.
        # Reset it on admission, NOT on restoration of the second lane.
        choice = "adventure/choice.mjs"
        data[choice] = per_session(data[choice].decode()).encode()
        data["adventure/milestone.mjs"] += (
            b"\nexport function fresh(){components.length=0;}\n"
        )
    return data


def drivers(f, root):
    d = root / "read.mjs"
    r = d.read_text()
    first = "const [folder,raw]=process.argv.slice(2),batch=JSON.parse(raw); let job=batch[0],spec=job.q;"
    r = edit(r, first, "const [folder,raw]=process.argv.slice(2);")
    r = edit(
        r,
        "const {seed,scenario}=spec.q;",
        """const seat=await load('seat');
for(const batch of JSON.parse(raw)){
let job=batch[0],spec=job.q;
seat.open(job.hand); (await load("milestone")).fresh();
const {seed,scenario}=spec.q;""",
    )
    r = edit(
        r,
        "delta.begin(job.mode,seed,12);",
        "delta.begin(job.mode,seed,12);assert.equal(delta.witness().length,0);",
    )
    r = r + "\n}\n"
    s = (f / "observers/s5.mjs").read_text()
    s = edit(
        s,
        "for(const {mode,q,file} of JSON.parse(raw)){",
        """const seat=await load('adventure/seat');
for(const {mode,q,file,hand,policy,brief} of JSON.parse(raw)){process.env.ADVENTURE_RESERVE=policy;seat.consult(brief);
    seat.open(hand);""",
    )
    s = edit(s, "    tape: digest(log),", "    tape:digest(log),full:log,")
    s = edit(
        s,
        "    words:(await load('adventure/draw_scopes')).ledger(h.day),",
        "    choice:seat.witness(h.party),words:(await load('adventure/draw_scopes')).ledger(h.day),",
    )
    # Preserve all historical output in its own digest. Only compare the
    # numerical encounter and decision trace after removing local source notes.
    r = edit(
        r,
        "send(job.file,{q:spec,record,proof,journal:delta.close(),probe:delta.witness(),checks});",
        """const answer=seat.road({q:spec,record,proof,journal:delta.close(),probe:delta.witness(),checks},t.party,history,decision,x.state);
send(job.file,answer);""",
    )
    s = edit(
        s,
        "  const begin = start(h);",
        "  const begin = start(h);seat.assertBrief(h.party,process.env.ADVENTURE_RESERVE);",
    )
    s = edit(
        s,
        "  const prior={at:early.at",
        "  const beforeLength=h.referee.registry.history.length;\n  const prior={beforeLength,at:early.at",
    )
    s = edit(
        s,
        "send(file,{q,record,journal:delta.close()});",
        "send(file,seat.town({q,record,journal:delta.close()},policy));",
    )
    s = edit(s, "    last:{", "    ...(q.control?{}:{last:{")
    s = edit(
        s,
        "shifts:h.referee.registry.shifts(),unitRolls:",
        "shifts:h.referee.registry.shifts()}),unitRolls:",
    )
    return {"3A": r, "2A": s}


def setup(f, root, store):
    cases.restrict(store)
    store.mkdir()
    j = store / "roads"
    spec = junction.prepare(f, j)
    drivers0 = drivers(f, j)
    v = {}
    signed = {}
    for day, ids in [
        ("3A", list(range(500, 516)) + list(range(556, 572))),
        ("2A", list(range(192))),
    ]:
        rows, _ = library.validate(f, day, branch.CACHE)
        for unit in sorted({rows[i]["unit"] for i in ids}):
            raw = j / spec["warm"] if day == "3A" else f / unit
            m = new_body(root, raw, 11 if day == "3A" else 5)
            src = seal(store, m)
            final = cases.setup_town(src, store) if day == "2A" else src
            v[unit] = final.name
        file = store / (day + ".mjs")
        file.write_text(drivers0[day])
        signed[day] = checksum(file)
    (store / "setup.json").write_bytes(encode({"units": v, "driver": signed}))


def task(root, day, unit, inputs, label):
    script = root / (day + ".mjs")
    s = play.read(root / "setup.json")
    require(checksum(script) == s["driver"][day], "driver changed")
    args = ["node", "--v8-pool-size=1", str(script), str(root / s["units"][unit])]
    if day == "2A":
        args.append(day)
    args.append(encode(inputs).decode())
    return Job(
        str(label),
        args,
        env={
            "CARE_SCOPE": "reach",
            "DRAW_RULE": "separate",
            "DRAW_CHECK": "clean",
            "VERIFY_TERRAIN": "no",
            "UV_THREADPOOL_SIZE": "1",
        },
        timeout=600,
    )


@lru_cache(12)
def offers(edition):
    # This predicts only the pre-departure declaration. The native session
    # independently verifies the real spell list and slots before turn one.
    selections = play.read(edition / "packet.json")["selections"]
    choices = set()
    for card in selections.values():
        p = card["profile"]
        if (
            card["identity"] == "Cleric"
            and {"Aid", "Healing Word"} <= set(p["known"])
            and p["slots"][0] > 0
            and p["slots"][1] > 0
        ):
            choices.add(card["family"])
    return frozenset(choices)


def config(row, i, hand, policy, label, edition):
    if row["day"] == "2A":
        mode = "parent"
        pressure = policy == "brief" and (
            row["request"]["control"] or hand[1] not in offers(edition)
        )
        plan = "last" if pressure else "spend"
    else:
        mode = policy
        plan = "none"
    return {
        "brief": policy == "brief",
        "hand": hand,
        "q": row["request"],
        "mode": mode,
        "skip": True,
        "policy": plan,
        "file": str(label),
    }


if __name__ == "__main__":
    require(
        sys.argv[1] == "setup", "use setup with the case archive, cards and destination"
    )
    setup(*map(Path, sys.argv[2:]))
