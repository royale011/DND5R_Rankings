"""Replay the public XPHB Wizard book budget, independently of loadout."""
from __future__ import annotations

import re

from .book_exceptions import BIOMANCY, INVENTION, MISSILES, PRINTS, ROOT, WIZARD, _at

CAREERS = {'标准': '混合卡', '标准·侦察': '侦察卡', '混合卡': '混合卡', '侦察卡': '侦察卡'}


class Rejected(ValueError):
    pass


def _need(test, reason):
    if not test:
        raise Rejected(reason)


def _names(value):
    _need(isinstance(value, (tuple, list, set, frozenset)) and
          all(type(n) is str and n for n in value) and len(value) == len(set(value)),
          'invalid or duplicate spell positions')
    return set(value)


def _features(identity, level, book):
    path = PRINTS[identity][0]
    def ref(i, suffix=''):
        return _at(path, f'/subclassFeature/{i}{suffix}')[1]

    # These are rules, not additional ordinary selections. The public protocol
    # does not activate any of these subclasses before class level 3.
    if identity == MISSILES:
        return [dict(route='named-free-book-entry', spell='Magic Missile', active=level >= 3,
                     inOriginalBook='Magic Missile' in book, ordinaryPick=False,
                     sourceRef=ref(36, '/entries/0'), separateCastingRef=ref(36, '/entries/2'))], set()
    if identity == INVENTION:
        return [dict(route='random-casting-not-a-grant', active=level >= 3, ordinaryPick=False,
                     sourceRef=ref(15), existingBookPreparationRef=ref(18), higherTableRef=ref(19))], set()
    feature, source_ref = _at(path, '/subclassFeature/88')
    expanded = {name.casefold() for rank, cell in feature['entries'][1]['rows']
                if level >= max(3, 2 * int(rank[0]) - 1)
                for name in re.findall(r'\{@spell ([^}|]+)(?:\|[^}]*)?\}', cell)}
    return [dict(route='expanded-list-and-copy-discount', active=level >= 3, ordinaryPick=False,
                 sourceRef=source_ref, expanded=sorted(expanded))], expanded


