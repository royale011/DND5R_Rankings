"""Evidence for the Nightsea. Keep ship directions, promises and original custody distinct."""

import json
import sys
from collections import Counter
from dataclasses import dataclass
from fractions import Fraction as F
from functools import cache
from itertools import product
from pathlib import Path

from strength.adventure import benefit_review as ledger
from strength.adventure import chapter_endings as ends
from strength.adventure import current_openings
from strength.adventure import foundry_reach as last
from strength.adventure import opening_checks as cards
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.chapter_trials import save
from strength.adventure.field_challenges import Check, probability
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest, encode

PUBLIC = ROOT / "docs/work-notes/sea-terms-20261227"
HERE = "adventure/adventure-jttrc.json"
ROOT_KEY = "/adventureData/0/data/12/entries/"
LEVEL = "bdc5b26e76d329d2ed5e4187575116b4bc5097f1c673502a0c0c66f49dd68695"
COAST = ("Atiba-Pa", "Djeneba")
CITY = ("Zisatta", "Broumane")
WEEK = 7 * 86400
REF = ("Ref", "")


def sources():
    refs = [
        (HERE, ROOT_KEY + p)
        for p in (
            "5/entries/6",
            "7/entries/4",
            "8/entries/6",
            "9/entries/5",
            "10/entries/0",
            "10/entries/5/entries/6",
            "10/entries/6",
            "11",
        )
    ]
    refs.extend(
        [
            ("class/class-bard.json", "/subclassFeature/16"),
            ("class/class-rogue.json", "/classFeature/38"),
            ("class/class-fighter.json", "/classFeature/27"),
            ("actions.json", "/action/21"),
            ("actions.json", "/action/27"),
        ]
    )
    facts = {key + "#" + path: digest(read(key, path)) for key, path in refs}
    require(
        set(COAST + CITY) == ends.CLIENTS and ends.TOMES == {"Aegis", "Blackmist"},
        "different promise",
    )
    table = "/bookData/0/data/1/entries/11/entries/3/entries/3/entries/1"
    dcs = read("book/book-xphb.json", table)
    require(
        [int(t[1]) for t in dcs["rows"]][1:4] == [10, 15, 20],
        "unknown difficulty bands",
    )
    facts["book/book-xphb.json#" + table] = digest(dcs)
    return facts


@dataclass(frozen=True)
class Offer:
    who: str
    terms: str
    spoken: int
    settled: int
    directions: int
    agreed_copy: int | None = None

    def __post_init__(self):
        ends.moment(self.spoken, self.settled, self.directions)
        require(
            self.who in CITY
            and self.terms in ("copy", "original")
            and self.spoken <= self.settled < self.directions,
            "no actual bargain",
        )
        if self.terms == "copy":
            ends.moment(self.agreed_copy)
            require(
                self.who == "Zisatta"
                and self.spoken <= self.agreed_copy <= self.settled,
                "no advance consent",
            )
        else:
            require(self.agreed_copy is None, "cannot quietly change the bargain")


@dataclass(frozen=True)
class Copy:
    brought: int
    finished: int
    retained: frozenset

    def __post_init__(self):
        ends.moment(self.brought, self.finished)
        require(
            self.brought < self.finished
            and type(self.retained) is frozenset
            and self.retained <= ends.TOMES,
            "invalid copy interval",
        )


@dataclass(frozen=True)
class Word:
    """Intention at the promise is an input. Never infer it from delivery."""

    decided: int
    intent: str
    learned: int | None = None
    changed: int | None = None
    news: str | None = None

    def __post_init__(self):
        ends.moment(self.decided)
        require(self.intent in ("sincere", "pretext", "unknown"), "unsourced intention")
        if self.changed is not None:
            ends.moment(self.learned, self.changed)
            require(
                self.intent == "sincere"
                and self.decided < self.learned <= self.changed
                and type(self.news) is str
                and self.news.strip(),
                "not an informed change",
            )
        else:
            require(self.learned is self.news is None, "unsupported change")

    def view(self, at):
        ends.moment(at)
        if at < self.decided:
            return "unasked"
        if self.intent == "pretext":
            return "comparison"
        if self.intent == "unknown":
            return "unclassified"
        if self.changed is not None and self.changed <= at:
            return "reconsidered"
        return "intended"


