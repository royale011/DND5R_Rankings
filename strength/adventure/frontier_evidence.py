"""Validate the resolved fork, the untouched end state, and the registered information set."""

import json
from collections import Counter

from . import aftermath_scores as crew
from . import frontier_trials as trial
from . import passage_audit as audit
from . import passage_score as score
from . import table_cause as enemy
from . import table_report as previous
from .draw_controls import die
from .field_profiles import require
from .live_pilot import ROOT
from .validation import digest, encode, verify_bundle

PUBLIC = ROOT / "docs/work-notes/adventure-policy-evidence/frontier-20261215"
# Names select only the already verified last attempt times in passage_trials.
BOUNDARY = {"cautious": "base", "regular": "joint", "bold": "insist"}
FIELDS = {"round", "room", "carrying", "humming", "quiet", "work", "vessel"}
LISTS = {
    "choices",
    "points",
    "statuses",
    "events",
    "orders",
    "paid",
    "checks",
    "reactions",
}


def raw(work):
    dest = work / "series"
    label = trial.contract()
    require(
        (dest / "plan.json").read_bytes() == encode(label)
        and all((dest / n).read_bytes() == b for n, b in trial.scripts().items()),
        "wrong controllers",
    )
    versions = json.loads((dest / "editions.json").read_bytes())
    for names in versions.values():
        for k in names:
            verify_bundle(work / "work/bases/workshop_exit" / k, k)
    seals = json.loads((dest / "complete.json").read_bytes())
    require(digest(label) == seals["plan"], "different study")
    for q, s in zip(trial.inputs(), seals["records"], strict=True):
        row = trial.table.draws.old.load(dest / (digest(q) + ".json.gz"))
        require(
            trial.validate(q, row, versions[q["enemy"]][q["control"]]) == s,
            "invalid replay",
        )
        yield row


class Ledger:
    def __init__(self):
        self.values = {}
        self.paths = []

    def ref(self, v):
        return self.values.setdefault(encode(v), len(self.values))

    def branch(self, b):
        if b is None:
            return None
        require(
            set(b) == {"choices", "points", "statuses", "observation"},
            "missing behaviour",
        )
        fields = {
            **b["observation"],
            **{k: b[k] for k in ("points", "statuses", "choices")},
        }
        return self.ref(
            {
                k: list(map(self.ref, v)) if k in LISTS else self.ref(v)
                for k, v in sorted(fields.items())
            }
        )

    def add(self, row):
        items = [
            [self.branch(z["main"]), self.branch(z["alternative"])]
            for z in row["result"]
        ]
        self.paths.append(encode([row["input"], row["edition"], items]))

    def files(self):
        out = {"index.jsonl": b"\n".join(self.paths) + b"\n"}
        values = list(self.values)
        for i in range(0, len(values), 48000):
            out[f"ledger-{i//48000:02}.jsonl"] = (
                b"\n".join(values[i : i + 48000]) + b"\n"
            )
        return out


def restore(folder=PUBLIC):
    pool = []
    for i, f in enumerate(sorted(folder.glob("ledger-*.jsonl"))):
        require(f.name == f"ledger-{i:02}.jsonl", "missing action block")
        pool.extend(f.read_bytes().splitlines())

    def read(k):
        require(type(k) is int and 0 <= k < len(pool), "missing evidence")
        return json.loads(pool[k])

    def branch(n):
        if n is None:
            return None
        data = {
            k: list(map(read, v)) if k in LISTS else read(v) for k, v in read(n).items()
        }
        other = {k: data.pop(k) for k in ("points", "choices", "statuses")}
        return {**other, "observation": data}

    for line in (folder / "index.jsonl").read_bytes().splitlines():
        q, version, plans = json.loads(line)
        yield {
            "input": q,
            "edition": version,
            "rankEligible": False,
            "result": [{"main": branch(a), "alternative": branch(b)} for a, b in plans],
        }


def historical():
    old = {}
    versions = {}
    for folder, names in (
        (previous.PUBLIC, trial.table.PLANS),
        (enemy.PUBLIC, enemy.run.PLANS),
    ):
        tag = "spend" if folder == previous.PUBLIC else "reserve"
        for row in previous.restore(folder):
            q = row["input"]
            if q["cohort"] != "test1":
                continue
            versions[tag, q["control"]] = row["edition"]
            for name, branch in zip(names, row["result"], strict=True):
                if name in ("respond", "appointment"):
                    old[tag, q["seed"], q["layout"], q["control"], name] = digest(
                        branch
                    )
    require(len(old) == 640 and len(versions) == 4, "incomplete pre-existing outcomes")
    return old, versions


def confirm_past(q, name, pair, old):
    if (
        q["block"] != "calibration"
        or q["enemy"] == "reserve"
        and (q["layout"] == "apart" or name != "respond")
    ):
        return
    key = q["enemy"], q["seed"], q["layout"], q["control"], name
    strip = {
        role: None if b is None else {k: v for k, v in b.items() if k != "choices"}
        for role, b in pair.items()
    }
    require(old.pop(key, None) == digest(strip), "regular behaviour drift")


