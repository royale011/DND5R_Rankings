"""Source-owned Mastery/Signature choices for an authenticated initial growth branch.

Default Cards are not rewritten. Prospective Mastery options are source/list
eligibility only; the runtime requires current acquired book grants and reading
custody after a genuine Long Rest. Spell effects are separate.
"""
from pathlib import Path
from . import party_edition as party
from .wizard_growth import FEATURE_HASHES, ALWAYS_HASH, high_grant_id
from .source_access import stamp
from .live_pilot import sha
from .card_evidence import AccessSources

EDITION = 'wizard-high-features-v1'


def qualify(sel, spells, world):
    access = sel['access']
    high = access.get('wizardHigh')
    if high is None:
        return []
    party.require(sel['identity'] == 'Wizard' and not sel.get('subclass') and 18 <= sel['level'] <= 20,
                  'high Wizard choices require the actual base Wizard branch')
    features = {f['name']: f for f in sel['classFeatures']}
    rules = {}
    for key, name in [('spellcasting', 'Spellcasting'), ('mastery', 'Spell Mastery'), ('signature', 'Signature Spells')]:
        if key == 'signature' and sel['level'] < 20:
            continue
        ref = features[name]
        row = party.read_ref(ref)
        party.require(row['source'] == row['classSource'] == 'XPHB' and row['className'] == 'Wizard' and
                      stamp(row) == FEATURE_HASHES[name], 'changed high Wizard source')
        rules[key] = dict(ref=ref, objectSha256=stamp(row))
    reader = AccessSources()
    count_ref = reader.always_prepared_rule()
    party.require(stamp(party.read_ref(count_ref)) == ALWAYS_HASH, 'changed always-prepared counting source')
    rules['alwaysPrepared'] = dict(ref=count_ref, objectSha256=ALWAYS_HASH)
    idx = {s['ref']['name']: s for s in spells}
    existing = {g['id'] for g in access['planner']['grants']}
    grants, options = [], []
    for name, pr in access['prints'].items():
        if pr['rank'] not in (1, 2) or name not in access['membershipEvidence']:
            continue
        raw = party.read_ref(pr['sourceRef'])
        definition = world['spells'].get(name)
        if (raw.get('time') != [dict(number=1, unit='action')] or raw.get('isReprinted') or raw.get('reprintedAs')
                or not definition or definition['source'] != pr['source'] or definition.get('permissionBooks')):
            continue
        uid = name + '|' + pr['source']
        native = idx.get(name)
        bound = bool(native and party.same(native['ref'], pr['sourceRef']) and native['level'] == pr['rank'])
        ids = []
        for route, basis, families in [('prepared', 'wizard-mastery-always', ['slot', 'ritual']), ('direct', 'spell-mastery', ['mastery'])]:
            gid = high_grant_id('mastery', route, uid)
            ids.append(gid)
            if gid not in existing:
                grants.append(dict(id=gid, resource=name, route=route, acquisition='eligible', sourceRef=rules['mastery']['ref']))
            sel['rules'][gid] = dict(basis=basis, families=families if bound else [], ruleRef=rules['mastery']['ref'],
                                     printRef=native['ref'] if bound else pr['sourceRef'])
            if not bound:
                sel['bindingGaps'].append(dict(grant=gid,sourceRef=rules['mastery']['ref'],resource=name,
                    reason='legal source Mastery option; native payment for this printing remains unbound'))
        options.append(dict(uid=uid, resource=name, level=pr['rank'], grantIds=ids, printRef=pr['sourceRef'],
                            membershipEvidence=access['membershipEvidence'][name], castingBound=bound))
    options_by_uid = {o['uid']: o for o in options}
    party.require(all(c['uid'] in options_by_uid for c in high['choices']['mastery']), 'selected Mastery lost source eligibility')
    selected_signature = []
    for choice in high['choices']['signature']:
        uid, name = choice['uid'], choice['resource']
        party.require(name not in high['nativeFreeOther'], 'overlapping independent free-use pools need another native payment binding')
        selected_signature.append({**choice, 'grantIds': [high_grant_id('signature', r, uid) for r in ('prepared', 'direct')]})
    sel['wizardHigh'] = dict(edition=EDITION, sourceId=sel['sourceId'], level=sel['level'],
        producerSha256=sha(Path(__file__).read_bytes()), rules=rules, grants=grants, options=options,
        initialMastery=[c['uid'] for c in high['choices']['mastery']], signature=selected_signature,
        independentAlways=high['independentAlways'], nativeFreeOther=high['nativeFreeOther'],
        scope='Authenticated initial base Wizard growth only. Mastery eligibility is not book acquisition. Same-spell independent free-use pools, reaction/target/effect dispatch and unsupported spell prints remain explicit gaps.')
    return [r['ref'] for r in rules.values()]
