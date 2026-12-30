"""Evidence about the next regular turn. No initiative scores or roll access."""

from dataclasses import dataclass, field

from .chain_catalog import require


@dataclass
class Order:
    """One witness in one encounter with stable, repeating turns.

    A cycle starts at the witness's own turn, not at the top of the
    round. Only compare participants actually witnessed in the same cycle.
    Pairs already established remain usable when an actor later misses a
    turn. Invalidate on reorder or a new encounter. Reactions are not turns.
    """

    actor: int
    interval: list = field(default_factory=list)
    prior: set = field(default_factory=set)
    ranges: dict = field(default_factory=dict)

    def reset(self):
        self.interval.clear()
        self.prior.clear()
        self.ranges.clear()

    def observe(self, participant, *, regular=True, reach=0):
        if participant == self.actor:
            return
        if reach:
            self.ranges[participant] = max(self.ranges.get(participant, 0), reach)
        if regular and participant not in self.interval:
            self.interval.append(participant)

    def start(self):
        for j, a in enumerate(self.interval):
            for b in self.interval[j + 1 :]:
                require((b, a) not in self.prior, "order changed without reset")
                self.prior.add((a, b))
        self.interval.clear()

    def before(self, helper, threat):
        require(helper != threat, "indeterminate single actor")
        if helper == self.actor or (helper, threat) in self.prior:
            return True
        if threat == self.actor or (threat, helper) in self.prior:
            return False
        return None

    def window(self, helper, dangers, *, crossing=False):
        if not dangers:
            return "unknown" if crossing else "clear"
        order = [self.before(helper, t) for t in dangers]
        if False in order:
            return "late"
        if crossing or None in order:
            return "unknown"
        return "before"


def choose(options):
    # A single known route can be enough. A delayed helper never vetoes
    # another one's earlier turn, even if the former has a stronger spell.
    priority = ("before", "clear", "unknown", "late")
    return min(options, key=lambda x: (priority.index(x[0]), x[1], x[2]), default=("none", 0, None))


def wait_for_help(window, *, uncertain=False):
    require(window in ("none", "late", "unknown", "before", "clear", "dead"), "invalid cue")
    return window in ("before", "clear") or uncertain and window == "unknown"
