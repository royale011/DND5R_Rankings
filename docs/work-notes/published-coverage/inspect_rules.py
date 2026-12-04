"""Print active source text or a compact feature ledger for one class or exact identity."""
import argparse
from library import catalogue,plain,registry,walk,load,ROOT
def main():
    p=argparse.ArgumentParser();p.add_argument('which');p.add_argument('--full',action='store_true');p.add_argument('--base',action='store_true');p.add_argument('--limit',type=int,default=230);p.add_argument('--scope',default='new')
    a=p.parse_args();ss,_,_=catalogue()
    for k,s in ss.items():
        if a.which not in ('*',s.cls,k,s.source,s.name):continue
        if a.base and not s.base:continue
        if a.scope=='new' and (s.group in ('官方','EGW对照','UA 映射') and s.source!='DnDBeyondDrops' or s.mapped):continue
        print(k, ' | '.join(f'{lv} {v["name"]}' for lv,v in s.features))
        if a.full:
            for lv,v in s.features:
                if v.get('entries'): print(' ',lv,v['name'],plain(v['entries'])[:a.limit])
if __name__=='__main__':main()
