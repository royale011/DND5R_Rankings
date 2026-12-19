"""Known failure before the piece moves. Do not roll through injury
without paying for it. The first success starts the same countdown.
"""

import json
import sys
from collections import Counter
from copy import deepcopy
from pathlib import Path

from .chain_catalog import require
from .landro import Engine, act
from .reclaim_split import CONTROL, KEEP, Split
from .reclaim_trials import FIELDS, PLANS, boards, choice_probe, people, replay
from .station_trials import dispatch
from .validation import digest

BASES = ("safe", "divine", "stone", "restOnly", "restDivine", "restStone")
RULES = ("resolve", "fit", "slot")


def willing(people):
    return sorted(
        (p for p in people if p.awake and p.hp * 2 > p.life.maximum),
        key=lambda p: (-(p.saves[4] - p.aura), -p.hp, p.i),
    )


class Retry(Split):
    def recover_here(self, actors):
        # No guard initiative yet. Keep the same out-of-combat seat
        # order, including a rescuing turn before a later death save.
        for j in range(12):
            if not any(p.life.dying for p in actors):
                break
            self.advance()
            self.turn = self.rng.round = 1000 + self.steps["followRounds"]
            self.steps["followRounds"] += 1
            for p in actors:
                self.owner = p.i
                p.main = True
                p.reset()
                for h in actors:
                    h.spent = False
                if p.life.dying:
                    p.life.death_save(self.roll(f"touch/save/{p.i}"), self.aura(p))
                if p.awake and any(h.life.dying for h in actors):
                    self.raise_one(p)
        self.turn = self.rng.round = 0
        require(not any(p.life.dying for p in actors), "extend the casualty record")
        return all(p.awake for p in actors)

    def release_piece(self):
        state = super().release_piece()
        if state or self.rule == "original":
            return state
        # No crystal transfer, no sentinel touched. Only failed tests.
        require(not self.picked and not self.steps["acquired"] and not self.plan.transfer, "already started")
        actors = [p for p in self.party if p.i not in self.absent]
        require(actors and all(p.active for p in actors), "absent volunteer")
        self.started = any(not h.hp for h in actors)
        if not self.recover_here(actors) or self.rule == "resolve":
            return None
        state = Engine(elapsed=self.tick)
        self.advance()
        if self.rule == "slot":
            # One additional affordable attempt. The earlier touches
            # confirmed that the effect was not suppressed.
            options = [
                p
                for p in actors
                if "Dispel Magic" in p.available and p.h.entry.casting is not None and 0 < p.slot(3) <= 5
            ]
            if options:
                p = min(options, key=lambda t: (t.slot(3), -t.h.entry.casting, t.i))
                rank = self.spell(p, "Dispel Magic", 3)
                require(3 <= rank <= 5, "unpriced second cast")
                state, _ = act(
                    state,
                    self.tick,
                    "dispel",
                    check=self.roll(f"again/dispel/{p.i}") + p.h.entry.casting,
                    slot=rank,
                )
                self.again.append((self.tick, p.i, rank, 0, int(bool(state.suppress_until))))
                self.advance()
        counts = Counter()
        # A volunteer stops after a serious injury. No rest or healing
        # loop creates a new trial. Protect timing even on a stopped test.
        while True:
            free = state.suppress_until is not None and self.tick < state.suppress_until
            choices = sorted(actors, key=lambda p: (-p.hp, p.i)) if free else willing(actors)
            if not choices:
                return None
            p = choices[0]
            key = f"again/{p.i}/{counts[p.i]}"
            counts[p.i] += 1
            require(counts[p.i] <= 50, "unresolved repeated attempt")
            if free:
                state, harm = act(state, self.tick, "touch")
            else:
                ok = self.save(p, 4, 15, key + "/test", important=True)
                state, harm = act(
                    state,
                    self.tick,
                    "touch",
                    check=15 if ok else 14,
                    damage=self.rng.dice(key + "/shock", 2, 10),
                )
                self.wound(p, harm, key + "/paid", "psychic")
            self.again.append((self.tick, p.i, 0, harm, int(state.held)))
            if state.held:
                self.holding = p.i
                self.loose = not p.hp
                self.picked = True
                return state
            if not p.hp:
                self.recover_here(actors)
                return None
            self.advance()


def select(folder, posterior, target):
    require(not target.exists(), "existing checkpoint")
    pins = json.loads(Path(__file__).with_name("reclaim_sources.json").read_bytes())
    post = json.loads((posterior / "sums.json").read_bytes())
    require(digest(post) == pins["split"], "mismatched split")
    control = {(s, k, m, p): v for s, k, m, rows in post for p, v in rows}
    samples = []
    for group in ("rounds", "mirror"):
        raw = json.loads((folder / group / "sums.json").read_bytes())
        require(digest(raw) == pins["runs"][group], "unknown base")
        for s, rows in raw:
            for k, m, data, _ in rows:
                check = []
                for arm, v in zip(PLANS, data, strict=True):
                    if arm not in BASES or not v[FIELDS.index("engine")]:
                        continue
                    initial = [v[FIELDS.index(f)] for f in KEEP]
                    if not initial[KEEP.index("acquired")]:
                        check.append((arm, "same", initial))
                    if (s, k, m, arm) in control:
                        item = control[s, k, m, arm][CONTROL.index("wait")]
                        if item[0] and not item[4 + KEEP.index("acquired")]:
                            check.append((arm, "wait", item[4:]))
                if check:
                    samples.append([s, k, m, check])
        del raw
    target.write_text(json.dumps(samples, separators=(",", ":")))
    print(len(samples), digest(samples))


def work(args):
    *folders, health, books, source, out = map(Path, args[:-2])
    i, n = map(int, args[-2:])
    jobs, opts, _, price = people.load(folders, health, books)
    maps, _ = boards()
    cases = {x[0]: x for x in people.cases("all") + people.cases("fresh") + choice_probe.cases()}
    updates = []
    for seed, k, m, rows in json.loads(source.read_bytes())[i::n]:
        team, hero = people.crew(cases[seed], opts)
        team[hero] = jobs[k]
        g = Retry(tuple(team), price, m, seed, maps[m], hero, "ordinary")
        g.cautious = True
        g.enter()
        require(g.steps["mouth"], "uncleared contact")
        changes = []
        for policy, arm, prior in rows:
            fresh = []
            for rule in ("original", *RULES):
                branch = deepcopy(g)
                branch.treatment = arm
                branch.rule = rule
                branch.again = []
                _, row, _ = replay(branch, policy)
                values = [row[FIELDS.index(f)] for f in KEEP]
                if rule == "original":
                    require(values == prior, "different checkpoint")
                    continue
                require(
                    branch.steps["engine"]
                    and hasattr(branch, "started")
                    and (not branch.rear or not branch.teleported),
                    "not a failed attempt",
                )
                fresh.append([values, branch.again, int(branch.started), branch.steps["followRounds"]])
            changes.append([policy, arm, prior, fresh])
        updates.append([seed, k, m, changes])
    (out / f"{i}.json").write_text(json.dumps(updates, separators=(",", ":")))


if __name__ == "__main__":
    if sys.argv[1] == "part":
        work(sys.argv[2:])
    elif sys.argv[1] == "select":
        select(*map(Path, sys.argv[2:]))
    else:
        dispatch("reclaim_retry", sys.argv[1:-1], int(sys.argv[-1]))
