"""Repeat only selected decision points. Hidden monster choices are retrospective evidence."""

import json
import sys
from collections import Counter
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path
from unittest.mock import patch

from . import lifeline_choice as choice
from . import lifeline_play as play
from . import lifeline_sight as sight
from . import lifeline_trials as trial
from .chain_catalog import require
from .station_trials import dispatch
from .validation import digest


class Observe(play.Battle):
    reserve = False

    def prepare(self, *a):
        super().prepare(*a)
        self.review_window = Counter()
        self.used_for = []

    @contextmanager
    def held(self, reason):
        if not self.held_spell:
            yield
            return
        caster = self.party[self.held_spell[0]]
        if not caster.react:
            yield
            return
        if self.reserve:
            caster.react = False
        try:
            yield
        finally:
            if self.reserve:
                caster.react = True
            elif not caster.react and not self.used_for:
                self.used_for.append("shield" if caster.shield else reason)

    def attack(self, *args, **kw):
        with self.held("defense"):
            return super().attack(*args, **kw)

    def save(self, *args, **kw):
        with self.held("save"):
            return super().save(*args, **kw)

    def counter(self, *args, **kw):
        with self.held("counter"):
            return super().counter(*args, **kw)

    def opportunity(self, p, q):
        if self.held_spell and p.i == self.held_spell[0]:
            if self.reserve:
                return
            self.used_for.append("opportunity")
        return super().opportunity(p, q)

    def damage(self, p, *args, **kw):
        old = p.hp
        with self.held("mitigation"):
            value = super().damage(p, *args, **kw)
        if self.delay and p.i == self.delay[1] and old and not p.hp:
            self.review_window["fell"] = 1
        return value

    def disable(self, p, condition):
        if self.delay and p.i == self.delay[1]:
            self.review_window["danceHit" if condition[0] == "dance" else "otherHit"] = 1
        return super().disable(p, condition)

    def dance(self, p):
        during = self.delay
        if during:
            self.review_window["opportunity"] = 1
        old = self.record["dance"]
        result = super().dance(p)
        if during and self.record["dance"] != old:
            self.review_window["display"] = 1
        return result

    def round_turn(self, uid):
        if self.delay and uid == self.delay[1]:
            reader = self.party[uid]
            self.review_window.update(
                reached=1,
                down=int(not reader.hp),
                disabled=int(bool(reader.hp and reader.stun)),
                conscious=int(reader.awake),
                noSource=int(reader.awake and not sight.funds(self, reader)),
            )
        return super().round_turn(uid)


class SaveForExit(Observe):
    reserve = True


def danger_when_together(g, p, foes, guards, leg):
    view, action, helping, joining = original(g, p, foes, guards, leg)
    if action == "together":
        # The opportunity to take the entire group does not require using
        # it if the operator would otherwise believe withdrawal can wait.
        reduced = replace(view, group_now=False)
        if choice.decide(reduced, g.style) not in choice.LEAVE:
            action = "wait"
    return view, action, helping, joining


original = sight.forecast
FIELDS = (
    "safe",
    "dead",
    "patrol",
    "patrolDead",
    "joined",
    "trip",
    "present",
    "slots",
    "cast",
    "scroll",
    "released",
    "broken",
    "reactionLost",
    "expired",
    "ended",
    "laterScroll",
    "laterSlot",
    "afterDeath",
    "station",
    "laterHome",
    "signal",
    "start",
    "actor",
    "round",
)
OBS = (
    "opportunity",
    "display",
    "danceHit",
    "otherHit",
    "fell",
    "reached",
    "down",
    "disabled",
    "conscious",
    "noSource",
)


def replay(cls, label, crew, forms, hero, seed, m, panel, cost):
    # Instrument the published playback function, including the terminal
    # classification when the alternate operator is no longer able to act.
    live = []

    class Capture(cls):
        def prepare(self, *args):
            super().prepare(*args)
            live.append(self)

    with patch.object(play, "Battle", Capture):
        book, note = play.play(crew, forms, hero, seed, m, panel, cost, label)
    (g,) = live
    return note, [book[k] for k in FIELDS], [g.review_window[k] for k in OBS], g.used_for


def same(outcome, seen, want, note):
    reference = dict(zip(trial.FIELDS, want, strict=True))
    require(outcome == [reference[k] for k in FIELDS] and digest(seen) == digest(note), "changed replay")


def run(case, prior, jobs, options, panels, cost):
    seed, seats, trio = case
    hero = seats.index(0)
    require([seed, hero] == prior[:2], "wrong seats")
    rng = trial.trial.base.Stream(seed)
    crew = [rng.hand(options[trio[k - 1]], i) if k else None for i, k in enumerate(seats)]
    forms = [""] * 4
    records = []
    for key, deck in jobs:
        name = key[0]
        card = crew[hero] = rng.hand(deck, hero)
        forms[hero] = trial.trial.choose(name, card)
        for who, m, raw, notes in prior[2]:
            if name != who:
                continue
            args = (tuple(crew), forms, hero, seed, m, panels[m], cost)
            for label in ("wait", "waitAlone", "prepay", "ready", "respond"):
                note = notes.get(label, {})
                if label in ("wait", "waitAlone"):
                    if note.get("choice") != "control":
                        continue
                    log, v, observed, _ = replay(Observe, label, *args)
                    same(v, log, raw[trial.DATA.index(label)], note)
                    records.append([name, m, label, observed])
                elif label == "respond":
                    if note.get("choice") != "together":
                        continue
                    with patch.object(sight, "forecast", danger_when_together):
                        log, v, _, _ = replay(Observe, label, *args)
                    records.append([name, m, label, v, log])
                elif "prepare" in note:
                    log, v, _, uses = replay(Observe, label, *args)
                    same(v, log, raw[trial.DATA.index(label)], note)
                    if not uses:
                        records.append([name, m, label, "none"])
                        continue
                    require(len(uses) == 1, "duplicate reaction")
                    next_log, w, _, _ = replay(SaveForExit, label, *args)
                    require(digest(next_log["prepare"]) == digest(log["prepare"]), "changed before holding")
                    records.append([name, m, label, uses[0], w, next_log])
    return [seed, records]


def work(args):
    *folders, health, prior, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    inputs = trial.trial.load(folders, health, "old")
    cases = sorted(trial.trial.cases("old") + trial.trial.cases("new"))
    batch = []
    for c in cases[i::n]:
        old = json.loads((prior / f"{c[0]}.done").read_bytes())
        row = run(c, old, *inputs)
        batch.append(row)
        (out / f"{c[0]}.done").write_text(json.dumps(row, separators=(",", ":")))
    (out / f"{i}.json").write_text(json.dumps(batch, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    else:
        dispatch("lifeline_follow", sys.argv[1:-1], int(sys.argv[-1]))
