"""Local actions on L13 paid encounter cards. Never installed in a ranking process."""

from contextlib import contextmanager, ExitStack
from functools import lru_cache
from strength.adventure import volunteer_crew, timely_colossus, burden_sheets
from unittest.mock import patch
import inspect, textwrap
from strength.storage import ROOT
from strength.adventure.chain_catalog import require
from strength.adventure import roles_loadout as kits, fort_attack, fort_aid, fort_heroes
from stage_opening import SUB
from strength.adventure.validation import digest
from tools.adventure_newcomer.roster import read

SCHOOL = {
    "Fireball",
    "Shatter",
    "Vitriolic Sphere",
    "Fire Bolt",
    "Ray of Frost",
    "Magic Missile",
}
CASES = {SUB[1]: "Life", SUB[2]: "Evoker"}


@lru_cache(1)
def rules():
    spells = read(ROOT / "5etools-src/data/spells/spells-xphb.json")["spell"]
    require(
        {q["name"] for q in spells if q["school"] == "V" and q["name"] in SCHOOL}
        == SCHOOL,
        "school",
    )
    book = read(ROOT / "5etools-src/data/class/class-cleric.json")
    [source] = [q for q in book["class"] if q["source"] == "XPHB"]
    [line] = [
        g for g in source["classTableGroups"] if g["colLabels"][0] == "Channel Divinity"
    ]
    require(line["rows"][12][0] == 3, "channel cap")
    require(
        ["Amulet", 1, 100] in burden_sheets.kit("Cleric", 13)["items"], "missing focus"
    )
    return digest([q for q in spells if q["name"] in SCHOOL])


def changed(original, edits):
    text = textwrap.dedent(inspect.getsource(original))
    for before, after in edits:
        require(text.count(before) == 1, ("moved rule", before))
        text = text.replace(before, after)
    scope = {}
    exec(
        compile(text, "<verified spell selection>", "exec"), original.__globals__, scope
    )
    return scope[original.__name__]


def safe_area(g, p, targets, radius, reach, name, rank):
    # Only an ally the caster can see is eligible. Never hide the caster
    # or dismiss a bystander just because the spell could spare others.
    normal = g.aim(p, targets, radius, reach)
    if (
        getattr(p, "form", "") != "Evoker"
        or name not in SCHOOL
        or (normal and len(normal[1]) == len(targets))
        or not targets
    ):
        return normal, ()
    from strength.adventure.fort_map import gap

    def zone(cells, limit):
        return fort_aid.footprint(g.mode, cells, limit, "ball", g.floor)

    forbid = set()
    eligible = []
    for ally in g.party:
        if not ally.active or ally.life.dead:
            continue
        cells = zone(ally.tiles, radius)
        if ally is not p and g.sight(p, ally):
            eligible.append((ally.i, cells))
        else:
            forbid.update(cells)
    for cell in g.civilians:
        forbid.update(zone((cell,), radius))
    if not eligible:
        return normal, ()
    centres = zone(p.tiles, reach) - forbid
    coverage = [(q, zone(q.tiles, radius)) for q in targets]
    candidates = centres & set.union(*(set(cells) for _, cells in coverage))
    best = len(normal[1]) if normal else 0
    pick = ()
    spared = ()
    improved = None
    for pt in candidates:
        group = [q for q, cells in coverage if pt in cells]
        if len(group) <= best:
            continue
        safe = tuple(i for i, cells in eligible if pt in cells)
        if len(safe) > rank + 1:
            continue
        order = (
            len(group),
            pt in coverage[0][1],
            -len(safe),
            -gap(g.mode, p.pos, pt),
            pt,
        )
        if order > pick:
            pick = order
            improved = (pt, group)
            spared = safe
    return improved or normal, spared


