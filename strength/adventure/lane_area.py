"""L14 gaze and L27 snares. Preserve the dated actions and replace only tied selections."""

from itertools import combinations

from .choice_battle import BEAST, SCOUTS, Clash
from .cordon_grants import roll
from .fort_map import between

ORDINARY = Clash.enemy_turn


def best(seed, g, p, stats, key, choices, score):
    if not choices:
        return None
    hits = [(score(k), k) for k in choices]
    top = max(v for v, k in hits)
    winners = sorted({k for v, k in hits if v == top})
    if len(winners) == 1:
        return winners[0]
    stats[key] += 1
    i = roll(seed, len(winners), "lane-zone", g.site, p.i, g.tick - g.start, key)
    return winners[i - 1]


def watch(seed, g, p, stats):
    if not p.ready:
        return ()
    seen = {q.i: q for q in g.party if q.awake and g.sight(p, q, 120)}
    if not seen:
        return ()
    pairs = list(combinations(sorted(seen), min(2, len(seen))))

    def score(ids):
        return tuple(sorted((-g.dist(p, seen[i]) for i in ids), reverse=True))

    selected = best(seed, g, p, stats, "gazeTies", pairs, score)
    return sorted([seen[k] for k in selected], key=lambda q: (g.dist(p, q), q.i))


def deploy(seed, g, p, stats):
    if not (p.awake and g.use_traps and p.stock["snare"]):
        return False
    seen = [q for q in g.party if q.hp and g.sight(p, q)]
    if not seen:
        return False

    def effect(t):
        return sum(between(g.mode, t, 1, q.pos, 1) <= 10 for q in seen)

    spots = [
        t for t in g.floor if t not in g.traps and between(g.mode, p.pos, 1, t, 1) <= 5 and effect(t) > 0
    ]
    where = best(seed, g, p, stats, "trapTies", spots, effect)
    if where is None:
        return False
    g.traps[where] = g.tick + 10
    g.record["trap"] += 1
    p.debit("snare")
    return True


def control(seed, stats, arm):
    def turn(g, p):
        if arm == "gaze" and p.i != BEAST or arm == "snare" and p.i not in SCOUTS:
            return ORDINARY(g, p)
        if p.i == BEAST:
            chosen = watch(seed, g, p, stats)
            if chosen:
                g.record["gaze"] += 1
                p.ready = False
                for q in chosen:
                    if not g.save(q, 4, 15, f"glare/{q.i}", important=True):
                        g.disable(q, ("ki", p.i, 15))
            q = g.approach_enemy(p)
            for j in range(1 if chosen else 2):
                if not q or not p.awake:
                    break
                g.close(p, q, f"bite/{j}")
                q = g.select(p, 5, q)
            return
        if p.i not in SCOUTS:
            return ORDINARY(g, p)
        q = g.approach_enemy(p)
        cost = deploy(seed, g, p, stats)
        for j in range(int(cost), 3):
            if not p.awake:
                return
            q = g.select(p, 5, q)
            if q:
                g.close(p, q, f"arm/{j}")
            elif t := g.select(p, 80):
                g.attack(
                    p,
                    t,
                    f"launcher/{j}",
                    8,
                    1,
                    8,
                    5,
                    "piercing",
                    edge=any(h is not p and h.awake and g.dist(h, t) <= 5 for h in g.live()),
                )

    return turn
