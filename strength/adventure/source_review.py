"""Trace the actual selection before comparing public resource projections.

This is a source audit, not a new casting authority. A confirmed provenance
record never fabricates a prepared spell, a payment, or an executed effect.
"""
from __future__ import annotations

from collections import Counter
from contextlib import nullcontext
from pathlib import Path

from . import (card_evidence, inputs, mapped_access, maverick, membership_review,
               sheet_lineage, source_access, supplemental_grants)
from .access_evidence import pathref, sha
from .live_pilot import HERE, ROOT
from .source_access import stamp
from strength.resources import Catalog

EDITION = 'adventure-source-recheck-v1'
FILES = (
    'source_review.py', 'source_access.py', 'access_evidence.py', 'card_evidence.py',
    'sheet_lineage.py', 'supplemental_grants.py', 'membership_review.py',
    'mapped_access.py', 'maverick.py', 'maverick_sources.json', 'source_inheritance.py',
    'source_extensions.py', 'source_extensions.json', 'source_inventory.py', 'inputs.py',
    'book_exceptions.py','dread_lineage.py',
)


def producer_hashes():
    paths = [HERE/name for name in FILES]
    if (HERE/'membership_pins.json').is_file():
        paths.append(HERE/'membership_pins.json')
    paths.extend(ROOT/'docs/work-notes/published-coverage'/name
                 for name in ('warlord_pack.py','warlord_pack_cards.py'))
    return {p.relative_to(ROOT).as_posix():sha(p.read_bytes()) for p in paths}


class JointWitnesses(sheet_lineage.Witnesses):
    """Two observers of the same producer call. No second build or fuzzy join."""

    def __init__(self, identity, modules):
        super().__init__(identity,modules)
        self.features=supplemental_grants.PublicationWitnesses(identity,modules)

    def observe(self, frame, event, result):
        super().observe(frame,event,result)
        self.features.observe(frame,event,result)

    def publication_selection(self, profile):
        return self.features.publication_selection(profile)


class SelectionSources(membership_review.ReviewedSources):
    """Reuse checked inputs only within a single immutable build.

    A negative decision on one printed list is not a ban on other routes.
    The actual owner, spell body and source model must all match. The objects
    are retained, so an id cannot be recycled while a result is live.
    """
    def __init__(self,catalog):
        super().__init__(catalog)
        self.checked={}
        self.checks={}

    def list_member(self,rec,cls,class_source,model_entry):
        key=id(rec),cls,class_source,id(model_entry)
        if key not in self.checked:
            result=super().list_member(rec,cls,class_source,model_entry)
            self.checked[key]=(rec,model_entry,result)
        ref,detail=self.checked[key][-1]
        # project() adds the current selector and class proof to this dict.
        return ref,None if detail is None else dict(detail)

    def failure(self,gap):
        from dpr.resource_matrix.model import spell_data
        src=gap['spellRef']
        key=(src['sourceId'],tuple(map(tuple,gap['sought'])))
        if key not in self.checks:
            rec,ref=self.at(src['path'],src['pointer'])
            if ref!=src or rec['name']!=gap['resource']:
                raise ValueError('unverified class-list diagnostic')
            checks=[self.explain(rec,c,s,spell_data().get(rec['name'])) for c,s in key[1]]
            classes={v['classification'] for v in checks}
            # Retain disagreements. Reporting a candidate as unsupported must
            # never remove a real class feature or another acquisition route.
            decision=('replaced' if classes=={'replaced'} else
                      'not-on-lists' if classes=={'ineligible'} else 'unresolved')
            self.checks[key]=dict(disposition=decision,checks=checks)
        return self.checks[key]


def _audit(public,packet,profile,result,modules,observer):
    ordinary = isinstance(observer,JointWitnesses) and bool(profile.get('publication'))
    provenance = observer.audit(profile) if ordinary else None
    extra = (supplemental_grants.inspect_grants(public,packet,profile,result,modules,observer)
             if ordinary and not result.get('baseOnly') else dict(confirmed=[],unresolved=[]))
    # Positive evidence must refer to the actual selected printing and to an
    # unlocked, witnessed rule. Do not silently remove other grants by name.
    valid=[]
    for row in extra['confirmed']:
        name=row['resource']
        ref=result.get('prints',{}).get(name,{}).get('sourceRef')
        if ref is None or row['spellRef']!=ref or name not in profile['known']:
            raise ValueError('supplemental proof belongs to another spell or profile')
        for r in (row['sourceRef'],ref):
            if public.at(r['path'],r['pointer'])[1]!=r:
                raise ValueError('supplemental source mismatch')
        valid.append(row)
    lists={g['resource']:public.failure(g) for g in result['gaps']
           if g['basis']=='class-list' and 'sought' in g}
    # A rejected list entry can be an unselected option for a future rest.
    # Distinguish it from an actual word on the opening character sheet.
    named=set(profile.get('known',()))|set(profile.get('releasable',()))
    in_book=set(profile.get('shortBook',()))|set(profile.get('longBook',()))
    list_roles=Counter('opening-name' if n in named else 'represented-book-or-flex' if n in in_book
                       else 'other-list-option' for n in lists)
    result['review']=dict(lineage=provenance,confirmed=valid,unresolved=extra['unresolved'],lists=lists,
                          listRoles=dict(list_roles),
                          paymentAuthority=False,effectCoverage=False)
    return result


