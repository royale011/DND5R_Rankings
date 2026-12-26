"""Paired 4D replay. Keep the adjudicator's record out of the policy."""

import gzip
import json
from collections import Counter, defaultdict

from . import burden_report as prior
from . import life_report, passage_audit, signs_lead
from . import signs_audit as audit
from . import signs_identity as identity
from . import signs_study as study
from . import signs_trials as trial
from .decision_trials import table
from .field_profiles import require
from .validation import digest

DELAY = ("wait", "two")
ARCANA = {
    "Cleric": 1,
    "Paladin": -1,
    "Fighter": -1,
    "Barbarian": -1,
    "Ref": 2,
    "Wizard": 11,
}
NAMES = {"wizard", "cleric", "warlock"}


def collect(folder, label):
    index = json.loads((folder / "manifest.json").read_bytes())
    entries = index["history"] if label in ("paired", "extra") else index["batches"]
    groups = []
    for row in entries:
        key = row[0] if "history" in index else row[:3] if label == "id" else row[:2]
        groups.append(
            list(
                map(
                    json.loads,
                    (folder / ("-".join(key) + ".jsonl")).read_bytes().splitlines(),
                )
            )
        )
    return [index, groups]


def original():
    root = prior.PUBLIC
    src = "reactions.json.gz"
    raw = (root / src).read_bytes()
    require(
        prior.sha(raw)
        == json.loads((root / "summary.json").read_bytes())["files"][src],
        "changed prior package",
    )
    return {
        who: rows
        for style, who, *_, rows in json.loads(gzip.decompress(raw))[0]
        if style == "reserve"
    }


def comparable(row):
    # Ignore recorder-only events and the renamed policy label. Keep
    # payments, declines, hours, initiative, checks and individual effects.
    data = {k: v for k, v in row.items() if k not in ("probed", "tape", "effects")}
    data["effects"] = [
        dict(e, policy="reserve")
        if e["type"] == "shield-response" and e["policy"] == "hit"
        else e
        for e in row["effects"]
        if e["type"] != "notice"
    ]
    return data


def observed(b, swings, draws, counts):
    def share(tag, value):
        key = b["q"]["seed"], tag
        if key in draws:
            require(draws[key] == value, "draw mismatch " + str(key))
            counts[tag[2]] += 1
        draws[key] = value

    for tag, v in life_report.witnesses(b, swings):
        share(tag, v)
    for e in b["effects"]:
        if e["type"] == "studied":
            share((e["round"], e["id"], "Study"), e["face"])
        if e["type"] == "vessel-test":
            for name in ("faces", "extra"):
                for j, v in enumerate(e[name]):
                    share((e["round"], e["id"], "vessel-" + name, j), v)
        if e["type"] == "shield-response" and e["save"]:
            share((e["round"], e["id"], "ward-save"), e["save"]["die"])


def consistent(before, other, style):
    a, b = before[0], other[0]
    require(
        b["q"] == a["q"] and a["probed"] and a["probed"] == b["probed"],
        "different intervention",
    )
    n = a["probed"]["prior"]
    require(
        a["orders"][:n] == b["orders"][:n] and a["before"] == b["before"],
        "different prefix",
    )
    sa, sb = before[2], other[2]
    if style in audit.VIEWS or (style == "name" and sb["target"] == "shell"):
        require(
            (sa["observed"], sa["answer"]) == (sb["observed"], sb["answer"]),
            "different reaction on equivalent information",
        )
    if style in audit.VIEWS and sa["answer"] == "counter":
        require(
            sa["stopped"] == sb["stopped"], "changed CON save at the same opportunity"
        )


