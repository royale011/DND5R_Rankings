"""Clock facts usable across modules. Never derive rest or party recovery from a handoff."""

from dataclasses import dataclass

from .chain_catalog import require


@dataclass(frozen=True)
class Protection:
    spell: str
    start: int
    ends: int
    targets: tuple[str, ...]
    spent: int | None = None

    def __post_init__(self):
        require(
            self.spell in ("Aid", "Death Ward")
            and type(self.start) is int
            and self.start >= 0
            and self.ends - self.start == 28800
            and 1
            <= len(set(self.targets))
            == len(self.targets)
            <= (1 if self.spell == "Death Ward" else 3),
            "wrong protection interval",
        )
        if self.spent is not None:
            require(
                self.spell == "Death Ward" and self.start <= self.spent < self.ends,
                "invalid consumption",
            )

    def remaining(self, at):
        require(type(at) is int and at >= 0, "invalid time")
        if (
            at < self.start
            or at >= self.ends
            or self.spent is not None
            and at >= self.spent
        ):
            return 0
        return self.ends - at


@dataclass(frozen=True)
class Opportunity:
    """Inputs available before deciding. None is unknown. No outcome grants a rest."""

    relief_announced: bool | None
    can_reach: bool | None
    safe_seconds: int | None
    free_seconds: int | None
    clock: int
    deadline: int | None = None

    def permits_hour(self, hp):
        require(
            hp >= 0
            and self.clock >= 0
            and all(
                x is None or type(x) is int and x >= 0
                for x in (self.safe_seconds, self.free_seconds, self.deadline)
            ),
            "invalid time offer",
        )
        if not hp or self.can_reach is False:
            return False
        rooms = [self.safe_seconds, self.free_seconds]
        if self.deadline is not None:
            rooms.append(self.deadline - self.clock)
        if any(t is not None and t < 3600 for t in rooms):
            return False
        if self.can_reach is None or None in rooms:
            return None
        return True


def from_session(v, e=None):
    aid = v["invested"] + (
        [x for x in e["events"] if x["kind"] == "early-aid"] if e else []
    )
    ward = v["wards"] + (
        [x for x in e["events"] if x["kind"] == "ward-used"] if e else []
    )
    require(
        not (aid and ward) and len(aid) <= 1 and len(ward) <= 2,
        "only one opening commitment in this experiment",
    )
    if aid:
        first = aid[0]
        return Protection("Aid", first["at"], first["end"], tuple(first["targets"]))
    if ward:
        r = ward[0]
        require(r["kind"] == "ward-paid", "missing ward")
        return Protection(
            "Death Ward",
            r["since"],
            r["until"],
            (r["target"],),
            ward[1]["at"] if len(ward) == 2 else None,
        )
    return None


def paid_hour(episode):
    """Return only observed recovery, after validating reachability, time and actions."""
    e = episode["extension"]
    scenes = {p["name"]: p for p in e["points"]}
    if "hour" not in scenes:
        require(not e["rests"], "rest without a window")
        return False
    here, then = scenes["together"], scenes["hour"]
    elapsed = then["at"] - here["at"]
    assigned = episode["q"]["window"] == "duty"
    offer = Opportunity(
        True,
        all(t["point"] == "area33" for t in here["team"]),
        3600,
        0 if assigned else 3600,
        here["at"],
        then["at"],
    )
    receipts = {
        r["actorId"] for r in e["rests"] if r["completed"] and r["at"] == then["at"]
    }
    require(
        elapsed == 3600
        and all(
            offer.permits_hour(t["hp"]) == (t["id"] in receipts) for t in here["team"]
        ),
        "attested rest mismatch",
    )
    return len(receipts) == 4
