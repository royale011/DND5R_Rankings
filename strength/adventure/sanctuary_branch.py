"""Separate the loss-conditional pursuit from a successful defense. Never score a skipped scene twice."""

import json
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction as F

from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import read, require
from strength.adventure.live_pilot import ROOT, sha
from strength.adventure.validation import digest

if __package__:
    from . import mission_registry as active
else:
    import mission_registry as active

PRIOR = ROOT / "docs/work-notes/continuity-20261220"
BOOK = "adventure/adventure-veor.json"
CITES = {
    "2/7/1/5/3/0": "f5c364ee91553f3154017b9cb1c43c5e7f82111ef279f8a523f59aeb4435ab55",
    "9/4/3": "d8917b23c3ea579782dcb3682ada4f64c5cfb79f904a9e94fd3208d1a033a36a",
    "9/4/5/0": "ee2777e6f9c7ec4ce427248e8b7a99ec4a8364eb0f01537d4fabe3b3e158ba88",
    "9/4/5/1/0": "fb0579533ee80005d025e149ac3f9f2b1a18107ef0b118d276857b832e13aebe",
    "9/4/5/2/3/1": "e3b7bb8490e47dc7e922db2764a2b899ef0ba424efe478f4b8d54e99f30766f5",
    "9/4/5/3/0": "2fba2682c39e2d226f826b6b2fa6d64d93480ab8aebc43305cc3d054bc9e778e",
    "9/4/5/3/2": "81d7150e81c2bc159050f9d9e81e9ecd72a7b4569c52e015437bf22519bdc8ca",
    "9/5/2": "f8b4117e40072d17f255d132693f6f5c4f68a72b93977cd1800751204d7cef08",
    "9/3/3/0": "94f0e63541faef3b9c645a4a0d0cfddfa55814e53ee12e55f858724eb4c0d180",
    "9/5/4/8/1/0": "3ae180988befa1743836ff8ab05375fca059aed8ff810b7defb1bc00af21658b",
    "10/2/2/0": "7e2ff7e1d9d486785dd3a1f6cd1ceaa81724fb272da7fac61caddddd6bbad4e0",
    "10/3/0": "45de567b2e95da7d67051838557e7a55b21c1a67a3df6cdb8c4453591a535fa8",
}


def checked():
    for k, h in CITES.items():
        require(
            digest(read(BOOK, "/adventureData/0/data/" + k.replace("/", "/entries/")))
            == h,
            "changed chapter: " + k,
        )
    return CITES


@dataclass(frozen=True)
class Trail:
    """One actual pursuit, with independent evidence of Kas's itinerary.

    A direction heard over the wind can guide play. Neither the compass
    bearing nor the DM's knowledge of Kas's base establishes his presence.
    The pursuit record is distinct from chapter 10's broken-seal trial.
    """

    witness: str
    lead: str
    departure: int
    outlook: int
    confirmation: int
    ridge: int
    destination_verified: bool

    def __post_init__(self):
        times = self.departure, self.outlook, self.confirmation, self.ridge
        require(
            type(self.witness) is str
            and self.witness.strip()
            and self.lead in ("battle", "footprints", "blood", "account", "sighting")
            and type(self.destination_verified) is bool
            and all(type(v) is int and v >= 0 for v in times)
            and self.departure < self.outlook <= self.confirmation <= self.ridge,
            "unverified timeline or traveler",
        )

    @property
    def confirmed(self):
        return self.destination_verified and self.lead != "battle"


