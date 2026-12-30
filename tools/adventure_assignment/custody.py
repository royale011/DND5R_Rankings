"""One decision before the transfer. No access to the encounter, RNG, seed or results."""

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Ready:
    hp: int
    maximum: int
    speed: int
    swift: bool
    wall: bool
    climb: bool
    wisdom: int
    inspired: bool

    def mobility(self):
        return (self.speed * (1 + int(self.swift)), self.wall, self.climb)


def decide(ordinary: Ready, quick: Ready, can_transport: bool):
    if quick.mobility() <= ordinary.mobility():
        return "same-pace"
    if quick.hp * 2 <= quick.maximum and (
        ordinary.hp * 2 > ordinary.maximum or quick.hp <= ordinary.hp
    ):
        return "wound"
    if can_transport and (
        ordinary.wisdom > quick.wisdom or ordinary.inspired and not quick.inspired
    ):
        return "transport"
    return "switch"
