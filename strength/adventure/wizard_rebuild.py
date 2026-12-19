"""New, versioned selection from the original Wizard build decisions.

The historical receipts stay read-only. The opening below is for use by the
book/rest trials, not an unreviewed substitution into party_edition.
"""
from __future__ import annotations

import argparse
from collections import Counter
import csv
from dataclasses import replace
import json
from pathlib import Path

from . import inputs, book_exceptions as prints
from .live_pilot import ROOT, sha
from .source_access import stamp
from .validation import digest, encode
from .wizard_course import Course, require, EDITION

ARCHIVE=ROOT/'docs/work-notes/adventure-policy-evidence/reassessment-20261212/book-conflicts.csv'


def old_conflicts():
    record = json.loads((ARCHIVE.parent/'source-comparison.json').read_bytes())
    require(sha(ARCHIVE.read_bytes())==record['bookTable'], 'changed reference conflicts')
    with ARCHIVE.open(encoding='utf-8',newline='') as stream:
        rows=list(csv.DictReader(stream))
    keyed={(r['identity'],int(r['level']),int(r['family']),int(r['alternative'])):r for r in rows}
    require(len(keyed)==len(rows)==record['totals']['bookConflicts'], 'conflict archive incomplete')
    return keyed


def parent_positions(course, level, window, stock):
    """Bind original *histories*, including multiple builds collapsed into one parent."""
    from strength.resources.cold_cards import options
    from strength.resources.schema import pack
    key=course.identity
    variant='related' if course.related else 'same'
    modules=course.modules
    prepare, annotate, normalize, fix=modules[2],*modules[4:7]
    groups=options(key,level,window,stock,variant=variant)
    lookup={}
    for i,(weight,choices) in enumerate(groups):
        require(len(choices)==1,'unexpected original family shape')
        sig=pack(choices[0])
        require(sig not in lookup, 'ambiguous original group')
        lookup[sig]=(i,0,weight)
    weights=Counter()
    results=[]
    for n,(weight,actual) in enumerate(modules[1].cards(key,level,course.related)):
        card=replace(actual,window=prepare.WINDOWS[window],stock=prepare.PRIMARY[stock])
        raw=prepare.raw_profile(card)
        before=normalize(annotate(fix(raw),window),'on')
        k=pack(before)
        require(k in lookup,'unmatched input or changed normalizer')
        family,alt,group_weight=lookup[k]
        weights[family]+=weight
        parent=dict(identity=key,level=level,variant=variant,window=window,stock=stock,
                    family=family,alternative=alt,weight=group_weight,profile_sha256=stamp(before))
        results.append((parent,n,weight,card,before))
    require(all(weights[i]==w for i,(w,choices) in enumerate(groups)) and abs(sum(weights.values())-1)<1e-8,
            'original family weight not conserved')
    return results


def rebuild(course, level, window=0, stock=0):
    """Separate non-spell facts from the corrected choice. No stale spell fields copied."""
    require(type(level) is int and 3<=level<=20 and
            all(type(v) is int and 0<=v<4 for v in (window,stock)), 'outside covered publication')
    for parent,ordinal,weight,card,before in parent_positions(course,level,window,stock):
        receipt=course.opening(card)
        chosen=receipt['choices']
        always=receipt['always']
        facts={k:before[k] for k in ('cls','level','short','pb','stat','skills','trained','slots',
                                     'hp','ac','speed','dc','prime','gear','evocation','hitDieCount',
                                     'hitDieFaces','flags','skillTraits','atts','save','mode')}
        require(facts['cls']=='Wizard' and facts['level']==level and
                facts['short']==course.subject.obj['shortName'] and
                bool(receipt['feat'])==facts['evocation'], 'wrong publication or paid feat')
        # Components, free uses, ritual reading and rest transitions require
        # their own authority. This interface does not offer the full class list.
        profile=dict(**facts, known=sorted(set(chosen)|set(always)|set(receipt['cantrips'])),
                     releasable=chosen, prepCapacity=receipt['capacity'],
                     longBook=receipt['longBook'],shortBook=receipt['shortBook'],
                     ritual=receipt['ritual'],mastery=receipt['mastery'],signature=receipt['signature'],
                     freeGrants=receipt['gifts'],alwaysPrepared=always,
                     fullLongPreparation=False)
        prior=card.sheet_data
        missing=sorted(set(prior[0])-prior[4])
        diff=dict(missingOriginal=missing,removedFalseFixed=sorted(set(prior[1])-set(always)),
                  addedPreparations=sorted(set(chosen)-set(before['releasable'])),
                  removedPreparations=sorted(set(before['releasable'])-set(chosen)),
                  removedFromLongList=sorted(set(before['longBook'])-set(receipt['book'])),
                  addedToLongList=sorted(set(receipt['book'])-set(before['longBook'])))
        yield dict(edition=EDITION,parent=parent,decision=ordinal,weight=weight,
                   selection=receipt,profile=profile,changes=diff,rankingEligible=False)


def selection(identity,level,decision,*,related=False,window=0,stock=0):
    require(type(decision) is int and decision>=0,'need an exact build decision')
    with inputs.full_vocabulary() as modules:
        course=Course(identity,related,modules)
        for row in rebuild(course,level,window,stock):
            if row['decision']==decision:
                return row
    raise ValueError('unavailable build decision')


