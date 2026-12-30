"""Level 16. A transporter is a visited destination, not another spell slot.
Conditional crossing, independent of the dock's safety and Chapter 1 XP.
"""

import json
import sys
from collections import Counter
from dataclasses import dataclass, replace
from functools import lru_cache
from itertools import combinations
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import lily_census as census
from strength.adventure import spire_resources as spire
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/landing-20261226"
RULES = {
    "actions.json#/action/28": "9392ba604cada46396e257a5921d2cbdfed1bde055d014cc9fcc4d4e2f2b6579",
    "class/class-warlock.json#/classFeature/21": "18dd189d6b1cb755593bdd11ad71dba4bbe474d965a4c2934a444d8291524435",
    "class/class-warlock.json#/class/1": "f324a1fac3383e5164c4f008094ffaec6f89fcaf773ab5b69b5dde1f921297f5",
    "spells/spells-xphb.json#/spell/12": "f57bccc454839cd906777ad7796f16adc4000d49a6b47fff095d1473674af787",
    "spells/spells-xphb.json#/spell/51": "21f38fcde934a29c81ff2c287ed013d684a980f9c49839f960b6abefff502e85",
}
LINKS = {
    "1/4/3/3": "4a0ca4beeecd3d2d73df71c9dab3ca0db829e40a31acf4fb330210468f6d50cd",
    "1/4/3/5": "11fc030d4433dfa00a703554223e25b5c4672066a6d71645739e8b5e33084ca8",
    "1/4/3/6": "3fbf40e2b6f37883cee721295bb8fb5e8867a7ebe665ed8f8f3481cb7d747128",
    "1/4/3/4/7/1": "6b215bafd56d6d54d43d18f76d0e8ba4737347a102b90cea2abbda78b39e1e76",
    "1/4/3/2/2/0": "84a39b18675dffa5d349991888c6d44ab42ea2d8588e54f1913fc8520914d383",
    "2/4/3/5/4": "8cf33257da37e07503b0d6434cd85c23105b111bf23898bdaf6208db38930bb1",
}
SEATS = frozenset(range(4))


def sources():
    spire.run()
    for k, h in RULES.items():
        require(digest(read(*k.split("#"))) == h, "different spell or class")
    for k, h in LINKS.items():
        require(
            digest(
                read(
                    "adventure/adventure-icc.json",
                    "/adventureData/0/data/" + k.replace("/", "/entries/"),
                )
            )
            == h,
            "check transporter",
        )
    return {
        "code": sha(Path(__file__).read_bytes()),
        "source": digest([LINKS, RULES]),
        "earlier": sha((spire.PUBLIC / "evidence.json").read_bytes()),
        "rankEligible": False,
    }


def lift(*, fallen, at):
    """Seconds after Deathwhisper dies. Down, wait, up, wait. Stop before boarding after departure."""
    require(type(fallen) is bool and type(at) is int and at >= 0, "bad clock")
    if not fallen:
        return None
    phase = at % 240
    return at - phase + 180 + (240 if phase >= 120 else 0)