@dataclass(frozen=True)
class Sanctuary:
    # Recorded results. None is still unresolved. Not seeing a branch isn't False.
    carried_away: bool | None
    arrived_after_theft: bool | None
    defeated_here: bool
    secured_rod: bool
    location_heard: bool
    heard_malaina: bool | None
    empty_trail: Trail | None = None

    def __post_init__(self):
        require(
            all(
                type(t) is bool
                for t in (self.defeated_here, self.secured_rod, self.location_heard)
            )
            and all(
                t is None or type(t) is bool
                for t in (
                    self.carried_away,
                    self.arrived_after_theft,
                    self.heard_malaina,
                )
            ),
            "not an observed verdict",
        )
        require(
            self.carried_away is True or self.arrived_after_theft is None,
            "did not enter pursuit",
        )
        require(
            self.carried_away is not True
            or not (self.defeated_here or self.secured_rod),
            "duplicated artifact or enemy",
        )

        require(
            self.empty_trail is None
            or (
                isinstance(self.empty_trail, Trail)
                and self.carried_away is False
                and self.secured_rod
                and not self.defeated_here
                and self.arrived_after_theft is None
            ),
            "conflicting trail",
        )

    @property
    def followed(self):
        return self.empty_trail is not None and self.empty_trail.confirmed

    @property
    def prevented(self):
        return (
            self.carried_away is False
            and self.defeated_here
            and self.secured_rod
            and self.location_heard
        )

    def measure(self, allow_early=True):
        """Score one confirmed route. False replays the old theft-only question."""
        require(type(allow_early) is bool, "select a fixed treatment")
        goal = active.current(18, "4E")
        if self.carried_away is True:
            first = self.arrived_after_theft
        elif allow_early and (self.prevented or self.followed):
            first = True
        elif allow_early and self.carried_away is False:
            # Observed protection is not victory. If the encounter is still open,
            # only the independent secret, if actually obtained, has been earned.
            first = None
        else:
            # No observed decision point, or the conditional pursuit was never entered.
            return None
        return goal.value({"pursuit": first, "secret": self.heard_malaina})


def connect(state, *, previous, received):
    """Use only a paid, continuous arrival at the originally scheduled level 19 start."""
    if state.carried_away is not True or state.arrived_after_theft is not True:
        require(previous is None and received is None, "invented link")
        return None
    require(
        isinstance(previous, active.continuity_start.Trace)
        and previous.continuous
        and previous.level == 18
        and previous.key == "4E",
        "unverified arrival",
    )
    return active.continuity_start.begin(
        active.continuity_start.catalogue()["4E", 19],
        previous.party,
        previous.grid,
        previous.seed,
        previous=previous,
        received=received,
        advance=True,
    )


@dataclass(frozen=True)
class Passage:
    """An observation at the seal, including an actual bypass, never a promise to skip."""

    state: Sanctuary
    skipped: bool
    previous: active.continuity_start.Trace | None = None
    received: dict | None = None

    def evidence(self):
        require(
            type(self.skipped) is bool and isinstance(self.state, Sanctuary),
            "unverified chapter",
        )
        if self.skipped:
            require(
                (self.state.prevented or self.state.followed)
                and self.previous is None
                and self.received is None,
                "no shortcut from an incomplete interception or actual pursuit",
            )
            return None
        require(
            not self.state.followed,
            "no breached seal on a verified empty-handed pursuit",
        )
        return connect(self.state, previous=self.previous, received=self.received)


@dataclass(frozen=True)
class RidgeStart:
    """A separately prepared pair of Lv19 inputs. Contents are checked upstream, never synthesized here."""

    trace: active.continuity_start.Trace
    balance: dict
    condition: str

    def verify(self):
        t = self.trace
        require(
            isinstance(t, active.continuity_start.Trace)
            and t.key == "4E"
            and t.level == 19
            and t.grid in ("square", "alternating")
            and type(t.party) is tuple
            and all(type(n) is str and n.strip() for n in t.party)
            and t.continuous
            and type(self.condition) is str
            and bool(self.condition.strip())
            and type(self.balance) is dict
            and self.balance.get("level") == 19
            and self.balance.get("origin") == "Carapace-Ridge"
            and self.balance.get("condition") == self.condition
            and self.balance.get("ritualKnown") is False
            and self.balance.get("seal") == "breached"
            and type(self.balance.get("roster")) is list
            and tuple(self.balance["roster"]) == t.party
            and type(self.balance.get("seed")) is int
            and type(self.balance.get("second")) is int
            and self.balance.get("second") == t.second
            and self.balance.get("grid") == t.grid
            and self.balance.get("seed") == t.seed
            and type(self.balance.get("paid")) is dict
            and set(self.balance["paid"]) == set(t.party)
            and all(
                type(e) is str and len(e) == 64 and set(e) <= set("0123456789abcdef")
                for e in self.balance["paid"].values()
            )
            and digest(self.balance) == t.digest,
            "missing or changed independent departure",
        )
        return active.continuity_start.Open("independent", t.digest, t.second)


