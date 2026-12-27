"""After a witnessed KO over the rim. Measure rescue opportunities separately from handoff."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import burden_sheets, opening_index
from strength.adventure import grid_policy as grid
from strength.adventure import hollow_rulings as terms
from strength.adventure import opening_checks as cards
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/hollow-landing-20261227"
FF = "Feather Fall"
LR = "Lesser Restoration"
SPARE = "Spare the Dying"
BASE = "/bookData/0/data/1/entries/17/entries/9/entries"
SOURCE = (
    ("variantrules.json", (24, 115, 117, 142, 180, 195, 205), "variantrule"),
    ("conditionsdiseases.json", (13, 29), "condition"),
    ("trapshazards.json", (22,), "hazard"),
    ("spells/spells-xphb.json", (133, 207, 316), "spell"),
    ("bestiary/bestiary-jttrc.json", (54, 57), "monster"),
)
ORDER = ("react", "late", "turnFirst", "noSlot", "noMedicine", "noSaves")


def pins():
    refs = {
        f + "#/" + part + "/" + str(i): digest(read(f, "/" + part + "/" + str(i)))
        for f, ids, part in SOURCE
        for i in ids
    }
    refs.update(
        {
            "book/book-xphb.json#" + BASE + "/" + str(i): digest(
                read("book/book-xphb.json", BASE + "/" + str(i))
            )
            for i in (1, 3, 4, 5)
        }
    )
    for suffix in (
        "5/entries/4/entries/4",
        "9/entries/5/entries/4/entries/2",
        "9/entries/7",
        "10",
    ):
        file = "adventure/adventure-jttrc.json"
        key = "/adventureData/0/data/4/entries/" + suffix
        refs[file + "#" + key] = digest(read(file, key))
    source = read("bestiary/bestiary-jttrc.json", "/monster/57")
    require(
        source["hp"]["average"] == 78
        and source["ac"] == [13]
        and source["size"] == ["M"]
        and source["speed"] == {"walk": 30, "fly": 30}
        and "unconscious" not in source["conditionImmune"]
        and "bludgeoning" not in source["resist"],
        "unknown flight",
    )
    require(
        read("bestiary/bestiary-jttrc.json", "/monster/54")["_copy"]["name"]
        == source["name"],
        "form",
    )
    require(
        read("spells/spells-xphb.json", "/spell/133")["time"][0]["unit"] == "reaction"
        and read("spells/spells-xphb.json", "/spell/207")["time"][0]["unit"] == "bonus",
        "time",
    )
    return refs


@dataclass(frozen=True)
class Outcomes:
    stable: F
    dead: F
    awake: F

    def __post_init__(self):
        require(
            all(type(t) is F and t >= 0 for t in (self.stable, self.dead, self.awake))
            and self.stable + self.dead + self.awake == 1,
            "mass",
        )


@cache
def assisted(fail, first=False, good=0, bad=0):
    # One identified, adjacent medic is able to help on each of their turns.
    # A natural 20 restores 1 HP and ends the KO; a conscious hostile is unresolved.
    require(
        type(fail) is F and 0 <= fail <= 1 and good < 3 and bad < 3, "medical state"
    )
    if good + bad == 0 and fail == 0 and not first:
        return Outcomes(F(1), F(), F())
    stable, dead, awake = F(), F(), F()
    work = F(1) if first else fail
    stable += 1 - work
    for p, s, t in (
        (F(1, 20), 0, 2),
        (F(8, 20), 0, 1),
        (F(10, 20), 1, 0),
        (F(1, 20), 0, 0),
    ):
        if not s + t:
            awake += p * work
        elif good + s >= 3:
            stable += p * work
        elif bad + t >= 3:
            dead += p * work
        else:
            v = assisted(fail, False, good + s, bad + t)
            stable += p * work * v.stable
            dead += p * work * v.dead
            awake += p * work * v.awake
    return Outcomes(stable, dead, awake)


def flags(c):
    # This is a held-slot control with a free hand, speech and ordinary
    # unpriced materials. No free cast or unverified scroll is assumed.
    normal = FF in c["known"] and cards.capacity(c, 1)
    expel = LR in c["known"] and cards.capacity(c, 2)
    require(not (normal and expel), "review joint casters")
    return normal, expel, c["skill"][7] >= 3, SPARE in c["known"], c["skill"][12]


def together(team):
    # Keep separate investigators and casters in the same team. The
    # individual-card audit in flags, above, checks for overlapping costs.

    return tuple(any(u[j] for u in team) for j in range(4)) + (max(u[4] for u in team),)


@cache
def branch(profile, condition):
    require(condition in ORDER, "not a tested condition")
    ff, lr, clue, stabilize, medicine = profile
    cover = ff and condition not in ("late", "noSlot")
    spell = lr and clue and condition != "noSlot"
    if cover:
        survival = Outcomes(F(1), F(), F())
    elif condition == "noSaves":
        survival = Outcomes(F(), F(1), F())
    else:
        fail = (
            F(1)
            if condition == "noMedicine"
            else (F() if stabilize else 1 - terms.jobs.d20(medicine, 10))
        )
        survival = assisted(fail, condition == "turnFirst")
    return (
        F(cover),
        survival.stable - F(cover),
        survival.dead,
        survival.awake,
        F(cover and spell),
        survival.stable * spell,
        F(spell),
    )


def team_weights(pop, paired):
    states = Counter()
    choices = [t for t in cards.TEAMS if not paired or "Fighter" in t]
    require(len(choices) == (66 if paired else 286), "missing trios")
    for crew in choices:
        take = [pop[n, ""] for n in crew if not paired or n != "Fighter"]
        for row in product(*(tuple(v.items()) for v in take)):
            weight = F(1, len(choices))
            for _, p in row:
                weight *= p
            states[together([a for a, p in row])] += weight
    require(sum(states.values()) == 1, "companions")
    return states


KEYS = (
    "protected",
    "stableAtZero",
    "dead",
    "awake",
    "intactAndSpell",
    "safeAndSpell",
    "contactSpell",
)


def sweep(pop, paired=True):
    helpers = team_weights(pop, paired)

    @cache
    def act(tag, name):
        totals = Counter()
        for others, w in helpers.items():
            prof = together((others, tag))
            for k, t in zip(KEYS, branch(prof, name), strict=True):
                totals[k] += w * t
        return totals

    reports = []
    short = {}
    for (key, var), weights in pop.items():
        for case in ORDER if paired else ("react",):
            totals = Counter()
            for tag, p in weights.items():
                for k, t in act(tag, case).items():
                    totals[k] += t * p
            require(sum(totals[k] for k in KEYS[:4]) == 1, "mixed terminal")
            if key == "Ref":
                short[case] = totals
            reports.append(
                dict(
                    identity=key,
                    variant=var,
                    group="fighter" if paired else "open",
                    case=case,
                    **totals,
                    rankEligible=False,
                )
            )
    for item in reports:
        for k in KEYS:
            item[k + "Net"] = item[k] - short[item["case"]][k]
    return reports


def loadouts(root):
    info = {}
    menu = []
    raw = []
    for n, role, level, v, options in opening_index.records(root):
        if level != 4:
            continue
        raw.append(digest([n, role, level, v, options]))
        require((n, v) not in info, "duplicate opening")
        d = cards.distribution(options, flags)
        info[n, v] = d
        for p, qs in options:
            (c,) = qs
            tag = flags(c)
            menu.append(
                {
                    "identity": n,
                    "variant": v,
                    "kind": role,
                    "card": c["proof"],
                    "original": str(p),
                    "reaction": int(tag[0]),
                    "release": int(tag[1]),
                    "insight": int(tag[2]),
                    "spare": int(tag[3]),
                    "medicine": tag[4],
                    "pact": cards.treatment(c) == "pact",
                    "rankEligible": False,
                }
            )
    require(
        len(info) == 570
        and len(menu) == 2243
        and len(set(raw)) == 570
        and info["Ref", ""],
        "missing start",
    )
    return info, menu, digest(raw)


def melee(hp):
    require(type(hp) is int and 1 <= hp <= 78, "observed starting wound")
    # Fighter with starting scimitar, no mastery rider, just one hit.
    strong = sum(1 for x, y in product(range(1, 7), repeat=2) if 4 + x + y >= hp)
    normal = sum(1 for x in range(1, 7) if 4 + x >= hp)
    return F(13 * normal, 120) + F(strong, 720)


def spot(mode, k, s):
    x, y, z = s["ledge"]
    grid.consistent(k == z * 5 and k in (5, 10, 15, 20), "unknown height")
    grid.consistent(
        s["attacker"] == (x, y + 1, z) and s["floor"] == (x, y, 0), "wrong landing"
    )
    caster = s["observer"]
    _a, b, c = sorted(abs(u - v) for u, v in zip(caster, s["ledge"], strict=True))
    ruler = (c + (b // 2 if mode == "alternating" else 0)) * 5
    grid.consistent(ruler == s["range"] and s["range"] <= 60, "unverified distance")
    grid.consistent(
        s["steps"] == [(0, 10, 0), (0, 9, 0), (-1, 9, 0), (-2, 9, 0)]
        and s["through"] == [s["floor"], *s["steps"][:-1]],
        "not both outside",
    )
    for col in ("steps", "through"):
        for p, q in zip(s[col], s[col][1:]):
            grid.consistent(
                sum(abs(i - j) for i, j in zip(p, q, strict=True)) == 1,
                "corner or jump",
            )
    grid.consistent(s["movement"] == 30, "grapple cost")


def sites():
    # Centre (89, 319) at (0, 0), 51-pixel grid. Ground approach below
    # the south walk; height is an explicit control not given on map 4.2.
    raw = {}
    for m in grid.MODES:
        raw[m] = {}
        for h in (5, 10, 15, 20):
            d = h // 5
            raw[m][h] = {
                "ledge": (1, 10, d),
                "attacker": (1, 11, d),
                "floor": (1, 10, 0),
                "observer": (2, 9, 0),
                "range": h,
                "steps": [(0, 10, 0), (0, 9, 0), (-1, 9, 0), (-2, 9, 0)],
                "through": [(1, 10, 0), (0, 10, 0), (0, 9, 0), (-1, 9, 0)],
                "movement": 30,
            }
    return grid.choose(raw, spot)


@dataclass(frozen=True)
class Commission:
    """Times are seconds after the shared start. Transfer is the actual living
    handover. Destruction is independently witnessed, never inferred from a KO."""

    accepted_paloma: int | None
    accepted_rosa: int | None
    separated: int | None = None
    destroyed: int | None = None
    delivered: int | None = None
    external: int | None = None
    died_under_control: int | None = None
    outside_observed: bool = False
    help_only: bool = False

    def report(self, now):
        from strength.adventure.mission_registry import current

        values = (
            self.accepted_paloma,
            self.accepted_rosa,
            self.separated,
            self.destroyed,
            self.delivered,
            self.external,
            self.died_under_control,
        )
        require(
            type(now) is int
            and now >= 0
            and all(x is None or type(x) is int and x >= 0 for x in values)
            and type(self.outside_observed) is type(self.help_only) is bool,
            "time or witness",
        )

        def seen(t):
            return t is not None and t <= now

        require(
            seen(self.accepted_paloma) and seen(self.accepted_rosa),
            "both clients must have been accepted",
        )
        require(
            all(
                t is None or t >= max(self.accepted_paloma, self.accepted_rosa)
                for t in values[2:]
            ),
            "wrong commission clock",
        )
        require(
            self.external is None
            or (
                self.delivered is not None
                and self.external >= self.delivered
                and self.destroyed is None
                and self.died_under_control is None
            ),
            "unverified outside help",
        )
        require(not self.help_only or self.delivered is not None, "no pending handover")
        require(
            self.died_under_control is None
            or (
                self.delivered is None
                and self.external is None
                and self.destroyed == self.died_under_control
                and not self.outside_observed
                and (
                    self.separated is None
                    or self.died_under_control >= self.separated + 300
                )
            ),
            "slain host",
        )
        if self.destroyed is not None and self.died_under_control is None:
            require(
                self.outside_observed
                and self.separated is not None
                and 0 <= self.destroyed - self.separated < 300,
                "not a witnessed kill during this window",
            )
        require(
            not self.help_only or self.destroyed is None, "both continuation policies"
        )
        kill = seen(self.destroyed)
        given = seen(self.delivered)
        outside = seen(self.external)
        failed = seen(self.died_under_control)
        facts = {
            "ends": True if kill or outside else None,
            "defeated": True
            if kill
            else False
            if outside or (given and self.help_only)
            else None,
            "delivered": True if given else False if failed else None,
        }
        goal = current(4, "hollow")
        require(
            goal.parts
            == (("ends", F(1, 4)), ("defeated", F(1, 4)), ("delivered", F(1, 2))),
            "changed commission shares",
        )
        result = goal.value(facts)
        require(
            result == terms.prices(**facts, independent=kill and self.outside_observed),
            "incorrect award",
        )
        return result


def clocks():
    docs = {
        "mother": Commission(0, 20, delivered=1800, external=9010, help_only=True),
        "mother-open": Commission(0, 20, delivered=1800),
        "separated": Commission(
            0, 20, separated=60, destroyed=110, delivered=1800, outside_observed=True
        ),
        "host-dead": Commission(0, 20, destroyed=110, died_under_control=110),
    }
    phases = []
    for (name, case), stamp in product(docs.items(), (20, 60, 110, 1799, 1800, 9010)):
        span = case.report(stamp)
        phases.append(
            {
                "route": name,
                "at": stamp,
                "minimum": span.low,
                "maximum": span.high,
                "rankEligible": False,
            }
        )
    table = []
    for before, waiting in product(range(4), range(6)):
        prior = terms.jobs.patient((False,) * before)
        for source in ("no-sun", "protected", "earlier-treatment"):
            total = (
                terms.jobs.patient(
                    (False,) * before + (source == "protected",) * waiting
                )
                if source != "earlier-treatment"
                else terms.jobs.patient(
                    (True,) + (False,) * (before + waiting), cure_before=1
                )
            )
            table.append(
                {
                    "initialExposed": before,
                    "additionalHours": waiting,
                    "condition": source,
                    "onArrival": prior if source != "earlier-treatment" else F(1),
                    "atCure": total,
                    "rankEligible": False,
                }
            )
    return phases, table


def stakes():
    p = []
    for f, o in product((F(1, 3), F(1, 2), F(2, 3)), (F(1, 4), F(1, 2), F(3, 4))):
        for tag, end, kill, delivered, free in (
            ("both", True, True, True, True),
            ("in-body", True, True, False, False),
            ("returned", None, False, True, False),
            ("after-help", True, False, True, False),
            ("separated-only", True, True, None, True),
        ):
            v = terms.prices(
                ends=end,
                defeated=kill,
                delivered=delivered,
                independent=free,
                first=f,
                outcome=o,
            )
            p.append(
                {
                    "first": f,
                    "cureShare": o,
                    "witness": tag,
                    "low": v.low,
                    "high": v.high,
                    "rankEligible": False,
                }
            )
    return p


def conditional(t, first, outcome, *, elapsed=1800, helped=False):
    """A traced carry to the west door, followed by a separately supplied
    route time. No assumed extra attack or decision taken from a true HP threshold."""
    require(
        type(elapsed) is int and elapsed >= 0 and type(helped) is bool, "missing time"
    )
    # Longest sequence is five Death Saves. Each alternating aid/turn pair
    # shares a round. Extra slack for approach, grapple and clearing the door.
    safe = t["protected"] + t["stableAtZero"]
    known = elapsed + 60 < 3600
    lost = t["dead"]
    # Only assign a cure after the external work actually happens.
    live = 1 - first + int(helped) * first * outcome
    low = lost * first + int(known) * safe * live
    high = (
        (1 - lost - int(known) * safe)
        + lost * first
        + int(known) * safe * (1 - first + first * outcome)
    )
    require(0 <= low <= high <= 1, "unknown gap")
    return low, high


def no_further_fight(rows):
    # Conditional aftermath: no further hostile action between stabilization
    # and the handoff, demon not separately defeated. Keep the common
    # alternate outside the main grade.
    ref = {q["case"]: q for q in rows if q["identity"] == "Ref"}
    out = []
    for q in rows:
        if q["case"] not in ("react", "noSaves") or q["identity"] == "Ref":
            continue
        for f, o in product((F(1, 3), F(1, 2), F(2, 3)), (F(1, 4), F(1, 2), F(3, 4))):
            r = ref[q["case"]]
            a, b = conditional(q, f, o)
            c, d = conditional(r, f, o)
            x, y = conditional(q, f, o, helped=True)
            z, w = conditional(r, f, o, helped=True)
            require(x == y - q["awake"] and z == w - r["awake"], "incomplete path")
            out.append(
                {
                    "identity": q["identity"],
                    "variant": q["variant"],
                    "case": q["case"],
                    "first": f,
                    "inner": o,
                    "returned": a,
                    "due": b,
                    "netKnown": a - c,
                    "lower": a - d,
                    "upper": b - c,
                    "witnessed": x,
                    "helpedKnown": x - z,
                    "helpedLow": x - w,
                    "helpedHigh": y - z,
                    "rankEligible": False,
                }
            )
    return out


def build(root, out):
    from strength.adventure import foundry_window as source

    if __package__:
        from . import foundry_injuries as opening
    else:
        import foundry_injuries as opening
    require(
        not out.exists()
        and all(not z.resolve().is_relative_to(ROOT.resolve()) for z in (root, out)),
        "external folder",
    )
    manifest = json.loads((root / "manifest.json").read_bytes())
    require(
        manifest == json.loads((cards.PUBLIC / "evidence.json").read_bytes())["raw"],
        "different opening",
    )
    pop, menu, signature = loadouts(root)
    require(signature == LEVEL, "changed menu")
    require(
        pop["Fighter", ""] == {(False, False, False, False, 2): F(1)},
        "unconfirmed fighter support",
    )
    subset = sweep(pop)
    all_trios = sweep(pop, False)
    proof, attacks = opening.study()
    require(proof == sites(), "different grids")
    heroes = source.crew()
    gear = burden_sheets.kit("Fighter", 4)
    require(
        heroes["Fighter"]["dex"] == 4
        and "Scimitar" in [s[0] for s in gear["items"]]
        and gear["load100"] <= gear["normal100"],
        "wrong weapon",
    )
    hits = [
        {"hpStart": n, "oneStrike": melee(n), "rankEligible": False}
        for n in range(1, 79)
    ]
    results = no_further_fight(subset)
    history = data(cards.PUBLIC / "history.csv")
    added = []
    for k in ORDER[1:]:
        record = {
            u["identity"] + "|" + u["variant"]: u
            for u in subset
            if u["case"] == "react"
        }
        changed = {
            u["identity"] + "|" + u["variant"]: u for u in subset if u["case"] == k
        }
        for key in ("intactAndSpell", "safeAndSpell", "protected", "dead"):
            scope = "4/landing/" + key + "/" + k
            tags = Counter()
            for t, r0 in sorted(record.items()):
                if r0["identity"] == "Ref":
                    continue
                amounts = [
                    x[key] for x in (r0, changed[t], record["Ref|"], changed["Ref|"])
                ]
                row = ledger.flow(
                    scope,
                    r0["identity"],
                    r0["variant"],
                    "route",
                    key,
                    "Ref",
                    amounts,
                    lambda f: (f, f),
                )
                tags[row["known"]] += 1
                added.append(row)
            history.append(
                dict(
                    scope=scope,
                    n=sum(tags.values()),
                    **{s: tags[s] for s in ledger.LABELS},
                )
            )
    cases, clocks_ = clocks()
    pieces = {
        "chronology": cases,
        "patient": clocks_,
        "menus": menu,
        "offers": all_trios + subset,
        "weights": stakes(),
        "carry": results,
        "opening": attacks,
        "strike": hits,
        "effects": added,
        "history": history,
    }
    out.mkdir()
    summary = meta(opening)
    summary["tables"] = [
        save(out, k, v, compress=k in ("menus", "offers", "carry", "effects"))
        for k, v in pieces.items()
    ]
    (out / "evidence.json").write_bytes(encode(summary))
    print(proof, [(k, len(v)) for k, v in pieces.items()])


LEVEL = "8bc6a8743b0dd48660b5aeca903d5f5f0bd21cb366218b4380bf6b4daa9c0eb2"


def meta(opening):
    return {
        "rankEligible": False,
        "rules": terms.spells(),
        "locations": pins(),
        "weapon": burden_sheets.item("Scimitar")["hash"],
        "start": digest(burden_sheets.kit("Fighter", 4)),
        "level": LEVEL,
        "grid": sites(),
        "code": {
            p.name: sha(p.read_bytes())
            for p in (
                Path(__file__),
                Path(opening.__file__),
                Path(opening.window.__file__),
            )
        },
        "previous": sha((cards.PUBLIC / "evidence.json").read_bytes()),
    }


def verify():
    if __package__:
        from . import foundry_injuries as opening
    else:
        import foundry_injuries as opening
    p = json.loads((PUBLIC / "evidence.json").read_bytes())
    tables = p.pop("tables")
    require(
        p == meta(opening)
        and [(k, n) for k, n, h in tables]
        == [
            ("chronology.csv", 24),
            ("patient.csv", 72),
            ("menus.csv.gz", 2243),
            ("offers.csv.gz", 3990),
            ("weights.csv", 45),
            ("carry.csv.gz", 10242),
            ("opening.csv", 72),
            ("strike.csv", 78),
            ("effects.csv.gz", 11380),
            ("history.csv", len(data(cards.PUBLIC / "history.csv")) + 20),
        ],
        "different coverage",
    )
    for f, n, h in tables:
        require(
            sha((PUBLIC / f).read_bytes()) == h and len(data(PUBLIC / f)) == n,
            "changed observations",
        )


if __name__ == "__main__":
    if len(sys.argv) == 1:
        verify()
    else:
        build(*map(Path, sys.argv[1:3]))
