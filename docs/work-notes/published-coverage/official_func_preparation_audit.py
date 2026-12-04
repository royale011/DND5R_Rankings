"""Read-only check of ordinary spell acquisition, recorded day cards, and costed options."""
from collections import Counter, defaultdict
from functools import cache
from pathlib import Path
import gzip
import json
import math

from official_func_summary import CACHE, CLASSES, SUBJECTS
from official_func_controls import source
from actor import Subject, THIRDS
from cards import Card, SPELL, native
from common import chassis
from dunamancy import choices
from recon_cards import wizard_book
from dpr.resource_matrix.subclasses.catalog import catalog

SPECS = {s.key: s for s in catalog()}
EVOCATION = {"Chromatic Orb", "Shatter", "Fireball", "Vitriolic Sphere", "Wall of Force"}


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


@cache
def capacity(key, lv):
    if lv == 0:
        return 0
    if key in THIRDS:
        return 0 if lv < 3 else int(SPECS[key].record["subclassTableGroups"][0]["rows"][lv - 1][0])
    return chassis(SUBJECTS[key]).get("preparedSpellsProgression", [0] * 20)[lv - 1]


def ordinary(card):
    spells = list(card.known)
    always = card.extra[0] if isinstance(card, Subject) else set()
    for before, after in source.PUBLISHED_REPLACEMENTS.get(card.cls, ()):
        if (card.sheet == "侦察卡" and before in spells and before not in always and not card.base_access(after)
                and SPELL[after]["level"] <= card.rank and native(card.cls, after)):
            spells[spells.index(before)] = after
    paid = set(spells) - always - (EVOCATION if card.feat_at else set())
    return tuple(spells), frozenset(paid)


@cache
def earliest(key, sheet, branch, mode, name):
    cls = SUBJECTS[key]
    for lv in range(1, 21):
        opts = {"variant": "侦察" if sheet == "侦察卡" else "标准"}
        card = Card(cls, lv, **opts) if key in CLASSES else Subject(cls, lv, key=key, branch=branch, mode=mode, **opts)
        if SPELL[name]["level"] > card.rank:
            continue
        if key in THIRDS:
            if lv >= 3 and native("Sorcerer" if cls == "Monk" else "Wizard", name):
                return lv
            continue
        if native(cls, name):
            return lv
        if cls == "Bard" and lv >= 10 and any(native(s, name) for s in ("Cleric", "Druid", "Wizard")):
            return lv
        if isinstance(card, Subject) and lv >= 3:
            if name in card.extra[2] or card.spec.short == "Divine Soul" and native("Cleric", name):
                return lv
    return 21


def feasible(key, lv, card, spells):
    released = {n: earliest(key, card.sheet, getattr(card, "branch", 0), getattr(card, "mode", ""), n) for n in spells}
    held = set()
    prev = 0
    for year in range(1, lv + 1):
        cap = capacity(key, year)
        # One exchange requires a previously occupied choice that may be surrendered.
        budget = cap - prev + int(prev > len(held))
        available = sorted((n for n in spells - held if released[n] <= year), key=lambda n: (released[n], n))
        held.update(available[:min(budget, cap - len(held))])
        prev = cap
    assert held == spells, (key, lv, spells - held)


def wizard(key, lv, card, spells):
    book = set(wizard_book(lv, card.sheet))
    assert len(book) == 6 + 2 * (lv - 1)
    extra, gone = choices(card.spec.short if isinstance(card, Subject) else "", card.sheet, lv)
    book.update(n for n, _ in extra)
    book.difference_update(gone)
    assert len(book) == 6 + 2 * (lv - 1)
    if isinstance(card, Subject):
        book.update(card.extra[3])
    if card.sheet == "侦察卡" and "Silvery Barbs" in spells and "Feather Fall" in book:
        book.remove("Feather Fall")
        book.add("Silvery Barbs")
    assert spells <= book and all(SPELL[n]["level"] <= card.rank for n in book), (key, lv, spells - book)


