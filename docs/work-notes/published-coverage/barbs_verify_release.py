"""Verify every archived baseline and final replacement, then read full-feature samples with no live scratch."""
import gzip,hashlib,json,tempfile
from pathlib import Path
from zipfile import ZipFile
from barbs_named_engine import sha
from barbs_named_jobs import jdump
import barbs_results as results
import barbs_named_results as resolved
from library import HERE,TMP

def load(p):return json.loads(p.read_text('utf8'))

def verify():
    base=results.WORK;expected={}
    for tag in ('official','published','selective'):
        f=HERE/f'barbs-{tag}-run.json';manifest=load(f);file=HERE/manifest['archive'];assert sha(file)==manifest['sha256']
        with ZipFile(file) as z:
            plan=json.loads(z.read('plan.json'));scopes=plan['jobs']
            if len(scopes)!=manifest['jobs']:raise ValueError(f)
            for group,region,lv,n in scopes:
                k=f'{group}/{region}/{lv}/';archive=z.read(k+'archive.json.gz');anchor=z.read(k+'anchor.json.gz') if manifest['anchor']=='on' else archive
                data=z.read(k+'observed.json.gz');receipt=json.loads(z.read(k+'receipt.json'))
                if receipt['inputs']['n']!=n or receipt['inputs']['engine']!=plan['revision'] or receipt['inputs']['policies']!=hashlib.sha256(anchor).hexdigest() or receipt['output']!=hashlib.sha256(data).hexdigest():raise ValueError((tag,k))
                expected[group,region,lv]=n
    final={}
    for tag in ('official','published'):
        f=HERE/f'barbs-{tag}-resolved-run.json';m=load(f);assert sha(HERE/m['archive'])==m['sha256']
        with ZipFile(HERE/m['archive']) as z:
            for key in expected:
                group,region,lv=key
                if (group=='official')!=(tag=='official'):continue
                physical=f'{group}/{region}/L{lv}.json.gz';b=z.read(physical)
                receipt=load(base/'named-resolved'/group/region/f'L{lv}.json.level-receipt.json')
                assert receipt['sha256']==hashlib.sha256(b).hexdigest()
                final[key]=1
    if set(final)!=set(expected) or len(final)!=412:raise ValueError('完整输入与联合输出坐标不一致')
    examples=[('official','standard',20),('final-production','standard',2),('final-production','standard',20),
              ('final-production','hunt',20),('final-shelves','standard',20),('final-selective','standard',20)]
    for g,r,l in examples:
        for mode in ('archive','on','off','legacy'):
            original=results.absolute(g,r,l,mode)
            live=results.WORK;previous=resolved.ROOT
            try:
                results.WORK=base/'intentionally-empty-archive-reader';resolved.ROOT=results.WORK/'nothing'
                if results.WORK.exists():raise ValueError('试验要求不可见的临时输入')
                independent=results.absolute(g,r,l,mode)
            finally:results.WORK=live;resolved.ROOT=previous
            assert original==independent,(g,r,l,mode)
    files=['barbs-official-run.json','barbs-published-run.json','barbs-selective-run.json','barbs-official-resolved-run.json',
        'barbs-published-resolved-run.json','barbs-official-tiers.csv','barbs-published-tiers.csv','barbs-official-base-score-components.csv',
        'barbs-official-level-modules.csv.gz','barbs-published-level-modules.csv.gz','barbs-current-preparations.csv.gz',
        'barbs-fixed-rear-effects.csv.gz','barbs-early-inheritance-summary.csv','barbs-results.md','official-barbs-nova-run.json','official-barbs-nova-offline.json']
    jdump(HERE/'barbs-release-validation.json',{'original_environment_levels':len(expected),'resolved_environment_levels':len(final),
        'offline_absolute_comparisons':4*len(examples),'examples':examples,'comparison':'both parties, all amounts, policies and 17 roles under four modes',
        'sha256':{n:sha(HERE/n) for n in files}})
    print(len(expected),len(final),4*len(examples),'full public checks',flush=True)
if __name__=='__main__':verify()
