"""The Price of Beauty. Keep a named ability check, object damage and a hypothetical spell prerequisite separate."""

import json
import sys
from collections import Counter
from dataclasses import replace
from fractions import Fraction as F
from functools import lru_cache
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import opening_checks as screen
from strength.adventure import opening_index as idx
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/portrait-20261226"
PINS = {
    "5/7": "e8d990c79728b4fc088131bf0d06fbe15c5c5567d5553b262e4a6cb8d9c42824",
    "5/9/10/4": "985675f1c8e755aebc2a9a6c5017331f554f612ca515767058d1ffbdd2081dc8",
    "5/10/7": "3ac9766f94e53475afa6719361097e011e0e05642a52a51d6373b152b11523fd",
    "5/9/6/2": "9d924063c3f68544bbb0d30088b7ff99e758c32f5e3fb0040a02efac82e61ece",
    "5/10/4": "1068d5dea6ffa56a1df03760b4d26a5f3b25cfaf8cbeebacbc712b65f3549709",
    "4": "a1fa0348cb486db1fb884a735a5d780d39ebd5d4efabe62bef29fb2fb6b02198",
    "5/5/6": "0875875e9d082255933a8b77d7c04954fee86597cee6a43d72a736cf1418b9ac",
    "5/10/8": "c3e482a90c090b6bc160dc2c9de61f1ab89f8e94cdc4a6064cb25f1ca0bc0dd1",
    "5/10/2/3": "adbea7d645c436018d546cc117f3758360f16f9109cdfd43b588a45031b0b077",
    "6": "f5363d35b3b8c9e4e0446b5a3baa13b8d382d51cb005a2833552765888825b16",
}
OTHER = {
    "spells/spells-xphb.json#/spell/135": "f00c4664c5e37c142b404cecd085b33dcf0ec78b6a06bb29e9fbffb6b84ce3bb",
    "spells/spells-xphb.json#/spell/136": "c9410f397367969fc20a37da2a4dd228900a653046c1133e14c859927599e521",
    "class/class-paladin.json#/classFeature/34": "d0e6e7afeb186d006e8911b2f51e9178477a1b67e741450f21b89d73aeeba777",
    "class/class-druid.json#/classFeature/24": "819c28f9785fc543f005064ff0e5fb2804e010b3d788083d85db07f2f2e48979",
    "optionalfeatures.json#/optionalfeature/149": "128b048eaa4d829bbf62e2cddb3063f6d2f0fa809aee681b6023108061b4d979",
}


def selection():
    from strength.adventure import current_bank as bank

    entries = [s for s in bank.candidates() if s["key"] == "spa"]
    require(
        len(entries) == 1
        and entries[0]["level"] == 5
        and entries[0]["new"]
        and entries[0]["use"] == "模拟题量",
        "selection changed",
    )
    plan = bank.plan(2)
    at_five = [(lv, key) for lv, key in plan.allocation() if lv == 5]
    require(
        len(at_five) == 3
        and (5, "spa") in at_five
        and plan.allocation()[5, "spa"] == F(1, 18),
        "wrong shares",
    )
    without = replace(plan, cases=tuple(t for t in plan.cases if t.key != "spa"))
    base, cut = plan.allocation(), without.allocation()
    require(
        not without.gaps
        and set(base) - set(cut) == {(5, "spa")}
        and all(v == (F(1, 12) if k[0] == 5 else base[k]) for k, v in cut.items())
        and sum(cut.values()) == sum(base.values()) == 1,
        "changed level outside trial",
    )
    review = {
        "scope": "local",
        "issue": "画像免受普通伤害，另列的运动动作是否还要额外施法。",
        "reports": [
            "https://www.reddit.com/r/CandlekeepMysteries/comments/psz0vw/",
            "https://www.reddit.com/r/CandlekeepMysteries/comments/olitf0/",
            "https://www.hipstersanddragons.com/price-of-beauty-5e-dnd/",
        ],
        "alternatives": [
            {
                "origin": "original",
                "scope": "same",
                "result": "converged",
                "finding": "原书规定运动 DC 18，失败受到 4d6 心灵伤害。使用该动作无需为画像补设生命值。",
            },
            {
                "origin": "community",
                "scope": "same",
                "result": "partial",
                "finding": "先解除魔法再尝试只作条件对照。",
            },
            {
                "origin": "project",
                "scope": "same",
                "result": "partial",
                "finding": "召唤物能否提供合用材料单列，不从生物类型推断。",
            },
        ],
    }
    return dict(
        review,
        decision=bank.disposition(review),
        level=5,
        activeSlot=False,
        tierSlots=[len(base), len(cut)],
        ifRemoved={k: str(v) for (lv, k), v in cut.items() if lv == 5},
        others=sorted(k for _, k in at_five if k != "spa"),
    )