def paid_files():
    from official_paid_run import SUFFIX
    root = CACHE / "paid-official" / json.loads((CACHE / "paid-official.json").read_text("utf8"))["revision"]
    counts = Counter()
    families = set()
    for policy in ("original", "reserve", "off"):
        for lv in range(1, 21):
            doc = read(root / policy / f"level-{lv}.json.gz")
            sigs = []
            for p in doc["profiles"]:
                sigs.append(tuple(tuple(sorted(n for n in p[col] if SPELL.get(n, {}).get("level", 0) > 0))
                                  for col in ("known", "releasable", "free", "arcanum", "longBook", "shortBook")) + (p["prepCapacity"],))
            def distribution(variants):
                groups = defaultdict(list)
                for indices, weight in variants:
                    groups[tuple(sorted({sigs[i] for i in indices}))].append(weight)
                return {k: math.fsum(v) for k, v in groups.items()}
            table = doc["families"]
            for k in table:
                if not k.endswith(SUFFIX):
                    continue
                origin = k.removesuffix(SUFFIX)
                families.add(origin)
                for w, conditions in enumerate(table[k]):
                    for s, v in enumerate(conditions):
                        a, b = distribution(v), distribution(table[origin][w][s])
                        assert a.keys() == b.keys() and all(abs(a[i]-b[i]) < 1e-12 for i in a), (k, lv, policy, w, s)
                        counts[policy] += 1
    return len(families), dict(counts)


def run():
    history, limited, wizard_endpoints = {}, set(), set()
    limited_ids, wizard_ids = set(), set()
    counters = Counter()
    daily = set()
    core = set(CLASSES) | set(THIRDS)
    for lv in range(1, 21):
        doc = read(CACHE / f"level-{lv}.json.gz")
        for key, cls in SUBJECTS.items():
            prior_rank = history.get(key, 0)
            amount = capacity(key, lv) - capacity(key, lv - 1)
            full = set()
            is_limited = cls in ("Bard", "Warlock", "Sorcerer") or key in THIRDS
            for weight, c in source.variants_of(key, lv):
                if not weight:
                    continue
                names, paid = ordinary(c)
                full.add(frozenset(names))
                assert all(SPELL[s]["level"] <= c.rank for s in paid)
                if key in core:
                    assert len(names) == len(set(names)) == capacity(key, lv)
                branch = (c.sheet, getattr(c, "branch", 0), getattr(c, "mode", ""))
                if is_limited:
                    stamp = (key, lv, *branch, paid)
                    if stamp not in limited:
                        feasible(key, lv, c, paid)
                        limited.add(stamp)
                        limited_ids.add(key)
                if cls == "Wizard":
                    stamp = (key, lv, *branch, getattr(c, "invest", False), bool(c.feat_at))
                    if stamp not in wizard_endpoints:
                        wizard(key, lv, c, paid)
                        wizard_endpoints.add(stamp)
                        wizard_ids.add(key)
                if prior_rank and c.rank > prior_rank:
                    high = sum(SPELL[n]["level"] == c.rank for n in paid)
                    if is_limited:
                        assert high <= amount + 1, (key, lv, high)
                    if cls in ("Paladin", "Ranger"):
                        assert high <= amount + 1, (key, lv, high)
                        if key in CLASSES and high > amount:
                            daily.add((key, lv))
            history[key] = c.rank
            ids = {i for group in doc["families"][key] for stock in group for picks, w in stock if w > 0 for i in picks}
            for i in ids:
                p = doc["profiles"][i]
                candidates = set(p["releasable"]) - set(p["arcanum"]) - set(p["free"]) - (EVOCATION if p["evocation"] else set())
                if is_limited and prior_rank and c.rank > prior_rank:
                    assert sum(SPELL[n]["level"] == c.rank for n in candidates) <= amount + 1
                if key in core:
                    assert any(set(p["releasable"]) <= f for f in full), (key, lv, p["releasable"])
                    counters["实际核心或三分之一配置端点"] += 1
    count, costs = paid_files()
    print(json.dumps({"身份": len(SUBJECTS), "升级换备身份": len(limited_ids), "逐法术已构造可达路径": len(limited),
                      "法师身份": len(wizard_ids), "法师书与机构分支": len(wizard_endpoints), **counters,
                      "需有同级既往长休的本职开环": sorted(daily), "付费身份": count, "付费窗口库存对照": costs},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    run()
