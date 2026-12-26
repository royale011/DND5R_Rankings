"""Close only witnessed parts. Missing strategies, conditional paths and trial measures stay out of releases."""

import gzip
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from strength.adventure import grid_policy as grid
from strength.adventure import sanctuary_branch as branch
from strength.adventure import sanctum_study as study
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.cordon_grants import roll
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

if __package__:
    from . import sanctum_routes as route
else:
    import sanctum_routes as route

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/sanctum-20261226"
WATCH = study.watch
SUBS = ("Fighter", "Rogue", "Cleric", "Wizard", "original")
N = len(study.SEEDS)
FOLLOW = ("printed", "handoff", "switch", "escape-quarter")
COLUMNS = ("grid", "policy", "custody", "replace", "wave")


def code():
    files = [
        Path(m.__file__)
        for m in (
            route,
            route.assist,
            route.roster,
            study,
            study.combat,
            WATCH,
            branch,
            grid,
        )
    ]
    files.extend(
        (
            Path(__file__),
            study.combat.FILE,
            HERE / "sanctum_trail.mjs",
            HERE / "sanctum_bridge.py",
        )
    )
    files.extend(
        route.ed.HERE / name
        for name in (
            "continuity_field.mjs",
            "outpost_gate.mjs",
            "grid_geometry.mjs",
            "continuity_driver.mjs",
        )
    )
    return {p.name: sha(p.read_bytes()) for p in files}


def premises():
    out = []
    for strategy in WATCH.Custody:
        for suspects in (False, True):
            order = WATCH.Intent(strategy, 0, suspects=suspects)
            for see, force in ((False, False), (True, False), (True, True)):
                if not order.present and (see or force):
                    continue
                result = WATCH.opening(order, observed_post=see, attempts_anyway=force)
                out.append(
                    {
                        "order": strategy.value,
                        "priorSuspicion": suspects,
                        "present": len(order.present),
                        "owner": order.owner,
                        "kasNotices": see,
                        "attemptDespitePost": force,
                        "opening": result,
                        "earnedAtPlan": 0,
                        "rankEligible": False,
                    }
                )
    return out


def geometry(mode, label, group):
    require(group and len(group) == N, "different independent samples")
    costs = WATCH.geometry(mode)
    reverse = WATCH.walk(mode, tuple(reversed(WATCH.PATH)))
    grid.consistent(
        reverse[-1] == costs[-1] and costs[-1] == (55 if mode == "square" else 65),
        "door distance",
    )
    for u in WATCH.POSTS:
        prefix = (u, *WATCH.PATH)
        grid.consistent(
            WATCH.walk(mode, prefix)[-1]
            == WATCH.walk(mode, tuple(reversed(prefix)))[-1],
            "different return cost",
        )
    for step in group:
        end, feet = step
        if end in ("theft", "departed-empty"):
            grid.consistent(feet == costs[-1], "door not reached")
        if end == "contained":
            grid.consistent(feet in costs[:-1] and feet <= 40, "wall after departure")