def choose(*, promised, available, can_copy, can_wait, independent, pretext=False):
    """Options heard by the crew. Only an actual agreement changes the cost.
    The assessor's client, destination DCs and future replies are not inputs."""
    ends.check(can_wait, independent, pretext)
    require(
        (promised is None or promised in ends.CLIENTS)
        and type(available) is frozenset
        and available <= set(CITY)
        and (can_copy is None or type(can_copy) is bool and "Zisatta" in available),
        "not the observed audience",
    )
    if independent:
        return "own-route"
    if promised in available:
        return "honor"
    if promised is None:
        return "hear-terms"
    if can_copy and can_wait and promised in COAST:
        return "agree-copy"
    if can_copy is None and "Zisatta" in available and can_wait and promised in COAST:
        return "ask-copy"
    if pretext and available:
        return "comparison"
    return "seek-alternative"


@dataclass(frozen=True)
class Passage:
    """One of two verified leads. The party may never have met the council.
    A direction does not prove arrival at the ship. Times are observed events."""

    start: int
    wreck: int
    obtained: int
    journey: ends.Return
    deal: Offer | None = None
    independent: int | None = None
    proof: str | None = None
    copy: Copy | None = None
    evaded: int | None = None
    word: Word | None = None

    def __post_init__(self):
        ends.moment(self.start, self.wreck, self.obtained)
        require(
            isinstance(self.journey, ends.Return)
            and self.start < self.wreck <= self.obtained <= self.journey.left,
            "impossible recovery",
        )
        self.journey.verdict("Atiba-Pa", closed=False)
        if self.deal is None:
            ends.moment(self.independent)
            require(
                type(self.proof) is str
                and self.proof.strip()
                and self.start <= self.independent < self.wreck,
                "unknown alternative route",
            )
        else:
            require(
                type(self.deal) is Offer
                and self.start <= self.deal.spoken
                and self.deal.directions < self.wreck
                and self.independent is self.proof is None,
                "mismatched lead",
            )
        if self.word is not None:
            require(
                type(self.word) is Word
                and self.deal is not None
                and self.word.decided == self.deal.settled
                and (
                    self.word.changed is None or self.word.changed <= self.journey.given
                )
                and (
                    self.word.changed is None
                    or self.evaded is None
                    or self.word.changed <= self.evaded
                ),
                "intent belongs to another event",
            )
        if self.copy is not None:
            require(
                isinstance(self.copy, Copy)
                and self.deal is not None
                and self.deal.terms == "copy"
                and self.obtained < self.copy.brought
                and self.copy.finished <= self.journey.left
                and self.copy.retained <= self.journey.recovered,
                "unavailable volumes",
            )
        if self.evaded is not None:
            ends.moment(self.evaded)
            require(
                self.deal is not None
                and self.deal.who == "Broumane"
                and self.obtained < self.evaded <= self.journey.left,
                "no witnessed deception",
            )

    def observe(self, at, client, *, closed=False):
        ends.moment(at)
        ends.check(closed)
        require(
            self.start <= at
            and client in ends.CLIENTS
            and (not closed or at >= self.journey.given),
            "not the appointed time or client",
        )
        sworn = self.deal if self.deal and self.deal.settled <= at else None
        way = self.independent if self.deal is None else self.deal.directions
        physical = at >= self.journey.given
        # Explicit consent to make a copy changes Zisatta's terms only.
        # It doesn't change the surface order. A lie changes neither one.
        copied = bool(
            self.copy
            and at >= self.copy.finished
            and ends.copied(
                consent=True,
                available=self.copy.brought,
                complete=self.copy.finished,
                departed=self.copy.finished,
                in_hand=self.copy.retained,
            )
        )
        target = (
            self.journey.verdict(client, closed=closed)["books"] if physical else None
        )
        counterpart = None
        if sworn:
            if sworn.terms == "copy":
                counterpart = ends.result(copied, closed or at >= self.journey.left)
            elif physical:
                counterpart = self.journey.verdict(sworn.who, closed=closed)["books"]
        return {
            "intention": self.word.view(at)
            if self.word
            else ("unclassified" if sworn else "unasked"),
            "directions": at >= way,
            "atWreck": at >= self.wreck,
            "copy": copied,
            "deceived": self.evaded is not None and at >= self.evaded,
            "originals": target,
            "counterpart": counterpart,
        }


