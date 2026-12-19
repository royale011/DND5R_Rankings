"""Pair complete, unweighted source audits without converting any gap to a loss."""
import argparse
from collections import Counter,defaultdict
import csv
import hashlib
import json
from pathlib import Path

from . import census_report,source_census,source_review
from .live_pilot import ROOT,sha

TERMS=('identityLevels','choices','partialBefore','partialAfter','newlyClear','newlyPartial',
       'sheetMissingBefore','sheetMissingAfter','sheetRecovered','sheetLost','distinctInvestments',
       'newlyIdentifiedKnown','explicitExtensions','unrepresentedBefore','unrepresentedAfter',
       'preSubclass','packProvenance','residualProvenance','bookConflicts',
       'knownProvenanceMissing','onlyListQuestions','onlyListOutsideOpening')
DESIGN=('scope','population','resource_index','subjects','cases','excluded','window','stock','variant','paid')


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def indexed(row):
    index={}
    for a in row['alternatives']:
        key=(a['family'],a['alternative'])
        require(key not in index,'duplicate family/alternative')
        require(a['status'] in ('unsupported','partial','projected') and
                bool(a['gaps'])==(a['status']!='projected'),'inconsistent projection status')
        index[key]=a
    require(index,'missing alternatives')
    return index


def pair_choices(before,after):
    for k in ('identity','level','input_sha256','source_spell_count'):
        require(before[k]==after[k],'changed cold input: '+k)
    old,new=indexed(before),indexed(after)
    require(old.keys()==new.keys(),'alternative population changed')
    for key,a in old.items():
        b=new[key]
        for field in ('weight','profile_sha256'):
            require(source_census.encoded(a[field])==source_census.encoded(b[field]),
                    'changed weight or original choice')
        require('review' not in a and b['review']['paymentAuthority'] is False and
                b['review']['effectCoverage'] is False,'mixed or overclaimed provenance')
        yield a,b


def names(a,basis):
    return {g['resource'] for g in a['gaps'] if g['basis']==basis and g.get('resource')}


def summarize_choice(a,b):
    rb=b['review']
    require(set(rb['identifiedKnown'])<=names(b,'known'),'foreign or unaccounted grant proof')
    old={g['basis'] for g in a['gaps']}
    new={g['basis'] for g in b['gaps']}
    before='sheet_data' in old
    after='sheet_data' in new
    if before and not after:
        require(rb['sheetBound'] and rb['lineage']=='bound','missing sealed source row')
    occupied=lambda r:(r.get('occupancy') or {}).get('unrepresented')
    # "Unrepresented" is the number of unreconstructed ordinary positions.
    # Null means not applicable or unspecified; it is never a free position.
    roles=rb.get('listRoles',{})
    require(sum(roles.values())==sum(rb.get('listFindings',{}).values()),'list checks without a role')
    require(not set(rb['identifiedKnown'])&set(rb.get('unresolvedKnown',[])) and
            set(rb['identifiedKnown'])|set(rb.get('unresolvedKnown',[]))==names(b,'known'),
            'incomplete known split')
    counts=Counter(choices=1,partialBefore=int(a['status']=='partial'),partialAfter=int(b['status']=='partial'),
        newlyClear=int(bool(old) and not new),newlyPartial=int(not old and bool(new)),
        sheetMissingBefore=int(before),sheetMissingAfter=int(after),
        sheetRecovered=int(before and not after),sheetLost=int(after and not before),
        distinctInvestments=int(rb['sheetBound'] and len(rb['investAlternatives'])>1),
        newlyIdentifiedKnown=len(set(rb['identifiedKnown'])&names(a,'known')),
        explicitExtensions=len(rb['verifiedExtensions']),
        unrepresentedBefore=int((occupied(a) or 0)>0),unrepresentedAfter=int((occupied(b) or 0)>0),
        preSubclass=int(bool(rb.get('baseOnly'))),packProvenance=int(rb.get('packMetadata',False)),
        residualProvenance=int(rb.get('residualProof',False)),bookConflicts=int(bool(rb.get('bookConflicts'))),
        knownProvenanceMissing=int(bool(rb.get('unresolvedKnown'))),
        onlyListQuestions=int(new=={'class-list'}),
        onlyListOutsideOpening=int(new=={'class-list'} and bool(roles) and not roles.get('opening-name')))
    return counts


def add_checks(issues,a):
    for g in a['gaps']:
        if g['basis']=='class-list' and 'sought' in g:
            issues.add((g['spellRef']['sourceId'],g['classRef']['sourceId'],
                        tuple(tuple(x) for x in g['sought'])))


