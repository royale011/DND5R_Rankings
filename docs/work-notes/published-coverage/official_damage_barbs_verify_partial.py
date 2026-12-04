"""Check a published intersection against original-format fixed choices and formation rows."""
import json
import math
from collections import defaultdict
from itertools import islice
from pathlib import Path
from tempfile import NamedTemporaryFile

from official_damage_atomic import replace
from official_damage_barbs_inputs import OUT,rows
from official_damage_barbs_handoff import file_hash
from dpr.resource_matrix.model import CN


def check():
    names=('official-barbs-dpr-full-ready-levels.csv.gz','official-barbs-dpr-compatible-ready-measured-profiles.csv.gz',
           'official-barbs-dpr-compatible-ready-formation-profiles.csv.gz')
    files=[OUT/n for n in names];before={f.name:file_hash(f) for f in files}
    levels={(r['身份'],r['等级'],r['分项']):r for r in rows(files[0])}
    forms=iter(rows(files[2]));sums=defaultdict(lambda:[[] for _ in range(10)])
    profile_fields=('条件未舍入%','本体贡献%','部署贡献%','N可归因%','own可归因%','N有效%','own有效%','稀少%','丰富%')
    level_fields=('查档用未舍入%','本体加权有效%','部署加权有效%',*profile_fields[3:])
    pn=fn=0;max_error=0.;max_forms=0.
    def equal(x,y):
        err=abs(x-y)
        if not math.isfinite(err) or err>2e-10:raise ValueError(('未能返算',x,y))
        return err
    for r in rows(files[1]):
        key=r['身份'],r['等级'],r['分项'];w=float(r['中央权重']);sub=sums[key];sub[0].append(w)
        for i,f in enumerate(profile_fields,1):sub[i].append(w*float(r[f]))
        count=int(r['非零部署场况数']);tickets=list(islice(forms,count))
        if len(tickets)!=count or len({v['部署条件'] for v in tickets})!=count:raise ValueError(('场况缺漏或重复',key,count))
        for v in tickets:
            if any(v[n]!=r[n] for n in ('身份','等级','分项','固定选择代码')):raise ValueError(('部署归属',key))
            equal(w,float(v['注册份额']))
        for n in ('中央出现率','稀少出现率','丰富出现率','极限出现率'):equal(math.fsum(float(v[n]) for v in tickets),1.)
        for n in profile_fields[:5]:
            max_forms=max(max_forms,equal(math.fsum(float(v['中央出现率'])*float(v[n]) for v in tickets),float(r[n])))
        pn+=1;fn+=count
    if next(forms,None) is not None:raise ValueError('多余的部署输入')
    for key,parts in sums.items():
        source=levels[key];v=[math.fsum(b) for b in parts];equal(v[0],1.)
        for i,f in enumerate(level_fields,1):
            n=float(source[f]);max_error=max(max_error,equal(v[i],n))
            if i>=4 and v[i]!=n:raise ValueError(('未舍入个人或环境字段逐位不一致',key,f,v[i],n))
    after={f.name:file_hash(f) for f in files}
    if before!=after:raise RuntimeError('读取过程中暂存表已被新一轮完整替换，请重试')
    result={'verified_cells':len(sums),'fixed_rows':pn,'formation_rows':fn,'other_ready_levels_at_read':len(levels)-len(sums),
            'compared_fixed_inputs_per_cell':len(level_fields),'exact_personal_and_scarcity_columns':6,
            'max_fixed_error_pp':max_error,'max_formation_error_pp':max_forms,'sha256':after}
    with NamedTemporaryFile(dir=OUT,delete=False,mode='w',encoding='utf8') as fp:
        temp=Path(fp.name);fp.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    replace(temp,OUT/'official-barbs-dpr-compatible-ready-validation.json')
    return result


if __name__=='__main__':print(check(),flush=True)
