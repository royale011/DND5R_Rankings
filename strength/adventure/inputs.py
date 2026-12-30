"""Unclipped source-rule input for the new adventure edition.

The legacy scenario vocabulary is a projection, not a spell-acquisition rule.
This explicitly isolated producer expands that projection while retaining paid
build choices. It does not claim that the fixed growth choices exhaust builds.
"""
from __future__ import annotations
import argparse
from contextlib import contextmanager
import hashlib
import json
import os
from pathlib import Path
import threading

from strength.function.core import packed, tier

VERSION = 'adventure-source-input-v1'
_lock = threading.RLock()
_active = False


@contextmanager
def full_vocabulary():
    """Use in one isolated producer process, never across concurrent editions."""
    global _active
    from strength.resources import cold_cards
    from strength.function import source_world
    with _lock:
        if _active:
            raise RuntimeError('adventure source context already active')
        _active = True
        before_env = os.environ.get('DND5R_SOURCE_ONLY_ROSTER')
        os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
        try:
            modules = cold_cards.modules()
            prepare = modules[2]
            old_names = prepare.inputs.SPELL_NAMES
            old_inherited = cold_cards.inherited_input_vocabulary
            all_names = tuple(sorted(prepare.inputs.SPELL))
            prepare.inputs.SPELL_NAMES = all_names
            cold_cards.inherited_input_vocabulary = lambda: all_names
            prepare.inputs.reloadable.cache_clear()
            prepare.normal.cache_clear()
            source_world.definition.cache_clear()
            try:
                yield modules
            finally:
                prepare.inputs.SPELL_NAMES = old_names
                cold_cards.inherited_input_vocabulary = old_inherited
                prepare.inputs.reloadable.cache_clear()
                prepare.normal.cache_clear()
                source_world.definition.cache_clear()
        finally:
            if before_env is None:
                os.environ.pop('DND5R_SOURCE_ONLY_ROSTER', None)
            else:
                os.environ['DND5R_SOURCE_ONLY_ROSTER'] = before_env
            _active = False


def produce(identity, level, *, window=0, stock=0, variant='same', paid=False):
    tier(level)
    if type(window) is not int or type(stock) is not int or not 0 <= window < 4 or not 0 <= stock < 4 or type(paid) is not bool:
        raise ValueError('window/stock must be actual indices 0..3 and paid must be boolean')
    from strength.resources.cold_cards import options
    from strength.function.source_world import definition
    with full_vocabulary() as modules:
        rows = options(identity, level, window, stock, variant=variant, paid=paid)
        group = modules[0].get(identity)
        official = identity == 'Ref' or identity in modules[2].inputs.SUBJECTS and (
            group.group in ('官方','EGW对照','Plane Shift 出版对照') or identity in modules[1].CORE)
        cohort = 0 if official else 4 if group and group.book == modules[7] else 3 if variant == 'selective' else 2 if variant == 'related' else 1
        world = definition(cohort)
        profiles = [{'weight': weight, 'alternatives': list(alternatives)} for weight, alternatives in rows]
        # Only Wizard's verified ordinary book-preparation lane is reconstructed
        # here. Free, item and other named grants are not smuggled into that book.
        books = []
        for row in profiles:
            for p in row['alternatives']:
                if p['cls'] == 'Wizard':
                    books.append({'profile_sha256':hashlib.sha256(packed(p).encode()).hexdigest(),
                                  'represented_book_members':sorted(set(p.get('releasable',())) |
                                      set(p.get('longBook',())) | set(p.get('shortBook',())) | set(p.get('ritual',()))),
                                  'scope':'source-derived represented members; acquisition journal still required for build edits'})
        return {'schema':1,'input_edition':VERSION,'identity':identity,'level':level,'window':window,'stock':stock,'cohort':cohort,
                'variant':variant,'paid':paid,'profiles':profiles,'world':world,'book_evidence':books,
                'source_spell_count':len(modules[2].inputs.SPELL_NAMES),
                'acquisition_search_complete':False,
                'producer_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest()}


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('identity');p.add_argument('level',type=int);p.add_argument('--window',type=int,default=0)
    p.add_argument('--stock',type=int,default=0);p.add_argument('--variant',default='same');p.add_argument('--paid',action='store_true')
    p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();d=produce(a.identity,a.level,window=a.window,stock=a.stock,variant=a.variant,paid=a.paid)
    a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(packed(d)+'\n',encoding='utf8')
    print(json.dumps({'identity':a.identity,'level':a.level,'families':len(d['profiles']),
                      'source_spells':d['source_spell_count'],'acquisition_search_complete':False}))


if __name__=='__main__':main()
