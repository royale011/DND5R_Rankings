"""Adopt only definitive strict-reaction day coordinates of the 13 signed base classes.

The peer archive contains a paid-primary mixture plus separate named endpoints.
Restore the raw unpaid side, edit the genuinely changed mode-on endpoint, and
mix once. Ordinary NPC/referee geometry and all local qualification questions
are separately certified.
"""
import argparse,hashlib,json,os,time,zipfile
from collections import Counter
from pathlib import Path
from library import HERE,TMP,CORE,read,write
from prepare import readzip,writezip
from run_trial import digest
from parity_peer_inputs import WORK,WHO,MANIFEST,ARCHIVE,public,frozen_packet,from_archive,load,standard,add_stats
from parity_peer_results import dump,threshold_table
from parity_peer_strict import workshop,local_inputs

SOURCE=TMP/'barbs/official-reaction-guard/base'
PAID='@paid-drops'
def one(lv):
    base=SOURCE/f'L{lv}';p=base/'guard.json.gz';proof=json.loads((base/'receipt.json').read_text('utf8'))
    assert digest(p)==proof['sha256'];raw=readzip(p)
    assert raw['engine']==proof['engine'] and raw['count']==proof['checked']
    name=f'level-{lv}.json.gz';prev=frozen_packet('source/standard/'+name)
    original=frozen_packet('standard/'+name);out=[list(row) for row in prev]
    idx={(v[1],v[2],v[3]):i for i,v in enumerate(out) if v[0]=='day'}
    active=set(k[1] for k in idx);_,weights=add_stats();rows=[];up=Counter();touched=set()
    for j,records in enumerate(raw['days']):
        eligible={}
        for code,v in records.items():
            key,di,sh=code.rsplit('|',2);di,sh=int(di),int(sh)
            if 'on' not in v:continue
            up['allOn']+=1
            if di in active and (key in CORE or key=='Ref' or key.removesuffix(PAID) in CORE):
                up['onWithQualifiedDay']+=1;eligible[key,di,sh]=v['on']['means'][:6]
        for di in sorted(active):
            for sh in (0,1):
                raw_values={}
                for k in ('Ref',*CORE):
                    prior=prev[idx[k,di,sh]][4+j]
                    ppaid=weights.get(k,0) if (k+PAID,di,sh) in idx else 0.
                    extra=prev[idx[k+PAID,di,sh]][4+j] if ppaid else prior
                    initial=prev[idx['Bard@fixed',di,sh]][4+j] if k=='Bard' else [
                        (x-ppaid*y)/(1-ppaid) if ppaid else x for x,y in zip(prior,extra)]
                    native=eligible.get((k,di,sh),initial);bought=eligible.get((k+PAID,di,sh),extra)
                    merged=[(1-ppaid)*x+ppaid*y for x,y in zip(native,bought)] if ppaid else native
                    raw_values[k]=merged
                    if k=='Bard':raw_values['Bard@fixed']=native
                    if ppaid:raw_values[k+PAID]=bought
                ref=raw_values['Ref'][0]
                for k,means in raw_values.items():
                    ix=idx[k,di,sh];was=prev[ix][4+j]
                    if abs(means[0]-was[0])>1e-12:
                        touched.add((k,di,sh,j));out[ix][4+j]=means
                    if k not in WHO:continue
                    oldr=prev[ix][6][j];net=100*(means[0]-ref);older=100*(was[0]-oldr)
                    rows.append((lv,k,di,sh,j,was[0],means[0],oldr,ref,older,net,abs(net-older)>1e-10))
                    if abs(ref-oldr)>1e-12:
                        out[ix][6]=list(out[ix][6]);out[ix][6][j]=ref
    changed={}
    if touched:
        target=WORK/'source/standard'/name;writezip(target,out);changed['source/standard/'+name]=target.read_bytes()
        new_day=[]
        for k,di,sh,v in original['day']:
            ix=idx[k,di,sh];who=out[ix];ref=out[idx['Ref',di,sh]]
            updated=50*(who[4][0]-ref[4][0]+who[5][0]-ref[5][0]);new_day.append([k,di,sh,updated])
        norm=WORK/'standard'/name;writezip(norm,{**original,'day':new_day});changed['standard/'+name]=norm.read_bytes()
        rc=norm.with_name(f'level-{lv}.receipt.json');r=json.loads(rc.read_text('utf8'));r.update(result=digest(norm),endpoint=digest(target),strictGuard=digest(p))
        dump(rc,r);changed['standard/'+rc.name]=rc.read_bytes()
    return {'lv':lv,'source':str(p.relative_to(TMP)),'sha256':digest(p),'receipt':digest(base/'receipt.json'),
        'engine':proof['engine'],'checked':proof['checked'],'flaggedOn':up['allOn'],'flaggedOnInUse':up['onWithQualifiedDay'],
        'qualifiedPhysicalCoordinatesChanged':len(touched),'meanSeatCoordinatesChanged':sum(r[-1] for r in rows)},rows,changed

def main(wait):
    while not all((SOURCE/f'L{lv}/receipt.json').is_file() for lv in range(1,21)):
        if not wait:raise FileNotFoundError('some guarded official levels await both independent confirmations')
        time.sleep(20)
    original=public();records=[];details=[];replace={}
    for lv in range(1,21):
        cert,vals,changes=one(lv);records.append(cert);details+=vals;replace.update(changes)
    write('parity-peer-final-standard-reactions.csv.gz',['等级','身份','双岗日','队伍','独立确认','原本人完成率','新本人完成率','原替补完成率','新替补完成率','原席位净增pp','最新席位净增pp','是否影响这一确认的席位净增'],details)
    if replace:
        dst=ARCHIVE.with_suffix('.pending');files=dict(original['files'])
        with zipfile.ZipFile(ARCHIVE) as old,zipfile.ZipFile(dst,'w',zipfile.ZIP_DEFLATED,compresslevel=4) as newer:
            for n in files:
                raw=replace[n] if n in replace else old.read(n)
                newer.writestr(n,raw);files[n]=hashlib.sha256(raw).hexdigest()
        os.replace(dst,ARCHIVE);dump(MANIFEST,{**original,'sha256':digest(ARCHIVE),'files':files})
        public.cache_clear();load.cache_clear();standard.cache_clear()
        threshold_table([(int(r['等级']),r['场景']) for r in read(HERE/'parity-peer-data-coverage.csv')])
    for lv in range(1,21):
        x=from_archive(lv)['day'];selected=[r for r in details if r[0]==lv]
        for (k,di,sh),v in x.items():
            expected=sum(r[10] for r in selected if r[1:4]==(k,di,sh))/2
            assert abs(v-expected)<1e-9,(lv,k,di,sh,v,expected)
    checked=HERE/'parity-peer-final-trigger-checks.json';summary=json.loads(checked.read_text('utf8'))
    summary.update(standardGuards=records,qualifiedStandardRows=len(details),twoConfirmationQualifiedChanges=sum(r[-1] for r in details),
                   actualMemberReplacements=list(replace),finalPeerArchive=digest(ARCHIVE),
                   publishedSparseCheckSHA256=digest(HERE/'parity-peer-final-standard-reactions.csv.gz'))
    dump(checked,summary)
    print(len(details),'standard qualification/rep rows;',sum(r[-1] for r in details),'changed;',len(replace),'changed archive members;',digest(ARCHIVE),flush=True)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--wait',action='store_true');args=p.parse_args();main(args.wait)