def tally(style, branch, extent, cases):
    sums = Counter()
    for b, (code, flags, score, _), answer in cases:
        sums.update(dict(zip(("pillar", "returned", "contained"), flags, strict=True)))
        sums["deaths"] += code.count("D")
        sums["task"] += score[0][0]
        if answer:
            sums["probe"] += 1
            sums[answer["answer"]] += 1
            sums["blocked"] += answer["stopped"]
            sums["paid"] += bool(answer["paid"])
            sums["success"] += any(
                c["actionId"] == b["orders"][b["probed"]["prior"]][2] and c["success"]
                for c in b["checks"]
            )
    fields = [
        "probe",
        "counter",
        "keep",
        "unavailable",
        "blocked",
        "paid",
        "success",
        "pillar",
        "returned",
        "contained",
        "deaths",
    ]
    return [
        style,
        branch,
        extent,
        len(cases),
        *[sums[k] for k in fields],
        prior.rounded(sums["task"] / len(cases)),
    ]


def reactions(inputs, draws):
    counts = Counter()
    modes = defaultdict(list)
    traces = {}
    reference = original()
    stats = Counter()
    for label, (manifest, groups) in inputs.items():
        require(
            manifest["rankEligible"] is False and len(manifest["runner"]) == 64,
            "wrong cohort",
        )
        need = []
        for row in trial.schedule(label == "extra"):
            need.append([*row, "column"])
            if row[0] == "old" and row[3] == "Cleric":
                need.extend([*row, x] for x in ("patient", "shell"))
        require(
            [entry[0] for entry in manifest["history"]] == need, "missing treatment"
        )
        for (key, program, requests, proof), records in zip(
            manifest["history"], groups, strict=True
        ):
            batch, style, info, who, branch = key
            expected = (
                trial.queries(batch, who)
                if branch == "column"
                else [b["q"] for b, _, _ in traces[style, "column"] if b["probed"]]
            )
            require(
                len(program) == 64
                and digest(records) == proof
                and digest(expected) == requests
                and [b["q"] for b in records] == expected,
                "mispaired group",
            )
            cases = []
            for i, b in enumerate(records):
                outcome, response, replies = audit.record(b, style, info, branch)
                observed(b, outcome[-1], draws, counts)
                stats.update(replies)
                stats[batch] += 1
                if batch == "old" and style == "guard" and branch == "column":
                    require(
                        comparable(b) == comparable(reference[who][i]),
                        "different from sealed reserve trial",
                    )
                    stats["reproduced"] += 1
                if batch == "fresh" or (style == "guard" and branch == "column"):
                    modes[batch, style, info, who].append((b, outcome[:4]))
                if batch == "old" and who == "Cleric":
                    cases.append((b, outcome[:4], response))
            if cases:
                traces[style, branch] = cases
    summary = [
        [
            "style",
            "branch",
            "group",
            "n",
            "eligible",
            "counter",
            "keep",
            "unavailable",
            "blocked",
            "paid",
            "immediatePillar",
            "pillar",
            "returned",
            "contained",
            "deaths",
            "task",
        ]
    ]
    for style in trial.scene.STYLES:
        baseline = traces[style, "column"]
        for branch in trial.scene.ROUTES:
            matches = iter(traces[style, branch]) if branch != "column" else None
            complete = []
            forks = []
            for base in baseline:
                run = base
                if base[0]["probed"]:
                    if matches is not None:
                        run = next(matches)
                        consistent(base, run, style)
                        stats["checkedForks"] += 1
                    forks.append(run)
                complete.append(run)
            require(matches is None or next(matches, None) is None, "extra forks")
            for extent, subset in [("all", complete), ("eligible", forks)]:
                summary.append(tally(style, branch, extent, subset))
    data = {"alternatives.csv": table(summary)}
    for name in ["old", "fresh"]:
        data.update(
            prior.physical_day(
                name,
                {
                    (style, info, who): rows
                    for (batch, style, info, who), rows in modes.items()
                    if batch == name
                },
            )
        )
    return {
        **stats,
        "draws": dict(counts),
        "episodes": stats["old"] + stats["fresh"],
    }, data


