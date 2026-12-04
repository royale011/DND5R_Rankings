"""Record the actual source versions, inputs, sampling budgets and joined release checksums."""
from pathlib import Path
import argparse
import json
import subprocess
import zipfile
from library import HERE,ROOT,TMP,read,write
from run_trial import digest

STAGES=(('初始实测','frozen','main'),('规则与人物差量','production','delta'),
        ('同书本职','shelves','main'),('随从复核','production','commanded-release'),
        ('同书随从复核','shelves','commanded-release'),('器皿、法表和双伙伴','production','companion-book'),
        ('同书器皿及法表','shelves','companion-book'),('全场景的十四个固定参照','production','fixed-controls'),
        ('按升级限额重测','spell-growth','growth'))

def release(root):
    if (HERE/'parity-run.json').is_file():
        from parity_release import verify_current
        print('Current source-aware release:',verify_current())
        return
    from official_func_total_manifest import verify_final_dpr
    verify_final_dpr()
    stages=list(STAGES)
    if (root/'production/batches/refit').is_dir():
        stages.append(('普通对照复测','production','refit'))
    for g in ('production','shelves'):
        if (root/g/'batches/companion-refit').is_dir():stages.append(('最终规则全组复核',g,'companion-refit'))
    jobs=[];inputs=set();scripts=set()
    for title,group,label in stages:
        working=root/group;batch=working/'batches'/label
        for receipt in sorted(batch.glob('*/*/level-*.receipt.json')):
            raw=json.loads(receipt.read_text('utf8'));j=raw['job']
            name=receipt.name.replace('.receipt.json','.json.gz')
            saved=receipt.with_name(name);lv=j['tierLevel']
            if raw['result']!=digest(saved):raise ValueError(saved)
            jobs.append((title,group,label,j['setting'],j['task'],lv,j['n'],j['screen'],j['seed'],
                         len(j['keys']),j['engine'],j['world'],j['input'],raw['result']))
            if raw['job']['input']!=digest_cached(working/f'level-{lv}.json.gz') or j['world']!=digest_cached(working/'world.json.gz'):
                raise ValueError(('changed character input',receipt))
            inputs.add((group,lv,j['input'],j['world']))
        if not any(q[:3]==(title,group,label) for q in jobs):raise ValueError(('empty measurement stage',batch))
    for h in sorted({j[10] for j in jobs}):
        archived=root/'engines'/h
        paths=sorted(p for p in archived.rglob('*') if p.is_file())
        if not paths:raise ValueError(('executable tree missing',h))
        import hashlib
        manifest={p.relative_to(archived).as_posix():digest(p) for p in paths}
        if hashlib.sha256(json.dumps(manifest,sort_keys=True).encode()).hexdigest()[:18]!=h:raise ValueError(('engine mismatch',h))
        scripts.update((h,k,v) for k,v in manifest.items())
    with zipfile.ZipFile(HERE/'measurement-fixtures.zip') as archive:
        fixture=json.loads(archive.read('manifest.json'))
    for grp,lv,x,w in inputs:
        if x!=fixture['levels'][str(lv)][grp] or w!=fixture['worlds'][grp] or digest_cached(root/grp/'targets.json')!=fixture['targets'][grp]:
            raise ValueError(('restoration package differs from observed population',grp,lv))
    for original in ('production','shelves'):
        name='final-'+original
        for row in read(HERE/('spell-growth-final-inputs-'+original+'.csv')):
            lv=row['等级']
            if row['终人物表SHA']!=fixture['levels'][lv][name] or row['终受控题SHA']!=digest_cached(root/name/'legacy'/('level-'+lv+'.json.gz')):
                raise ValueError(('restoration package missing corrected character input',name,lv))
    for h,k,v in scripts:
        if fixture['engines'].get(h,{}).get(k)!=v:raise ValueError(('restoration package missing executed rule',h,k))
    write('release-sampling.csv.gz',['测次','输入组','批次','环境','任务','等级','每确认批样本','策略筛选数','确认种子','身份数','执行版本','世界指纹','人物表指纹','结果SHA256'],jobs)
    write('release-inputs.csv',['输入组','等级','人物表SHA256','世界SHA256'],sorted(inputs))
    write('release-engines.csv',['执行版本','规则脚本或场景数据','SHA256'],sorted(scripts))
    dependencies=['5etools-src','5etools-cn','5etools-unearthed-arcana','5etools-homebrew','DND5e_chm','DND2014_legacy']
    submodules=[]
    for dep in dependencies:
        commit=subprocess.check_output(['git','-C',str(ROOT/dep),'rev-parse','HEAD'],text=True).strip()
        submodules.append((dep,commit))
    write('release-source-versions.csv',['来源','实际提交'],submodules)
    parameters={
        '.codex/skills/official-dnd-ranking-review/references/ranking-scale.json':'综合档序和资格上限',
        'docs/work-notes/tier-adventure-days/field-trial/conversion.csv':'四阶线性换算系数',
        'docs/work-notes/overall-score-trial/calibrate.py':'净增、资格约束与公布精度',
        'docs/work-notes/functional-pilot/measure.py':'受控功能试读档线',
        'dpr/resource_matrix/rank_bands.py':'分阶伤害查档',
    }
    write('release-scale-inputs.csv',['项目内路径','用途','SHA256'],[(n,purpose,digest(ROOT/n)) for n,purpose in parameters.items()])
    pub=['ranks.md','changes.md','scores.csv','components.csv.gz','career-environments.csv','related-book-careers.csv','run-cells.csv',
         'damage-levels.csv.gz','functional-levels.csv.gz','gate-evidence.csv.gz','score-level-net.csv.gz','repeatability.csv',
         'matched-book-levels.csv.gz','matched-book-tiers.csv','release-sampling.csv.gz','release-source-versions.csv','release-scale-inputs.csv',
         'release-inputs.csv','release-engines.csv','release-batches.csv','companion-batches-production.csv',
         'companion-batches-shelves.csv','ordinary-control-inputs.csv','measured-files.csv','book-parent-measured-files.csv','reference-fixtures.csv','reference-fixtures.zip',
         'measurement-fixtures.zip','official-functional.csv','official-totals.csv','official-totals-run.json',
         'official-totals-damage-inputs.csv.gz','official-totals-qualification-inputs.csv.gz','official-controlled-features.csv.gz','official-preparation-legality.md',
         'damage-tiers.csv.gz','controlled-tiers.csv.gz','field-tiers.csv.gz','setting-damage-seat-bridge.csv.gz',
         'setting-damage-inputs.csv','setting-damage-opponents.csv','setting-damage-windows.csv','setting-damage-raw.csv.gz',
         'setting-damage-weighted-deltas.csv','setting-damage-grade-impact.csv','setting-damage-verification.csv','setting-damage-method.md',
         'companion-checks.events.csv','companion-checks.horde.csv','companion-checks.turns.csv.gz',
         'spell-growth-scope.csv.gz','spell-growth-changes.csv','spell-growth-extras-controls.csv','spell-growth-extras-sources.md',
         'spell-growth-grade-impact.csv','spell-growth-capacity-audit.csv','spell-growth-before-capacity.csv','setting-damage-growth-verification.csv',
         'spell-growth-final-inputs-production.csv','spell-growth-final-inputs-shelves.csv','spell-growth-final-events-production.csv','spell-growth-final-events-shelves.csv',
         'valda-selective-scores.csv','valda-selective-careers.csv','valda-selective-loadouts.csv','valda-selective-evidence.csv',
         'valda-reconstruction-ward.json.gz','valda-reconstruction-ward-levels.csv','valda-reconstruction-ward-cells.csv.gz',
         'arcane-order-surge-scores.csv',
         'dpr-levels.csv.gz','dpr-tiers.csv','dpr-run.json','dpr-findings.md','dpr-changes.csv',
         'dpr-measured-profiles.csv.gz','dpr-formation-profiles.csv.gz','dpr-ex-new-bounds.csv']
    for listing in ('measured-files.csv','book-parent-measured-files.csv'):
        pub.extend(r['文件'] for r in read(HERE/listing))
    files=[(n,(HERE/n).stat().st_size,digest(HERE/n)) for n in sorted(set(pub))]
    write('release-files.csv',['产物','字节','SHA256'],files)
    print(len(jobs),'paired jobs;',len(scripts),'versioned executable inputs;',len(files),'verified artifacts')
from functools import cache
@cache
def digest_cached(p):return digest(p)
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,default=TMP)
    release(parser.parse_args().root)
