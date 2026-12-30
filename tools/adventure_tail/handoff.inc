const delta=await load('choice');
const {guard,rewrite,project,revalue,clearTrail}=await load('twin');
function observer(p) {
  clearTrail();
  if(!watch)return p;
  const view=(id,v)=>{
    if(id!==C||!proof.offered||proof.reason)return v;
    ++proof.reads;
    return guard(v,grade,7-grade,reason=>{proof.reason??=reason;});
  };
  return {...p,view:(id,...args)=>view(id,p.view(id,...args)),
    turn:(id,fn,...args)=>p.turn(id,v=>fn(view(id,v)),...args)};
}
// common entry
function play(q,r,active){
  grade=r;watch=active;
  const mode='parent';
  delta.begin(mode,q.seed);
  let record=trial(q);
  let changed=null;
  if(record.unbound){
    assert(!proof.offered&&q.returnGroup.kind==='link'&&q.detail.kind==='Wight'&&q.seed===12&&q.level===9);
    const denied=record;
    const old=delta.close();
    delta.begin(mode,q.seed);
    record=trial({...q,returnGroup:q.detail});
    const encounter=record.boundary.find(v=>v.kind==='return-check');
    assert(encounter&&encounter.level<2&&encounter.at===denied.trigger);
    const before=rows=>rows.filter(z=>z.at<encounter.at);
    assert.deepEqual(before(record.branch),before(denied.before));
    changed={at:encounter.at,level:encounter.level,from:'link',to:'Wight',tests:old.tests};
  }
  const journal=delta.close();
  if(proof.offered===1){
    proof.tail=performance.now()-proof.fork;
    delete proof.fork;
  }
  return {q,record,journal,changed};
}
for (const {q,mode,folder} of JSON.parse(raw)){
  const shared=mode!=='direct';
  const rank=mode==='reverse'?4:3;
  const one=play(q,rank,shared);
  const note=proof;
  assert(note.offered<=1);
  const alternative=following;
  const other=shared && !note.offered ? one :
    shared && alternative ? {...one,record:alternative} : play(q,7-rank,false);
  if(note!==proof)note.secondTail=proof.tail??null;
  note.kind=!shared?'control':!note.offered?'same':alternative?'joint':'replay';
  send(folder+'/'+rank+'.gz',one);
  send(folder+'/'+(7-rank)+'.gz',other);
  console.log(JSON.stringify(note));
}
