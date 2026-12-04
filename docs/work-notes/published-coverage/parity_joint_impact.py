"""Project only the verified absolute panel deltas through the ordinary two-party coefficients."""
from collections import Counter,defaultdict
from model_scores import HERE,TMP,AXES,CASES,WEIGHTS,read,write,readzip,pair
from library import catalogue

def main():
    rows=read(HERE/'parity-joint-skill-cells.csv.gz');src=catalogue()[0];by=defaultdict(lambda:[0,0,0]);levels={};status=Counter()
    for r in rows:
        g,k,lv=r['来源组'],r['身份'],int(r['等级']);j,case=int(r['axis']),int(r['case'])
        before,after=float(r['旧绝对达成率']),float(r['新绝对达成率'])
        refkey=g,lv
        if refkey not in levels:
            cand=[TMP/'parity-joint-controls'/g/'legacy',TMP/'parity'/g/'legacy',
                  TMP/('final-production' if g=='production' else 'book-parents')/'legacy']
            for d in cand:
                file=d/f'level-{lv}.json.gz'
                if not file.exists():continue
                obj=readzip(file)
                if k not in obj or not {'Ref','Bard'}<=obj.keys():continue
                levels[refkey]=(file,obj);break
            if refkey not in levels:raise ValueError(('no common fixed controls',g,lv))
        f,data=levels[refkey];n=data.get(k)
        if n:
            v=n['panel'][j][case];state='旧确认' if abs(v-before)<1e-8 else '新确认' if abs(v-after)<1e-8 else '另有受控题修正'
            status[(g,state)]+=1
        b,h=(data[q]['panel'][j][case] for q in ('Ref','Bard'))
        x,y=pair(before,b,h),pair(after,b,h)
        t=1+sum(lv>=m for m in (5,11,17))
        cap=src[k].limit if k in src else 20
        lo,hi=((1,4),(5,10),(11,16),(17,20))[t-1]
        coefficient=WEIGHTS[AXES[j]]*CASES[case]/(2*(min(hi,cap)-lo+1))
        pos=by[g,k,t];pos[2]+=1
        for i in (0,1):pos[i]+=(y[i]-x[i])*coefficient
    write('parity-joint-skill-impact.csv',['组','身份','Tier','混合席净增差pp','固定诗人席净增差pp','两队等权席位净增差pp','有变化的逐级绝对题格'],
          ((g,k,t,m,b,(m+b)/2,n) for (g,k,t),(m,b,n) in sorted(by.items())))
    print(len(by),status)
    print(sorted(((s[0]+s[1],k) for k,s in by.items()),reverse=True)[:3])

if __name__=='__main__':main()