def verify(identity, level, variant, related, book, chosen, *, paid=(), prior_books=None,
           scout_swap=False, sources=None):
    """Check a typed book and ordinary preparations, not a raw access projection.

    Use the public rules modules in their normal import context. `variant` is
    the career, not the shelf. Paid rows are (class level, forgone authored
    pick, replacement), in chronological order. For paid rows require every
    original preceding typed book, in level order, from the same career.
    Even success is conditional on the supplied evidence, not authentication.
    """
    r = dict(verified=False, paymentAuthenticated=False, history=[], features=[])
    try:
        _need(type(identity) is str and identity in PRINTS, 'unreviewed identity')
        _need(type(level) is int and 1 <= level <= 20, 'invalid class level')
        _need(type(variant) is str and variant in CAREERS and type(related) is bool,
              'invalid career or shelf')
        original, chosen = _names(book), _names(chosen)
        r['absentFromOriginal'] = sorted(chosen - original)
        # Data/printing selectors only; never call loadout, repair or normalize.
        from books import book_spells, optional_shelves, paired_shelves, scope
        from casting_book import base_subject, legal_list, slots
        from character_spells import BOOK_CHOICES, db
        from dpr.resource_matrix.model import spell_data
        from library import catalogue
        from recon_cards import wizard_book, native, SPELLS
        from .source_review import SelectionSources
        sources = sources if sources is not None else SelectionSources(None)

        path, ptr, _ = PRINTS[identity]
        obj, r['identityRef'] = _at(path, ptr)
        subject = catalogue()[0][identity]
        _need(subject.obj == obj and subject.path.resolve() == ROOT / path and
              not (subject.base or subject.mapped or subject.branch) and level <= subject.limit,
              'public identity mismatch')
        _need(related in paired_shelves(subject), 'unoffered related shelf')
        wizard, r['classRef'] = _at(WIZARD, '/class/1')
        _need(wizard['source'] == 'XPHB' and base_subject('Wizard').obj == wizard, 'not the XPHB base')
        progression = next(g['rowsSpellProgression'] for g in wizard['classTableGroups']
                           if 'rowsSpellProgression' in g)
        d = db(identity, related)
        legal, ordinary = legal_list(identity, '', related), legal_list(identity, '', False)
        shelves = optional_shelves(subject, related)
        owned = scope(subject, related)
        core = spell_data()
        custom = {n for names in BOOK_CHOICES.values() for n in names}
        sheet = CAREERS[variant]
        _need(type(scout_swap) is bool and (not scout_swap or sheet=='侦察卡'),
              'wrong scouting course')
        _need(len(chosen)<=wizard['preparedSpellsProgression'][level-1],'above preparation limit')
        r['features'], _ = _features(identity, level, original)

        _need(isinstance(paid, (tuple, list)), 'invalid paid rows')
        changes = {}
        last = 0
        for serial, row in enumerate(paid, 1):
            _need(isinstance(row, (tuple, list)) and len(row) == 3, 'invalid paid row')
            when, payer, added = row
            _need(type(when) is int and max(last, 3) <= when <= level and
                  all(type(n) is str and n for n in (payer, added)), 'invalid paid level or spell')
            events = changes.setdefault(when, {})
            _need(payer != added and payer not in events and serial <= 1 + (when >= 9),
                  'duplicate payer or paid budget exceeded')
            events[payer] = added
            last = when
        if paid or prior_books is not None:
            _need(isinstance(prior_books, (tuple, list)) and len(prior_books) == level - 1,
                  'paid replay requires all preceding original typed books in level order')
            observations = [_names(b) for b in prior_books] + [original]
        else:
            observations = None

        def pick(name, cap, expanded):
            _need(name in d, f'no selected DBS print: {name}')
            spell = d[name]
            rank, src = spell['level'], spell['source']
            _need(type(rank) is int and 0 < rank <= cap, f'out-of-rank selection: {name}')
            qualifier,_=sources.list_member(spell,'Wizard','XPHB',core.get(name))
            _need(qualifier is not None,f'no exact printed Wizard-list membership for {name}')
            if name in legal and name in core and core[name][0] == spell and 'Wizard' in core[name][1]:
                lane = 'published-Wizard-list'
            elif name in legal and src in shelves and book_spells(src, 'Wizard').get(name) == spell:
                lane = 'permitted-book-Wizard-list'
            else:
                raise Rejected(f'no Wizard-list evidence for selected print: {name}|{src}')
            return dict(spell=name, source=src, rank=rank, list=lane)

        previous = ()
        acquired = set()
        for when in range(1, level + 1):
            actual = wizard_book(when, sheet)
            count = 6 if when == 1 else 2
            new = actual[len(previous):]
            _need(actual[:len(previous)] == previous and len(new) == count and
                  len(_names(actual)) == len(actual), f'broken authored picks at level {when}')
            _need(tuple(progression[when - 1]) == slots(identity, when), f'slot table mismatch at level {when}')
            cap = max(i for i, n in enumerate(progression[when - 1], 1) if n)
            events = changes.get(when, {})
            _need(events.keys() <= set(new), f'payer not a new authored pick at level {when}')
            _, expanded = _features(identity, when, original) if events and identity == BIOMANCY else (None, set())
            picks = []
            for base in new:
                baseline = pick(base, cap, set())
                _need(d[base] == SPELLS.get(base) and native('Wizard', base), f'authored print mismatch: {base}')
                n = events.get(base, base)
                if scout_swap and when==2 and base=='Feather Fall':
                    n='Silvery Barbs'
                    _need(d[n]['source']=='SCC','wrong scout printing')
                _need(n not in acquired, f'already acquired: {n}')
                if base in events:
                    _need(n not in actual, f'replacement already on authored book at level {when}: {n}')
                    entry = pick(n, cap, expanded)
                    _need(n.casefold() in expanded or n not in ordinary or
                          (n in custom and entry['source'] in owned), f'not a published purchase option: {n}')
                    entry.update(forgone=baseline)
                elif n != base:
                    entry=pick(n,cap,set())
                    entry.update(forgone=baseline)
                else:
                    entry = baseline
                picks.append(entry)
                acquired.add(n)
            r['history'].append(dict(level=when, rankCap=cap, picks=picks))
            if observations is not None:
                observed = observations[when - 1]
                if observed != acquired:
                    r.update(mismatchLevel=when, absentFromObserved=sorted(acquired - observed),
                             unexpectedInObserved=sorted(observed - acquired))
                    raise Rejected(f'original book does not match replay at level {when}')
            previous = actual

        if original != acquired:
            r.update(mismatchLevel=level, absentFromObserved=sorted(acquired - original),
                     unexpectedInObserved=sorted(original - acquired))
            raise Rejected('original book differs from authored replay; no matching dated replacement evidence')
        r['bookVerified'] = True
        if chosen - original:
            raise Rejected('ordinary preparations absent from original typed book')
        r.update(verified=True, reason='ordinary book and preparation membership reproduced')
    except (ImportError, AttributeError, LookupError, OSError, TypeError, ValueError, StopIteration) as exc:
        r['reason'] = str(exc) if isinstance(exc, Rejected) else f'incomplete public evidence: {exc}'
    return r