def stories():
    histories = []
    promise = Offer("Zisatta", "copy", 60, 120, 10920, 100)
    direct = Offer("Zisatta", "original", 60, 120, 10920)
    other = Offer("Broumane", "original", 60, 120, 10920)
    copied = Copy(30060, 30060 + WEEK, ends.TOMES)
    for client in sorted(ends.CLIENTS):
        for name, deal, copy, ignored in (
            ("independent", None, None, None),
            ("original", direct, None, None),
            ("copy", promise, copied, None),
            ("short", promise, Copy(30060, 30060 + WEEK - 1, ends.TOMES), None),
            ("diverted", other, None, 30065),
            ("pretext", other, None, 30065),
            ("later", other, None, 30065),
        ):
            out = copy.finished if copy else 30240
            # Controlled observations after recovery; the last leg is
            # witnessed. These numbers are not a prescribed ship timetable.
            for receiver in sorted(ends.CLIENTS):
                final = ends.Return(
                    ends.TOMES, out, out + 9000, out + 9006, receiver, ends.TOMES
                )
                trip = Passage(
                    0,
                    19920,
                    21060,
                    final,
                    deal,
                    10920 if not deal else None,
                    "independent fix" if not deal else None,
                    copy,
                    ignored,
                    Word(120, "pretext")
                    if name == "pretext"
                    else Word(
                        120, "sincere", 21070, 21076, "heard the custodians' request"
                    )
                    if name == "later"
                    else Word(120, "sincere")
                    if name in ("original", "copy", "short")
                    else None,
                )
                for tick in (
                    59,
                    120,
                    10919,
                    10920,
                    19920,
                    30060,
                    out,
                    final.given - 1,
                    final.given,
                ):
                    evidence = trip.observe(tick, client, closed=tick == final.given)
                    histories.append(
                        dict(
                            client=client,
                            case=name,
                            to=receiver,
                            at=tick,
                            **evidence,
                            rankEligible=False,
                        )
                    )
    return histories


def profile(c):
    floor = any(t[:2] == ["skillfloor", "Silver Tongue"] for t in c["traits"])
    return tuple(
        (
            c["skill"][idx],
            key in c["trained"],
            floor or c["rogue"] >= 7 and key in c["trained"],
            c["levels"].get("Fighter", 0) >= 2,
        )
        for key, idx in (("Persuasion", 8), ("Deception", 9))
    )


@cache
def advantage(floor, edge):
    if edge:
        return F(sum(max(floor, a, b) for a, b in product(range(1, 21), repeat=2)), 400)
    return F(sum(max(floor, a) for a in range(1, 21)), 20)


@cache
def lead(team, which, aid):
    # Pilot only. Neither the opponent nor the destination DC is an input.
    require(
        type(aid) is str and aid in ("plain", "mean", "floor", "typical"),
        "unregistered dispatch",
    )
    choices = []
    for i, p in enumerate(team):
        for s in which:
            mod, trained, talent, tactic = p[s]
            floor = 10 if talent else 1
            help_ = aid != "plain" and any(
                j != i and row[s][1] for j, row in enumerate(team)
            )
            die = 10 if tactic and aid != "plain" else 0
            expected = advantage(floor, help_) + mod + (F(11, 2) if die else 0)
            ability = Check(mod, floor, help_, trained)
            bar = mod + floor + int(bool(die))
            priority = (
                bar
                if aid == "floor"
                else sum(probability(ability, level, die) for level in (10, 15, 20))
                if aid == "typical"
                else expected
            )
            choices.append(((priority, expected, mod + floor, -i, -s), (ability, die)))
    return max(choices)[1]