@dataclass(frozen=True, order=True)
class Stock:
    door: bool
    slots: tuple[int, ...]
    pact: int = 0
    maximum: int = 0
    eye: bool = False
    sight: bool = False

    def __post_init__(self):
        require(
            all(type(q) is bool for q in (self.door, self.eye, self.sight))
            and type(self.slots) is tuple
            and all(type(rank) is int and 3 <= rank <= 9 for rank in self.slots)
            and type(self.pact) is type(self.maximum) is int
            and 0 <= self.pact <= self.maximum <= 3,
            "incorrect inventory",
        )

    def pay(self, rank):
        # At this level the only eligible Pact Magic pool in these cards
        # is rank five. A lower-rank named multiclass pact never enters here.
        use = next((i for i, n in enumerate(self.slots) if n >= rank), None)
        if self.pact and (use is None or self.slots[use] >= 5):
            return replace(self, pact=self.pact - 1), 5
        if use is not None:
            return replace(
                self, slots=self.slots[:use] + self.slots[use + 1 :]
            ), self.slots[use]
        return None

    def restore(self):
        return replace(
            self, pact=min(self.maximum, self.pact + (self.maximum + 1) // 2)
        )

    def calls(self):
        return (sum(s >= 4 for s in self.slots) + self.pact) if self.door else 0


def card(c):
    known = set(c["known"])
    slots = tuple(i for i, n in enumerate(c["slots"], 1) if i >= 3 for _ in range(n))
    p = c["pact"]
    if c["cls"] == "Warlock" and not p:
        require(slots == (5, 5, 5) and c["levels"] == {"Warlock": 16}, "pact history")
        n, slots = 3, ()
    elif p and p["rank"] >= 4:
        require(
            p["rank"] == 5 and c["levels"].get("Warlock") == 15 and p["count"] == 3,
            "wrong pact rank",
        )
        n = 3
    else:
        n = 0
    return Stock(
        "Dimension Door" in known,
        slots,
        n,
        n,
        "Arcane Eye" in known,
        "Clairvoyance" in known,
    )


@dataclass(frozen=True)
class Site:
    link: str
    seconds: int
    ready: frozenset = frozenset()
    distance: int = 400
    safe: bool = True
    # Tracked directions are real input, not inferred from a node name.
    directions: frozenset = SEATS

    def __post_init__(self):
        require(
            self.link in ("off", "individual", "shared")
            and type(self.seconds) is int
            and self.seconds >= 0
            and type(self.distance) is int
            and self.distance > 0
            and type(self.safe) is bool
            and all(
                type(s) is frozenset and s <= SEATS and all(type(v) is int for v in s)
                for s in (self.ready, self.directions)
            ),
            "unverified window",
        )


def route(kind, who, pilots):
    """One Magic action at a time in a quiet bounded staging exercise.
    Both pads have unobstructed egress: previous arrivals can step off.
    """
    other = sorted(SEATS - set(pilots))
    if kind == "pair":
        return (("out", pilots[0], other[0]), ("out", pilots[1], other[1]))
    if kind == "share":
        return (
            ("out", who, other[0]),
            ("activate", who, None),
            ("ride", other[1], None),
            ("ride", other[2], None),
        )
    require(kind in ("return", "self"), "unknown route")
    hops = [("activate", who, None)] if kind == "return" else []
    for i, v in enumerate(other):
        if i:
            hops.append(("ride" if kind == "return" else "back", who, None))
        hops.append(("out", who, v))
    return tuple(hops)


@dataclass(frozen=True)
class Log:
    actions: tuple
    remaining: tuple
    at_upper: frozenset
    activated: tuple
    rite_used: frozenset
    seconds: int
    door_casts: int
    ranks: int


def trace(team, site, steps):
    """A feasible schedule only. Interrupted, ill-informed or unpaid schedules cannot certify transport."""
    require(len(team) == 4 and all(isinstance(t, Stock) for t in team), "party missing")
    members = list(team)
    at = set()
    activated = [set(), set()]
    spent = set()
    used = elapsed = price = 0
    events = []
    if not site.safe or site.distance > 500:
        return None
    for kind, i, p in steps:
        require(
            type(i) is int
            and i in SEATS
            and (p is None or type(p) is int and p in SEATS and p != i),
            "invalid actors",
        )
        require(
            kind in ("out", "back", "ride", "activate", "rite"), "unrecognized move"
        )
        if kind != "out":
            require(p is None, "unauthorized passenger")
        side = int(i in at)
        if kind == "rite":
            if (
                i not in site.ready
                or i in spent
                or members[i].pact == members[i].maximum
            ):
                return None
            members[i] = members[i].restore()
            spent.add(i)
        elif kind == "activate":
            if site.link == "off" or i in activated[side]:
                return None
            activated[side].add(i)
        elif kind == "ride":
            dest = activated[1 - side]
            if (
                site.link == "off"
                or not dest
                or (i not in dest and site.link != "shared")
            ):
                return None
            at.symmetric_difference_update([i])
        else:
            if (
                i not in site.directions
                or not members[i].door
                or (kind == "out") == bool(side)
            ):
                return None
            if p is not None and p in at:
                return None
            paid = members[i].pay(4)
            if not paid:
                return None
            members[i], rank = paid
            used += 1
            price += rank
            at.symmetric_difference_update([i])
            if p is not None:
                at.add(p)
        elapsed += 60 if kind == "rite" else 6
        if elapsed > site.seconds:
            return None
        events.append((elapsed, kind, i, p))
    if at != SEATS:
        return None
    return Log(
        tuple(events),
        tuple(members),
        frozenset(at),
        tuple(map(frozenset, activated)),
        frozenset(spent),
        elapsed,
        used,
        price,
    )


@lru_cache(None)
def best(team, site):
    if not site.safe or site.distance > 500:
        return None
    active = [i for i, c in enumerate(team) if c.door and i in site.directions]
    options = []
    for a, b in combinations(active, 2):
        rites = tuple(
            ("rite", i, None) for i in (a, b) if not team[i].calls() and i in site.ready
        )
        v = trace(team, site, rites + route("pair", a, (a, b)))
        if v:
            options.append(v)
    for i in active:
        for mode in ("share", "return", "self"):
            if mode == "share" and site.link != "shared":
                continue
            if mode == "return" and site.link == "off":
                continue
            steps = route(mode, i, (i,))
            if team[i].calls() >= (
                1 if mode == "share" else 3 if mode == "return" else 5
            ):
                v = trace(team, site, steps)
                if v:
                    options.append(v)
            elif i in site.ready and team[i].maximum:
                for j in range(len(steps)):
                    v = trace(team, site, steps[:j] + (("rite", i, None),) + steps[j:])
                    if v:
                        options.append(v)
    # Retain cheaper legal alternatives even if the full budget is available.
    # Minimize Door uses first for this resource comparison, never award extra XP.
    return (
        min(options, key=lambda x: (x.door_casts, x.ranks, x.seconds))
        if options
        else None
    )


def briefing(
    team, *, mode, focus, logs, visible, passable=True, range_ft=400, walk_ft=450
):
    """Payment, observation time and resulting ability to give directions."""
    require(
        mode in ("eye", "sensor")
        and all(type(v) is bool for v in (focus, logs, visible, passable))
        and type(range_ft) is type(walk_ft) is int
        and 0 < range_ft <= walk_ft,
        "uncertified report",
    )
    for i, owner in enumerate(team):
        if mode == "eye":
            if not owner.eye:
                continue
            rank = 4
            duration = max(1, (walk_ft + 29) // 30) * 6
            learned = passable and duration <= 3600 and visible
        else:
            if not focus or not owner.sight or range_ft > 5280:
                continue
            rank = 3
            duration = 600
            learned = visible
        payment = owner.pay(rank)
        if payment is None:
            continue
        user, cost = payment
        updated = team[:i] + (user,) + team[i + 1 :]
        # Direct visualization is personal. Shared directions need a full log
        # of the eye's route. A distant image alone is not a measured vector.
        access = SEATS if (mode == "eye" and logs) else frozenset([i])
        yield i, updated, duration, cost, access if learned else frozenset()


def spent_once(team):
    """Control only. One previously used qualifying slot per eligible carrier."""
    out = []
    for t in team:
        paid = t.pay(4) if t.door else None
        out.append(paid[0] if paid else t)
    return tuple(out)


@lru_cache(None)
def findings(team):
    flags = frozenset(i for i, s in enumerate(team) if s.maximum)
    old = best(team, Site("off", 120))
    personal = best(team, Site("individual", 120))
    shared = best(team, Site("shared", 120))
    quick = best(team, Site("off", 30, flags))
    wait = best(team, Site("off", 120, flags))
    both = best(team, Site("individual", 120, flags))
    require(
        bool(old) == bool(quick)
        and (not old or personal and shared)
        and (not personal or shared and both)
        and (not wait or both),
        "missing legal alternative",
    )

    def survey(method, log):
        return any(
            dirs
            and best(after, Site("individual", 1200 - duration, flags, directions=dirs))
            for i, after, duration, rank, dirs in briefing(
                team, mode=method, focus=True, logs=log, visible=True
            )
        )

    spent = spent_once(team)
    off_after = best(spent, Site("off", 120))
    personal_after = best(spent, Site("individual", 120))
    shared_after = best(spent, Site("shared", 120))
    recovered = best(spent, Site("individual", 120, flags))
    without_after = best(spent, Site("off", 120, flags))
    require(
        not off_after or personal_after and shared_after and old,
        "spending improved simple options",
    )
    require(
        not personal_after or personal and shared_after and recovered,
        "lost safe return",
    )
    return (
        bool(old),
        bool(personal),
        bool(shared),
        bool(wait),
        bool(both),
        survey("eye", False),
        survey("eye", True),
        survey("sensor", False),
        old.door_casts if old else 0,
        personal.door_casts if personal else 0,
        shared.door_casts if shared else 0,
        bool(off_after),
        bool(personal_after),
        bool(shared_after),
        bool(recovered),
        bool(without_after),
    )


FIELDS = (
    "without",
    "personal",
    "shared",
    "rite",
    "either",
    "eye",
    "logged",
    "sensor",
    "calls",
    "personalCalls",
    "sharedCalls",
    "spentOffline",
    "spentPersonal",
    "spentShared",
    "spentRecovery",
    "spentRite",
)


def compare(root):
    pop = {}
    roles = {}
    for k, role, n, v, groups in spire.idx.records(root):
        if n != 16:
            continue
        if role == "build":
            saved = spire.idx.named_cards.card(root / "cards", k, n, v)
            require(groups[0][1][0]["proof"] == digest(saved), "wrong named plan")
            groups = [[1, [spire.idx.sheet(spire.careers.current(saved), True)]]]
        pop[k, v] = spire.runs.distribution(groups, card)
        roles[k, v] = role
    require(len(pop) == 548, "missing sixteenth-level card")
    trios = spire.runs.bin_companions(pop)

    @lru_cache(None)
    def one(subject):
        out = Counter()
        for group, p in trios.items():
            team = (subject, *group)
            for k, score in zip(FIELDS, findings(team), strict=True):
                out[k] += p * score
        return out

    aggregate = {}
    for k, choices in pop.items():
        row = Counter()
        for tag, p in choices.items():
            for name, v in one(tag).items():
                row[name] += p * v
        aggregate[k] = row
    ref = aggregate["Ref", ""]
    raw = []
    change = []
    old = {
        (x["identity"], x["variant"]): x
        for x in data(spire.PUBLIC / "transport.csv.gz")
    }
    tests = (
        ("without", "personal"),
        ("personal", "shared"),
        ("without", "rite"),
        ("eye", "logged"),
        ("spentOffline", "spentPersonal"),
        ("spentPersonal", "spentShared"),
        ("spentPersonal", "spentRecovery"),
        ("spentRite", "spentRecovery"),
    )
    for ident, t in aggregate.items():
        k, v = ident
        require(
            float(t["without"]) == float(old[ident]["relay"]), "lost earlier crossing"
        )
        raw.append(
            dict(
                identity=k,
                variant=v,
                role=roles[ident],
                **{m: float(t[m]) for m in FIELDS},
                **{m + "Delta": float(t[m] - ref[m]) for m in FIELDS},
                rankEligible=False,
            )
        )
        if k == "Ref":
            continue
        for x, y in tests:
            change.append(
                ledger.flow(
                    "16/link/" + x + "/" + y,
                    k,
                    v,
                    roles[ident],
                    "conditional crossing",
                    "Ref",
                    (t[x], t[y], ref[x], ref[y]),
                    lambda val: (val, val),
                )
            )
    history = data(census.PUBLIC / "history.csv")
    require(len(history) == 2090, "audit previous comparisons")
    for x, y in tests:
        scope = "16/link/" + x + "/" + y
        counts = Counter(v["known"] for v in change if v["scope"] == scope)
        require(sum(counts.values()) == 547, "missing reference")
        history.append(
            dict(scope=scope, n=547, **{k: counts[k] for k in ledger.LABELS})
        )
    return {"access": raw, "changes": change, "history": history}


def ranges():
    """Side elevations, not a reconstructed published map. Both endpoints and
    a 5 ft adjacent passenger landing are independently known unoccupied."""
    from strength.adventure import grid_policy as grid
    from strength.adventure import lifeline_grid

    batches = {}
    for mode in grid.MODES:
        samples = {}
        for rise, side in ((400, 0), (475, 100), (500, 0), (505, 0)):
            squares = (side // 5, rise // 5)
            value = lifeline_grid.feet(mode, (0, 0), squares)
            person = Stock(True, (), 3, 3)
            team = (person,) + (Stock(False, ()),) * 3
            run = best(team, Site("individual", 120, distance=value))
            samples[rise, side] = {
                "grid": mode,
                "rise": rise,
                "offset": side,
                "distance": value,
                "all": run is not None,
                "casts": run.door_casts if run else None,
                "seconds": run.seconds if run else None,
                "rankEligible": False,
            }
        batches[mode] = samples

    def cross(mode, key, row):
        rise, side = key
        y = 0
        for j in range(1, 1 + rise // 5):
            y += 10 if mode == "alternating" and j <= side // 5 and j % 2 == 0 else 5
        grid.consistent(
            row["distance"] == y and row["all"] == (y <= 500),
            "range and legal path disagree",
        )

    choice = grid.choose(batches, cross)
    return [
        dict(q, primary=mode == choice["primary"])
        for mode, rows in batches.items()
        for q in rows.values()
    ]


def clocks():
    baseline = Stock(False, ())
    pact = Stock(True, (), 3, 3)
    pair = Stock(True, (4,), 0, 0)
    one = frozenset((0,))
    for case, group in (
        ("one", (pair, baseline)),
        ("pair", (pair, pair)),
        ("warlock", (pact, baseline)),
        ("one-used", (replace(pact, pact=2), baseline)),
        ("two-used", (replace(pact, pact=1), baseline)),
    ):
        team = (*group, baseline, baseline)
        for access in ("off", "individual", "shared"):
            for rite in (False, True):
                for span in (12, 24, 30, 36, 60, 90, 96):
                    m = best(
                        team,
                        Site(
                            access,
                            span,
                            one if rite and group[0].maximum else frozenset(),
                        ),
                    )
                    yield {
                        "case": case,
                        "access": access,
                        "available": rite,
                        "window": span,
                        "arrived": bool(m),
                        "time": m.seconds if m else None,
                        "calls": m.door_casts if m else None,
                        "restored": bool(m and m.rite_used),
                        "steps": str(m.actions) if m else "",
                        "rankEligible": False,
                    }


def run(root=None, out=None):
    meta = sources()
    if out is not None:
        require(
            not out.exists()
            and not any(
                t.resolve().is_relative_to(ROOT.resolve()) for t in (root, out)
            ),
            "external only",
        )
        require(
            json.loads((root / "manifest.json").read_bytes())
            == spire.runs.verify()["raw"],
            "unrecognized cards",
        )
        out.mkdir()
        views = compare(root) | {"ranges": ranges(), "clocks": list(clocks())}
        meta["tables"] = [
            save(out, n, t, compress=n in ("access", "changes"))
            for n, t in views.items()
        ]
        (out / "evidence.json").write_bytes(encode(meta))
        return
    v = json.loads((PUBLIC / "evidence.json").read_bytes())
    tabs = v.pop("tables")
    require(meta == v, "updated resource")
    for (f, n, h), (name, count) in zip(
        tabs,
        (
            ("access.csv.gz", 548),
            ("changes.csv.gz", 4376),
            ("history.csv", 2098),
            ("ranges.csv", 8),
            ("clocks.csv", 210),
        ),
        strict=True,
    ):
        require(
            f == name
            and n == count == len(data(PUBLIC / f))
            and h == sha((PUBLIC / f).read_bytes()),
            "updated tables",
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
