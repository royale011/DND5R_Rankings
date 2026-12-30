"""One reservation before contact. No results, scores or future turns."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Profile:
    i: int
    hp: int
    maximum: int
    speed: int
    bonus: bool
    wall: bool
    climb: bool
    approach: int
    floor: int
    athletics: int
    inspired: bool

    def clears(self, depth):
        return self.wall and self.speed * (1 + int(self.bonus)) >= self.approach + depth


def decide(team, who, depth):
    original = min(team, key=lambda p: (p.wall or p.climb, p.athletics, p.i))
    fast = team[who]
    if fast.clears(depth):
        return original.i, "independent"
    exposed = [
        p
        for p in team
        if p.i != who
        and p.hp * 2 <= p.maximum
        and not p.clears(depth)
        and not p.inspired
        and p.floor + p.athletics < fast.floor + fast.athletics
    ]
    if exposed:
        return min(
            exposed, key=lambda p: (p.floor + p.athletics, p.hp, p.i)
        ).i, "wounded"
    return who, "bearer"