def check_recon(b, plan, lead=False):
    """Check who could act on each clue and exactly when 11c lost its vessel."""
    orders = {o[2]: o for o in b["orders"] if o[3] in ("examine-runes", "dagger-body")}
    stop = b["withdrawal"]["workshopDisabledAt"]
    windows = [e for e in b["effects"] if e["type"] == "initiative-dice"]
    require(not windows if not lead else 1 <= len(windows) <= 60, "unproven initiative")
    for ix, w in enumerate(windows):
        t, j = divmod(ix, 6)
        name = signs_lead.ORDER[j]
        require(
            w["round"] == t
            and w["at"] == t * 6
            and w["id"] == name
            and w["slot"] == passage_audit.slot(b["q"]["seed"], t, name),
            "altered initiative",
        )
    informed = set()
    data = Counter()
    hp = 99
    for event in b["effects"]:
        if event["type"] not in ("studied", "vessel-test"):
            continue
        t, actor, _key, action, target, rank = orders.pop(event["action"])
        require(
            t == event["round"]
            and actor == event["id"]
            and event["at"] == t * 6
            and not rank,
            "unpaid check",
        )
        if event["type"] == "studied":
            modifier = {"wizard": 11, "cleric": ARCANA[b["q"]["who"]], "warlock": 6}[
                actor
            ]
            require(
                t == 0
                and action == "examine-runes"
                and plan in ("silent", "gesture", "look")
                and actor not in informed
                and target == event["target"] == "pillar-west"
                and (actor == "wizard" or plan != "look")
                and event["modifier"] == modifier
                and 1 <= event["face"] <= 20,
                "invalid rune check",
            )
            clue = event["face"] + modifier >= 20
            require(event["clue"] == ("powers-golem" if clue else None), "extra lore")
            allies = (NAMES - {actor}) if clue and plan == "gesture" else set()
            require(
                sorted(event["observers"]) == sorted(allies), "remote or unshared clue"
            )
            data["checks"] += 1
            data["clues"] += clue
            data["messages"] += bool(allies)
            if clue:
                informed.add(actor)
            informed.update(allies)
        else:
            e = event
            require(
                action == "dagger-body"
                and target == "slab-body"
                and actor == "rogue"
                and e["room"] == "11c"
                and not e["allies"]
                and e["stage"] in ("shell", "body")
                and e["asleep"] == (e["stage"] == "shell")
                and e["asleep"]
                == (stop is None or stop > e["at"] or (lead and stop == e["at"]))
                and hp == e["hp"] > 0
                and e["mod"] == 5,
                "wrong room or body",
            )
            strong = e["prone"] or e["asleep"]
            advantage = strong and not e["down"]
            slow = e["down"] and not strong
            faces = e["faces"]
            require(
                e["adv"] == advantage
                and e["disadvantage"] == slow
                and len(faces) == 1 + int(advantage or slow)
                and all(1 <= v <= 20 for v in faces),
                "wrong advantage",
            )
            face = (min if slow else max)(faces)
            hit = face != 1 and face + 11 >= 12
            crit = hit and (face == 20 or e["asleep"])
            require(
                (face, face + 11, hit, crit)
                == (e["face"], e["total"], e["hit"], e["critical"])
                and len(e["extra"]) == (9 * (1 + int(crit)) if advantage and hit else 0)
                and tuple(e["extra"])
                == passage_audit.rolls(b["q"]["seed"], t, len(e["extra"]))
                and (
                    6 + int(crit) <= e["baseDamage"] <= 9 + 4 * int(crit)
                    if hit
                    else e["baseDamage"] == 0
                ),
                "wrong hit or Sneak Attack",
            )
            require(
                e["damage"] == sum(e["extra"]) + e["baseDamage"], "wrong body damage"
            )
            hp = max(0, hp - e["damage"])
            require(hp == e["after"], "lost damage")
            data["asleep"] += int(e["asleep"])
            data["firstAsleep"] += int(e["asleep"] and t == 0)
            data["secondAsleep"] += int(e["asleep"] and t == 1)
    require(
        not orders
        and b["freedom"]["hp"] == (210 if b["freedom"]["form"] == "shell" else hp),
        "missing vessel or rune check",
    )
    first = [o for o in b["orders"] if o[0] == 0 and o[1] in NAMES]
    if plan == "silent":
        require(data["checks"] == 3, "lost first actions")
    if plan in DELAY:
        require(sum(o[3] == "life-dodge" for o in first) == 3, "lost Dodge")
    if plan == "look":
        require(data["checks"] == 1, "wrong lead")
    if plan == "gesture":
        require(
            data["checks"]
            and all(o[1] in informed for o in first if o[3] == "dispel-pillar"),
            "undeclared hand signal",
        )
    data["informed"] += int(bool(informed))
    data["early"] += int(b["withdrawal"]["workshopDisabledAt"] == 0)
    data[b["freedom"]["reason"]] += 1
    return data