@contextmanager
def admitted(journal):
    rules()
    start = kits.Member.__init__
    refresh = kits.Member.after_rest
    cast0 = fort_attack.Attacks.cast
    heal0 = fort_aid.Aid.heal
    aid0 = fort_aid.Aid.aid_allies

    def init(p, *args, **kw):
        start(p, *args, **kw)
        if p.form == "Life":
            require(p.level("Cleric") == 13, "wrong cleric")
            p.stock["channel"] = 3

    def after(p):
        refresh(p)
        if p.form == "Life":
            p.stock["channel"] = min(3, p.stock["channel"] + 1)

    def cast(g, p, spell, rank, key, **kw):
        result = cast0(g, p, spell, rank, key, **kw)
        g.meterSpell = (p, spell, result, key) if result > 0 and rank > 0 else None
        if result > 0 and rank > 0:
            g.meterBlessed = False
        journal(("cast", p.i, spell, rank, result))
        return result

    def heal(g, p, who, amount, name):
        trace = getattr(g, "meterSpell", None)
        if (
            getattr(p, "form", None) == "Life"
            and trace
            and trace[0] is p
            and trace[3] == name
            and (trace[1], name)
            in {
                ("Heal", "heal"),
                ("Healing Word", "word"),
                ("Cure Wounds", "touch"),
                ("Mass Healing Word", "mass"),
            }
        ):
            lift = 2 + trace[2]
            life = getattr(who, "life", who)
            hp = life.hp
            heal0(g, p, who, amount + lift, name)
            if life.hp > hp:
                journal(("disciple", p.i, name, lift))
                if who is not p and not g.meterBlessed and not p.life.dead:
                    g.meterBlessed = True
                    heal0(g, p, p, lift, "blessed")
                    journal(("blessed", p.i, lift))
            if name != "mass":
                g.meterSpell = None
            return
        return heal0(g, p, who, amount, name)

    def preserve(g, p):
        if (
            getattr(p, "form", None) == "Life"
            and p.awake
            and p.main
            and not p.rage
            and p.stock["channel"]
        ):
            candidates = [
                q
                for q in g.party[:4]
                if not q.life.dead and q.active and not q.hp and g.sight(p, q, 30)
            ]
            if candidates and (len(candidates) > 1 or not p.bonus or not p.slot(1)):
                candidates.sort(
                    key=lambda q: (
                        not q.life.dying,
                        q.i not in getattr(g, "unplayed", ()),
                        g.dist(p, q),
                        q.i,
                    )
                )
                p.main = False
                p.debit("channel")
                left = 65
                for i, q in enumerate(candidates):
                    part = min(
                        q.life.maximum // 2 - q.hp,
                        (left + len(candidates) - i - 1) // (len(candidates) - i),
                    )
                    if part > 0:
                        g.heal(p, q, part, "preserve")
                        left -= part
                        require(q.hp <= q.life.maximum // 2, "healing limit")
                journal(("preserve", p.i, 65 - left, p.stock["channel"]))
                return True
        return False

    def aid(g, p):
        preserve(g, p)
        return aid0(g, p)

    original_raise = timely_colossus.Gate.raise_one

    def lift(g, p):
        if preserve(g, p):
            g.stats["spentAid"] += 1
            return
        return original_raise(g, p)

    # Eligible shared damage is changed once, before saves. Do not
    # apply Empowered Evocation to each dart or to a non-evocation.
    H = fort_heroes.Heroes
    area = changed(
        H.area,
        [
            (
                "choice = self.aim(p, targets, radius, reach)",
                "choice, protected = _safe_area(self,p,targets,radius,reach,name,rank)",
            ),
            (
                'base = self.total("area", count, faces)',
                """base = self.total("area",count,faces)
        if protected:
            _seat_event(("sculpt",p.i,name,paid,protected))
        if getattr(p,"form","")=="Evoker" and name in ("Fireball","Shatter","Vitriolic Sphere"):
            base+=p.card.stats[3]
            _seat_event(("empowered",p.i,name,p.card.stats[3]))""",
            ),
        ],
    )
    offence = changed(
        H.offense,
        [
            (
                'self.total("missile", rank + 2, 4) + rank + 2',
                'self.total("missile", rank + 2, 4) + rank + 2 + (p.card.stats[3] if getattr(p,"form","")=="Evoker" else 0)',
            )
        ],
    )
    cantrip = changed(
        H.spell_attack,
        [
            (
                'q[4] if typ == "radiant" and p.level("Druid") >= 7 else 0,',
                'q[4] if typ == "radiant" and p.level("Druid") >= 7 else q[3] if getattr(p,"form","")=="Evoker" and name in ("Fire Bolt","Ray of Frost") else 0,',
            ),
            (
                'if hit and typ == "cold":',
                """if not hit and getattr(p,"form","")=="Evoker" and name in ("Fire Bolt","Ray of Frost"):
        half=(self.total("cantrip/dmg",3,10 if typ=="fire" else 8)+q[3])//2
        self.damage(e,half,"cantrip",typ)
        _seat_event(("potent",p.i,name,half))
    if hit and typ == "cold":""",
            ),
        ],
    )
    with ExitStack() as exits:
        exits.enter_context(patch.dict(kits.SUBS, CASES))
        require(
            volunteer_crew.NORMAL is H.spell_attack, "unrecognized entry for cantrips"
        )
        exits.enter_context(patch.object(volunteer_crew, "NORMAL", cantrip))
        exits.enter_context(
            patch.object(fort_heroes, "_safe_area", safe_area, create=True)
        )
        exits.enter_context(
            patch.object(fort_heroes, "_seat_event", journal, create=True)
        )
        for cls, name, fn in (
            (timely_colossus.Gate, "raise_one", lift),
            (kits.Member, "__init__", init),
            (kits.Member, "after_rest", after),
            (fort_attack.Attacks, "cast", cast),
            (fort_aid.Aid, "heal", heal),
            (fort_aid.Aid, "aid_allies", aid),
            (H, "area", area),
            (H, "offense", offence),
            (H, "spell_attack", cantrip),
        ):
            exits.enter_context(patch.object(cls, name, fn))
        yield
