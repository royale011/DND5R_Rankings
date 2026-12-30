"""Chosen packages on published L13 cards. A short label never confers an ability."""

from .chain_catalog import require
from .relay_profile import Adventurer
from .relay_traits import ASSASSIN, BERSERKER

EXPERT = "build:战士 ／ 游侠：远程武器专家"
SUBS = {
    ASSASSIN: "Assassin",
    BERSERKER: "Berserker",
    "Barbarian/Path of the Zealot/XPHB": "Zealot",
    "Barbarian/Path of the World Tree/XPHB": "World Tree",
    "Ranger/Gloom Stalker/XPHB": "Gloom Stalker",
    "Ranger/Hunter/XPHB": "Hunter",
    "Ranger/Swarmkeeper/TCE": "Swarmkeeper",
    "Fighter/Battle Master/XPHB": "Battle Master",
    "Fighter/Champion/XPHB": "Champion",
    "Fighter/Psi Warrior/XPHB": "Psi Warrior",
    "Fighter/Samurai/XGE": "Samurai",
    "Paladin/Oath of Devotion/XPHB": "Devotion",
    "Paladin/Oath of Vengeance/XPHB": "Vengeance",
    "Bard/College of Lore/XPHB": "Lore",
    "Bard/College of Valor/XPHB": "Valor",
    "Monk/Warrior of Mercy/XPHB": "Mercy",
    "Monk/Warrior of the Open Hand/XPHB": "Open Hand",
}
BUILDS = {
    EXPERT: "Battle Master/Hunter",
    "build:勇气吟游诗人 ／ 魔契师：Pistolero 中程炮手": "Valor",
    "build:勇气吟游诗人 ／ 魔契师：咒唤微元素炮台": "Valor",
}
MARK = "Hunter's Mark"


def choose(identity, card):
    form = SUBS.get(identity, BUILDS.get(identity, ""))
    if form:
        require(card.school == form, "unexpected subclass")
        if identity in SUBS:
            require(card.training == ((identity.split("/")[0], 13),), "wrong subclass level")
        elif identity == EXPERT:
            require(
                card.training == (("Fighter", 10), ("Ranger", 3))
                and card.far.hit == 12
                and card.far.flat == 5
                and card.attacks == 2,
                "reprice archer",
            )
        else:
            require(card.levels("Bard") in (10, 11), "reprice Valor")
    return form


class Member(Adventurer):
    def __init__(self, i, pos, card, info, form, *, common=True):
        super().__init__(i, pos, card, info)
        self.common = common
        self.form = form
        self.expert = form == "Battle Master/Hunter"
        self.probe = "legacy"
        self.inspired = None
        self.heroic = False
        self.root_owner = None
        self.weapon_light = None
        self.challenged = None
        self.fanatic = False
        self.refunds = ()
        self.study = ()
        self.archery = False
        if not common:
            require(not form, "subclass without common actions")
            return
        if self.level("Barbarian") == 13:
            self.probe = "both" if form == "Berserker" else "thrown"
        if self.level("Rogue") >= 3:
            self.probe = "assassinate" if form == "Assassin" else "aim"
        if self.level("Ranger"):
            lv = self.level("Ranger")
            require(lv in (13, 3) and MARK in self.available, "missing Favored Enemy")
            self.stock["marks"] = 5 if lv == 13 else 2
        if self.level("Ranger") == 13 or self.level("Fighter") == 13:
            require(
                card.far and card.far.name == "Longbow" and card.far.hit == 5 + card.stats[1],
                "archery already priced",
            )
            self.archery = True
        if self.level("Bard"):
            require(10 <= self.level("Bard") < 15, "check Inspiration die")
        if form == "Gloom Stalker":
            self.init += card.stats[4]
        self.stock.update(
            superiority=5 if form == "Battle Master" or self.expert else 0,
            psi=10 if form == "Psi Warrior" else 0,
            spirit=3 if form == "Samurai" else 0,
            zeal=6 if form == "Zealot" else 0,
            cry=int(form == "Zealot"),
            channel=3 if form in ("Vengeance", "Devotion") else 0,
            whole=max(1, card.stats[4]) if form == "Open Hand" else 0,
            dread=max(1, card.stats[4]) if form == "Gloom Stalker" else 0,
        )

    def after_rest(self):
        if not self.common:
            return
        for field, cap, amount in (
            ("superiority", 5, 5),
            ("channel", 3, 1),
            ("psi", 10, 1),
            ("inspire", max(1, self.card.stats[5]), 10),
        ):
            if field == "inspire" and self.level("Bard") < 5:
                continue
            if field == "superiority" and not (self.form == "Battle Master" or self.expert):
                continue
            if field == "psi" and self.form != "Psi Warrior":
                continue
            if field == "channel" and self.form not in ("Vengeance", "Devotion"):
                continue
            gained = min(cap - self.stock[field], amount)
            require(gained >= 0, "rest exceeded capacity")
            self.stock[field] += gained
            if gained:
                self.refunds += ((field, gained),)


def is_pc(p):
    return isinstance(p, Member) and p.common


def uses(p, spec):
    return is_pc(p) and p.form == spec
