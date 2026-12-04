"""Keep the measured outcomes used for scoring in the repository, independently of local solver caches."""
import argparse,csv,gzip,hashlib,io,json,os,sys,tempfile
from collections import Counter
from contextlib import ExitStack,contextmanager
from pathlib import Path
from library import HERE,TMP,write,catalogue,read
from prepare import readzip,FIELD,TRIAL,evidence_identity
sys.path.insert(0,str(FIELD))
from reference import FIELDS
from dpr.resource_matrix.model import targets,CN,tier

@contextmanager
def compressed(file,destination=HERE):
    with tempfile.NamedTemporaryFile(dir=destination,prefix='.record-',delete=False) as tmp:
        pending=Path(tmp.name)
        try:
            with gzip.GzipFile(fileobj=tmp,mode='wb',filename='',mtime=0,compresslevel=6) as archive,io.TextIOWrapper(archive,encoding='utf-8',newline='') as text:
                yield text
        except BaseException:
            tmp.close();pending.unlink(missing_ok=True);raise
    os.replace(pending,destination/file)
def main(root,which,parents=False,destination=HERE):
    destination=destination.resolve()
    destination.mkdir(parents=True,exist_ok=True)
    directory=root/'batches'/which;ss=catalogue()[0]
    prefix='book-parent-' if parents else ''
    parent_keys={r['使用同书目的本职对照'] for r in read(HERE/'matched-books.csv')} if parents else set()
    def acceptable(k):
        if k=="Bard@fixed" or k.endswith(("@harm-base","@harm-paid")):return True
        if parents:return k=='Ref' or k in parent_keys
        return k=='Ref' or k.endswith(' [已付款本职]') or evidence_identity(k) in ss and ss[evidence_identity(k)].group!='旧中文档案对照'
    cases=json.loads((TRIAL.parent/'cards.json').read_text('utf8'))['cards']
    counters=Counter()
    with ExitStack() as pool:
        def output(file,cols):
            f=pool.enter_context(compressed(prefix+file,destination));w=csv.writer(f,lineterminator='\n');w.writerow(cols);return w
        days=output('measured-days.csv.gz','身份 等级 Tier 环境 日程 队伍 确认种子 样本数 预选策略 整日完成比例 战斗段交付 非战段交付 同队净增pp 配对标准误pp 休息次数 消耗次数 首岗完成 次岗完成 同时完成'.split())
        fields=output('measured-fields.csv.gz','身份 等级 Tier 环境 岗位 现场 主动作与专注已占用 预选策略 甲批达成率 乙批达成率 每批样本'.split())
        harm=output('measured-damage.csv.gz','身份 等级 Tier 分项 种子 样本 N实际模拟削血% own实际模拟削血% N标准误pp own标准误pp N本人% N部署% own本人% own部署% 每目标HP 目标数 AC'.split())
        legacy=pool.enter_context(compressed(prefix+'measured-controlled.jsonl.gz',destination))
        for lv in range(1,21):
            t=tier(lv);p=root/'legacy'/f'level-{lv}.json.gz'
            for k,row in readzip(p).items():
                if acceptable(k):
                    legacy.write(json.dumps([k,lv,row],ensure_ascii=False,separators=(',',':'))+'\n');counters['controlled']+=1
            for env in sorted(q for q in directory.iterdir() if q.is_dir()):
                for rep in (0,1):
                    path=env/f'day{rep}'/f'level-{lv}.json.gz'
                    if not path.is_file():continue
                    data=readzip(path)
                    for r in data['rows']:
                        if not acceptable(r['key']):continue
                        v=r['means'];days.writerow((r['key'],lv,t,env.name,cases[r['day']]['name'],('混合','诗人')[r['shell']],data['seed'],data['n'],r['policy'],*v[:3],r['gain']*100,r['se']*100,v[6],v[7],*v[3:6]));counters['days']+=1
                field=env/'field0'/f'level-{lv}.json.gz'
                if field.is_file():
                    data=readzip(field)
                    for k,level,axis,case,locked,policy,x,y in data['data']:
                        if acceptable(k):fields.writerow((k,level,t,env.name,FIELDS[axis][0],case,locked,policy,x,y,data['n']));counters['fields']+=1
                if env.name!='standard':continue
                for rep in (0,1):
                    p=env/f'harm{rep}'/f'level-{lv}.json.gz';data=readzip(p)
                    for row in data['all']:
                        k,lane,n,own,se0,se1,*ownership=row
                        if not acceptable(k):continue
                        target=targets()[lv,lane]
                        if len(ownership)!=4 or abs(sum(ownership[:2])-n)>1e-8 or abs(sum(ownership[2:])-own)>1e-8:raise ValueError(('伤害归属不闭合',k,lv,lane))
                        harm.writerow((k,lv,t,CN[lane],data['seed'],data['n'],n*100,own*100,se0*100,se1*100,*(100*x for x in ownership),target['hp'],target['count'],target['ac']));counters['damage']+=1
    manifest=[]
    for name,kind in [('measured-days.csv.gz','days'),('measured-fields.csv.gz','fields'),('measured-damage.csv.gz','damage'),('measured-controlled.jsonl.gz','controlled')]:
        name=prefix+name;p=destination/name
        with p.open('rb') as f:digest=hashlib.file_digest(f,'sha256').hexdigest()
        manifest.append((name,counters[kind],p.stat().st_size,digest))
    write(destination/(prefix+'measured-files.csv'),['文件','数据行','字节','SHA256'],manifest)
    print(dict(counters),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--input',type=Path);p.add_argument('--label',default='complete')
    p.add_argument('--parents',action='store_true');q=p.parse_args()
    current=(HERE/'parity-run.json').is_file()
    default=TMP/'parity'/('shelves' if q.parents else 'production') if current else TMP/('final-shelves' if q.parents else 'final-production')
    main(q.input or default,q.label,q.parents)
