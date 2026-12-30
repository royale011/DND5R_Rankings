"""One priced recovery round in the safe area, with no refresh or information from the fort."""

from .chain_catalog import require

MASS = "Mass Cure Wounds"
WORD = "Healing Word"
PRAYER = "Mass Healing Word"
TOUCH = "Cure Wounds"


def heal(home, p, party, source, cost, amount, log):
    actual = 0
    for q in party:
        previous = q.hp
        home.heal(p, q, amount, source)
        actual += q.hp - previous
    log.append([home.tick, p.i, source, cost, [q.i for q in party], actual])


def support(home, p, log):
    targets = sorted(
        [
            q
            for q in home.party
            if q.i in home.passengers and not q.life.dead and q.hp < q.life.maximum and home.sight(p, q, 60)
        ],
        key=lambda q: (q.hp > 0, q.hp / q.life.maximum, q.i),
    )
    if not targets:
        return
    first = targets[0]
    if p.stock["wind"] and p.hp * 2 <= p.life.maximum and p.bonus:
        p.debit("wind")
        p.bonus = False
        heal(home, p, [p], "Second Wind", 1, p.level("Fighter") + home.roll("regroup/wind", 10), log)
    if p.stock["lay"] and p.bonus and home.sight(p, first, 5):
        amount = min(p.stock["lay"], first.life.maximum - first.hp)
        if amount:
            p.debit("lay", amount)
            p.bonus = False
            heal(home, p, [first], "Lay on Hands", amount, amount, log)
        return
    if p.silenced or p.rage:
        return
    # Leave seventh-level slots untouched. The same person may need to return the party.
    for name, base, condition in (
        (MASS, 5, len(targets) > 1),
        ("Heal", 6, first.life.maximum - first.hp >= 40),
        (PRAYER, 3, len(targets) > 1 and p.bonus and p.aid.mass is not None),
        (TOUCH, 1, home.sight(p, first, 5) and len(p.card.training) == 1),
        (WORD, 1, p.bonus and p.aid.heal is not None),
    ):
        rank = p.slot(base)
        if not (condition and name in p.available and 0 < rank < 7):
            continue
        group = targets if name in (MASS, PRAYER) else [first]
        if name == MASS:
            amount = home.total("regroup/group", rank, 8) + dict(p.card.kit.origin.spells)[MASS]
        elif name == "Heal":
            amount = 70
        elif name == PRAYER:
            amount = home.total("regroup/prayer", rank - 1, 4) + p.aid.mass
        elif name == WORD:
            amount = home.total("regroup/word", 2 * rank, 4) + p.aid.heal
        else:
            amount = home.total("regroup/cure", 2 * rank, 8) + p.card.dc - 13
        require(p.pay(name, base) == rank and len(group) <= 6, "unpaid treatment")
        if name in (PRAYER, WORD):
            p.bonus = False
        else:
            p.main = False
        heal(home, p, group, name, rank, amount, log)
        return


def recover(home):
    log = []
    home.tick += 1
    for _, _, i in home.order:
        if i not in home.passengers:
            continue
        p = home.party[i]
        if p.life.dead:
            continue
        home.owner = i
        p.spent = False
        home.turn_start(p)
        if p.awake:
            p.main = True
            support(home, p, log)
        home.turn_end(p)
        p.check()
    return log
