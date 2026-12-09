"""Build a party casting edition in a fresh process, outside the repository.

python -m strength.adventure.party_edition --work /tmp/party --pick Wizard:17:0:0:0:0 --pick Cleric:17:0:0:0:0
"""
from __future__ import annotations

import argparse
from functools import lru_cache
import json
import os
from pathlib import Path
import shutil
import tempfile

from . import inputs, source_access
from .live_pilot import ROOT, HERE, OLD, materialize, encode, sha, tree, write, refresh_runtime_manifests
from .native_edition import isolate, source_rows

EDITION = 'adventure-party-transactions-v1'
REVIEWED = {'Cleric', 'Wizard', 'Warlock', 'Rogue'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


@lru_cache(None)
def document(path):
    file = (ROOT / path).resolve()
    require(file.is_relative_to((ROOT/'5etools-src/data').resolve()), 'not a reviewed public data path')
    data = file.read_bytes()
    return sha(data), json.loads(data)


def read_ref(ref):
    h, value = document(ref['path'])
    require(h == ref['sha256'], 'source changed: ' + ref['path'])
    require(ref['pointer'].startswith('/'), 'expected a JSON pointer')
    for token in ref['pointer'][1:].split('/'):
        key = token.replace('~1', '/').replace('~0', '~')
        value = value[int(key)] if isinstance(value, list) else value[key]
    return value


def same(a, b):
    # Only used for references supplied by the two authority-side producers.
    return bool(a and b and all(a[k] == b[k] for k in ('path', 'pointer', 'sha256')))


def join(pick, inp, projection):
    name, *indices = pick.split(':')
    lv, win, stock, family, alt = map(int, indices)
    require(name in REVIEWED and min(indices, key=int) is not None and min(map(int, indices)) >= 0,
            'unreviewed identity or negative selection')
    for k, v in dict(identity=name, level=lv, window=win, stock=stock).items():
        require(inp[k] == projection[k] == v, 'wrong selected ' + k)
    for k in ('variant', 'paid', 'input_edition', 'cohort', 'producer_sha256', 'source_spell_count'):
        require(inp[k] == projection[k], 'different source inputs: ' + k)
    h = source_access.stamp(inp)
    require(projection['edition'] == source_access.EDITION and projection['input_sha256'] == h,
            'projection is not of this complete source input')
    row, other = inp['profiles'][family], projection['profiles'][family]
    p, a = row['alternatives'][alt], other['alternatives'][alt]
    require(a['family'] == family and a['alternative'] == alt and row['weight'] == other['weight'] and
            a['profile_sha256'] == source_access.stamp(p), 'different source alternative')
    require(a['planner'] is not None and name == p['cls'] and lv == p['level'] and
            not (p.get('short') or p.get('publication') or p.get('named')), 'unreviewed class, publication or build')
    ptr = f'/profiles/{family}/alternatives/{alt}'
    return dict(identity=name, level=lv, window=win, stock=stock, family=family, alternative=alt,
                variant=inp['variant'], paid=inp['paid'], cohort=inp['cohort'], familyWeight=row['weight'],
                producerSha256=inp['producer_sha256'], inputSha256=h, pointer=ptr,
                sourceId=f'{inp["input_edition"]}:{h}#{ptr}', profile=p, access=a,
                projectionSha256=source_access.stamp(projection), accessPointer=ptr)


def qualify(sel, spells, features):
    a, cls, lv = sel['access'], sel['identity'], sel['level']
    profile, plan = sel['profile'], a['planner']
    base = read_ref(a['classRef'])
    require(same(a['classRef'], a['subjectRef']) and (base['name'], base['source']) == (cls, 'XPHB'),
            'not the reviewed base class')
    uids = {v if isinstance(v, str) else v.get('classFeature') for v in base['classFeatures']}
    def active(r):
        if r['className'] != cls or not 1 <= r['level'] <= lv:
            return False
        uid = '|'.join([r['ref']['name'], cls, 'XPHB', str(r['level'])])
        return uid in uids or uid+'|XPHB' in uids
    owned = [r for r in features if active(r)]
    def feature(n, level):
        hits = [r['ref'] for r in owned if r['ref']['name'] == n and r['level'] == level]
        return hits[0] if len(hits) == 1 else None
    spellcasting = feature('Pact Magic' if cls == 'Warlock' else 'Spellcasting', 1)
    idx = {r['ref']['name']:r for r in spells}
    require(len(idx) == len(spells), 'ambiguous native XPHB print')
    rules, direct, missing = {}, [], []
    selected = set(a['selectedBuild']['selected'])
    base_profile = plan['profile']
    for g in plan['grants']:
        gid, n, ref = g['id'], g['resource'], g['sourceRef']
        basis, pr = a['grantBasis'][gid], a['prints'][n]
        native = idx.get(n)
        read_ref(ref)
        if not native or not same(pr['sourceRef'], native['ref']) or pr['rank'] != native['level']:
            missing.append(dict(grant=gid, sourceRef=ref, resource=n, reason='no reviewed native binding for selected spell printing'))
            continue
        membership = a['membershipEvidence'].get(n, {})
        member = (same(membership.get('classRef'), a['classRef']) and same(membership.get('spellRef'), native['ref']) and
                  same(membership.get('membershipRef'), a['inventory'].get(n)) and
                  ((membership['rule'] in ('exact','selected-source-extension') and membership['owner'] == cls and membership['ownerSource'] == 'XPHB') or
                   (membership['rule'] == 'classSpells' and membership['membershipRef']['pointer'].startswith(a['classRef']['pointer']+'/classSpells/'))))
        payment = None
        families = ['slot', 'ritual']
        if basis == 'class-list' and member and same(ref, membership['membershipRef']) and g['acquisition'] == 'class-list':
            payment = spellcasting
        elif basis == 'paid-selection' and member and n in selected and n in base_profile['known'] and same(ref, a['classRef']):
            payment = spellcasting
        elif cls == 'Wizard' and basis == 'spellbook' and n in a['representedSpellbook'] and same(ref, spellcasting):
            payment = spellcasting
        elif cls == 'Wizard' and basis == 'wizard-ritual' and n in a['representedSpellbook'] and same(ref, feature('Ritual Adept', 1)):
            payment, families = feature('Ritual Adept', 1), ['ritual']
        elif basis == 'evocation-adept-always' and n in plan['alwaysPrepared']:
            e = a['featureEvidence'][gid]
            feat = read_ref(e['featRef'])
            # project() checked the actual unlocked prepared UID and Card.base_access mode.
            times=e.get('featAtAlternatives',[e['featAt']])
            if (feat['name'], feat['source']) == ('Evocation Adept', 'AU') and same(ref, e['featRef']) and same(e['classRef'], a['classRef']) and same(e['spellRef'], native['ref']) and times and all(type(t) is int and 4<=t<=lv for t in times) and spellcasting:
                payment = dict(ref, name=feat['name'])
        elif basis == 'always' and n in plan['alwaysPrepared']:
            if cls == 'Wizard' and n in a['representedSpellbook']:
                payment = next((f for f in (feature('Spell Mastery', 18), feature('Signature Spells', 20)) if same(ref, f)), None)
            elif cls == 'Warlock' and n == 'Contact Other Plane' and (same(ref, a['classRef']) or same(ref,feature('Contact Patron',9))):
                payment = feature('Contact Patron', 9)
        elif cls == 'Wizard' and basis == 'spell-mastery' and same(ref, feature('Spell Mastery', 18)) and n in plan['alwaysPrepared'] and n in a['representedSpellbook'] and native['level'] in (1, 2) and native['time'] == [dict(number=1, unit='action')]:
            payment, families = feature('Spell Mastery', 18), ['mastery']
        elif cls == 'Warlock' and basis == 'fixed-arcanum' and same(ref, a['classRef']) and n in base_profile['arcanum'] and 6 <= native['level'] <= 9 and lv >= 2*native['level']-1:
            payment, families = feature('Mystic Arcanum', 11), ['arcanum']
        if payment:
            rules[gid] = dict(basis=basis, families=families, ruleRef=payment, printRef=native['ref'])
        else:
            missing.append(dict(grant=gid, resource=n, sourceRef=ref, reason='no transaction binding: '+basis))

    def add(n, route, ref):
        gid = json.dumps(['party-feature', route, n], separators=(',', ':'))
        direct.append(dict(id=gid, resource=n, route='direct', acquisition='acquired', sourceRef=ref))
        rules[gid] = dict(basis=route, families=[route], ruleRef=ref, printRef=idx[n]['ref'])
    di, grand = feature('Divine Intervention', 10), feature('Greater Divine Intervention', 20)
    wish = idx['Wish']
    wish_ok = wish['level'] == 9 and wish['time'] == [dict(number=1, unit='action')] and wish['components'] == {'v':True}
    wish_routes = {route for g in plan['grants'] if g['resource'] == 'Wish' for route in rules.get(g['id'], {}).get('families', [])}
    for g in plan['grants']:
        rule = rules.get(g['id'])
        if cls == 'Cleric' and di and rule and rule['basis'] == 'class-list' and idx[g['resource']]['level'] <= 5:
            add(g['resource'], 'intervention', di)
    for n, r in idx.items():
        if r['level'] > 8 or not wish_ok:
            continue
        if di and grand:
            add(n, 'grand', grand)
        if 'slot' in wish_routes:
            add(n, 'wish', wish['ref'])
        if 'arcanum' in wish_routes:
            add(n, 'wishArcanum', wish['ref'])
    sel.update(classFeatures=[r['ref'] for r in owned], rules=rules, direct=direct, bindingGaps=missing)


def build(work, picks, *, variant='same', paid=False):
    work = Path(work).resolve()
    require(not work.is_relative_to(ROOT) and picks and len(set(picks)) == len(picks), 'need external work and distinct explicit picks')
    os.environ['DND5R_SOURCE_ONLY_ROSTER'] = '1'
    from strength.function.cold_context import Cold
    work.mkdir(parents=True, exist_ok=True)
    document.cache_clear()
    selections, sources, cache, world = {}, {}, {}, None
    spells = list(source_rows('5etools-src/data/spells/spells-xphb.json', 'spell', lambda r: True))
    features = []
    for cls in sorted(REVIEWED):
        features.extend(source_rows(f'5etools-src/data/class/class-{cls.lower()}.json', 'classFeature',
                                    lambda r: r.get('className') == cls and r.get('classSource') == 'XPHB'))
    for pick in picks:
        cls, level, win, stock, _, _ = pick.split(':')
        require(cls in REVIEWED, 'subclasses, publications, named multiclasses and other chassis are not reviewed: '+cls)
        key = cls, int(level), int(win), int(stock)
        if key not in cache:
            opts = dict(window=key[2], stock=key[3], variant=variant, paid=paid)
            cache[key] = (inputs.produce(cls, key[1], **opts), source_access.build(cls, key[1], **opts))
        inp, access = cache[key]
        sel = join(pick, inp, access)
        qualify(sel, spells, features)
        require(world is None or world == inp['world'], 'party selections require the same source world')
        world = inp['world']
        selections[pick] = sel
        # Only export the public manifest. Membership witnesses can be pointers
        # into generated lists; a sourceId is never parsed as a rule.
        for ref in access['sources']:
            require(ref.get('visibility', 'public') == 'public', 'nonpublic source')
            read_ref(ref)
            ref = dict(ref, visibility='public')
            k = ref['sourceId'], ref['path'], ref['pointer']
            require(k not in sources or sources[k] == ref, 'inconsistent source alias')
            sources[k] = ref
    with tempfile.TemporaryDirectory(dir=work) as tmp:
        original, dest = Path(tmp)/'legacy', Path(tmp)/'party'
        with Cold(Path(tmp)/'cold') as cold:
            materialize(cold, original)
        legacy = tree(original)
        shutil.copytree(original, dest)
        [kernel] = [p for p in dest.rglob('*.mjs') if OLD in p.read_bytes()]
        kernel.write_bytes(isolate(kernel.read_bytes()))
        adv = dest/'adventure'
        adv.mkdir()
        for n in ('party_source', 'native_source', 'native_payments', 'live_actor', 'casting', 'rest', 'capabilities', 'preparation', 'information'):
            shutil.copyfile(HERE/(n+'.mjs'), adv/(n+'.mjs'))
        write(adv/'native.mjs', ('export {Actor,Dice,prepareProfiles} from '+json.dumps(os.path.relpath(kernel, adv).replace(os.sep, '/'))+';\n').encode())
        path = kernel.relative_to(dest).as_posix()
        write(dest/'packet.json', encode(dict(edition=EDITION, world=world, selections=selections, sources=list(sources.values()),
            index=dict(spells=spells, features=features), producerSha256=sha(Path(__file__).read_bytes()),
            nativePath=path, originalNative=legacy[path], legacyTree=sha(encode(legacy)))))
        refresh_runtime_manifests(dest)
        manifest = encode(tree(dest))
        out = work/sha(manifest)
        write(dest/'manifest.json', manifest)
        require(tree(original) == legacy, 'changed legacy runtime')
        if out.exists():
            require(tree(out) == tree(dest), 'damaged party edition')
        else:
            dest.rename(out)
        return out


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--work', required=True, type=Path)
    p.add_argument('--pick', required=True, action='append')
    p.add_argument('--variant', default='same', choices=['same', 'related', 'selective'])
    p.add_argument('--paid', action='store_true')
    args = p.parse_args()
    print(build(args.work, args.pick, variant=args.variant, paid=args.paid))
