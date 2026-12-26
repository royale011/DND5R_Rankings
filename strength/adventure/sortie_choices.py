"""Character sheets first. Use only announced setting information and party roles before the opening."""

import csv
import json
from collections import Counter, defaultdict
from fractions import Fraction as F
from itertools import product

from . import interpret_census as census
from . import interpret_languages as language
from . import interpret_report as prior
from . import interpret_trials as trial
from . import sortie_access as access
from .chain_catalog import require
from .validation import digest

# Roll two distinct standard languages per member. Only the explicit
# campaign hint changes a choice. No actual population shares.
ARMS = ("rolled", "late", "fill", "speaker", "sole", "everyone")
METRICS = ("team", "patrol", "ez", "carried", "joined")
LOCKS = ("legacy", "pack", "loan", "buy")
TRIES = (1, 3, 10)


def assign(mask, role, plan):
    require(role in range(4) and 0 <= mask <= 15 and plan in ARMS, "invalid speaker selection")
    if plan in ("rolled", "late"):
        return mask
    if plan == "sole":
        return 1 << role
    if plan == "everyone":
        return 15
    return (mask | 1 << role) if plan == "speaker" or mask == 0 else mask


def delegate(crew, seats):
    # Highest routine competence over all faces. No DC or hidden audience.
    def value(i):
        q = crew[i].kit.origin.aid.hand.entry.seat.actor["Persuasion"]
        return (sum(max(q.floor, n) + q.modifier for n in range(1, 21)), -i)

    return seats[max(range(4), key=value)]


def counts(data):
    return (
        data["safe"].bit_count(),
        data["patrol"].bit_count(),
        int(bool(data["patrol"] & 4)),
        data["present"].bit_count(),
        data["joined"],
    )


def tool_choices(crew, hero):
    # This independent check assumes the same uninjured party at the door.
    # A trade or a purchase is a distinct arm, not free access on every task.
    seats = [h.kit.origin.aid.hand.entry.seat for h in crew]
    jobs = [h.training[0][0] if h.training else "Ref" for h in crew]
    require(all(k in access.STANDARD for k in jobs), "class kit not established")
    stock = [access.kit(k) for k in jobs]
    held = [i for i, (owns, *_) in enumerate(stock) if owns]
    skill = [access.lock(q) for q in seats]
    eligible = [
        i
        for i, (_, credit, load, capacity) in enumerate(stock)
        if credit >= 2500 and load + 100 <= min(capacity, 1500 * (10 + 2 * seats[i].strength))
    ]
    rating = lambda i: (access.chance(skill[i], 1), -i)
    planned = max(eligible, key=rating, default=None)
    by = {}
    for arm in LOCKS:
        spend = int(arm == "buy" and not held and planned is not None)
        stockholders = [planned] if spend else held
        if arm == "legacy":
            users = {i: q.lock() for i, q in enumerate(seats) if q.lock() is not None}
        elif arm == "pack" or not stockholders:
            users = {i: skill[i] for i in stockholders}
        else:
            users = {
                i: skill[i]
                for i in range(4)
                if i in stockholders
                or stock[i][2] + 100 <= min(stock[i][3], 1500 * (10 + 2 * seats[i].strength))
            }
        best = max(users, key=lambda i: (access.chance(users[i], 1), i in stockholders, -i), default=None)
        out = {
            "n": 1,
            "bought": spend,
            "held": int(bool(held)),
            "ready": int(bool(users)),
            "loan": int(arm != "legacy" and best is not None and best not in stockholders),
            "subject": int(best == hero),
            "edge": int(best is not None and users[best].advantage),
        }
        for n in TRIES:
            out["try" + str(n)] = access.chance(users[best], n) if best is not None else F(0)
        by[arm] = out
    return by


def number(v):
    return round(float(v), 8)


def summarize(tables, group, totals, keys):
    first, second = trial.fresh.SEEDS
    for name, env, arm, b in sorted(totals):
        if b != first:
            continue
        scale = 13 if name == "13" else 1
        n = 572 * scale

        def summed(k, x, env=env, arm=arm):
            return sum(totals[k, env, arm, i][x] for i in (first, second))

        require(summed(name, "n") == n, "lost opening")
        out = {"identity": name, "mode": env, "plan": arm, "n": n}
        for k in keys:
            v = summed(name, k)
            out[k] = number(v)
            out[k + "Net"] = number(v - scale * summed("Ref", k))
        tables[group].append(out)


def tests(inputs, work, tables):
    facts = prior.public()
    manifest = dict(json.loads((work / "language/sums.json").read_bytes()))
    require(digest(sorted(manifest.items())) == facts["trials"]["languages"]["source"], "stale assignments")
    raw = json.loads((work / "fresh/sums.json").read_bytes())
    require(digest(raw) == prior.results.old.public()["confirmation"]["runs"], "late information")
    weights = [language.mass(i, language.chance()) for i in range(16)]
    require(sum(weights) == 1, "invalid probabilities")
    # Precompute exact fractional weights. The combat denominator does not
    # change when the player would have made another language choice.
    choices = {}
    for arm, k in product(ARMS, range(4)):
        c = Counter()
        for m, v in enumerate(weights):
            c[assign(m, k, arm)] += v
        choices[arm, k] = c
    totals = defaultdict(Counter)
    locks = defaultdict(Counter)
    for case, (s, hero, states) in zip(trial.fresh.schedule(), raw, strict=True):
        require(case[0] == s and case[1].index(0) == hero, "wrong beneficiary")
        _, previous = census.member_data(work / "language", s, manifest[s])
        by = {(name, m): q for name, m, q in previous}
        prior_state = {(name, m): values for name, m, values, _ in states}
        for name, mode, args in trial.parties(case, inputs):
            crew = args[0]
            k = delegate(crew, case[1])
            identities = [name, "13"] if name != "Ref" and "/" not in name else [name]
            if mode == "square":
                for arm, result in tool_choices(crew, hero).items():
                    for key in identities:
                        locks[key, "door", arm, s // 10000].update(result)
            data = by.pop((name, mode), None)
            for j, env in enumerate(language.ENVS):
                if data:
                    measured = [counts(dict(zip(language.fight.FIELDS, x[0], strict=True))) for x in data[j]]
                else:
                    metric = counts(
                        dict(zip(trial.fresh.experiment.FIELDS, prior_state[name, mode][2][:-1], strict=True))
                    )
                    measured = [metric] * 16
                for arm in ARMS:
                    for identity in identities:
                        dst = totals[identity, env + "/" + mode, arm, s // 10000]
                        dst["n"] += 1
                        dst["chosen"] += int(k == 0)
                        for index, m in enumerate(METRICS):
                            dst[m] += sum(w * measured[mask][index] for mask, w in choices[arm, k].items())
        require(not by, "unpaired conversation")
    summarize(tables, "briefing", totals, (*METRICS, "chosen"))
    summarize(
        tables, "lock", locks, ("bought", "held", "ready", "loan", "subject", "edge", "try1", "try3", "try10")
    )
    with (prior.PUBLIC / "random.csv").open(encoding="utf-8-sig") as f:
        anchors = {(x["identity"], x["arm"] + "/" + x["mode"]): x for x in csv.DictReader(f)}
    for row in tables["briefing"]:
        if row["plan"] in ("rolled", "late"):
            old = anchors[row["identity"], row["mode"]]
            require(
                all(
                    abs(row[k] - float(old[k])) < 0.000001
                    for k in ("team", "patrol", "joined", "teamNet", "patrolNet")
                ),
                "different random baseline",
            )
    return totals, locks