@cache
def chance(team, which, dc, aid):
    check, die = lead(team, which, aid)
    return probability(check, dc, die), probability(check, dc, die) - probability(
        check, dc
    )


@cache
def offer(team, aid):
    # Entries with support have the actions to help, a suitable common
    # approach and at least two Wind uses. No oath or fictitious receiver
    # is invented if an NPC refuses. Measures below stop at the court.
    meeting, w1 = chance(team, (0, 1), 16, aid)
    agreement, w2 = chance(team, (0,), 20, aid)
    writing, w3 = chance(team, (0,), 14, aid)
    deny, _ = chance(team, (1,), 18, aid)
    substitute, _ = chance(team, (1,), 14, aid)
    return (
        writing,
        meeting,
        agreement,
        meeting * writing,
        agreement * writing,
        deny,
        substitute,
        w3,
        w1 + meeting * w3,
        w2 + agreement * w3,
    )


NAMES = (
    "copy",
    "private",
    "both",
    "privateCopy",
    "bothCopy",
    "denial",
    "decoy",
    "copyWind",
    "privateWind",
    "bothWind",
)


def flips(changes):
    summary = {}
    worst = {}
    for r in changes:
        a, b, c, e = (F(r[k]) for k in ("own", "after", "control", "later"))
        key = r["scope"]
        m = summary.setdefault(key, Counter())
        m["n"] += 1
        delta = a - c
        if delta * (b - e) >= 0:
            continue
        m["narrow"] += int(abs(b - e) < F(1, 500))
        m["flip"] += 1
        left = delta * (b - c) < 0
        right = delta * (a - e) < 0
        m[
            "either"
            if left and right
            else "subject"
            if left
            else "reserve"
            if right
            else "joint"
        ] += 1
        if key not in worst or abs(b - e) > abs(worst[key][2]):
            worst[key] = (r["identity"], delta, b - e)
    out = []
    for key, m in summary.items():
        name, old, new = worst.get(key, ("", F(), F()))
        require(
            m["flip"] == m["either"] + m["reserve"] + m["subject"] + m["joint"],
            "double counted cause",
        )
        out.append(
            {
                "case": key,
                **{
                    a: m[a]
                    for a in (
                        "n",
                        "flip",
                        "narrow",
                        "reserve",
                        "subject",
                        "either",
                        "joint",
                    )
                },
                "example": name,
                "prior": old,
                "after": new,
                "rankEligible": False,
            }
        )
    return out


def shifts(roster):
    # Isolate the contribution of reference-team dispatch without
    # sorting it away in a bucket of otherwise identical profiles.
    rows = []
    for trio in cards.TEAMS:
        options = [roster[k, ""] for k in trio]
        bucket = Counter()
        for entry in product(*(t.items() for t in options)):
            chance = F(1)
            for _, p in entry:
                chance *= p
            rest = tuple(t for t, _ in entry)
            for who in ("Ref", "Wizard", "Rogue"):
                for hero, p in roster[who, ""].items():
                    for rule in ("mean", "typical", "floor"):
                        bucket[who + rule] += chance * p * offer((hero, *rest), rule)[0]
        rows.append(dict(trio="/".join(trio), **bucket, rankEligible=False))
    return rows