def compare(before,after,*,book_rows=None):
    old,_=census_report.verify(before)
    plan,report=census_report.verify(after)
    require(not old.get('review') and plan.get('review')==source_review.EDITION,'wrong versions')
    require(plan['review_producers']==source_review.producer_hashes()
            and all(report['source_file_hashes'].get(k)==v for k,v in plan['review_producers'].items()),
            'current review code does not match the audit')
    for key in DESIGN:
        require(source_census.encoded(old[key])==source_census.encoded(plan[key]),'changed design: '+key)
    summaries=[census_report.summarize(path) for path in (before,after)]
    counts=defaultdict(Counter)
    bases=[Counter(),Counter()]
    distinct=[set(),set()]
    unresolved=Counter()
    lists=Counter()
    extra=Counter()
    evidence=Counter()
    transition=Counter()
    roles=Counter()
    book_questions=Counter()
    check=[hashlib.sha256(),hashlib.sha256()]
    for example in plan['cases']:
        filename=source_census.stamp(example)+'.json'
        cases=[]
        for i,folder in enumerate((before,after)):
            data=(folder/'cases'/filename).read_bytes()
            check[i].update(hashlib.sha256(data).digest())
            cases.append(json.loads(data))
        target=counts[example['identity']]
        target['identityLevels']+=1
        for a,b in pair_choices(*cases):
            target.update(summarize_choice(a,b))
            for i,r in enumerate((a,b)):
                bases[i].update({g['basis'] for g in r['gaps']})
                add_checks(distinct[i],r)
            transition[a['status']+' → '+b['status']]+=1
            review=b['review']
            if review['lineage']=='gap':
                unresolved[review['reason']]+=1
            lists.update(review['listFindings'])
            roles.update(review['listRoles'])
            for spell in review['bookConflicts']:
                book_questions[(example['identity'],spell)]+=1
            if review['bookConflicts'] and book_rows is not None:
                require(not review['sheetBound'] and review['lineage']=='gap'
                        and any(g['basis']=='sheet_data' for g in b['gaps']),
                        'book conflict must remain unresolved')
                book_rows.append([example['identity'],example['level'],b['family'],b['alternative'],
                                  b['profile_sha256'],review['proofDigest'],
                                  '|'.join(review['bookDiagnostic']),'|'.join(review['bookConflicts'])])
            extra.update(review['confirmed'])
            evidence.update(review['unresolvedByBasis'])
    for raw,summary in zip(check,summaries,strict=True):
        require(raw.hexdigest()==summary['orderedCaseDigests'],'case data changed during review')
    total=Counter()
    for row in counts.values():
        total.update(row)
    summary=dict(edition=source_review.EDITION,rankingEligible=False,coverageOfEffects=False,
        subjects=len(counts),totals={k:total[k] for k in TERMS},transition=transition,
        selectorChecks=dict(window=plan['window'],stock=plan['stock'],variant=plan['variant'],paid=plan['paid']),
        orderedInputs=[s['orderedCaseDigests'] for s in summaries],plans=[s['planSha256'] for s in summaries],
        alternatives=[s['alternatives'] for s in summaries],basisByChoice=bases,
        uniquePrintAndListChecks=[len(s) for s in distinct],
        remainingListChecks=lists,remainingListUses=roles,additionalProofs=extra,
        otherEvidenceLimits=evidence,unresolvedLineage=unresolved,
        bookQuestions=[dict(identity=k,spell=s,profiles=n) for (k,s),n in sorted(book_questions.items())])
    return summary,counts


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('before',type=Path)
    parser.add_argument('after',type=Path)
    parser.add_argument('--out',type=Path,required=True)
    args=parser.parse_args()
    out=args.out.resolve()
    require(not out.exists() and not out.is_relative_to(ROOT) and
            not any(out.is_relative_to(p.resolve()) for p in (args.before,args.after)),'new external output required')
    book_rows=[]
    summary,groups=compare(args.before,args.after,book_rows=book_rows)
    out.mkdir(parents=True)
    table=out/'identities.csv'
    with table.open('x',encoding='utf8',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['identity',*TERMS])
        for name,row in sorted(groups.items()):
            writer.writerow([name,*(row[k] for k in TERMS)])
    summary['table']=sha(table.read_bytes())
    require(len(book_rows)==summary['totals']['bookConflicts'],'missing book conflict')
    book_table=out/'book-conflicts.csv'
    with book_table.open('x',encoding='utf8',newline='') as stream:
        writer=csv.writer(stream,lineterminator='\n')
        writer.writerow(['identity','level','family','alternative','profile_sha256','proof_sha256',
                         'diagnostic','missing'])
        writer.writerows(sorted(book_rows))
    summary['bookTable']=sha(book_table.read_bytes())
    (out/'summary.json').write_bytes(source_census.encoded(summary))
    print(json.dumps(summary['totals']))


if __name__=='__main__':
    main()
