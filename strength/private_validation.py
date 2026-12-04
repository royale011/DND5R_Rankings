"""Check projection, independent-day mixing and joint edition replacement using private measurements."""
from __future__ import annotations

from collections import defaultdict
from contextlib import closing
from math import isclose

from .changes import Scenario
from .private_scenarios import numeric
from .storage import read_only


def verify(folder):
    def project(**settings):
        return {(r['key'], r['tier']): r for r in numeric(folder, Scenario.from_dict(settings),original=True)}

    basic = project()
    families = defaultdict(list)
    with closing(read_only(folder / 'private.sqlite3')) as db:
        for key, cls in db.execute('SELECT key,class_name FROM subject ORDER BY key'):
            families[cls].append(key)
        rows = list(db.execute('SELECT s.*,p.display_score AS parent_score FROM stage s JOIN subject i '
                               'ON i.key=s.subject JOIN parent_stage p ON p.class_name=i.class_name AND p.tier=s.tier'))
    if not rows or len(rows) != len(basic):
        raise ValueError('Incomplete private stage roster')
    disabled = project(resources=[{'op': 'ban', 'id': 'private:' + k} for keys in families.values() for k in keys])
    for row in rows:
        coord = row['subject'], row['tier']
        for result, prefix, score in ((basic[coord], '', row['score']),
                                      (disabled[coord], 'base_', row['parent_score'])):
            expected = (row[prefix + 'mixed_pp'], row[prefix + 'bard_pp'])
            if result['score'] != score or not all(isclose(x, y, abs_tol=1e-8)
                                                  for x, y in zip(result['teams'], expected, strict=True)):
                raise ValueError(('Private stage does not reproduce its matched source', coord, prefix))

    first, second = next(v[:2] for v in families.values() if len(v) >= 2)
    swap = {'op': 'modify', 'id': 'private:' + first, 'parameters': {'replace_with_version': 'private:' + second}}
    ban = {'op': 'ban', 'id': 'private:' + second}
    single = project(resources=[swap])
    joint = project(resources=[swap, ban])
    reversed_joint = project(resources=[ban, swap])
    for t in range(1, 5):
        for x, y in ((single[first, t], basic[second, t]), (joint[first, t], disabled[first, t]),
                     (joint[first, t], reversed_joint[first, t])):
            if x['score'] != y['score'] or x['teams'] != y['teams']:
                raise ValueError(('Joint replacement lost a ban, a cap, or a party score', t))

    mix = project(scenes=[{'op': 'mix', 'id': 'adventure-days', 'parameters': {'shares': {'T4': [2, 1, 1, 1, 1]}}}])
    changed = [k for k in basic if not isclose(mix[k]['net_pp'], basic[k]['net_pp'], abs_tol=1e-10)]
    if not changed or any(t != 4 for _, t in changed):
        raise ValueError('Changing the T4 encounter population must affect measured T4 tasks only')
    current_stages=0
    if (folder/'private-current.json').is_file():
        from .private_edition import selected
        from .storage import checksum
        import json
        edition=json.loads((folder/'private-current.json').read_text('utf8'))
        active,limits,_=selected(folder)
        if checksum(active)!=edition['basis_sha256'] or checksum(limits)!=edition['limits_sha256']:
            raise ValueError('Private active edition fingerprint mismatch')
        if edition.get('choices'):
            from .storage import ROOT
            from .formal_private import private_path
            if checksum(private_path(folder/edition['choices']))!=edition['choices_sha256']:
                raise ValueError('Private prepared menus do not belong to the active source')
            if checksum(private_path(ROOT/'homebrews'/edition['choice_plan']))!=edition['choice_plan_sha256']:
                raise ValueError('Private source gate map differs from the active edition')
            with closing(read_only(folder/'editorial.sqlite3')) as registry:
                for subject,expected in edition.get('source_revisions',{}).items():
                    origin=registry.execute('SELECT path FROM rule_source WHERE subject=?',(subject,)).fetchone()
                    if origin is None or checksum(private_path(ROOT/'homebrews'/origin['path']))!=expected:
                        raise ValueError(('The active private measurement is superseded by a new manuscript',subject))
        case=Scenario.from_dict({'resources':[{'op':'ban','id':'private:'+k} for keys in families.values() for k in keys]})
        with closing(read_only(limits)) as db:
            parent={(r['class_name'],r['tier']):r['display_score'] for r in db.execute('SELECT * FROM parent_stage')}
        for r in numeric(folder,case):
            if parent[r['class_name'],r['tier']]!=r['score']:raise ValueError(('Current private parent score mismatch',r['key'],r['tier']))
            current_stages+=1
    return {'complete': True, 'subjects': sum(map(len, families.values())), 'reproduced_stages': len(rows),
            'reproduced_parent_stages': len(disabled), 'joint_version_stages': 4,
            'changed_t4_subjects_with_new_day_mix': len(changed),'verified_current_parent_stages':current_stages,'new_dice': 0}
