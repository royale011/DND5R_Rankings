"""Build, verify, query and render the strength model."""
from __future__ import annotations

import argparse
from dataclasses import asdict
import json
from pathlib import Path

from .changes import Scenario
from .runtime import cached_variant,data_folder,edition_key,evaluation
from .storage import PRIVATE,PUBLIC,ROOT,atomic_bytes


def emit(value):print(json.dumps(value,ensure_ascii=False,indent=2,default=str,allow_nan=False))


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);sub=parser.add_subparsers(dest='command',required=True)
    build=sub.add_parser('build',help='Build the requested immutable inputs in staging')
    build.add_argument('--out',type=Path,default=ROOT/'tmp/strength-vectors/stage')
    build.add_argument('--part',choices=('baseline','resources','function','damage','basis','history','explanations','builds','private','all'),default='all')
    for name in ('rank','review','plan','apply','verify','render-reviews','benchmark','scores'):
        p=sub.add_parser(name)
        location=p.add_mutually_exclusive_group();location.add_argument('--data',type=Path);location.add_argument('--edition')
        p.add_argument('--out',type=Path)
        if name in ('rank','review','plan','apply'):
            p.add_argument('--scenario',type=Path);p.add_argument('--variant',type=Path)
        if name in ('plan','apply'):
            p.add_argument('--scoring-only',action='store_true',help='Replay only observations that can change overall scores or their qualifications')
        if name in ('rank','review','plan','apply','render-reviews'):
            p.add_argument('--subject',action='append');p.add_argument('--historical',action='store_true')
        if name in ('rank','review','render-reviews'):
            p.add_argument('--bands',choices=('current','none'),default='current')
        if name=='rank':p.add_argument('--format',choices=('md','json'),default='md');p.add_argument('--related',action='store_true')
        if name=='verify':p.add_argument('--deep',action='store_true')
        if name=='benchmark':p.add_argument('--gpu',action='store_true')
        if name=='scores':p.add_argument('--facets',action='store_true',help='Also export the existing DPR and controlled function bands')
    private=sub.add_parser('private',help='Build or render only the gitignored personal edition')
    private.add_argument('action',choices=('build','update-scores','verify','choices','rank','scores','render-reviews'));private.add_argument('--data',type=Path,default=PRIVATE)
    private.add_argument('--public-data',type=Path)
    private.add_argument('--measurements',type=Path,help='Signed paired contrasts for an updated private source')
    private.add_argument('--out',type=Path);private.add_argument('--scenario',type=Path);private.add_argument('--bands',choices=('current','none'),default='current')
    private.add_argument('--subject');private.add_argument('--level',type=int)
    private.add_argument('--window',type=int);private.add_argument('--stock',type=int)
    publish=sub.add_parser('publish');publish.add_argument('--stage',type=Path,required=True);publish.add_argument('--version',required=True)
    current=sub.add_parser('update-scores',help='Rebuild only the score coordinates affected by completed current measurements')
    current.add_argument('--stage',type=Path,required=True)
    printed=sub.add_parser('build-scores',help='Export the independently measured multiclass progressions')
    which=printed.add_mutually_exclusive_group();which.add_argument('--data',type=Path);which.add_argument('--edition')
    printed.add_argument('--out',type=Path,required=True);printed.add_argument('--scenario',type=Path)
    resource=sub.add_parser('resource',help='Look up a source-qualified choice or an actual prepared card')
    resource.add_argument('action',choices=('find','show','choices'));resource.add_argument('key')
    resource.add_argument('--data',type=Path);resource.add_argument('--kind');resource.add_argument('--source')
    resource.add_argument('--level',type=int);resource.add_argument('--shelf',default='same');resource.add_argument('--profile');resource.add_argument('--state')
    a=parser.parse_args(argv)
    if a.command=='resource':
        from .resources import Catalog
        from .release import hydrate
        loc=a.data or hydrate(PUBLIC,('resource*',))
        with Catalog(loc) as catalog:
            if a.action=='find':result=catalog.find(a.key,a.kind,a.source)
            elif a.action=='show':
                if catalog.get(a.key) is None:parser.error('unknown source-qualified resource ID')
                result={'resource':catalog.get(a.key),'rules':catalog.coordinates(a.key),'provenance':catalog.provenance(a.key)}
            else:
                if a.level is None:parser.error('choices requires --level')
                result=catalog.choices(a.key,a.level,variant=a.shelf,state=a.state,profile=a.profile)
        emit(result);return
    if a.command=='build':
        from . import baseline,basis,damage,evidence,function,history,resources
        from .private_archive import build as private_build
        from . import build_careers
        if a.part=='private':
            from .private_terms import build as private_terms
            from .private_choices import build as private_choices
            emit({'archive':private_build(),'basis':private_terms(),'choices':private_choices()});return
        steps={'baseline':baseline.public,'resources':resources.build,'function':function.build,'damage':damage.build,
               'basis':basis.build,'history':history.build,'explanations':evidence.build,'builds':build_careers.build}
        for name,fn in steps.items():
            if a.part in (name,'all'):emit({name:fn(a.out.resolve())})
        return
    if a.command=='private':
        from .private_archive import build as private_build
        from .formal_private import private_path
        a.data=private_path(a.data)
        if a.action=='update-scores':
            from .private_edition import update
            emit(update(a.data,data_folder(a.public_data),measurements=a.measurements));return
        if a.action=='build':
            from .private_terms import build as private_terms
            from .private_choices import build as private_choices
            emit({'archive':private_build(a.data),'basis':private_terms(a.data),'choices':private_choices(a.data)});return
        if a.action=='choices':
            from .private_choices import choices
            if not a.subject or any(v is None for v in (a.level,a.window,a.stock)):
                parser.error('private choices requires --subject, --level, --window and --stock')
            rows=choices(a.data,a.subject,a.level,a.window,a.stock)
            if a.out:
                from .storage import write_json
                write_json(private_path(a.out),rows)
            else:emit(rows)
            return
        if a.action=='verify':
            from .private_validation import verify
            from .storage import write_json
            result=verify(a.data)
            if a.out:write_json(private_path(a.out),result)
            emit(result);return
        if a.action=='scores':
            from . import score_tables
            emit(score_tables.private(a.data,a.out or a.data/'分数表'));return
        if a.action=='render-reviews':
            from .formal import render_private
            emit(render_private(a.data,output=a.out,mode=a.bands));return
        case=Scenario.read(a.scenario)
        if (a.data/'private-basis.sqlite3').is_file() or case.resources or case.scenes:
            from .private_scenarios import evaluate
            text=evaluate(a.data,case,mode=a.bands)
        else:
            from .private_report import rankings
            text=rankings(a.data,case.policy,mode=a.bands)
        if a.out:
            atomic_bytes(private_path(a.out),text.encode('utf8'))
        else:print(text,end='')
        return
    if a.command=='publish':
        from .release import publish as seal
        from .validation import release_proof
        p=a.stage.resolve();emit(str(seal(p,a.version,verification=release_proof(p,deep=True))));return
    if a.command=='update-scores':
        from .edition_update import update
        info=update(a.stage.resolve())
        emit({k:(len(v) if k=='changed_environment_scores' else v) for k,v in info.items()});return
    if a.command=='build-scores':
        from . import build_careers
        from .edits import separate_day_mix
        from .release import hydrate
        folder=a.data or hydrate(PUBLIC,(build_careers.ROSTER,build_careers.MATRIX,'build-score-ready.json'),version=a.edition)
        case=separate_day_mix(Scenario.read(a.scenario))
        if case.resources or case.scenes:
            raise ValueError('A changed printed build needs measured alternatives for that fixed progression')
        result=build_careers.tables(folder,a.out,policy=case.policy if a.scenario else None)
        emit({'output':str(a.out),'stages':result['source']['scores'],'files':result['files']});return
    from .edits import separate_day_mix
    scenario=separate_day_mix(Scenario.read(getattr(a,'scenario',None)))
    joint=bool(scenario.resources or scenario.scenes)
    saved=getattr(a,'variant',None)
    if joint and a.command in ('rank','review') and saved is None and a.data is None:
        scores_only=data_folder(None,version=a.edition)
        saved=cached_variant(ROOT/'tmp/strength-vectors/variants',scenario,edition_key(scores_only),a.subject)
    needs_domains=(a.command=='verify' or joint and
                   (a.command in ('plan','apply') or saved is None or not saved.is_file()))
    extra=('damage-class-ready.json','damage-class-tiers.sqlite3','function-class-facets.sqlite3',
           'function-class-facets.json') if getattr(a,'facets',False) else ()
    if a.command=='render-reviews':
        from .formal_measures import FILES
        extra=FILES
    folder=data_folder(a.data,domains=needs_domains,version=a.edition,extra=extra)
    if a.command=='verify':
        from .validation import release_proof
        emit(release_proof(folder,deep=a.deep));return
    if a.command=='scores':
        from . import score_tables
        manifest=folder/'release.json'
        version=json.loads(manifest.read_text('utf8'))['version'] if manifest.is_file() else 'staging'
        destination=a.out or PUBLIC/'score-tables'/version
        result=score_tables.public(folder,destination)
        if a.facets:
            from .aspect_tables import export
            result['facets']=export(folder,destination/'分项')
        emit({k:v for k,v in result.items() if k!='display_bands'});return
    if a.command=='benchmark':
        from .benchmark import measure
        result=measure(folder,gpu=a.gpu);emit(result)
        if a.out:
            from .storage import write_json
            write_json(a.out,result)
        return
    if a.command=='render-reviews':
        from .formal import render_public
        emit(render_public(folder,output=a.out,subjects=a.subject,bands=a.bands));return
    if a.command in ('plan','apply'):
        from .counterfactual import plan,calculate
        if a.command=='plan':result=plan(folder,scenario,identities=a.subject,scoring_only=a.scoring_only)
        else:
            if not a.out:parser.error('apply requires --out for the measured delta')
            result=calculate(folder,scenario,a.out,identities=a.subject,scoring_only=a.scoring_only)
        if a.command=='plan' and a.out:
            from .storage import write_json
            write_json(a.out,result)
        emit(result);return
    from .report import rankings,review
    from .scope import select
    store,scores,policy,replay=evaluation(folder,scenario,variant=a.variant,restrict=a.subject)
    scores=select(scores,folder,historical=a.historical)
    paired={}
    if a.bands=='current' and not (a.scenario or a.variant or joint):
        from .repeatability import reviews as pairs
        paired=pairs(folder)
    if a.command=='rank':
        if a.format=='json':
            from .report import grades
            bands=grades(a.bands)
            ordered=sorted(scores.values(),key=lambda r:(r.tier,-r.primary.continuous,-r.primary.net_pp,r.subject.key))
            records=[]
            for r in ordered:
                if not a.related and r.subject.shelf!='same':continue
                row=asdict(r)
                if bands:
                    from .percentiles import official_position
                    from .bands import band,label
                    for side in ('primary','alternate'):
                        x=row[side]['continuous']
                        row[side]['official_percentile']=official_position(r.tier,x)
                        row[side]['overall_band']=band(r.tier,x)
                        pair=paired.get((r.subject.key,r.tier)) if side=='primary' else None
                        row[side]['band_label']=label(r.tier,x,pair)
                        if pair is not None:row[side]['batch_review']={**asdict(pair),'category':pair.category}
                records.append(row)
            text=json.dumps(records,ensure_ascii=False,indent=2,allow_nan=False)+'\n'
        else:text=rankings(scores,mode=a.bands,show_related=a.related,paired=paired)
    else:
        if not a.subject or len(a.subject)!=1:parser.error('review requires exactly one --subject identity')
        text=review(store,scores,a.subject[0],policy=policy,mode=a.bands,destination=a.out,replayed=replay,paired=paired)
    if a.out:atomic_bytes(a.out,text.encode('utf8'))
    else:print(text,end='')


if __name__=='__main__':main()
