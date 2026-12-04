"""Canonical finite reaction stocks for identical physical dice, after all RPG costs are paid."""
OFFICIAL='caa303dfb63e0873df54780efe31bb222962357d0f93424965773a56a9fe8408'
EXPANDED='34149ac4a07638b85660e989a5885fff94dd4671633f749212c3bd91107594b7'


def normalize(job):
    """Rename interchangeable reaction counters in the certified SCC simulator.

    Every counter uses the same SCC roll and grant. Only counters 0 and 1
    have an additional reset on a real new-owner-turn event. The physical
    recipient, positions, purchases and multiple real reactors are retained.
    """
    events=job['turns'];single=len(events);original=[];mask=0;resets=0
    for tr in events:
        for event in tr:
            if event.get('newOwnerTurn'):resets+=1
            for tag in ('scc','sccBurn'):
                if tag not in event:continue
                profile=event[tag]
                if not isinstance(profile,dict) or profile.keys()!={'mask','stock'}:return job
                m=profile['mask'];stock=profile['stock']
                if type(m) is not int or not 0<=m<16 or len(stock)!=4:return job
                if any(type(x) is not int or x<0 for x in stock):return job
                original.append((event,tag,profile));mask|=m
    if not original:return job
    active=[i for i in range(4) if mask&(1<<i)]
    # Slot order is significant when two actors may be eligible on one roll.
    # Retain the order for all future calls within this complete job.
    if resets:
        shift={i:i for i in active if i<2};helpers=[i for i in active if i>=2]
        shift.update((old,2+j) for j,old in enumerate(helpers))
    else:shift={old:j for j,old in enumerate(active)}
    changed={}
    for event,tag,profile in original:
        counts=[0]*4;newmask=0
        for i,j in shift.items():
            counts[j]=min(profile['stock'][i], single+(resets if i<2 else 0))
            if profile['mask']&(1<<i):newmask|=1<<j
        if newmask==profile['mask'] and counts==profile['stock']:continue
        replacement=changed.setdefault(id(event),dict(event))
        replacement[tag]={'mask':newmask,'stock':counts}
    if not changed:return job
    return {**job,'turns':[[changed.get(id(e),e) for e in tr] for tr in events]}


def approved(physics):
    import csv,hashlib,inspect
    from official_damage_barbs_inputs import HERE,OUT
    if physics not in (OFFICIAL,EXPANDED):return False
    path=next((folder/'official-barbs-dpr-dice-alias-controls.csv' for folder in (OUT,HERE)
               if (folder/'official-barbs-dpr-dice-alias-controls.csv').is_file()),None)
    if path is None:return False
    rule=hashlib.sha256(inspect.getsource(normalize).encode()).hexdigest()
    with path.open(encoding='utf-8-sig',newline='') as f:
        checked={int(r['每例独立样本']) for r in csv.DictReader(f) if r['骰核SHA256']==physics and
                 r.get('归并规则SHA256')==rule and r['原完整物理结果SHA256']==r['规范化完整物理结果SHA256'] and int(r['计划数'])>=160}
    if checked!={256,8192}:return False
    paid=set()
    for actual in path.parent.glob('official-barbs-dpr-dice-alias-routes-*.csv'):
        with actual.open(encoding='utf-8-sig',newline='') as f:
            proofs=list(csv.DictReader(f))
        if {int(r['样本']) for r in proofs}>={256,8192} and all(r['原全部结果SHA256']==r['归并全部结果SHA256'] for r in proofs):
            paid.update(r['已准备银光'] for r in proofs)
    return paid=={'True','False'}


class SameDice:
    """Only canonicalize tickets that were missing from the original physical cache."""
    def __init__(self,store,stream):
        self.store=store;self.stream=stream;self.counts=[0,0,0,0]

    def __call__(self,work,n,seed):
        import hashlib,json
        prefix=f'{n}/{seed}/'.encode();roll=[];refs=[];unique={}
        for job in work:
            if not any('scc' in e or 'sccBurn' in e for tr in job['turns'] for e in tr):
                refs.append(('direct',len(roll)));roll.append(job);continue
            canon=normalize(job)
            encoded=json.dumps(canon,sort_keys=True,separators=(',',':')).encode()
            key=hashlib.blake2b(prefix+encoded,digest_size=16).digest()
            unique[key]=canon;refs.append(('alias',key))
        if not unique:return self.stream(work,n,seed)
        result={k:self.store.values[k] for k in unique if k in self.store.values}
        needed={k for k in unique if k not in result}
        for db in self.store.priors:
            remaining=list(needed)
            for start in range(0,len(remaining),500):
                group=remaining[start:start+500];marks=','.join('?' for _ in group)
                for k,v in db.execute(f'SELECT h,v FROM dice WHERE h IN ({marks})',group):
                    result[k]=json.loads(v);needed.remove(k)
        keys=sorted(needed);before=len(roll);roll.extend(unique[k] for k in keys)
        values=self.stream(roll,n,seed) if roll else []
        new={k:values[before+i] for i,k in enumerate(keys)}
        if new:
            with self.store.db:
                self.store.db.executemany('INSERT OR IGNORE INTO dice VALUES (?,?)',
                      [(k,json.dumps(v,separators=(',',':'))) for k,v in new.items()])
        result.update(new);self.store.values.update(result)
        metrics=(len(work),len(work)-before,len(unique),len(keys))
        self.counts=[a+b for a,b in zip(self.counts,metrics)]
        return [values[ref] if tag=='direct' else result[ref] for tag,ref in refs]

    def close(self):
        if not self.counts[0]:return
        with self.store.db:
            self.store.db.execute('CREATE TABLE IF NOT EXISTS scc_alias_stats(input INTEGER, eligible INTEGER, unique_jobs INTEGER, projected INTEGER)')
            self.store.db.execute('INSERT INTO scc_alias_stats VALUES (?,?,?,?)',self.counts)
