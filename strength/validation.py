"""Check scored cells, publication scope, reproducible projections and versioned source coverage."""
from __future__ import annotations

import json
import math
from collections import Counter,defaultdict
from contextlib import closing
from pathlib import Path

from . import baseline
from .contracts import ENVIRONMENTS,TEAMS
from .policy import Policy
from .scoring import Scores
from .storage import checksum,read_only


def compare_direct(matrix,policy):
    calculated=matrix.evaluate(policy);weights=matrix._policy_weights(policy)
    raw=defaultdict(list)
    for sid,t,e,j,l,values in matrix.rows:
        raw[sid,t,e,j].append(math.fsum(a*b for a,b in zip(values,weights[t,l],strict=True)))
    high=0.
    for (sid,t,e,j),parts in raw.items():
        result=calculated[matrix.subjects[sid].key,t]
        label=('standard','setting')[e]
        endpoint=result.primary if result.primary.environment==label else result.alternate
        high=max(high,abs(endpoint.party_pp[j]-math.fsum(parts)))
    if high>1e-8:raise ValueError(('cached projection differs from the level/tier matrix',high))
    return {'team_endpoints':len(raw),'largest_pp_difference':high}


def compare_current_observations(matrix,scope):
    """Check every compiled coordinate once on publication, including terms that cancel at default weights."""
    from . import basis
    levels=0;coordinates=0;maximum=0.;mismatches=[]
    with closing(read_only(matrix.path)) as db,basis.domain_readers(matrix.folder,current=True) as readers:
        rows=db.execute('SELECT * FROM level_basis ORDER BY subject,level,environment,team')
        for r in rows:
            s=matrix.subjects[r['subject']]
            if s.identity_key not in scope:continue
            lv=r['level'];env=ENVIRONMENTS[r['environment']];team=TEAMS[r['team']]
            signed={q['term_id']:q for q in basis.score_rows(readers,s.identity_key,lv,env,team,s.shelf,current=True)}
            layout=matrix.layouts[r['layout']]
            if set(signed)!={k for k,_,_ in layout}:raise ValueError(('Task definition changed',s.key,lv,env,team))
            for (key,group,weight),val in zip(layout,basis.unpack(r['values_f64le']),strict=True):
                q=signed[key];delta=abs(val-q['raw_seat_pp']);maximum=max(maximum,delta)
                if delta>1e-8 or group!=q['group'] or abs(weight-q['default_weight'])>1e-12:
                    mismatches.append((s.key,lv,env,team,key,delta))
                    if len(mismatches)>=12:raise ValueError(('Current matrix differs from signed task observations',mismatches))
            coordinates+=len(signed);levels+=1
    if mismatches:raise ValueError(('Current matrix differs from signed task observations',mismatches))
    return {'level_team_environments':levels,'signed_numeric_coordinates':coordinates,'maximum_pp_difference':maximum}


def current_damage_coverage(folder,scope,edition):
    from functools import lru_cache
    from .damage.source_revision import needed
    counts=Counter()
    required=lru_cache(None)(needed)
    with closing(read_only(folder/'damage.sqlite3')) as db:
        if not db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='current_cell'").fetchone():
            return counts
        has=db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='active_source_lane'").fetchone()
        stamps={(r['cell'],r['proof']):r['rule'] for r in db.execute('SELECT * FROM active_source_lane WHERE edition=?',(edition,))} if has else {}
        for who,shelf,lv,cell,proof in db.execute('''SELECT i.identity,i.shelf,c.level,c.id,v.proof FROM cell c
                JOIN identity i ON c.who=i.id LEFT JOIN current_cell v ON v.cell=c.id AND v.edition=?''',(edition,)):
            main=who in scope and shelf in ('same','related','selective')
            control=who.endswith(' [已付款本职]') or who in ('EldritchKnight','ValorTurret')
            if not main and not control:continue
            counts['wanted']+=1
            if proof:
                counts['signed']+=1
                rule=required(who,lv)
                if rule and stamps.get((cell,proof))!=rule:
                    counts['pending_source_revision']+=1
                else:
                    counts['ready']+=1
            if main and shelf=='same':counts['primary_wanted']+=1
    return counts


def freeze_migration(folder, version, *, root=None):
    """Preserve the independently reconstructed pre-update numbers under a separate, inactive edition."""
    from .release import publish
    from .storage import PUBLIC
    matrix=Scores(folder)
    populations=baseline.verify(folder)
    audit=matrix.audit_prior(matrix.evaluate())
    if audit['unchanged_environment_scores']!=populations['paired_environments']:
        raise ValueError('The historical matrix must reproduce every prior environment')
    proof={'kind':'historical-migration','complete':True,'coverage':populations,'reconstruction':audit}
    names=('baseline.sqlite3','score-basis.sqlite3','explanations.sqlite3','history.sqlite3',
           'public-scope.csv','public-scope-ready.json','baseline-reconstruction.json')
    return publish(folder,version,root=root or PUBLIC,names=names,verification=proof,activate=False)


