"""Summarize effective prepared state, every real gear/window and the four-seat schema."""
import csv,gzip,json,time
from pathlib import Path
from collections import defaultdict
from barbs_inputs import WORK,packed
from barbs_projection import writer
from library import write

def run():
    maps=defaultdict(list);examples={};accept={}
    cols=['原参照路径','实际身份','实际等级','日','准备窗口','装备档','当天窗口','官方装备权重','原扩展装备权重','官方实际可施放比例','原扩展实际可施放比例','选卡物理不同占比','具体不同字段及占比']
    for lv in range(1,21):
        f=WORK/'fixed-roster'/f'L{lv}.json.gz'
        while not f.is_file():time.sleep(20)
        p=packed(f)
        while 'selective' not in p['groups']:
            time.sleep(15);p=packed(f)
        for row in p['rows']:
            group,job,l,di,window,gear,active,w,w2,official,expanded,diff,names=row
            if abs(w-w2)>1e-12:raise ValueError(('固定物品档权重改变',group,lv,w,w2))
            if job in ('Ref','Guard','Guide'):
                if abs(diff)>1e-12:raise ValueError(('其他固定参照也不同',group,lv,job,names))
            elif job=='Bard':
                if set(names)-{'known','releasable','prepared'}:raise ValueError(('固定后援需核实新的有差字段',group,lv,di,window,gear,row))
            if active and w>0:maps[group,lv,job].append(row)
        for entry in p.get('patterns',[]):
            sign=entry['name'],tuple(entry['off']),tuple(entry['pub'])
            examples.setdefault(sign,lv)
        accept[lv]=p
    with writer('barbs-fixed-roster.csv.gz',cols) as save:
        for p in accept.values():
            for row in p['rows']:save(row[:-1]+[json.dumps(row[-1],ensure_ascii=False,sort_keys=True)])
    summaries=[]
    for (group,lv,job),rows in sorted(maps.items()):
        keyed={r[3] for r in rows}
        fields=sorted({k for r in rows for k in r[-1]})
        values=[sum(r[i]*r[7] for r in rows)/len(keyed) for i in [9,10,11]]
        summaries.append((group,lv,job,*values,','.join(fields)))
    write('barbs-fixed-roster-levels.csv',['输入来源','等级','座位或共享主体','官方本阶段持有比例','该域原持有比例','同一选卡位置实值差异','变化字段'],summaries)
    with writer('barbs-fixed-roster-spells.csv.gz',['首见等级','字段','官方人物值','原扩展人物值']) as save:
        for (k,x,y),lv in sorted(examples.items()):save([lv,k,' | '.join(x),' | '.join(y)])
    print('20个实际等级',len(summaries),sum(len(p['rows']) for p in accept.values()),flush=True)

if __name__=='__main__':run()
