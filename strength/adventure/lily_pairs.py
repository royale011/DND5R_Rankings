"""Retain both one-sided entry groups. Do not rank only the doubly successful starts."""

import json
import sys
from collections import Counter
from fractions import Fraction as F
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_gifts as pack
from strength.adventure import lily_lock_chance as prior
from strength.adventure import lily_roles as roles
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode
from strength.physical_workers import Job, run_jobs

HERE = Path(__file__).parent
PUBLIC = ROOT / "docs/work-notes/lily-pairs-20261227"
ARMS = ("plain", "pool", "repeat")
PEERS = (
    "Ranger",
    "Ranger/Gloom Stalker/XPHB",
    "Fighter",
    "Monk/Warrior of Mercy/XPHB",
    "Rogue/Soulknife/XPHB",
)


def run(people, volume, doses, out, n):
    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, doses, out)
        ),
        "external paths",
    )
    old = pack.sim.race.sim.contact.previous.old
    roster = old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "unknown team",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "changed assignments",
    )
    game, script = pack.prepare(out)
    pack.sim.race.sim.patch(
        script, [("const row = () => ({", "export const row = () => ({")]
    )
    rows, _ = roles.identities()

    def find(name):
        return next(i for i, z in enumerate(rows) if z["identity"] == name)

    jobs = []
    for mode in pack.sim.race.clock.policy.MODES:
        for arm in ARMS:
            for j in (0, 1):
                ids = [find(k) for k in ("Ref", *PEERS[j::2])]
                part = mode + arm + str(j)
                jobs.append(
                    Job(
                        part,
                        [
                            "node",
                            str(HERE / "lily_pairs.mjs"),
                            str(volume),
                            str(people / "party.json"),
                            str(game),
                            str(script),
                            str(contract),
                            json.dumps(ids),
                            mode,
                            arm,
                            str(out / (part + ".part")),
                        ],
                        timeout=1400,
                    )
                )
    for t in run_jobs(jobs, n):
        require(
            t.exitcode == 0 and not t.timed_out and not t.error,
            t.key + " " + t.stderr.decode()[-632:],
        )


def separate(people, volume, doses, out, n):
    import itertools

    require(
        type(n) is int
        and 1 <= n <= 16
        and not out.exists()
        and not any(
            q.resolve().is_relative_to(ROOT.resolve())
            for q in (people, volume, doses, out)
        ),
        "external paths",
    )
    old = pack.sim.race.sim.contact.previous.old
    roster = old.old.roster
    require(
        roster.signature(volume, roster.hands.lily_people.load(people))
        == roster.audit(),
        "unknown team",
    )
    contract = doses / "contracts"
    require(
        digest(json.loads(contract.read_bytes()))
        == json.loads((old.PUBLIC / "evidence.json").read_bytes())["assignments"],
        "changed assignments",
    )
    game = pack.sim.prepare(out)
    script = out / "test.mjs"
    script.write_text(
        (pack.sim.HERE / "lily_fighter.mjs")
        .read_text()
        .replace("from './lily_", "from '" + pack.sim.HERE.as_uri() + "/lily_")
    )
    pack.sim.race.sim.patch(
        script, [("const row = () => ({", "export const row = () => ({")]
    )
    jobs = []
    for mode, k, keep in itertools.product(
        ("square", "alternating"),
        ("team", "team3"),
        itertools.product((True, False), repeat=2),
    ):
        key = mode + k + str(int(keep[0])) + str(int(keep[1]))
        jobs.append(
            Job(
                key,
                [
                    "node",
                    str(HERE / "lily_glamour.mjs"),
                    str(volume),
                    str(people / "party.json"),
                    str(game),
                    str(contract),
                    mode,
                    k,
                    json.dumps(keep),
                    "[1,2]",
                    str(out / (key + ".part")),
                ],
                timeout=1400,
            )
        )
    for t in run_jobs(jobs, n):
        require(
            t.exitcode == 0 and not t.timed_out and not t.error,
            t.key + " " + t.stderr.decode()[-588:],
        )


def sources():
    prior.verify()
    z = "class/class-ranger.json#/subclassFeature/83"
    h = digest(read(*z.split("#")))
    require(
        h == "aaee4fd60d0ee38eeb163160aa3c5cf595902ef6845ad9ab99261e22341bdadd",
        "recheck subclass",
    )
    return {
        "rankEligible": False,
        "prior": sha((prior.PUBLIC / "evidence.json").read_bytes()),
        "ability": {z: h},
        "program": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                HERE / "lily_pairs.mjs",
                HERE / "lily_glamour.mjs",
            )
        },
    }


