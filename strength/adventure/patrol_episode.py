"""Scene-specific rescue proofs for the patrol. The fort has a different contract."""

from collections import Counter
from fractions import Fraction as Q
from functools import lru_cache

from strength.adventure import aid_inventory, steed_account
from strength.adventure.captive_report import data
from strength.adventure.chain_catalog import require
from strength.adventure.rescue_window import Checkpoint, Rescue

if __package__:
    from . import rescue_episode as episode
else:
    import rescue_episode as episode

Channel = episode.Channel
Check = episode.Check
State = episode.State
Verdict = episode.Verdict
TARGETS = steed_account.parent.CURRENT.targets


# Only an explicitly declared controlled opening excludes unrepresented
# autonomous or prepared help. The broader audit keeps those leads open.
@lru_cache(None)
def flags():
    choices = data(aid_inventory.PUBLIC / "selected.csv")
    candidates = {
        "Find Familiar",
        "Summon Celestial",
        "Animate Dead",
        "Create Undead",
        "Regenerate",
        "Contingency",
        "Guardian of Faith",
    }
    return {
        v["identity"]: tuple(sorted(key for key in candidates if Q(v[key]) > 0))
        for v in choices
    }


def incomplete_support(subject, crew, *, mounted):
    present = (subject, *crew)
    # This is a caution list, never evidence that a spell was cast or that a
    # creature has an independent action. Include a second possible steed.
    extra = {item for name in present for item in flags().get(name, ())}
    if sum(name in steed_account.play.TARGETS for name in present) > int(mounted):
        extra.add("Find Steed")
    return tuple(sorted(extra))


def shut(snapshot, tail, owner, policy, paid, *, broader):
    require(snapshot is not None and snapshot[0] == tail[0], "lost last round")
    clock, stable, dead, burning, gone, focus, readied, foes, order, places, used = (
        snapshot
    )
    require(
        1 <= clock <= 60
        and len(order) == len(set(order)) == 10
        and set(order) == set(range(7)) | set(steed_account.play.trail.UNIT_NAMES)
        and len(places) == 7
        and all(tuple(p) in steed_account.play.trail.TRACK for p in places)
        and len(used) == len(set(map(tuple, used)))
        and not set(map(tuple, used)) - steed_account.play.trail.TRACK
        and type(stable) is int
        and type(dead) is int
        and stable | dead == 127
        and not stable & dead
        and (stable >> 4, dead >> 4) == (tail[2], tail[3])
        and set(foes) <= set(steed_account.play.trail.UNIT_NAMES)
        and (burning, gone, focus, readied) == (0, 0, 0, 0),
        "unaccounted actor, effect or position",
    )
    if not foes:
        return "hostiles-unconfirmed"
    if not mounted(policy, owner):
        return "possible-support" if broader else "not-deployed"
    if paid[0]:
        return "interference"
    if dead >> owner & 1:
        return "possible-support" if broader else "vanished"
    if paid[2]:
        return "possible-support" if broader else "spent"
    return "location-or-timing"


def mounted(policy, owner):
    return owner is not None and policy != "ground"


@lru_cache(None)
def choices(reason):
    if reason not in ("not-deployed", "vanished", "spent"):
        return ()
    # In this version only the four original characters, three guards and
    # one declared mount are in play. No third party, enduring regeneration
    # or previously dispatched support was part of that opening.
    no = State.EXHAUSTED
    return (
        Check(
            Channel.SELF,
            no,
            "last death saves settled; recovery requires a later safe interval",
        ),
        Check(Channel.TEAM, no, "no conscious PC or patrol member"),
        Check(Channel.ALLY, no, reason),
        Check(Channel.EFFECT, no, "no registered automatic recovery left"),
        Check(Channel.INCOMING, no, "no requested assistance on the way"),
        Check(Channel.RETURN, no, "no off-site original member or current transport"),
        Check(Channel.RETRY, no, "no authorized reset that preserves this engagement"),
    )


def evaluate(key, status, trace, snapshot, owner, policy, activity, extra=()):
    """Return a task verdict and, independently, the three physical statuses."""
    _before, (end, after), _, _ = trace
    tick, up, stable, dead, _dying, burn, _, hidden, *_ = after
    sent = status[2]
    interference = bool(activity and activity[0])
    reason = {
        "cleared": "cleared",
        "away": "away",
        "window": "observation",
        "fallen": "return-not-established",
        "incapacitated": "needs-check",
    }[end]
    if end == "incapacitated":
        require(not sent and not (status[5] or status[6]), "two active crews")
        reason = shut(snapshot, after, owner, policy, activity, broader=extra)
    if interference:
        reason = "interference"
    # The physical ledger is kept, even for an observation which cannot
    # certify a scored outcome under the proposed deployment.
    cleared = 7 ^ sent if end == "cleared" else 0
    cut = Checkpoint(
        key,
        tick,
        TARGETS,
        up,
        stable,
        dead,
        cleared,
        sent,
        ongoing=burn,
        uncertain=hidden,
    )
    observed = cut.status()
    require((observed.safe, observed.dead) == tuple(status[:2]), "different patrol")
    if interference:
        # A footprint or an area effect not resolved on this branch can
        # affect the preceding fight. Do not award, remove, or average it.
        return (Verdict.UNKNOWN,) * 3, observed, reason
    checks = choices(reason)
    closed = bool(checks)
    if not closed:
        checks = (
            Check(
                Channel.RETURN if sent or end == "fallen" else Channel.ALLY,
                State.GAP,
                reason,
            ),
        )
    plans = tuple(
        episode.Episode(
            key, name, tick, checks, True, "active enemy in control" if closed else None
        )
        for name in TARGETS
    )
    results = episode.assess(Rescue(cut), plans)
    return tuple(results.values()), observed, reason


def summarize(key, status, trace, terminal, owner, policy, activity, extra):
    states, people, reason = evaluate(
        key, status, trace, terminal, owner, policy, activity
    )
    protected = states
    if extra and reason in ("vanished", "not-deployed", "spent"):
        protected, other, _ = evaluate(
            key, status, trace, terminal, owner, policy, activity, extra
        )
        require(other == people, "changed physical evidence")
    counts = Counter(states)
    guard = Counter(protected)
    result = Counter(
        n=1,
        rescued=counts[Verdict.RESCUED],
        ended=counts[Verdict.ENDED],
        taskOpen=counts[Verdict.CONTINUE] + counts[Verdict.UNKNOWN],
        dead=people.dead.bit_count(),
        physicallyOpen=people.open.bit_count(),
        observed=people.safe.bit_count(),
        unknownIfExtra=guard[Verdict.UNKNOWN] + guard[Verdict.CONTINUE],
        conflict=int(reason == "interference"),
        stableEnded=people.open.bit_count() if counts[Verdict.ENDED] else 0,
        groundBreak=int(bool(counts[Verdict.ENDED])),
        pendingMount=int(reason == "location-or-timing"),
        currentStop=int(trace[1][0] == "incapacitated"),
        moreSupport=int(bool(extra) and bool(counts[Verdict.ENDED])),
    )
    require(
        result["rescued"] + result["ended"] + result["taskOpen"] == 3
        and result["observed"] + result["dead"] + result["physicallyOpen"] == 3
        and result["taskOpen"] <= result["unknownIfExtra"]
        and not (counts[Verdict.ENDED] and people.safe),
        "unrelated ledgers",
    )
    return result, reason