def verify(row):
    p=row['parent']
    fresh=selection(p['identity'],p['level'],row['decision'],related=p['variant']=='related',
                    window=p['window'],stock=p['stock'])
    require(digest(row)==digest(fresh),'unverified opening or receipt')
    return fresh


def crosscheck(course, selected, independent):
    """Independently account for all levels, the paid picks and the scouting swap."""
    from . import book_history
    r=selected['selection']
    p=selected['profile']
    journal=r['journal']
    ledger=journal['rows']
    lv=r['level']
    paid=[(x['level'],x['original'],x['spell']) for row in ledger for x in row
          if x['reason']=='publication-investment']
    earlier=[course.journal(r['sheet'],r['invest'],level) for level in range(1,lv)]
    require(all(ledger[:n]==h['rows'] for n,h in enumerate(earlier,1)),
            'an earlier level changed in retrospect')
    check=book_history.verify(r['identity'],lv,r['sheet'],r['related'],r['book'],r['choices'],
                              paid=paid,prior_books=[list(h['acquired']) for h in earlier],
                              scout_swap=r['sheet']=='侦察卡',sources=independent)
    require(check['verified'],check['reason'])
    actual=[[(x['spell'],x['uid']) for x in row] for row in ledger]
    expected=[[(x['spell'],x['spell']+'|'+x['source']) for x in row['picks']] for row in check['history']]
    require(actual==expected and set(r['book'])==set(journal['acquired']), 'independent growth mismatch')
    require(p['longBook']==r['book'] and p['shortBook']==(r['book'] if lv>=5 else []) and
            p['releasable']==r['choices'] and len(p['releasable'])==p['prepCapacity'] and
            set(p['releasable'])<=set(p['longBook']) and
            not set(p['releasable']).intersection(p['alwaysPrepared']) and
            set(p['known'])==set(p['releasable']+p['alwaysPrepared']+r['cantrips']),
            'invalid opening, rest list or duplicated preparation')
    return digest(check)


def review(work):
    from . import book_history, wizard_course
    from .source_review import SelectionSources
    require(not work.exists() and not work.is_relative_to(ROOT),'use a fresh external directory')
    work.mkdir(parents=True)
    controls=old_conflicts()
    covered=set()
    groups={}
    table=[]
    programs={Path(mod).name:sha(Path(mod).read_bytes()) for mod in
              (__file__,wizard_course.__file__,book_history.__file__)}
    with inputs.full_vocabulary() as modules, (work/'receipts.jsonl').open('xb') as out:
        independent=SelectionSources(None)
        for key in prints.PRINTS:
            for related in modules[2].paired_shelves(modules[0][key]):
                course=Course(key,related,modules)
                shelf='related' if related else 'same'
                counts=Counter()
                parent_set=set()
                conflicts=set()
                for level in range(3,21):
                    for row in rebuild(course,level):
                        r=row['selection']
                        p=row['parent']
                        before=(key,level,p['family'],p['alternative'])
                        parent_set.add(before)
                        row['independent']=crosscheck(course,row,independent)
                        out.write(encode(row)+b'\n')
                        d=row['changes']
                        found=controls.get(before) if not related else None
                        if not related:
                            require(bool(d['missingOriginal'])==bool(found),'changed conflict population')
                        if found:
                            require(found['profile_sha256']==p['profile_sha256']
                                    and found['missing'].split('|')==d['missingOriginal'],
                                    'conflict input changed')
                            covered.add(before)
                        if d['missingOriginal']:
                            conflicts.add(before)
                        counts['decisions']+=1
                        counts['ordinaryPositions']+=r['capacity']
                        counts['investmentDecisions']+=bool(r['journal']['investments'])
                        counts['unearnedFixedRemoved']+=bool(d['removedFalseFixed'])
                        counts['restPoolReduced']+=bool(d['removedFromLongList'])
                        counts['preparationsChanged']+=bool(d['addedPreparations'] or d['removedPreparations'])
                        table.append([key,shelf,level,p['family'],p['alternative'],row['decision'],
                                      r['variant'],int(r['invest']),row['weight'],len(r['book']),len(r['choices']),
                                      '|'.join(d['missingOriginal']),'|'.join(d['addedPreparations']),
                                      '|'.join(d['removedPreparations']),len(d['removedFalseFixed']),
                                      len(d['removedFromLongList']),p['profile_sha256'],digest(row)])
                groups[key+'@'+shelf]=dict(counts,parents=len(parent_set),conflictedParents=len(conflicts))
    require(set(controls)==covered,'not all previous conflicts checked')
    path=work/'decisions.csv'
    with path.open('x',newline='',encoding='utf-8') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['identity','shelf','level','family','alternative','decision','variant','invest',
                         'weight','bookCount','preparedCount','missingBefore','added','dropped',
                         'falseFixedRemoved','outsideLongListRemoved','oldProfile','receipt'])
        writer.writerows(table)
    report=dict(edition=EDITION,firstSubclassLevel=3,groups=groups,archive=sha(ARCHIVE.read_bytes()),
                oldConflictsReplayed=len(covered),unresolvedOrdinaryBookConflicts=0,
                tables={'decisions.csv':sha(path.read_bytes()),'receipts.jsonl':sha((work/'receipts.jsonl').read_bytes())},
                programs=programs,rankingEligible=False,scope='initial books, selections and eligible rest lists only')
    (work/'report.json').write_bytes(encode(report))
    return report


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--work',type=Path,required=True)
    print(json.dumps(review(parser.parse_args().work.resolve()),ensure_ascii=False,indent=2))