def build(identity,level,*,index=None,window=0,stock=0,variant='same',paid=False):
    with inputs.full_vocabulary() as modules:
        subject=modules[0][identity]
        witness=JointWitnesses
        if subject.mapped:
            witness=mapped_access.MappedWitnesses
        elif identity==maverick.IDENTITY and level>=3:
            witness=maverick.Witnesses
        observer=witness(identity,modules)
    packet=observer.produce(inputs.produce,identity,level,window=window,stock=stock,
                            variant=variant,paid=paid)
    original=stamp(packet)
    with (Catalog(index) if index else nullcontext()) as catalog, inputs.full_vocabulary() as modules:
        from strength.resources import cold_cards
        from dpr.resource_matrix import model
        import casting_book,character_spells,recon_cards,spell_growth,cards,library
        import barbs_profiles,parity_inputs,parity_residual_choices,source_actions_delta
        public=SelectionSources(catalog)
        producers=[pathref(ROOT/rel,'module') for rel in producer_hashes()]
        producers.extend(pathref(m.__file__,'module') for m in (
            cold_cards,casting_book,character_spells,recon_cards,spell_growth,cards,
            library,model,modules[1],modules[2],modules[2].inputs,barbs_profiles,
            parity_inputs,parity_residual_choices,source_actions_delta))
        if identity=='Bard/College of Lore/XPHB' and level>=6:
            import actor,registry,specialist_rules
            producers.extend(pathref(m.__file__,'module') for m in (actor,registry,specialist_rules))
        profiles=[]
        for i,group in enumerate(packet['profiles']):
            alternatives=[]
            for j,profile in enumerate(group['alternatives']):
                selected=packet
                if isinstance(observer,JointWitnesses) and level<3 and profile.get('publication'):
                    trace=observer.audit(profile)
                    replacements=[path.get('preSubclass') for path in trace['paths']]
                    if trace['status']=='bound' and any(replacements):
                        expected=casting_book.base_subject(subject.cls).key
                        if not all(r==dict(requested=identity,selected=expected) for r in replacements):
                            raise ValueError('mixed early base and subclass histories')
                        selected=dict(packet,identity=expected)
                a=source_access.project(selected,profile,i,j,modules,public,observer)
                if selected is not packet:
                    if a.get('classRef')!=a.get('subjectRef') or not a.get('sheetWitness'):
                        raise ValueError('early projection did not retain its base class')
                    a['baseOnly']=selected['identity']
                alternatives.append(_audit(public,packet,profile,a,modules,observer))
            profiles.append(dict(weight=group['weight'],alternatives=alternatives))
        if stamp(packet)!=original:
            raise ValueError('review changed the original build')
        return dict(edition=EDITION,identity=identity,level=level,input_edition=packet['input_edition'],
                    window=window,stock=stock,paid=paid,variant=variant,cohort=packet['cohort'],
                    input_sha256=original,producer_sha256=packet['producer_sha256'],
                    producers=producers,projection_sha256=sha(Path(__file__).read_bytes()),
                    evidence_sha256=sha((HERE/'access_evidence.py').read_bytes()),
                    card_evidence_sha256=sha(Path(card_evidence.__file__).read_bytes()),
                    source_spell_count=packet['source_spell_count'],sources=list(public.refs.values()),
                    profiles=profiles,acquisition_search_complete=False,ranking_eligible=False)


def evidence(a):
    """Compact per-choice sidecar; underlying gaps remain available for review."""
    audit=a['review']
    trace=audit['lineage']
    paths=trace['paths'] if trace else []
    conflicts=[r['bookDiagnostic'] for r in paths if r.get('bookDiagnostic')]
    issues=sorted({s for c in conflicts for s in c.get('missing',[])})
    bases=Counter(x['basis'] for x in audit['confirmed'])
    verified={x['resource'] for x in audit['confirmed']}
    recovered=sorted({g['resource'] for g in a['gaps']
                      if g['basis']=='known' and g.get('resource') in verified})
    return dict(lineage=None if trace is None else trace['status'],
                baseOnly=a.get('baseOnly'),
                bookConflicts=issues,
                bookDiagnostic=sorted({c.get('classification','unresolved') for c in conflicts}),
                residualProof=any('residual' in r for r in paths),
                packMetadata=any(any(step['stage']=='pack-metadata' for step in r.get('steps',[])) for r in paths),
                reason=trace['reason'] if trace else None,
                independentHistories=len(trace['paths']) if trace else 0,
                investAlternatives=trace['variations'].get('invest',[]) if trace else [],
                sheetBound=bool(a.get('sheetWitness')),proofDigest=stamp(audit),
                confirmed=dict(bases),identifiedKnown=recovered,
                unresolvedKnown=sorted({g['resource'] for g in a['gaps']
                    if g['basis']=='known' and g.get('resource') and g['resource'] not in verified}),
                listRoles=audit['listRoles'],
                listFindings=dict(Counter(r['disposition'] for r in audit['lists'].values())),
                verifiedExtensions=sorted(n for n,m in a.get('membershipEvidence',{}).items()
                                         if m['rule'].startswith('selected-public-print-')),
                unresolvedByBasis=dict(Counter(x['basis'] for x in audit['unresolved'])),
                paymentAuthority=False,effectCoverage=False)