def inspect(q, name, style, record):
    r = record["observation"]
    maximum = {m[0]: m[2] for m in r["begin"]["team"]}
    turns = [
        (e["round"], e["id"], e["room"]) for e in r["events"] if e["type"] == "pc-turn"
    ]
    seen = set()
    limit = score.trials.LAST[BOUNDARY[style]]
    first = trial.table.briefing(name)["waitRounds"]
    for event, choice in zip(turns, record["choices"], strict=True):
        who, n, hp, cap, v, decision = choice
        t = v["round"]
        place = v["room"]
        require(
            set(v) == FIELDS
            and event == (t, who, place)
            and 0 < hp <= cap == maximum[who]
            and 0 <= n <= len(r["orders"])
            and (who, t) not in seen,
            "invalid local turn",
        )
        seen.add((who, t))
        for key in FIELDS - {"round", "room"}:
            require(type(v[key]) is bool, "undocumented observation")
        if v["carrying"]:
            expected = "carry"
        elif style == "cautious" and hp * 2 <= cap:
            expected = "exit"
        elif place == "11c" and t < (2 if style == "cautious" else 3):
            expected = "body" if v["vessel"] else "wait"
        elif place != "13" or v["quiet"] or not v["humming"] or t > limit:
            expected = "exit"
        elif t < first:
            expected = "wait"
        elif v["work"]:
            expected = "work"
        elif t < min(limit, 3):
            expected = "wait"
        else:
            expected = "exit"
        require(decision == expected, "not the registered inclination")
        if decision in ("body", "work"):
            require(
                n < len(r["orders"])
                and r["orders"][n][:2] == [t, who]
                and r["orders"][n][3]
                == ("dispel-pillar" if decision == "work" else "dagger-body"),
                "missing action",
            )
        if place == "13" and t <= 4 and v["humming"]:
            points = [p for p in record["points"] if (p["t"], p["id"]) == (t, who)]
            require(
                len(points) == 1
                and points[0]["n"] == n
                and points[0]["decision"] == decision
                and v["work"] == bool(points[0]["rank"])
                and v["quiet"] == ("0" in points[0]["mask"]),
                "inconsistent information",
            )
    require(
        all(
            x["face"]
            == die("4D", q["seed"], ["dispel", str(x["at"]), x["actor"], x["target"]])
            for x in r["checks"]
        ),
        "borrowed roll",
    )
    require(not enemy.observed(r) or q["enemy"] == "reserve", "changed response")
    audit.vessel(q, "with", r)
    return score.inspect(q, record)


def assess(q, name, style, main, alternative):
    r = main["observation"]
    original = digest(r)
    facts = inspect(q, name, style, main)
    anchor = BOUNDARY[style]
    p = score.trials.anchor(anchor, main)
    require(bool(p) == bool(alternative), "missing or spurious replay")
    access = facts["retreat"]
    if p:
        result = inspect(q, name, style, alternative)
        score.same_state(anchor, main, alternative)
        score.verify_order(anchor, p, main, True)
        score.verify_order(anchor, p, alternative, False)
        require(
            main["choices"][
                : 1
                + next(
                    i
                    for i, z in enumerate(main["choices"])
                    if (z[0], z[1], z[4]["round"]) == (p["id"], p["n"], p["t"])
                )
            ]
            == alternative["choices"][
                : 1
                + next(
                    i
                    for i, z in enumerate(alternative["choices"])
                    if (z[0], z[1], z[4]["round"]) == (p["id"], p["n"], p["t"])
                )
            ],
            "earlier knowledge changed",
        )
        access |= score.compatible(facts, result)
    require(not q["blocked"] or not access, "closed door credited")
    status, stats, _life = crew.observation(q, r)
    actual = sum(score.PARTS[k] for k in facts if facts[k])
    power = actual + score.DOOR * (int(access) - int(facts["retreat"]))
    require(int(2 * power) == 2 * power and original == digest(r), "changed trajectory")
    debits = Counter(
        (id0, rank)
        for _, id0, _, rank, _ in r["paid"]
        if id0 in score.audit.field.NAMES
    )
    slots = []
    for before, after in zip(r["begin"]["team"], r["end"], strict=True):
        for level, (opening, left) in enumerate(
            zip(before[7], after[7], strict=True), 1
        ):
            require(
                opening - left == debits[before[0], level] and left >= 0,
                "invented resources",
            )
            if opening:
                slots.append((before[0], level, opening, opening - left))
    return {
        "actual": int(2 * actual),
        "ability": int(2 * power),
        "safe": int(stats["partySafe"]),
        "dead": stats["dead"],
        "pending": stats["unresolved"],
        "code": status,
        "work": int(facts["workshop"]),
        "crossed": int(facts["retreat"]),
        "access": int(access),
        "mage": int(facts["mage"]),
        "slots": tuple(slots),
        "at": r["now"],
        "tape": r["tape"],
    }
