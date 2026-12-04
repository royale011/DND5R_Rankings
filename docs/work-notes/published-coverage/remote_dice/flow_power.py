"""Read the running Z13 user daemon and temporarily set the documented ordinary AC limits."""
import argparse,json,re
from datetime import datetime,timezone
from flow_host import HERE,WORK,LOCK,remote,state

def text(args):return remote(args).stdout.decode('utf8').strip()

def overrides(state):
    return {v.strip().lower() for v in state['override'].split(',') if v.strip().lower() not in ('','none')}

def other_tuning(state):
    current=overrides(state)-{'tdp'}
    result={'overrides':sorted(current)}
    if 'fan curve' in current:
        report=text(['z13ctl-plus','fancurve','--get'])
        points=re.findall(r'^\s*(\d+)°C:\s*(\d+)/255\b',report,re.M)
        mode=re.search(r'\bmode:\s*([^,\n]+)',report)
        if len(points)!=8 or not mode:raise ValueError('Cannot identify the active independent fan curve')
        result['fan_mode']=mode[1].strip();result['fan_curve']=[[int(t),int(pwm)] for t,pwm in points]
    if 'undervolt' in current:result['undervolt']=text(['z13ctl-plus','undervolt','--get'])
    return result

def inspect():
    report=text(['z13ctl-plus','status']);get=text(['z13ctl-plus','tdp','--get'])
    watts=[int(v) for v in re.findall(r':\s*(\d+)\s*$',get,re.M)]
    if len(watts)!=5:raise ValueError('unexpected installed TDP readback: '+get)
    return {'host':text(['hostname']),'ac':text(['cat','/sys/class/power_supply/AC0/online'])=='1',
            'watts':watts,'profile':text(['z13ctl-plus','profile','--get']),'report':report,
            'presets':text(['z13ctl-plus','preset','list']),'version':text(['z13ctl-plus','--version']),
            'override':re.search(r'^Overrides:\s*(.+)$',report,re.M)[1].strip()}

def publish(record):
    def brief(q):return {k:q[k] for k in ('host','ac','watts','profile','override','presets','version')}
    daemon=json.loads((WORK/'power.json').read_text('utf8')) if (WORK/'power.json').exists() else {}
    public={'设备':'NERO-FLOW','固件档位':'balanced','取值顺序':['PL1/SPL','PL2/sPPT','PL3/fPPT','APU sPPT','Platform sPPT'],
        '原设置':brief(record['before']),'TDP应用命令':'z13ctl-plus tdp --set 75 --pl2 93 --pl3 93','应用后':brief(record['after']),
        '标准档守护权限结果':daemon.get('message',''),'TDP命令退出码':record['code'],'本次覆盖仍在使用':record['active'],
        '核对命令':['z13ctl-plus tdp --get','z13ctl-plus profile --get','z13ctl-plus status','z13ctl-plus preset list'],
        '恢复命令':'z13ctl-plus tdp --reset','来源说明':'该工具的 stock 恢复会保留当前其他覆盖，原 Plugged In 使用 stock TDP。',
        '本机复原入口':'py -3.12 -B -X utf8 docs/work-notes/published-coverage/remote_dice/flow_power.py restore',
        '采集UTC':record['captured']}
    if 'restorationReadback' in record:public.update({'恢复后':brief(record['restorationReadback']),'逐项恢复原值':record['restored']})
    if 'retainedTuning' in record:public['恢复 TDP 时保留的独立设置']=record['retainedTuning']
    (HERE/'remote-power-receipt.json').write_text(json.dumps(public,ensure_ascii=False,indent=2)+'\n','utf8')

def main(action):
    p=WORK/'z13-power.json'
    if action=='report':publish(json.loads(p.read_text('utf8')));return
    old=inspect()
    if action=='inspect':print(json.dumps(old,ensure_ascii=False));return
    if action=='enable':
        if p.exists():
            previous=json.loads(p.read_text('utf8'))
            if previous.get('active') or previous.get('attempted') and not previous.get('restored'):
                print('already checked',previous.get('active'),old['watts']);return
        if old['host']!='NERO-FLOW' or not old['ac'] or 'tdp' in old['override'].lower():raise RuntimeError('AC stock TDP required to restore the exact pre-test override state')
        cli=text(['z13ctl-plus','tdp','--help'])
        if 'capped at 75W by default' not in cli or '93W without --force' not in cli or '--reset' not in cli:
            raise RuntimeError('unrecognized installed normal limits')
        record={'before':old,'requested':[75,93,93,93,93],'attempted':True,'active':False,'captured':datetime.now(timezone.utc).isoformat()}
        state(p.name,record)
        result=remote(['flock','-x','-w','5',LOCK,'z13ctl-plus','tdp','--set','75','--pl2','93','--pl3','93'],checked=False)
        now=inspect()
        record.update(code=result.returncode,stdout=result.stdout.decode('utf8','replace'),stderr=result.stderr.decode('utf8','replace'),
                      after=now,active=now['watts']!=old['watts'] or now['override']!=old['override'])
        state(p.name,record);publish(record)
        print('AC',now['ac'],'CLI',result.returncode,'PPT',now['watts'],'overrides',now['override'])
        if result.returncode:print(record['stderr'][:240])
        return
    record=json.loads(p.read_text('utf8'))
    if not record.get('active'):print('no active task override');return
    if old['watts']==record['before']['watts'] and old['profile']==record['before']['profile'] and 'tdp' not in overrides(old):
        record.update(restored=True,active=False,restorationReadback=old)
        state(p.name,record);publish(record);print('already restored',old['watts']);return
    if (not old['ac'] or old['profile']!=record['after']['profile'] or old['watts']!=record['after']['watts'] or
            old['presets']!=record['after']['presets'] or 'tdp' not in overrides(old)):
        raise RuntimeError(f"settings changed outside this trial: {old['watts']}, {old['override']}")
    retained=other_tuning(old)
    r=remote(['flock','-x','-w','8',LOCK,'z13ctl-plus','tdp','--reset'],checked=False)
    now=inspect();after_tuning=other_tuning(now)
    restored=(r.returncode==0 and now['watts']==record['before']['watts'] and 'tdp' not in overrides(now) and
              now['profile']==old['profile'] and now['presets']==old['presets'] and after_tuning==retained)
    record.update(restored=restored,active=not restored,restorationCode=r.returncode,restorationReadback=now,
                  retainedTuning={'before_reset':retained,'after_reset':after_tuning})
    state(p.name,record);publish(record);print('restored',restored,now['watts'],now['override'])
    if not restored:raise RuntimeError('the daemon and original firmware limits have not yet been confirmed')
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('action',choices=['inspect','enable','restore','report']);main(p.parse_args().action)