def trials(root):
    roster = {}
    info = {}
    raw = []
    for key, role, lv, var, grp in current_openings.records(root, 12):
        if lv != 12:
            continue
        raw.append(digest([key, role, lv, var, grp]))
        roster[key, var] = cards.distribution(grp, profile)
        info[key, var] = role
    require(digest(raw) == LEVEL and len(roster) == 548, "changed profiles")
    bins = cards.bin_companions(roster)

    @cache
    def assigned(t, aid):
        total = [F() for _ in NAMES]
        for trio, q in bins.items():
            for i, v in enumerate(offer((t, *trio), aid)):
                total[i] += v * q
        return total

    records = []
    bank = {}
    for k, choices in roster.items():
        for aid in ("plain", "mean", "floor", "typical"):
            vec = [F() for _ in NAMES]
            for t, wt in choices.items():
                for i, v in enumerate(assigned(t, aid)):
                    vec[i] += wt * v
            m = dict(zip(NAMES, vec, strict=True))
            require(
                0 <= m["bothCopy"] <= m["copy"] <= 1
                and 0 <= m["privateCopy"] <= m["copy"]
                and 0 <= m["denial"] <= m["decoy"] <= 1,
                "unbalanced court",
            )
            bank[k, aid] = m
            records.append(
                dict(
                    identity=k[0],
                    variant=k[1],
                    kind=info[k],
                    support=aid,
                    **m,
                    rankEligible=False,
                )
            )
    history = data(last.PUBLIC / "history.csv")
    changes = []
    for k, low, high, i, j in (
        ("copyHelp", "copy", "copy", "plain", "mean"),
        ("convinceHelp", "bothCopy", "bothCopy", "plain", "mean"),
        ("publicPrivate", "privateCopy", "copy", "mean", "mean"),
        ("sharedPrivate", "bothCopy", "privateCopy", "mean", "mean"),
        ("plausibleRelic", "denial", "decoy", "mean", "mean"),
        *(
            (field + mode, field, field, "mean", mode)
            for field in ("copy", "privateCopy", "bothCopy", "denial")
            for mode in ("floor", "typical")
        ),
    ):
        title = "12/sea/" + k
        counts = Counter()
        for seat in roster:
            if seat == REF:
                continue
            seq = [bank[t, l][a] for t in (seat, REF) for a, l in ((low, i), (high, j))]
            row = ledger.flow(
                title, *seat, info[seat], high, "Ref", seq, lambda v: (v, v)
            )
            changes.append(row)
            counts[row["known"]] += 1
        history.append(
            dict(
                scope=title,
                n=sum(counts.values()),
                **{k: counts[k] for k in ledger.LABELS},
            )
        )
    partners = shifts(roster)
    require(
        all(
            sum(row[name + rule] for row in partners) / 286
            == bank[(name, ""), rule]["copy"]
            for name in ("Ref", "Wizard", "Rogue")
            for rule in ("mean", "typical", "floor")
        ),
        "lost trio",
    )
    return {
        "methods": records,
        "changes": changes,
        "history": history,
        "signs": flips(changes),
        "trios": partners,
    }


def build(root=None, out=None):
    trials0 = stories()
    meta = {
        "sources": sources(),
        "level": LEVEL,
        "program": sha(Path(__file__).read_bytes()),
        "rankEligible": False,
        "prior": sha((last.PUBLIC / "evidence.json").read_bytes()),
        "endings": sha(Path(ends.__file__).read_bytes()),
    }
    if root is None:
        old = json.loads((PUBLIC / "evidence.json").read_bytes())
        files = old.pop("tables")
        require(old == meta, "changed sea terms")
        for (key, n, h), (file, l) in zip(
            files,
            (
                ("branches.csv", 1008),
                ("methods.csv.gz", 2192),
                ("changes.csv.gz", 7111),
                ("history.csv", 2105),
                ("signs.csv", 13),
                ("trios.csv", 286),
            ),
            strict=True,
        ):
            require(
                key == file
                and n == l
                and len(data(PUBLIC / key)) == n
                and sha((PUBLIC / key).read_bytes()) == h,
                "changed study",
            )
        require(
            data(PUBLIC / "branches.csv")
            == [
                {k: "" if v is None else str(v) for k, v in t.items()} for t in trials0
            ],
            "changed facts",
        )
        return
    require(
        not out.exists()
        and not any(p.resolve().is_relative_to(ROOT.resolve()) for p in (root, out)),
        "external work",
    )
    tables = {"branches": trials0, **trials(root)}
    out.mkdir()
    meta.update(
        tables=[
            save(out, k, rows, compress=k in ("methods", "changes"))
            for k, rows in tables.items()
        ]
    )
    (out / "evidence.json").write_bytes(encode(meta))
    print(meta["tables"])


if __name__ == "__main__":
    build(*map(Path, sys.argv[1:]))
