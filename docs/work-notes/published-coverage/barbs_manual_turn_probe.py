"""Probe reaction refresh timing within the two separate workshop rooms."""
import os,subprocess,shutil
from barbs_named_engine import BASIC,build
from barbs_fixed_service import FIXROOT,ORIGINAL
from barbs_inputs import packed
from library import write

def run():
    base=build(BASIC);place=FIXROOT/'turn-window-audit';alt=place/'individual'
    place.mkdir(parents=True,exist_ok=True);shutil.copytree(base,alt,dirs_exist_ok=True)
    p=alt/'tier-adventure-days/trial/high.mjs';s=p.read_text('utf8')
    before='    encounterTick(d);\n    for(const i of d.choices(body)){'
    after='    const prior=d.party.map(a=>a.react);encounterTick(d);\n    for(let j=0;j<prior.length;j++)d.party[j].react=prior[j];\n    for(const i of d.choices(body)){d.party[i].react=true;'
    assert s.count(before)==1;s=s.replace(before,after)
    at=s.index('function workshop(d)');end=s.index('function relicChase(d)',at);part=s[at:end];old='for(const i of d.choices(front)){';assert part.count(old)==1
    p.write_text(s[:at]+part.replace(old,old+'d.party[i].react=true;')+s[end:],encoding='utf8')
    checks=[]
    for lv in (17,20):
        pairs=[]
        for title,engine in [('group',base),('own',alt)]:
            out=place/title/f'L{lv}';key='Ref|Bard|Cleric|Fighter|Paladin|Rogue|Sorcerer|Wizard'
            cmd=['node',str(engine/'tier-adventure-days/trial/roll.mjs'),f'levels={lv}','days=18','keys='+key,'n=128','screen=24','run='+str(out)]
            subprocess.run(cmd,env={**os.environ,'DND5R_TRIAL_CACHE':str(ORIGINAL),'DND5R_BARBS':'on'},check=True,capture_output=True)
            pairs.append({(r['key'],r['shell']):r for r in packed(out/f'level-{lv}.json.gz')['rows']})
        for key,a in pairs[0].items():
            b=pairs[1][key];checks.append((lv,*key,a['policy'],b['policy'],a['means'][0],b['means'][0],b['means'][0]-a['means'][0],max(abs(x-y) for x,y in zip(a['means'][:6],b['means'][:6])),b['observedSCC'][0]+b['observedSCC'][1]-a['observedSCC'][0]-a['observedSCC'][1]))
    write('barbs-workshop-reaction-window.csv',['级','身份','队伍','按组策略','按个人策略','原完成率','按个人完成率','变化','六项最大绝对差','总施放数变化'],checks)
    print(len(checks),sum(abs(r[-3])>1e-10 for r in checks),max(abs(r[-3]) for r in checks),sum(abs(r[-1]) for r in checks))
if __name__=='__main__':run()
