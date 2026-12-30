"""ExploringEberron24: bind the extra preparations to the actual publication card.

The ordered input/output of maverick_prepared identifies the payer even when an
extra pick (e.g. Revivify) also belongs to the base list. No search of `known`.
"""
from collections import defaultdict
import json
from pathlib import Path

from .access_evidence import SheetWitnesses, pathref
from .card_evidence import signature
from .source_inheritance import BindingGap

IDENTITY = 'Artificer/Maverick/ExploringEberron24'
PINS = json.loads(Path(__file__).with_name('maverick_sources.json').read_bytes())


class Witnesses(SheetWitnesses):
    """Trace the live seven-column sheet, raw_profile and the option actually packed."""

    def __init__(self, identity, modules):
        super().__init__(identity)
        from source_actions_delta import maverick_prepared
        from strength.resources import cold_cards
        self.delta = maverick_prepared.__code__
        self.sheet = modules[1].PublishedCard.sheet_data.fget.__code__
        self.raw_profile = modules[2].raw_profile.__code__
        self.pack = cold_cards.pack.__code__
        self.options = cold_cards.options.__code__
        self.delta_ref = pathref(self.delta.co_filename, 'maverick_prepared')
        self.raw_ref = pathref(self.raw_profile.co_filename, 'raw_profile')
        self.cards = {}
        self.raw = {}
        self.final = defaultdict(list)

    def observe(self, frame, event, result):
        code = frame.f_code
        if event == 'call' and code is self.pack and frame.f_back.f_code is self.options:
            env = frame.f_back.f_locals
            raw, final = env['raw'], env['rr']
            link = self.raw.get(id(raw))
            # Only accept annotations, not edits to the observed card. Keep all
            # contributing witnesses when options with equal outputs coalesce.
            w = link[1] if link and link[0] is raw and all(k in final and final[k] == v for k, v in raw.items()) else None
            self.final[signature(final)].append(w)
        if event != 'return':
            return
        if code is self.delta and frame.f_back.f_code is self.sheet and result is not None:
            c = frame.f_locals['c']
            if c.key == self.identity:
                before = frame.f_locals['loadout'][0]
                # Keep the actual card alive to prevent identity reuse.
                self.cards[id(c)] = c, tuple(before), result
        if code is self.raw_profile and isinstance(result, dict):
            c = frame.f_locals['c']
            hit = self.cards.pop(id(c), None)
            if not hit or hit[0] is not c:
                return
            _, before, (chosen, always, free, expanded, book, cans, once) = hit
            fixed = set(always) | set(free) | set(cans) | set(once)
            # spellmetadata may be cached or computed with a different Card.
            # Reconcile the exact typed positions consumed here, not a superset.
            if (tuple(frame.f_locals['chosen']) != tuple(chosen) or set(frame.f_locals['added']) != fixed or
                    result['releasable'] != [n for n in chosen if n not in fixed] or
                    set(result['publication']['cantrip']) != set(cans) or tuple(chosen[:len(before)]) != before):
                return
            from casting_book import branches
            w = dict(chosen=list(chosen), base=list(before), bonus=list(chosen[len(before):]),
                     always=sorted(always), free=sorted(free), expanded=sorted(expanded), book=sorted(book),
                     cantrips=sorted(cans), onceSlot=sorted(once), branch=branches(c.source)[c.branch],
                     mode=c.mode, related=c.related, producer=self.raw_ref, selectionProducer=self.delta_ref)
            self.raw[id(result)] = result, w

    def find(self, profile):
        hits = self.final.get(signature(profile), ())
        return hits[0] if hits and all(hit == hits[0] for hit in hits) else None


def pinned(public, group, key, suffix=''):
    pin = PINS[group]
    obj, ref = public.at(pin['path'], pin[key] + suffix)
    if ref['sha256'] != pin['sha256']:
        raise BindingGap('review changed Maverick preparation source: ' + ref['sourceId'])
    return obj, ref


def preparations(public, subject_ref, class_ref, p, sheet, inventory, printed, model):
    """Validate distinct occupied positions *before* any planner grants are made."""
    lv = p['level']
    subject, selected_ref = pinned(public, 'book', 'subclass')
    entry, entry_ref = pinned(public, 'book', 'entry')
    feature, feature_ref = pinned(public, 'book', 'spells')
    base, expected_class = pinned(public, 'parent', 'class')
    spellcasting_ref = public.class_feature(base, 'Spellcasting', lv)
    uid_tail = '|Artificer|EFA|Maverick|ExploringEberron24|3'
    if (subject_ref != selected_ref or class_ref != expected_class or
            p['cls'] != subject['className'] or subject['classSource'] != base['source'] or
            entry['name'] + uid_tail not in subject['subclassFeatures'] or
            {'type':'refSubclassFeature', 'subclassFeature':feature['name'] + uid_tail} not in entry['entries'] or
            feature['name'] != 'Maverick Spells' or not feature['level'] <= lv <= 20 or
            spellcasting_ref != pinned(public, 'parent', 'spellcasting')[1]):
        raise BindingGap('not the unlocked ExploringEberron24 Maverick on its EFA parent')
    if not sheet:
        raise BindingGap('extra preparation positions lack a bound producer witness')

    base_limit, progression_ref = pinned(public, 'parent', 'class', f'/preparedSpellsProgression/{lv-1}')
    pb_cell, pb_ref = pinned(public, 'advancement', 'table', f'/rows/{lv-1}/2')
    pb = int(pb_cell)
    slots, slots_ref = pinned(public, 'parent', 'class', f'/classTableGroups/1/rowsSpellProgression/{lv-1}')
    max_rank = max(i for i, count in enumerate(slots, 1) if count)
    original, extra = sheet['base'], sheet['bonus']
    choices = original + extra
    if (type(p['pb']) is not int or p['pb'] != pb or tuple(p['slots']) != tuple(slots) or
            len(original) > base_limit or len(extra) > pb or len(set(choices)) != len(choices) or
            choices != sheet['chosen'] or choices != list(p['releasable']) or not set(choices) <= set(p['known']) or
            type(p['prepCapacity']) is not int or p['prepCapacity'] != len(choices)):
        raise BindingGap('producer positions, proficiency, slots or counts do not reconcile with the two preparation limits')

    for name in original:
        r = printed(name, 'maverick-base')
        if not r or not 1 <= r['level'] <= max_rank or name not in inventory:
            raise BindingGap('base preparation lacks EFA list and rank evidence: ' + name)
    picks = {}
    for name in extra:
        r = printed(name, 'maverick-spells')
        if not r or not 1 <= r['level'] <= max_rank:
            raise BindingGap('extra preparation outside the EFA spell slot ranks: ' + name)
        for owner, src in (('Artificer', 'EFA'), ('Cleric', 'XPHB'), ('Wizard', 'XPHB')):
            membership, detail = public.list_member(r, owner, src, model.get(name))
            if membership:
                picks[name] = dict(**detail, membershipRef=membership)
                break
        else:
            raise BindingGap('extra preparation lacks verified three-list membership: ' + name)
    return dict(entryRef=entry_ref, featureRef=feature_ref, spellcastingRef=spellcasting_ref,
                baseProgressionRef=progression_ref, slotsRef=slots_ref, proficiencyRef=pb_ref,
                baseLimit=base_limit, bonusLimit=pb, baseSelections=original, bonusSelections=picks,
                selectionProducer=sheet['selectionProducer'])