@dataclass(frozen=True)
class Comparison:
    route: str
    campaign: tuple
    openings: tuple

    def __post_init__(self):
        require(
            self.route in ("separate", "carry", "pending")
            and len(self.campaign) == 2
            and (
                len(self.openings) == 2
                if self.route != "pending"
                else not self.openings
            ),
            "incomplete comparison",
        )


def paired(left, right, *, seat, common=None):
    """Select the source of TWO comparison inputs, not the score of either side."""
    require(
        type(seat) is int
        and seat in range(4)
        and isinstance(left, Passage)
        and isinstance(right, Passage),
        "invalid legs",
    )
    campaign = left.evidence(), right.evidence()

    def same(a, b):
        require(
            (a.grid, a.seed) == (b.grid, b.seed)
            and all(a.party[j] == b.party[j] for j in range(4) if j != seat),
            "different grid, dice, or teammates",
        )

    if not (left.skipped or right.skipped):
        require(common is None, "no reset after an actual pursuit")
        if None in campaign:
            return Comparison("pending", campaign, ())
        same(left.previous, right.previous)
        return Comparison("carry", campaign, campaign)
    require(
        type(common) is tuple
        and len(common) == 2
        and all(isinstance(x, RidgeStart) for x in common),
        "one-sided or missing common start",
    )
    openings = tuple(x.verify() for x in common)
    a, b = common
    same(a.trace, b.trace)
    require(
        a.condition == b.condition
        and a.trace.second == b.trace.second
        and all(
            a.balance["paid"][a.trace.party[j]] == b.balance["paid"][b.trace.party[j]]
            for j in range(4)
            if j != seat
        ),
        "unmatched starting conditions",
    )
    for past, own in zip((left, right), common, strict=True):
        if past.previous:
            require(
                past.previous.party == own.trace.party
                and past.previous.grid == own.trace.grid,
                "replaced the other campaign",
            )
    return Comparison("separate", campaign, openings)


def receipt_tests():
    # Truth cases only; none establishes how often the party is present or wins.
    conditions = {
        "not-yet": (None, None, False, False, False, None),
        "only-keep": (False, None, False, True, False, None),
        "standing-watch": (False, None, False, False, False, False),
        "blocked-with-secret": (False, None, False, True, False, True),
        "enemy-fled": (False, None, False, True, True, False),
        "did-not-hear": (False, None, True, True, False, None),
        "missing-rod": (False, None, True, False, True, True),
        "early": (False, None, True, True, True, False),
        "early-secret": (False, None, True, True, True, True),
        "early-uncertain-secret": (False, None, True, True, True, None),
        "pursuit": (True, True, False, False, False, False),
        "pursuit-secret": (True, True, False, False, False, True),
        "still-following": (True, None, False, False, False, True),
        "confirmed-lost": (True, False, False, False, False, True),
    }
    out = []
    for label, params in conditions.items():
        state = Sanctuary(*params)
        a, b = state.measure(False), state.measure()
        out.append(
            {
                "case": label,
                "stolen": params[0] if params[0] is not None else "unresolved",
                "defeated": params[2],
                "retained": params[3],
                "informed": params[4],
                "secret": params[-1] if params[-1] is not None else "unresolved",
                "ridge": params[1]
                if params[1] is not None
                else ("unresolved" if state.carried_away else "not-entered"),
                "oldLow": a.low if a else "",
                "oldHigh": a.high if a else "",
                "mainLow": b.low if b else "",
                "mainHigh": b.high if b else "",
                "proceed19": bool(state.arrived_after_theft),
                "automatic19": 0,
                "rankEligible": False,
            }
        )
    for name, kind, proved in (
        ("heard-fighting", "battle", True),
        ("unknown-fate", "footprints", False),
        ("followed", "footprints", True),
        ("followed-secret", "account", True),
    ):
        secret = name == "followed-secret"
        s = Sanctuary(
            False,
            None,
            False,
            True,
            False,
            secret,
            Trail("pc", kind, 10, 40, 52, 110, proved),
        )
        v = s.measure()
        out.append(
            {
                "case": name,
                "stolen": False,
                "defeated": False,
                "retained": True,
                "informed": False,
                "secret": secret,
                "ridge": kind if proved else "unverified",
                "oldLow": "",
                "oldHigh": "",
                "mainLow": v.low,
                "mainHigh": v.high,
                "proceed19": False,
                "automatic19": 0,
                "rankEligible": False,
            }
        )
    return out