def facts():
    for k, h in PINS.items():
        loc = "/adventureData/0/data/7/entries/" + k.replace("/", "/entries/")
        require(
            digest(read("adventure/adventure-cm.json", loc)) == h,
            "different paintings: " + k,
        )
    for k, h in OTHER.items():
        require(digest(read(*k.split("#"))) == h, "unverified grant")
    return {
        "rankEligible": False,
        "code": sha(Path(__file__).read_bytes()),
        "sites": PINS,
        "others": OTHER,
        "decision": selection(),
        "opening": sha((screen.PUBLIC / "evidence.json").read_bytes()),
    }


def application(*, celestial, actually_available, fresh, allowed, used):
    args = (celestial, actually_available, fresh, allowed, used)
    require(all(type(v) is bool for v in args), "uncertain resource")
    return all(args)


def uses(records, *, summoned_control=False):
    """Each receipt is one independently established application, never a whole creature."""
    require(type(summoned_control) is bool, "choose a fixed ruling")
    spent = set()
    resolved = set()
    for token, who, available, celestial, fresh, allowed, summon, cursed in records:
        require(
            type(token) is str
            and token
            and token not in spent
            and type(summon) is bool
            and type(cursed) is bool
            and who in ("Gorba", "Glitter", "Sylvarie", "Falthrax")
            and who not in resolved,
            "unverified quantity or portrait",
        )
        require(not summon or summoned_control, "summons are a separate control")
        require(
            application(
                celestial=celestial,
                actually_available=available,
                fresh=fresh,
                allowed=allowed,
                used=True,
            ),
            "unverified use",
        )
        require(attempt(cursed=cursed, splash=True) == "destroyed", "barred action")
        spent.add(token)
        resolved.add(who)
    return frozenset(resolved)


def attempt(
    *, cursed, athletics=None, disruption_needed=False, disrupted=False, splash=False
):
    require(
        all(type(v) is bool for v in (cursed, disruption_needed, disrupted, splash))
        and (athletics is None or type(athletics) is int)
        and not (splash and athletics is not None),
        "ambiguous action",
    )
    if cursed:
        return "blocked"
    if splash:
        return "destroyed"
    if athletics is None or disruption_needed and not disrupted:
        return "unresolved"
    return "destroyed" if athletics >= 18 else "psychic-4d6"


@lru_cache(None)
def risk(hp):
    require(type(hp) is int and hp > 0, "living actor")
    return F(sum(sum(q) >= hp for q in product(range(1, 7), repeat=4)), 6**4)


def tag(v):
    return (
        v["skill"][0],
        "Athletics" in v["trained"],
        v["skill"][4],
        "Dispel Magic" in v["known"] and screen.capacity(v, 3),
        "Find Steed" in v["known"] and v["levels"].get("Paladin", 0) >= 5,
        "Find Familiar" in v["known"] or v["bookCast"],
    )


@lru_cache(None)
def trial(team):
    # Only one as-yet-unharmed portrait, a known objective and a free
    # action. In this experiment everyone is able to act and free of the curse.
    a = max(i[0] for i in team)
    p = screen.house.d20(a, 18)
    helped = any(
        i[1] and j != k
        for k, t in enumerate(team)
        if t[0] == a
        for j, i in enumerate(team)
    )
    h = screen.house.d20(a, 18, int(helped))
    can = any(t[3] for t in team)
    study = screen.house.d20(max(t[2] for t in team), 18)
    steed = any(t[4] for t in team)
    familiar = any(t[5] for t in team)
    return (
        p,
        h,
        p * can,
        study,
        steed,
        familiar,
        p + (1 - p) * study * steed,
        p + (1 - p) * study * (steed or familiar),
    )