def matches(path):
    roster, _ = roles.identities()
    grid = pack.sim.race.clock.policy.MODES
    expected = {
        (t["mode"], t["identity"], t["variant"], t["support"], int(t["batch"])): t
        for t in data(prior.trace.PUBLIC / "account.csv.gz")
    }
    checked = set()
    results = []
    for file in sorted(path.glob("*.part")):
        for q in json.loads(file.read_bytes()):
            h = roster[q["i"]]
            name = h["identity"]
            mode, arm, batch = q["mode"], q["who"], q["wave"]
            event = (name, mode, arm, batch)
            require(event not in checked and h["variant"] == "", "duplicate mission")
            checked.add(event)
            own, ref = Counter(), Counter()
            n = 0
            for label, item in sorted(q["rows"].items()):
                a = dict(zip(q["fields"], item["own"], strict=True))
                b = dict(zip(q["fields"], item["ref"], strict=True))
                require(
                    label in ("both", "hero", "reserve", "neither")
                    and item["n"] == item["win"] + item["lose"] + item["same"]
                    and a["entered"] == item["n"] * int(label in ("both", "hero"))
                    and b["entered"] == item["n"] * int(label in ("both", "reserve")),
                    "wrong group",
                )
                own.update(a)
                ref.update(b)
                n += item["n"]
                results.append(
                    dict(
                        identity=name,
                        mode=mode,
                        style=arm,
                        wave=batch,
                        entry=label,
                        n=item["n"],
                        higher=item["win"],
                        lower=item["lose"],
                        same=item["same"],
                        **a,
                        **{x + "Ref": y for x, y in b.items()},
                        rankEligible=False,
                    )
                )
            require(n == 4576, "filtered by entry")
            for sums, actor in ((own, name), (ref, "Ref")):
                control = expected[mode, actor, "", arm, batch]
                require(
                    all(sums[k] == int(control[k]) for k in q["fields"]),
                    "different paired totals",
                )
    require(checked == set(product(PEERS, grid, ARMS, (1, 2))), "missing condition")
    return results


def abilities(path):
    old = {
        (q["identity"], q["mode"], q["style"], int(q["batch"])): q
        for q in data(roles.PUBLIC / "dispatch.csv.gz")
        if q["identity"] in ("Ranger", "Ranger/Fey Wanderer/XPHB", "Ref")
    }
    out = []
    group = {}
    for file in sorted(path.glob("*.part")):
        for q in json.loads(file.read_bytes()):
            mode, k, w = q["mode"], q["k"], q["wave"]
            record = q["paid"]
            roles.check(record, k)
            wk, talk = q["keep"]
            key = mode, k, w, wk, talk
            require(key not in group, "duplicate feature")
            group[key] = record
            if wk and talk:
                priorRow = old["Ranger/Fey Wanderer/XPHB", mode, k, w]
                require(
                    all(
                        int(priorRow[roles.column(field)]) == count
                        for field, count in record.items()
                    ),
                    "changed fey",
                )
            if not wk and not talk:
                priorRow = old["Ranger", mode, k, w]
                require(
                    all(
                        int(priorRow[roles.column(field)]) == record[field]
                        for field in (
                            *roles.ADMISSION,
                            "first",
                            "second",
                            "third",
                            "fourth",
                        )
                    ),
                    "other explanation",
                )
    require(len(group) == 32, "incomplete feature test")
    for mode, k, wk, talk in product(
        ("square", "alternating"), ("team", "team3"), (False, True), (False, True)
    ):
        total = Counter(group[mode, k, 1, wk, talk])
        total.update(group[mode, k, 2, wk, talk])
        group[mode, k, 0, wk, talk] = total
    for (mode, k, w, wk, talk), record in sorted(group.items()):
        ref = old["Ref", mode, k, w]
        out.append(
            dict(
                mode=mode,
                style=k,
                batch=w,
                wis=wk,
                persuasion=talk,
                **roles.counters(record),
                **{
                    p + "Net": F(record[p] - int(ref[p]), 48 * record["n"])
                    for p in roles.MEASURE
                },
                rankEligible=False,
            )
        )
    history = data(prior.trace.PUBLIC / "history.csv")
    require(len(history) == 2477, "history")
    for mode, k, p in product(
        ("square", "alternating"), ("team", "team3"), roles.MEASURE
    ):
        for code, a, b in (
            ("wisOnly", (False, False), (True, False)),
            ("talkOnly", (False, False), (False, True)),
            ("wis", (False, True), (True, True)),
            ("talk", (True, False), (True, True)),
        ):
            difference = group[mode, k, 0, *b][p] - group[mode, k, 0, *a][p]
            tag = "aligned" if difference else "same"
            history.append(
                dict(
                    scope=f"5/fey/{mode}/{k}/{p}/{code}",
                    n=1,
                    **{z: int(z == tag) for z in ledger.LABELS},
                )
            )
    return out, history


def publish(pair, alone, out):
    require(
        not out.exists()
        and not any(
            p.resolve().is_relative_to(ROOT.resolve()) for p in (pair, alone, out)
        ),
        "external work",
    )
    m = sources()
    cases = matches(pair)
    rows, history = abilities(alone)
    out.mkdir()
    m["tables"] = [
        save(out, k, v, compress=k == "paired")
        for k, v in (("paired", cases), ("feature", rows), ("history", history))
    ]
    (out / "evidence.json").write_bytes(encode(m))
    print([len(v) for v in (cases, rows, history)])


def verify():
    m = json.loads((PUBLIC / "evidence.json").read_bytes())
    labels = m.pop("tables")
    require(
        m == sources()
        and len(labels) == 3
        and [k for k, n, h in labels]
        == ["paired.csv.gz", "feature.csv", "history.csv"],
        "unknown observation",
    )
    for k, n, h in labels:
        require(
            len(data(PUBLIC / k)) == n and sha((PUBLIC / k).read_bytes()) == h,
            "changed record",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        people, volume, doses, pair, alone, out = map(Path, sys.argv[1:7])
        n = int(sys.argv[7])
        run(people, volume, doses, pair, n)
        separate(people, volume, doses, alone, n)
        publish(pair, alone, out)