def study_table(inputs, draws):
    lead = set(inputs) == {"lead"}
    modes = defaultdict(list)
    shared = Counter()
    fields = [
        "checks",
        "clues",
        "informed",
        "messages",
        "early",
        "firstAsleep",
        "secondAsleep",
        "asleep",
        "no-vessel",
        "body-dead",
        "awake",
        "still-in-shell",
    ]
    stats = [["plan", "class", "n", *fields]]
    for label, (manifest, batches) in inputs.items():
        require(
            manifest["rankEligible"] is False
            and manifest["pilot"] is False
            and (
                [len(name) for name in manifest["drivers"]] == [64, 64]
                if lead
                else len(manifest["driver"]) == 64
            ),
            "unregistered pilot",
        )
        need = [
            [who, plan]
            for who in trial.SEATS
            for plan in (
                signs_lead.ARMS if lead else DELAY if label == "hold" else study.PLANS
            )
        ]
        require(
            [row[:2] for row in manifest["batches"]] == need, "missing interventions"
        )
        for (who, plan, edition, proof), rows in zip(
            manifest["batches"], batches, strict=True
        ):
            require(
                [b["q"] for b in rows] == trial.queries("fresh", who)
                and digest(rows) == proof
                and len(edition) == 64,
                "wrong session",
            )
            counts = Counter()
            for b in rows:
                counts.update(check_recon(b, plan, lead))
                results, _, _ = audit.record(b, "guard", "hit", "column")
                observed(b, results[-1], draws, shared)
                modes[plan, "hit", who].append((b, results[:4]))
            stats.append([plan, who, len(rows), *[counts[k] for k in fields]])
    diff = [
        [
            "plan",
            "versus",
            "class",
            "n",
            "gainContain",
            "loseContain",
            "gainStop",
            "loseStop",
            "changedDelivery",
            "changedBody",
            "sameCastChecks",
        ]
    ]
    for who in trial.SEATS:
        for plan, other in [
            ("look", "cover"),
            ("silent", "wait"),
            ("gesture", "silent"),
            ("wait", "hunch"),
            ("two", "wait"),
        ]:
            if lead and (plan not in signs_lead.ARMS or other not in signs_lead.ARMS):
                continue
            differences = Counter()
            for (a, x), (b, y) in zip(
                modes[plan, "hit", who], modes[other, "hit", who], strict=True
            ):
                require(
                    a["q"] == b["q"] and a["before"] == b["before"],
                    "unpaired investigation",
                )
                for i in (0, 2):
                    differences[i, "gain"] += x[1][i] and not y[1][i]
                    differences[i, "loss"] += y[1][i] and not x[1][i]
                differences["task"] += x[1] != y[1]
                differences["vessel"] += (
                    a["freedom"]["reason"] != b["freedom"]["reason"]
                )

                def checks(episode):
                    return [
                        {k: v for k, v in entry.items() if k != "actionId"}
                        for entry in episode["checks"]
                    ]

                differences["same"] += checks(a) == checks(b)
            diff.append(
                [
                    plan,
                    other,
                    who,
                    len(modes[plan, "hit", who]),
                    differences[2, "gain"],
                    differences[2, "loss"],
                    differences[0, "gain"],
                    differences[0, "loss"],
                    differences["task"],
                    differences["vessel"],
                    differences["same"],
                ]
            )
    tables = prior.physical_day("lead" if lead else "study", modes)
    tables.update({"timing.csv": table(stats), "timing-paired.csv": table(diff)})
    if lead:
        tables = {k.replace("timing", "lead-timing"): v for k, v in tables.items()}
    meta = {"draws": dict(shared), "episodes": sum(map(len, modes.values()))}
    if not lead:
        meta["matched"] = digest(
            sorted(
                ((who, plan, b["q"]["seed"]), digest(b))
                for (plan, _, who), records in modes.items()
                if plan in identity.PLANS
                for b, _ in records
            )
        )
    return meta, tables