def incoming(row, mode, key):
    before, after = row
    if after is None:
        require(not before["ready"], "lost departure")
        return
    seed, _line, _plan, _slot, _cause = key
    crew = before["crew"]
    names = [p["id"] for p in crew]
    require(
        before["ready"]
        and after["witness"] == digest([mode, key, before])
        and all(p["hp"] > 0 for p in crew)
        and after["secret"] == names
        and after["atReply"] == before["seconds"] + 13,
        "unknown or unpaid arrival",
    )
    if "slot" not in after:
        require(names[3] == "Ref" and after["stop"] == "no-group-spell", "missing cast")
        return
    paid = crew[3]["slots"].copy()
    n = next(i for i, v in enumerate(paid) if i >= 4 and v)
    paid[n] -= 1
    require(
        names[3] == "Wizard" and n + 1 == after["slot"] and paid == after["remaining"],
        "fifth level or higher",
    )
    require(len(after["attempts"]) == 4, "absent companion")
    for name, attempts, v in zip(
        names, after["attempts"], after["hidden"], strict=True
    ):
        c = study.combat.cards()[name]
        vals = [
            max(
                10 if name == "Rogue" and c["trained"] else 1,
                roll(seed, 20, "outlook-hide", name, k + 1),
            )
            + c["stealth"]
            for k in range(attempts)
        ]
        require(
            1 <= attempts <= 100
            and vals[-1] == v >= 15
            and all(x < 15 for x in vals[:-1]),
            "not first known success",
        )
    if "phases" not in after:
        require(
            after.get("stop") == "direction-open"
            and len(after["checks"]) == 4
            and max(t[-1] for t in after["checks"]) < 20,
            "no supported trail",
        )
        return
    require(
        after["checks"][-1][2] >= 20
        and after["entry"] > before["seconds"]
        and after["entry"] < after["expires"],
        "direction or time",
    )
    for label in ("phases", "walk"):
        require(len(after[label]) == 5, "missing phase")
        for reached, at, hp, damage, receipt in after[label]:
            fresh = [p["hp"] for p in crew]
            for k, name, prior, d, remaining, die, veil in damage:
                i = names.index(name)
                require(
                    fresh[i] == prior and remaining == max(0, prior - d),
                    "replaced injury",
                )
                if die is not None:
                    require(
                        name == "Wizard"
                        and d
                        and die == roll(seed, 20, "outlook-concentration", k, name, 0)
                        and veil
                        == bool(
                            remaining
                            and die + study.combat.cards()[name]["save"][2]
                            >= min(30, max(10, d // 2))
                        ),
                        "concentration",
                    )
                fresh[i] = remaining
            require(
                hp == fresh
                and len(receipt) == 64
                and after["entry"] < at < after["expires"]
                and (not reached or all(hp)),
                "unverified phase",
            )


def load_trail(path):
    info = json.loads((path / "trail.json").read_bytes())
    verified = code()
    require(
        info["limit"] == N
        and all(
            info["code"][p] == verified[p]
            for p in (
                "sanctum_routes.py",
                "sanctum_rescue.py",
                "sanctum_roster.py",
                "sanctum_trail.mjs",
            )
        ),
        "wrong continuation",
    )
    rows = {}
    for mode in grid.MODES:
        trace = info["runs"][mode]
        data = json.loads(gzip.decompress((path / (mode + ".gz")).read_bytes()))
        require(
            trace["records"] == digest(data)
            and len(data) == trace["count"]
            and trace["audit"]["checks"]
            == 10 * sum(route.subset(k) and bool(b) for k, a, b in data)
            > 0,
            "incomplete sample",
        )
        for k, a, b in data:
            incoming((a, b), mode, k)
            name = (mode, *k)
            require(name not in rows, "duplicate continuation")
            rows[name] = (a, b)
    return info, rows


def waves(i):
    return ("all", "a" if i < N // 2 else "b")


def is_live(label, slot):
    return label in ("printed", "handoff", "escape-quarter") or (
        label == "switch" and slot == -1
    )


def witnessed(seed, post, record, label, index):
    # Only under the explicit conditions of a real flight toward the redoubt,
    # a readable imprint left by Kas and line of sight from the cliff foot.
    # Wind-borne combat or an unexplained compass bearing will not suffice.
    reached, at, _hp, _damage, _receipt = record[label][index]
    checks = record["tracks" if label == "phases" else "walkTracks"][index]
    require(len({c[0] for c in checks}) == len(checks), "repeated search")
    witness = None
    for who, sec, feet, die, total in checks:
        card = study.combat.cards()[who]
        floor = 10 if who == "Rogue" and card["survivalTrained"] else 1
        require(
            who in record["order"]
            and record["entry"] <= sec < at
            and feet == 25
            and die == roll(seed, 20, "west-sign", who)
            and total == max(die, floor) + card["survival"],
            "unverified clue",
        )
        if reached and total >= 16 and witness is None:
            witness = branch.Trail(
                who, "footprints", post["seconds"], record["entry"], sec, at, True
            )
    if witness is None:
        return False
    event = branch.Sanctuary(
        False, None, False, True, False, bool(record["secret"]), witness
    )
    require(
        event.followed and event.measure().low == 1 and event.measure(False) is None,
        "unjustified chase",
    )
    return True


def concatenate(seed, mode, line, plan, slot, end, row, tail):
    b, t = tail or (None, None)
    require(bool(b) == (end in ("theft", "departed-empty")), "lost branch")
    if b:
        require(
            b["source"] == (digest(row) if row else digest(b["crew"])), "different loss"
        )
    early = end == "spoke"
    proved = 5 * early
    events = Counter(
        starts=1,
        spoke=int(early),
        departed=int(end == "departed-empty"),
        stolen=int(end == "theft"),
    )
    if b:
        events.update(
            down=int(bool(b["down"])),
            ready=int(b["ready"]),
            afterDeaths=sum(x["dead"] for x in b["crew"]),
            healing=sum(s[2] == "Healing Word" for s in b["journal"]),
            wish=sum(s[2] == "Wish" for s in b["journal"]),
            medicine=sum(s[2] == "medicine" for s in b["journal"]),
            wait=int(any(s[2] == "wait" for s in b["journal"])),
            waitReady=int(b["ready"] and any(s[2] == "wait" for s in b["journal"])),
        )
    if t:
        events["secret"] = int(bool(t["secret"]))
        if t.get("stop"):
            events[t["stop"]] += 1
        else:
            events["attempted"] += 1
            events["higher"] += int(t["slot"] > 5)
            for label in ("phases", "walk"):
                count = sum(a[0] for a in t[label])
                events[label + "Hits"] = sum(bool(a[3]) for a in t[label])
                events[label + "Complete"] += count
                if end == "theft":
                    events[label + "Stolen"] += count
                    if label == "phases":
                        proved += count
                else:
                    require(type(row[3]) is int and row[7][row[3]][1] > 0, "lost staff")
                    valid = sum(witnessed(seed, b, t, label, i) for i in range(5))
                    events[label + "Empty"] += valid
                    events[label + "Unconfirmed"] += count - valid
    events["withoutEmpty"] = proved
    events["primary"] = proved + events["phasesEmpty"]
    events["walkPrimary"] = 5 * early + events["walkStolen"] + events["walkEmpty"]
    require(
        0 <= proved <= events["primary"] <= 5 and 0 <= events["walkPrimary"] <= 5,
        "double-counted",
    )
    if early:
        require(
            branch.Sanctuary(False, None, True, True, True, None).measure().low * 10
            == 7,
            "wrong scope",
        )
    elif end == "theft":
        got = True if events["secret"] else None
        state = branch.Sanctuary(
            True, True if proved == 5 else None, False, False, False, got
        )
        require(
            state.measure().low * 10 == 7 * (proved == 5) + 3 * bool(got),
            "wrong secret",
        )
    return events


def fixed(d):
    return dict(zip(COLUMNS, d, strict=True))


def effects(counts):
    # All quantities are paired counts of observed receipts. A missing action
    # remains unresolved, including one which would replace a missing caster.
    output = []
    for k, who in sorted(counts.items()):
        mode, line, plan, sub, wave = k
        if sub == "original":
            continue
        p = counts[mode, line, plan, "original", wave]
        n = p["starts"]
        require(n == who["starts"] == (N if wave == "all" else N // 2), "wrong count")
        output.append(
            {
                **fixed(k),
                "starts": n,
                "earlyA": p["spoke"],
                "earlyB": who["spoke"],
                "earlyDelta": p["spoke"] - who["spoke"],
                "lateA": p["phasesStolen"] // 5,
                "lateB": who["phasesStolen"] // 5,
                "fivePerSeed": n * 5,
                "confirmedA": p["primary"],
                "confirmedB": who["primary"],
                "openA": n * 5 - p["primary"],
                "openB": n * 5 - who["primary"],
                "minNet": p["primary"] - n * 5,
                "maxNet": n * 5 - who["primary"],
                "withoutEmptyA": p["withoutEmpty"],
                "withoutEmptyB": who["withoutEmpty"],
                "walkA": p["walkPrimary"],
                "walkB": who["walkPrimary"],
                "rankEligible": False,
            }
        )
    return output


def compare(root, contacts, trail, out):
    if __package__:
        from . import sanctum_bridge as bridge
    else:
        import sanctum_bridge as bridge
    require(
        not out.resolve().is_relative_to(ROOT.resolve())
        and (contacts / "inputs.txt").read_bytes() == encode(study.stamp()),
        "external report and current stamp required",
    )
    require(not root.resolve().is_relative_to(ROOT.resolve()), "external cache")
    out.mkdir()
    sheets, legs = bridge.compare(root, contacts, trail)
    study.combat.cards()
    branch.checked()
    meta, arrivals = load_trail(trail)
    summary = defaultdict(Counter)
    totals = defaultdict(Counter)
    marks = defaultdict(Counter)
    batch = {m: defaultdict(list) for m in grid.MODES}
    hashes = []
    book = []
    examples = set()
    nb = 0
    abilities = (
        "relay",
        "stepped",
        "secured",
        "dropped",
        "caught",
        "legendMove",
        "shift",
        "opportunity",
        "wish",
        "knockout",
        "staffHit",
    )
    for i in range(N):
        seed, records = route.source(contacts, i)
        hashes.append(
            {"seed": seed, "allCases": len(records), "digest": digest(records)}
        )
        seen = set()
        original = {}
        for (line, q), v in zip(route.CASES, records, strict=True):
            mode, plan, slot = q.mode, q.plan, q.substitute
            name = SUBS[slot]
            why, _turn, hp, owner, said, acts, order, crew, gone, posts, last = v
            batch[mode][line, plan, slot].append((why, gone))
            require(
                why in study.OUTCOMES and (line, plan, slot, mode) not in seen,
                "unknown trial",
            )
            seen.add((line, plan, slot, mode))
            require(
                len(crew) == 4
                and len({tuple(t) for t in posts}) == 4
                and [p[0] for p in crew]
                == [
                    nm if j != slot else "Ref"
                    for j, nm in enumerate(study.combat.PARTY)
                ],
                "wrong seat",
            )
            require(
                sorted(order) == ([*range(5)] if q.onwatch is None else [q.onwatch, 4])
                and last in order,
                "wrong initiative",
            )
            if why == "spoke":
                require(
                    said
                    and all(crew[j][1] > 0 for j in said)
                    and type(owner) is int
                    and crew[owner][1] > 0
                    and hp == 21
                    and acts.get("knockout") == 1,
                    "unconfirmed victory",
                )
            if why == "theft":
                require(owner == "Kas" and not said, "two owners")
            mark = dict(
                starts=1,
                dead=sum(p[2] for p in crew),
                down=sum(p[1] == 0 for p in crew),
                relayed=int(bool(acts.get("relay"))),
                slots=sum(len(p[9]) for p in crew),
                **{k: acts.get(k, 0) for k in abilities},
            )
            if (
                mode == "square"
                and slot == -1
                and (
                    line in ("handoff", "borrow", "escape-quarter")
                    or line.startswith("alone-")
                )
                and (line, plan, why) not in examples
            ):
                examples.add((line, plan, why))
                check, sequence = study.run_one(q, seed, True)
                require(encode(check) == encode(v), "different replay")
                book.append([seed, line, plan, why, sequence, v])
            for wave in waves(i):
                c = summary[mode, line, plan, name, wave]
                c[why] += 1
                c.update(mark)
                if slot != -1 and (line, plan, -1, mode) in seen:
                    a = original[line, plan, mode]
                    z = marks[mode, line, plan, name, wave]
                    z["different"] += int(why != a)
                    z["onlyOriginal"] += int(a == "spoke" and why != "spoke")
                    z["onlyRef"] += int(a != "spoke" and why == "spoke")
                    z["both"] += int(a == why == "spoke")
            if slot == -1:
                original[line, plan, mode] = why
            nb += 1
            if is_live(line, slot):
                tail = arrivals.pop((mode, seed, line, plan, slot, why), None)
                flow = concatenate(seed, mode, line, plan, slot, why, v, tail)
                if tail:
                    require(tail[0] == route.assist.rally(seed, q, v), "changed rescue")
                    control = route.assist.rally(seed, q, v, teamwork=False, wait=False)
                    flow.update(
                        priorDeaths=sum(s["dead"] for s in control["crew"]),
                        priorReady=int(control["ready"]),
                    )
                for wave in waves(i):
                    totals[mode, line, plan, name, wave].update(flow)
        for mode in grid.MODES:
            for slot in study.SLOTS:
                t = arrivals.pop((mode, seed, "printed", "retire", slot, "theft"))
                require(t[0] == route.card(seed, slot, mode), "changed baseline")
                flow = concatenate(
                    seed, mode, "printed", "retire", slot, "theft", None, t
                )
                for wave in waves(i):
                    totals[mode, "printed", "retire", SUBS[slot], wave].update(flow)
    require(not arrivals and nb == N * len(route.CASES), "missing observations")
    policy = grid.choose(batch, geometry)
    collected = []
    for k, c in sorted(summary.items()):
        require(
            c["starts"]
            == sum(c[j] for j in study.OUTCOMES)
            == (N if k[-1] == "all" else N // 2),
            "lost opening",
        )
        collected.append(
            {
                **fixed(k),
                "starts": c["starts"],
                **{
                    j: c[j]
                    for j in (
                        *study.OUTCOMES,
                        "dead",
                        "down",
                        "slots",
                        "relayed",
                        *abilities,
                    )
                },
                "rankEligible": False,
            }
        )
    pairs = []
    for k, z in sorted(marks.items()):
        m, line, plan, name, wave = k
        before = summary[m, line, plan, "original", wave]
        after = summary[k]
        require(
            z["both"] + z["onlyOriginal"] == before["spoke"]
            and z["onlyRef"] + z["both"] == after["spoke"],
            "wrong contrast",
        )
        pairs.append(
            {
                **fixed(k),
                "starts": before["starts"],
                **dict(z),
                "delta": z["onlyOriginal"] - z["onlyRef"],
                "rankEligible": False,
            }
        )
    cols = sorted(set().union(*[z.keys() for z in totals.values()]))
    follow = [
        {**fixed(k), **{j: z[j] for j in cols}, "rankEligible": False}
        for k, z in sorted(totals.items())
    ]
    changes = effects(totals)
    samples = encode(book)
    (out / "samples.json").write_bytes(samples)
    desc = {
        "source": code(),
        "grid": policy,
        "starts": N,
        "contacts": nb,
        "inputs": study.stamp(),
        "trails": meta,
        "samples": [len(book), sha(samples)],
        "rankEligible": False,
        "sources": {
            key: digest(read("bestiary/bestiary-veor.json", f"/monster/{i}"))
            for key, i in (("Degloth", 13), ("Vlazok", 64))
        },
        "tables": [
            save(out, key, rows)
            for key, rows in (
                ("starts", hashes),
                ("openings", premises()),
                ("contacts", collected),
                ("pairs", pairs),
                ("chase", follow),
                ("effects", changes),
                ("level19", sheets),
                ("bridge", legs),
            )
        ],
    }
    (out / "evidence.json").write_bytes(encode(desc))
    return audit(out)


def audit(out=PUBLIC):
    v = json.loads((out / "evidence.json").read_bytes())
    require(
        v["source"] == code()
        and v["inputs"] == study.stamp()
        and v["rankEligible"] is False
        and v["starts"] == N
        and v["contacts"] == N * len(route.CASES),
        "changed scope",
    )
    for key, i, passive in (("Degloth", 13, 14), ("Vlazok", 64, 13)):
        npc = read("bestiary/bestiary-veor.json", f"/monster/{i}")
        require(
            v["sources"][key] == digest(npc)
            and npc["name"] == key
            and npc["passive"] == passive
            and npc["senses"] == ["darkvision 120 ft."],
            "different observers",
        )
    sample = (out / "samples.json").read_bytes()
    require(
        v["samples"] == [len(json.loads(sample)), sha(sample)] and v["samples"][0] > 0,
        "bad samples",
    )
    expected = {
        k + ".csv"
        for k in (
            "starts",
            "openings",
            "contacts",
            "pairs",
            "chase",
            "effects",
            "level19",
            "bridge",
        )
    }
    for name, rows, h in v["tables"]:
        require(
            name in expected and sha((out / name).read_bytes()) == h and rows > 0,
            "changed table",
        )
        expected.remove(name)
    require(not expected, "missing table")
    return v


if __name__ == "__main__":
    audit() if len(sys.argv) == 1 else compare(*map(Path, sys.argv[1:]))