def release_proof(folder:Path,*,deep=False):
    from .scope import public_keys
    manifest=folder/'release.json'
    sealed=json.loads(manifest.read_text('utf8')).get('verification',{}) if manifest.exists() else {}
    if sealed.get('kind')=='independent-named-builds':
        from .build_careers import load as build_scores
        bank,scores=build_scores(folder, archive=True)
        if (not sealed.get('complete') or sealed['matrix_sha256']!=checksum(bank.path) or
                sealed['roster_sha256']!=checksum(bank.roster_path) or len(scores)!=sealed['scores'] or
                len(bank.gates)!=2*len(scores)):
            raise ValueError('Invalid independent build projection')
        return {'complete':True,'kind':sealed['kind'],'careers':len(bank.by_key),'stages':len(scores),
                'direct_checks':compare_direct(bank,Policy()) if deep else None}
    result={'baseline':baseline.verify(folder)};pending=[]
    matrix=Scores(folder);default=matrix.evaluate()
    if sealed.get('kind')=='verified-parent-slice':
        proof=sealed
        if (not proof.get('complete') or proof['matrix_sha256']!=checksum(matrix.path) or
                proof['roster_sha256']!=checksum(folder/'baseline.sqlite3') or len(default)!=52 or len(matrix.gates)!=104):
            raise ValueError('Invalid 13-parent score projection')
        return {**result,'kind':'verified-parent-slice','complete':True,'stages':len(default),'qualified_environments':len(matrix.gates),
                'direct_checks':compare_direct(matrix,Policy()) if deep else None}
    if sealed.get('kind')=='historical-migration':
        proof=matrix.audit_prior(default)
        if proof['unchanged_environment_scores']!=result['baseline']['paired_environments']:
            raise ValueError('Historical environment coverage is incomplete')
        return {**result,'complete':True,'kind':'historical-migration','reconstruction':proof,
                'direct_checks':compare_direct(matrix,Policy()) if deep else None}
    reconstruction=folder/'baseline-reconstruction.json'
    if reconstruction.exists():result['migration']=json.loads(reconstruction.read_text('utf8'))
    else:result['migration']=matrix.audit_prior(default)
    result['kind']='class-and-subclass-strength'
    result['counted_score_tiers']=len(default)
    result['counted_score_tier_scope']='all numeric witnesses, including historical identities and alternative shelves'
    if deep:
        result['direct_checks']=[compare_direct(matrix,Policy.from_dict(p)) for p in
            ({},{'groups':{'damage':0.,'days':.6}}, {'teams':{'mixed':.7,'bard':.3},'terms':{'day.0':.05}},
             {'tiers':{'T4':{'groups':{'control':.25},'terms':{'damage.common.ranged_aoe.own':.02}}}})]
    try:scope=public_keys(folder)
    except FileNotFoundError:scope=None;pending.append('public publication roster')
    if scope is not None:
        result['included_careers']=len({r.subject.identity_key for r in default.values() if r.subject.shelf=='same' and r.subject.identity_key in scope})
        result['eligible_primary_tiers']=sum(r.subject.shelf=='same' and r.subject.identity_key in scope for r in default.values())
        if result['included_careers']!=len(scope):pending.append('every admitted identity must have numeric scores')
    from .damage.store import digest
    edition=digest(('strength-damage/v1','v2.41.4',{'resources':[],'scenes':[]}))
    if (folder/'damage.sqlite3').exists() and scope is not None:
        coverage=current_damage_coverage(folder,scope,edition)
        result['current_damage']=dict(coverage)
        expected=6*sum(s.level_limit for s in matrix.subjects.values() if s.shelf=='same' and s.identity_key in scope)
        if coverage['primary_wanted']!=expected or not coverage['wanted'] or coverage['wanted']!=coverage['ready']:
            pending.append('current damage measurements and printed-rule signatures')
    else:pending.append('verified damage scope')
    if deep:
        from .resources import verify as verify_rules
        from .function import verify as verify_function
        from .damage.verification import verify as verify_damage
        result['resources']=verify_rules(folder);result['function']=verify_function(folder);result['damage']=verify_damage(folder,deep=True)
        if result['damage'].get('complete') is not True:
            pending.append('independent verification of the complete damage edition')
    for name in ('function-current-verification.json','function-damage-gates.json','intervention-acceptance.json','score-update.json'):
        path=folder/name
        if not path.exists():pending.append(name)
        else:
            receipt=json.loads(path.read_text('utf8'))
            if receipt.get('complete') is not True:pending.append(name)
            if name=='score-update.json':
                if receipt.get('matrix_sha256')!=checksum(matrix.path):pending.append('current score matrix fingerprint')
                if receipt.get('all_compared_environments')!=2*len(default):pending.append('current score audit coverage')
                linked=(('function-current.sqlite3',receipt.get('function_sha256')),
                        ('function-damage-gates.sqlite3',receipt.get('qualification',{}).get('gate_db_sha256')),
                        ('damage-class-tiers.sqlite3',receipt.get('career_damage_tiers_sha256')),
                        ('function-class-facets.sqlite3',receipt.get('functional_stage_view_sha256')))
                for filename,claim in linked:
                    if not (folder/filename).is_file() or checksum(folder/filename)!=claim:
                        pending.append('score input fingerprint: '+filename)
            result[name]={'sha256':checksum(path),'complete':receipt.get('complete') is True}
    if deep and not pending:
        result['current_observations']=compare_current_observations(matrix,scope)
    result['pending']=pending;result['complete']=not pending
    return result