def identity_table(inputs, draws):
    manifest, groups = inputs["id"]
    require(
        manifest["sources"] == identity.inscription.source()
        and manifest["rankEligible"] is False,
        "unexpected source",
    )
    expected = [
        [who, plan, mark]
        for who in trial.SEATS
        for plan in identity.PLANS
        for mark in identity.MEMORY
    ]
    require(
        expected == [e[:3] for e in manifest["batches"]],
        "missing recognition comparison",
    )
    modes = defaultdict(list)
    shared = Counter()
    choices = Counter()
    base = {}
    drivers = {}
    for (who, plan, mark, actor, entry, proof), rows in zip(
        manifest["batches"], groups, strict=True
    ):
        require(
            [b["q"] for b in rows] == trial.queries("fresh", who)
            and digest(rows) == proof
            and len(actor) == len(entry) == 64
            and drivers.setdefault((plan, mark), entry) == entry,
            "altered recognition trial",
        )
        closed = mark == "name"
        for b in rows:
            q = b["q"]
            check_recon(b, plan)
            outcome, _, _ = audit.record(b, "guard", "hit", "column")
            observed(b, outcome[-1], draws, shared)
            modes[plan, mark, who].append((b, outcome[:4]))
            orders = {
                (t, who): act
                for t, who, _, act, _, _ in b["orders"]
                if act in ("dagger-body", "life-dodge")
            }
            seen = set()
            for t, observer, room, appearance, receipt in b["sightings"]:
                require(
                    observer == "rogue"
                    and room == "11c"
                    and t not in seen
                    and 0 <= t < 3,
                    "unavailable recognition",
                )
                seen.add(t)
                stop = b["withdrawal"]["workshopDisabledAt"]
                dead = any(
                    e["type"] == "vessel-test" and e["round"] < t and not e["after"]
                    for e in b["effects"]
                )
                look = (
                    "destroyed"
                    if dead
                    else "motionless"
                    if stop is None or 6 * t < stop
                    else "awake"
                )
                fact = (
                    None
                    if closed or dead
                    else {
                        "sense": "sight",
                        "subject": "slab-body",
                        "predicate": "recognized",
                        "value": {"person": "Trobriand", "source": mark},
                    }
                )
                require(
                    appearance == look and receipt == fact,
                    "identity without a portrait or direct observation",
                )
                order = None if dead else "life-dodge" if closed else "dagger-body"
                require(
                    orders.pop((t, observer), None) == order,
                    "acting outside the mandate",
                )
                if order:
                    choices[order] += 1
            require(
                0 in seen and not any(id0 == "rogue" and t < 3 for t, id0 in orders),
                "skipped recognition",
            )
            if closed:
                require(
                    not any(e["type"] == "vessel-test" for e in b["effects"]),
                    "name only",
                )
            else:
                base[who, plan, q["seed"]] = digest(
                    {k: v for k, v in b.items() if k != "sightings"}
                )
    require(len(drivers) == len(set(drivers.values())) == 4, "unseparated drivers")
    return {
        "draws": dict(shared),
        "episodes": sum(map(len, modes.values())),
        "actions": dict(choices),
        "matched": digest(sorted(base.items())),
    }, prior.physical_day("identity", modes)
