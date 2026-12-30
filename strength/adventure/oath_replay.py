"""Content-addressed party child for the four public XPHB Paladin oaths."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from strength.function.core import packed
from . import inputs, party_edition as party, source_access, spell_day_rules
from .field_edition import verify
from .live_pilot import ROOT, HERE, encode, sha, tree, write
from .subclass_casting import _entries, BOOK, RITUAL
from .subclass_grants import SPELL_TAG

PATH = '5etools-src/data/class/class-paladin.json'
PIN = '3a282030fe790e9f8ce07768caadce5e8f211c6840b74f3616fdccfb5aa0b53f'
SPELL_PIN = '4f5dc87ee487a9c2efb461bfe392cb5a7f4a47757edd8a87ab58d3821728dcf7'
OATHS = {f'Paladin/{name}/XPHB': (name, short, row, table) for name, short, row, table in (
    ('Oath of Devotion', 'Devotion', 18, 104), ('Oath of Glory', 'Glory', 19, 111),
    ('Oath of the Ancients', 'Ancients', 20, 99), ('Oath of Vengeance', 'Vengeance', 21, 117),
)}
DEFAULT = tuple(f'{name}:5:0:0:0:0' for name in (*OATHS, 'Rogue', 'Paladin'))
BASE = {'Paladin', 'Rogue', 'Cleric', 'Wizard'}
require, same, read = party.require, party.same, party.read_ref


def coordinate(path, pointer, name):
    ref = party.source_ref(path, pointer, dict(source='XPHB', name=name))
    read(ref)
    return ref


def ancestry(identity, a, p, lv):
    name, short, row, table = OATHS[identity]
    bref, sref = a['classRef'], a['subjectRef']
    for ref, pointer in ((bref, '/class/1'), (sref, f'/subclass/{row}')):
        require(ref == dict(path=PATH, pointer=pointer, sha256=PIN, visibility='public',
                            sourceId=f'{PATH}#{pointer}'), 'not a pinned direct Paladin oath coordinate')
    require(not {'mapping', 'subjectComposition', 'classComposition'} & a.keys(), 'mapped or composed oath')
    base, subject = read(bref), read(sref)
    require((base['name'], base['source'], base['edition']) == ('Paladin', 'XPHB', 'one') and
            (subject['name'], subject['shortName'], subject['className'], subject['classSource'], subject['source'],
             subject['edition']) == (name, short, 'Paladin', 'XPHB', 'XPHB', 'one') and
            '_copy' not in base and '_copy' not in subject, 'wrong oath ancestry')
    markers = {int(f['classFeature'].split('|')[3]): f['classFeature'] for f in base['classFeatures']
               if isinstance(f, dict) and f.get('gainSubclassFeature') is True}
    require(min(markers) == 3 and markers[3] == 'Paladin Subclass|Paladin|XPHB|3' and
            (p['cls'], p['level'], p['short']) == ('Paladin', lv, short if lv >= 3 else '') and
            not (p.get('publication') or p.get('named')), 'unreviewed actual oath profile')
    doc = party.document(PATH)[1]
    active, seen = [], set()

    def visit(uid, parent, at=None):
        bits = uid.split('|')
        require(len(bits) == 6 and bits[1:5] == ['Paladin', 'XPHB', short, 'XPHB'], 'foreign oath feature UID')
        rank = int(bits[5])
        require(uid not in seen and (rank in markers if at is None else rank == at), 'invalid oath feature ancestry')
        seen.add(uid)
        [(i, feat)] = [(i, f) for i, f in enumerate(doc['subclassFeature'])
                       if (f['name'], f['className'], f['classSource'], f['subclassShortName'], f['subclassSource'],
                           f['level'], f['source']) == (bits[0], *bits[1:5], rank, 'XPHB')]
        require('_copy' not in feat, 'copied oath feature')
        ref = party.source_ref(PATH, f'/subclassFeature/{i}', feat)
        if rank <= lv:
            active.append(dict(ref=ref, level=rank, parentRef=parent))
        for child in _entries(feat['entries']):
            visit(child, ref, rank)

    for uid in subject['subclassFeatures']:
        visit(uid, sref)
    require(f'{name}|Paladin|XPHB|{short}|XPHB|3' in seen, 'missing acquiring oath feature')
    owned = {f if isinstance(f, str) else f['classFeature'] for f in base['classFeatures']}
    rows = [r for r in party.feature_rows('Paladin') if f"{r['ref']['name']}|Paladin|XPHB|{r['level']}" in owned]
    acquisition, = [r['ref'] for r in rows if r['ref']['name'] == 'Paladin Subclass' and r['level'] == 3]
    sub = dict(subjectRef=sref, baseRef=bref, acquisitionRef=acquisition, acquiredAt=3,
               active=lv >= 3, activeSubclassLevel=lv if lv >= 3 else None, features=active)
    return sub, [r['ref'] for r in rows if r['level'] <= lv], subject, base, table


def qualify(pick, inp, projection, idx):
    """Join the original exact cold card and projection; derive only transaction lanes."""
    identity, lv, win, stock, family, alt = parse(pick)
    require(identity in OATHS and all(inp[k] == projection[k] == v for k, v in dict(
        identity=identity, level=lv, window=win, stock=stock, variant='same', paid=False).items()), 'wrong oath inputs')
    input_hash = source_access.stamp(inp)
    require(projection['edition'] == source_access.EDITION and projection['input_sha256'] == input_hash and
            all(inp[k] == projection[k] for k in ('input_edition', 'cohort', 'producer_sha256', 'source_spell_count')),
            'different cold input or projection producer')
    require(family < len(inp['profiles']) and family < len(projection['profiles']), 'missing cold family')
    raw, projected = inp['profiles'][family], projection['profiles'][family]
    require(alt < len(raw['alternatives']) and alt < len(projected['alternatives']), 'missing cold alternative')
    p, a = raw['alternatives'][alt], projected['alternatives'][alt]
    require((a['family'], a['alternative'], a['profile_sha256'], projected['weight']) ==
            (family, alt, source_access.stamp(p), raw['weight']) and a['planner'] is not None, 'unbound oath alternative')
    sub, features, subject, base, table = ancestry(identity, a, p, lv)
    casting, = [f for f in features if f['name'] == 'Spellcasting']
    require((base['casterProgression'], base['spellcastingAbility'], base['preparedSpellsChange']) ==
            ('artificer', 'cha', 'restLong') and p['prime'] == p['stat'][5] and p['dc'] == 8+p['pb']+p['stat'][5],
            'wrong printed Paladin casting ability or progression')
    [(i, group)] = [(i, g) for i, g in enumerate(base['classTableGroups']) if g.get('title') == 'Spell Slots per Spell Level']
    slots, limit = group['rowsSpellProgression'][lv-1], base['preparedSpellsProgression'][lv-1]
    require(list(p['slots']) == slots and a['occupancy']['rulePreparationLimit'] == limit and p['prepCapacity'] <= limit,
            'wrong printed slot stock or preparation limit')
    slots_ref = coordinate(PATH, f'/class/1/classTableGroups/{i}/rowsSpellProgression/{lv-1}', 'Spell slots')
    limit_ref = coordinate(PATH, f'/class/1/preparedSpellsProgression/{lv-1}', 'Prepared Spells')
    sub['casting'] = dict(featureRef=casting, ability='cha', progression='half (round up)', slotsRef=slots_ref,
                          preparationLimitRef=limit_ref, cantripChoiceLimit=0, cantripLimitRef=None)
    extra = [*features, sub['acquisitionRef'], slots_ref, limit_ref, *(f['ref'] for f in sub['features'])]
    selected = set(a['selectedBuild']['selected'])
    require(selected == set(p['releasable']) and selected <= set(p['known']) and len(selected) <= p['prepCapacity'],
            'mismatched represented preparation')
    top = max(i for i, n in enumerate(slots, 1) if n)
    grants, bases, rules, witnesses, gaps, always, ordinary = [], {}, {}, {}, [], set(), set()
    source_plan = a['planner']
    projected_grants = {(a['grantBasis'][g['id']], g['resource']): g for g in source_plan['grants']}
    require(len(projected_grants) == len(source_plan['grants']), 'ambiguous oath projection')

    def native(n):
        pr, sp = a['prints'].get(n), idx.get(n)
        return sp if pr and sp and sp['ref']['sha256'] == SPELL_PIN and same(pr['sourceRef'], sp['ref']) and (
            pr['source'], pr['rank']) == ('XPHB', sp['level']) and 0 < sp['level'] <= top else None

    def gap(n, ref, reason, evidence=None):
        gaps.append(dict(resource=n, sourceRef=ref, reason=reason, grant=None, evidence=evidence))

    def add(n, basis, ref, acquisition, witness):
        gid = packed([basis, 'prepared', n])
        grants.append(dict(id=gid, resource=n, route='prepared', acquisition=acquisition, sourceRef=ref))
        bases[gid] = basis
        families = ['slot']
        if idx[n].get('meta', {}).get('ritual'):
            ritual = coordinate(BOOK, RITUAL, 'Rituals')
            require(all(t in read(ritual)['entry'] for t in ('10 minutes longer', "doesn't expend a spell slot", 'must have it prepared')),
                    'unreviewed general ritual rule')
            extra.append(ritual)
            witness = dict(witness, ritualRef=ritual)
            families.append('ritual')
        rules[gid] = dict(ruleRef=casting if basis == 'class-list' else ref, printRef=idx[n]['ref'], basis=basis,
                          families=families, **({'ordinaryOnly': True} if basis == 'class-list' and n in always else {}))
        witnesses[gid] = witness

    inactive_payment = {uid.split('|', 1)[0] for row in base.get('additionalSpells', ())
                        for key, uids in row.get('prepared', {}).items() if int(key) <= lv for uid in uids}
    if sub['active']:
        [feature] = [f for f in sub['features'] if f['ref']['pointer'] == f'/subclassFeature/{table}']
        ref = feature['ref']
        text, printed = read(ref)['entries']
        require(feature['level'] == 3 and printed['caption'] == ref['name'] == OATHS[identity][0]+' Spells' and
                'always have the listed spells prepared' in text and printed['colLabels'] == ['Paladin Level', 'Spells'],
                'not the oath preparation rule')
        [additional] = subject['additionalSpells']
        typed = additional['prepared']
        require([k for k, _ in printed['rows']] == list(typed) == ['3', '5', '9', '13', '17'], 'wrong oath table unlocks')
        for j, (key, cell) in enumerate(printed['rows']):
            tags = [re.fullmatch(SPELL_TAG, tag) for tag in cell.split(', ')]
            require(all(tags), 'not an exact XPHB spell tag')
            names = [tag[1] for tag in tags]
            uids = [f'{n.casefold()}|xphb' for n in names]
            require(len(set(uids)) == len(uids) == 2 and set(uids) == set(typed[key]), 'typed oath grants disagree with text')
            if int(key) > lv:
                continue
            for n, uid in zip(names, uids):
                uid_ref = coordinate(PATH, f"{sub['subjectRef']['pointer']}/additionalSpells/0/prepared/{key}/{typed[key].index(uid)}", 'Typed oath spell UID')
                text_ref = coordinate(PATH, f"{ref['pointer']}/entries/1/rows/{j}/1", 'Oath spell table row')
                extra.extend([uid_ref, text_ref])
                witness = dict(unlockedAt=int(key), uid=uid, uidRef=uid_ref, textRef=text_ref, subjectRef=sub['subjectRef'],
                               acquisitionRef=sub['acquisitionRef'], parentRef=feature['parentRef'], castingRef=casting)
                g = projected_grants.get(('always', n))
                if not (g and same(g['sourceRef'], sub['subjectRef']) and (g['route'], g['acquisition']) == ('prepared', 'acquired') and
                        n in p['known'] and n in source_plan['alwaysPrepared'] and native(n)):
                    inactive_payment.add(n.casefold())
                    gap(n, ref, 'oath position lacks joined cold acquisition or exact eligible XPHB print', witness)
                    continue
                always.add(n)
                add(n, 'subclass-always', ref, 'acquired', witness)

    for n, ref in sorted(a['inventory'].items()):
        if n.casefold() in inactive_payment or n in always and n not in selected:
            continue
        sp = native(n)
        g = projected_grants.get(('class-list', n))
        if (not sp or not g or not same(g['sourceRef'], ref) or (g['route'], g['acquisition']) != ('prepared', 'class-list') or
                not party.membership_rule(a, n, sp, casting, None)):
            if g:
                gap(n, ref, 'ordinary list candidate lacks reviewed native XPHB binding')
            continue
        if n in selected:
            ordinary.add(n)
        add(n, 'class-list', ref, 'class-list', a['membershipEvidence'][n])
    for n in sorted(selected - ordinary):
        gap(n, casting, 'ordinary position lacks exact native list/printing; not an available vacancy')
    for n in sorted(set(p['known']) - always - ordinary):
        gap(n, a['subjectRef'], 'represented known position has no qualified payment in this child')
    for (basis, n), g in projected_grants.items():
        if basis not in ('always', 'class-list') or (basis == 'always' and n not in always):
            gap(n, g['sourceRef'], 'unbound projected route: '+basis)

    profile = dict(cls='Paladin', level=lv, known=sorted(ordinary), releasable=sorted(ordinary),
                   prepCapacity=len(ordinary), paidOverlap=sorted(ordinary & always), fullLongPreparation=True,
                   longBook=[], shortBook=[], arcanum=[], formulaBook=None)
    access = dict(a, planner=dict(profile=profile, alwaysPrepared=sorted(always), grants=grants), grantBasis=bases)
    pointer = f'/profiles/{family}/alternatives/{alt}'
    return dict(identity=identity, level=lv, window=win, stock=stock, family=family, alternative=alt, variant='same',
                paid=False, cohort=inp['cohort'], familyWeight=raw['weight'], producerSha256=inp['producer_sha256'],
                inputSha256=input_hash, sourceId=f'{inp["input_edition"]}:{input_hash}#{pointer}', pointer=pointer,
                accessPointer=pointer, accessSha256=source_access.stamp(a), projectionSha256=source_access.stamp(projection),
                profile=p, access=a, subclass=sub, transactionAccess=access, subclassGrantEvidence=witnesses,
                classFeatures=features, rules=rules, direct=[], bindingGaps=gaps), [*projection['sources'], *extra]


def parse(pick):
    identity, *parts = pick.split(':')
    require(identity in OATHS or identity in BASE, 'unreviewed oath or companion: '+identity)
    require(len(parts) == 5 and all(re.fullmatch(r'0|[1-9][0-9]*', n) for n in parts), 'need exact pick indices')
    lv, win, stock, family, alt = map(int, parts)
    require(1 <= lv <= 20 and win == stock == 0, 'need original pre-briefing cold card (window and stock 0)')
    return identity, lv, win, stock, family, alt


def _build(work, picks):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT) and len(picks) == len(set(picks)), 'need external work and distinct picks')
    subjects = {p: parse(p)[0] for p in picks}
    oaths = [p for p, name in subjects.items() if name in OATHS]
    require(oaths, 'need at least one exact XPHB oath pick')
    # Companions and the control row come from the parent, never an oath proxy.
    bases = list(dict.fromkeys([*(p for p in picks if p not in oaths), 'Rogue:5:0:0:0:0']))
    parent = party.build(work, bases)
    verify(parent)
    packet = json.loads((parent/'packet.json').read_bytes())
    idx = {s['ref']['name']: s for s in packet['index']['spells']}
    require(len(idx) == len(packet['index']['spells']) and all(s['ref']['sha256'] == SPELL_PIN for s in idx.values()),
            'unreviewed native spell index')
    sources = {(r['sourceId'], r['path'], r['pointer']): r for r in packet['sources']}
    cold = {}
    for pick in oaths:
        identity, lv, *_ = parse(pick)
        if (identity, lv) not in cold:
            cold[identity, lv] = (inputs.produce(identity, lv), source_access.build(identity, lv))
        inp, projection = cold[identity, lv]
        require(encode(inp['world']) == encode(packet['world']), 'oath and parent use different source worlds')
        sel, refs = qualify(pick, inp, projection, idx)
        packet['selections'][pick] = sel
        for ref in refs:
            require(ref.get('visibility', 'public') == 'public', 'nonpublic oath evidence')
            read(ref)
            r = dict(ref, visibility='public')
            k = r['sourceId'], r['path'], r['pointer']
            require(k not in sources or sources[k] == r, 'inconsistent source alias')
            sources[k] = r
    packet['sources'] = list(sources.values())
    packet['oathReplay'] = dict(edition='paladin-oath-replay-v1', parent=parent.name, rankEligible=False,
        picks=oaths, evidence=spell_day_rules.evidence(), producerSha256=sha(Path(__file__).read_bytes()),
        classSha256=PIN, spellSha256=SPELL_PIN)
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        stage = Path(tmp)/'oaths'
        shutil.copytree(parent, stage)
        adv = stage/'adventure'
        io = adv/'native_payments.mjs'
        require(io.read_bytes() == (HERE/io.name).read_bytes(), 'unexpected parent payments seam')
        io.write_bytes(party._subclass_payments(io.read_bytes(), packet['selections']))
        party._registry_runtime(adv)
        shutil.copyfile(HERE/'oath_replay.mjs', adv/'oath_replay.mjs')
        (stage/'packet.json').write_bytes(packed(packet).encode())
        (stage/'manifest.json').unlink()
        manifest = encode(tree(stage))
        out = work/sha(manifest)
        write(stage/'manifest.json', manifest)
        if not out.exists():
            stage.rename(out)
        verify(out)
        verify(parent)
    return out


def build(work, picks=DEFAULT):
    """Build beside a verified parent in a separate cold producer process."""
    picks = tuple(picks)
    require(picks and len(picks) == len(set(picks)) and any(parse(p)[0] in OATHS for p in picks),
            'need distinct picks and at least one exact oath')
    return Path(subprocess.check_output([sys.executable, '-B', '-m', __spec__.name, '--work', str(Path(work).resolve()),
        *[part for p in picks for part in ('--pick', p)]], cwd=ROOT, text=True,
        env={**os.environ, 'DND5R_SOURCE_ONLY_ROSTER': '1'}).strip())


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--work', required=True)
    cli.add_argument('--pick', action='append')
    cli.add_argument('--replay', action='store_true', help='run the bounded level-5 day and print JSON')
    args = cli.parse_args()
    out = _build(args.work, args.pick or DEFAULT)
    if args.replay:
        subprocess.run(['node', '--v8-pool-size=1', str(out/'adventure/oath_replay.mjs')], check=True)
    else:
        print(out)


if __name__ == '__main__':
    main()