FIELDS = (
    "check",
    "help",
    "requireDispel",
    "identify",
    "steed",
    "familiar",
    "steedIfConfirmed",
    "eitherIfConfirmed",
)


# Exactly four objects. Keep only 0..3 successes. The missing probability
# mass represents finishing all four before a new actor is needed.
BACKLASH = Counter(map(sum, product(range(1, 7), repeat=4)))
NO_TRY = (F(1), F(), F(), F())


@lru_cache(None)
def capacity_until_stop(p, hp, retry):
    """Separate a single backlash from repeated safe attempts. No healing or free resets."""
    require(
        type(p) is F
        and 0 <= p <= 1
        and type(hp) is int
        and hp > 0
        and type(retry) is bool,
        "invalid pulling conditions",
    )
    if hp <= 24:
        return NO_TRY
    after = [F()] * 4
    if retry:
        for hit, n in BACKLASH.items():
            for j, v in enumerate(capacity_until_stop(p, hp - hit, retry)):
                after[j] += n * v / (6**4)
    else:
        after[0] = F(1)
    # First attempt failed with actual damage or succeeded and left HP intact.
    result = []
    for value in after:
        result.append((1 - p) * value + (p * result[-1] if result else 0))
    return tuple(result)


@lru_cache(None)
def combine(a, b):
    return tuple(sum(a[j] * b[i - j] for j in range(i + 1)) for i in range(4))


@lru_cache(None)
def relay(group, *, retry, help_available):
    """A quiet room, conscious non-cursed actors, no deadline, no rest or active perks.

    Actors can hand the next attempt to a fresh ally. A helper can still
    assist while consciously declining the next risky pull. Each such
    attempt consumes another Help action, never a permanent source of advantage.
    """
    require(
        0 <= len(group) <= 4
        and type(retry) is bool
        and type(help_available) is bool
        and all(
            type(m) is int and type(trained) is bool and type(hp) is int and hp > 0
            for m, trained, hp in group
        ),
        "bad eligibility or activation",
    )
    trained_count = sum(t[1] for t in group)
    v = NO_TRY
    for mod, trained, hp in group:
        helper = help_available and trained_count > trained
        p = screen.house.d20(mod, 18, int(helper))
        v = combine(v, capacity_until_stop(p, hp, retry))
    all_four = 1 - sum(v)
    mean_share = all_four + sum(i * q for i, q in enumerate(v)) / 4
    one = 1 - v[0]
    require(0 <= all_four <= mean_share <= one <= 1, "bad cap")
    return one, mean_share, all_four


def slots(card):
    if "Dispel Magic" not in card["known"]:
        return 0
    pact = card["pact"]
    return sum(card["slots"][2:]) + (pact["count"] if pact and pact["rank"] >= 3 else 0)


def diagnostic(team):
    # The spell threshold tests supply only. It is never a successful rescue.
    group = tuple(sorted((a[0], a[1], a[6]) for a in team))
    allowance = sum(a[7] for a in team)
    return (
        *relay(group, retry=False, help_available=False),
        *relay(group, retry=True, help_available=False),
        *relay(group, retry=True, help_available=True),
        allowance >= 1,
        allowance >= 4,
    )


EXTRA = (
    "firstBacklash",
    "shareBacklash",
    "fourBacklash",
    "firstSafe",
    "shareSafe",
    "fourSafe",
    "firstHelp",
    "shareHelp",
    "fourHelp",
    "oneSlot",
    "fourSlots",
)


def ritual(root):
    # Re-read the original selections. The short opening export intentionally
    # kept prepared and stored spells, not every ritual available from a book.
    indexed = {}
    with idx.full_vocabulary():
        for name, role, lv in idx.list_jobs():
            if lv != 5:
                continue
            for _, choices in idx.options(name, 5, 0, 0):
                for s in choices:
                    indexed[digest(s)] = (
                        "Find Familiar" in s["ritual"] and s["cls"] == "Wizard",
                        s["hp"],
                    )
    for name, v in idx.admitted():
        c = idx.named_cards.card(root / "cards", name, 5, v)
        indexed[digest(c)] = (
            "Find Familiar" in c["spells"]["written"].get("Wizard", ()),
            c["hit_points"],
        )
    return indexed


