"""Replace measured families by source key without sharing an integer profile ID between files."""
from pathlib import Path
from collections import Counter
import argparse,json
from library import TMP,HERE,write,stable,load,SUCCESSORS
from prepare import readzip,writezip
def update(base,patch,part,levels,keys):
    results=[]
    for lv in levels:
        old=base/part/f'level-{lv}.json.gz';changed=patch/part/f'level-{lv}.json.gz'
        d=readzip(old);new=readzip(changed)
        if part=='legacy':
            for k in list(d):
                if k.removesuffix(' [关联出版物]') in SUCCESSORS:del d[k]
            rows={k:v for k,v in new.items() if k.removesuffix(' [关联出版物]') in keys}
            d.update(rows);writezip(old,d);results.append((lv,len(rows)));continue
        for k in list(d['families']):
            if k.removesuffix(' [关联出版物]') in SUCCESSORS:del d['families'][k]
        lookup={stable(p):i for i,p in enumerate(d['profiles'])};affected=0
        def map_id(i):
            p=new['profiles'][i];h=stable(p);ix=lookup.get(h)
            if ix is None:ix=len(d['profiles']);d['profiles'].append(p);lookup[h]=ix
            return ix
        for k,family in new['families'].items():
            if k.removesuffix(' [关联出版物]') not in keys:continue
            d['families'][k]=[[[[[map_id(i) for i in ids],w] for ids,w in gear] for gear in window] for window in family]
            affected+=1
        writezip(old,d);results.append((lv,affected))
    print(part,results)
if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--base',type=Path,default=TMP/'release');cli.add_argument('--patch',type=Path,default=TMP/'latest')
    cli.add_argument('--keys',nargs='+');cli.add_argument('--book-updates',choices=('subjects','parents'));cli.add_argument('--part',choices=('profiles','legacy'),default='profiles')
    cli.add_argument('--levels',nargs='+',type=int,default=list(range(1,21)));a=cli.parse_args()
    ids=set(a.keys or ())
    if a.book_updates:
        from book_updates import selected
        from book_parents import PREFIX
        ids.update(k for k in selected() if k.startswith(PREFIX)==(a.book_updates=='parents'))
    if not ids:cli.error('请指定已核对的输入身份')
    update(a.base,a.patch,'' if a.part=='profiles' else a.part,a.levels,ids)