def scope():
    paper = json.loads((PRIOR / "audit.json").read_bytes())
    require(paper["rankEligible"] is False, "not formal")

    def table(key):
        [(n, h)] = [(n, h) for f, n, h in paper["tables"] if f == key]
        path = PRIOR / key
        result = data(path)
        require(
            sha(path.read_bytes()) == h and len(result) == n, "different prior input"
        )
        return result

    old = [v for v in table("incoming.csv.gz") if v["cohort"] == "same"]
    links = table("handoff.csv.gz")
    receipts = {q["key"]: q for q in table("tape.csv.gz")}
    seen = set()
    buckets = defaultdict(Counter)
    founders = defaultdict(set)
    for row, link in zip(old, links, strict=True):
        require(
            all(
                row[k] == link[k]
                for k in ("mode", "second", "plan", "seed", "phase", "at")
            )
            and row["arrival"] == link["arrived"]
            and row["rest"] == "0",
            "unmatched hot start",
        )
        a = int(link["arrived"])
        require(
            a in (0, 1)
            and int(row["lost"]) == 1 - a
            and bool(link["proof"]) == bool(a),
            "invalid receipt",
        )
        for treatment in ("current", "wounds", "legacy"):
            token = link[treatment]
            require(bool(token) == bool(a), "unvisited encounter was awarded")
            u = v = 0
            if a:
                q = receipts[token]
                require(
                    q["policy"] == treatment and q["seed"] == row["seed"],
                    "reused charge",
                )
                seen.add(token)
                u, v = int(q["spoke"]), int(q["after"])
            for wave in ("all", "a" if int(row["seed"]) < 90000000 else "b"):
                idx = row["mode"], row["second"], row["plan"], treatment, wave
                buckets[idx].update(
                    cases=1, reached=a, held=1 - a, heard=u, heardAfter=v
                )
                founders[idx].add(row["seed"])
    require(
        seen == set(receipts) and len(links) == 7680 and len(receipts) == 1030,
        "other downstream evidence",
    )
    rows = []
    for idx, amount in sorted(buckets.items()):
        n = len(founders[idx])
        require(
            n == (64 if idx[-1] == "all" else 32)
            and n * 5 == amount["cases"]
            and amount["heard"] <= amount["heardAfter"] <= amount["reached"],
            "not a full paired block",
        )
        rows.append(
            dict(zip(("grid", "position", "plan", "state", "wave"), idx, strict=True))
            | {"starts": n, **dict(amount), "earlyTested": False, "rankEligible": False}
        )
    return rows


def limits():
    # Theoretical exposure, not EV or a prediction about the frequency of early success.
    rows = []
    for n, part in [(18, "pursuit"), (18, "secret"), (19, "location"), (19, "Miska")]:
        price = dict(active.current(n, "4E").parts)[part]
        value = price * active.budget(n, "4E")
        for ratio in (F(0), F(1, 100), F(1, 10), F(1, 2), F(1)):
            rows.append(
                {
                    "level": n,
                    "part": part,
                    "fraction": ratio,
                    "weight": price,
                    "oneTeamChange": ratio * value,
                    "treatment": "exposure-only",
                    "rankEligible": False,
                }
            )
    return rows