def tables(root):
    book = ritual(root)
    pop = {}
    roles = {}
    for k, role, lv, v, f in idx.records(root):
        if lv == 5:
            for _, cards in f:
                for card in cards:
                    card["bookCast"], card["hp"] = book[card["proof"]]
            pop[k, v] = screen.distribution(f, lambda c: (*tag(c), c["hp"], slots(c)))
            roles[k, v] = role
    require(len(pop) == 570, "missing fifth-level sheet")
    partners = screen.bin_companions(pop)

    @lru_cache(None)
    def one(probe):
        out = Counter()
        for choices, p in partners.items():
            team = (probe, *choices)
            for k, v in zip(
                FIELDS + EXTRA, trial(team) + diagnostic(team), strict=True
            ):
                out[k] += p * v
        return out

    averages = {}
    for k, options in pop.items():
        metrics = Counter()
        for probe, m in options.items():
            for name, x in one(probe).items():
                metrics[name] += m * x
        averages[k] = metrics
    ref = averages["Ref", ""]
    items = []
    changes = []
    follow = []
    before_after = (
        ("fourBacklash", "fourSafe"),
        ("fourSafe", "fourHelp"),
        ("oneSlot", "fourSlots"),
    )
    for key, t in averages.items():
        k, var = key
        items.append(
            dict(
                identity=k,
                variant=var,
                role=roles[key],
                **{a: float(t[a]) for a in FIELDS},
                **{a + "Delta": float(t[a] - ref[a]) for a in FIELDS},
                riskHP14=float((1 - t["check"]) * risk(14)),
                rankEligible=False,
            )
        )
        require(
            t["oneSlot"] >= t["fourSlots"]
            and t["firstSafe"] >= t["firstBacklash"] >= t["check"]
            and t["fourHelp"] >= t["fourSafe"] >= t["fourBacklash"],
            "unexpected relay",
        )
        follow.append(
            dict(
                identity=k,
                variant=var,
                role=roles[key],
                **{a: float(t[a]) for a in EXTRA},
                **{a + "Delta": float(t[a] - ref[a]) for a in EXTRA},
                rankEligible=False,
            )
        )
        if k == "Ref":
            continue
        for x, y in before_after:
            changes.append(
                ledger.flow(
                    "5/portrait/" + y,
                    k,
                    var,
                    roles[key],
                    "slot-supply" if y == "fourSlots" else "four-paintings",
                    "Ref",
                    (t[x], t[y], ref[x], ref[y]),
                    lambda n: (n, n),
                )
            )
        for policy in (
            "help",
            "requireDispel",
            "steedIfConfirmed",
            "eitherIfConfirmed",
        ):
            z = ledger.flow(
                "5/portrait/" + policy,
                k,
                var,
                roles[key],
                "one-painting",
                "Ref",
                (t["check"], t[policy], ref["check"], ref[policy]),
                lambda x: (x, x),
            )
            changes.append(z)
    history = data(screen.PUBLIC / "history.csv")
    require(len(history) == 2031, "missing history")
    for policy in (
        "help",
        "requireDispel",
        "steedIfConfirmed",
        "eitherIfConfirmed",
        *(y for x, y in before_after),
    ):
        scope = "5/portrait/" + policy
        totals = Counter(t["known"] for t in changes if t["scope"] == scope)
        require(sum(totals.values()) == 569, "lost route")
        history.append(
            dict(scope=scope, n=569, **{k: totals[k] for k in ledger.LABELS})
        )
    return {"agents": items, "changes": changes, "history": history, "relay": follow}


def run(root=None, out=None):
    meta = facts()
    if out:
        require(
            not out.exists()
            and all(
                not p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)
            ),
            "external only",
        )
        screen.verify()
        require(
            json.loads((root / "manifest.json").read_bytes()) == screen.verify()["raw"],
            "wrong card volume",
        )
        out.mkdir()
        meta["tables"] = [
            save(out, k, v, compress=k != "history") for k, v in tables(root).items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        return
    v = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = v.pop("tables")
    require(meta == v, "changed inputs")
    for (f, n, h), k in zip(
        tabs,
        ("agents.csv.gz", "changes.csv.gz", "history.csv", "relay.csv.gz"),
        strict=True,
    ):
        require(
            f == k
            and n == len(data(PUBLIC / f))
            and h == sha((PUBLIC / f).read_bytes()),
            "changed trial",
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
