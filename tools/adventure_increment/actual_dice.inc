// formation.attach installs an instance uniform() on each live die. A
// prototype watcher alone misses the addressed roll stream entirely.
function recordFormation(day, frame, bag) {
  assert.equal(frame.site,'1E');
  assert.equal(frame.arm,'post');
  const lanes=[day.r,...day.rd];
  assert.equal(new Set(lanes).size,5);
  const attached=[];
  const initiative=[];
  for(const [pool,die] of lanes.entries()){
    assert.ok(Object.hasOwn(die,'uniform'),'missing formation adapter');
    const raw=die.uniform;
    const watch=function(){
      assert.equal(this,die);
      const active=frame.active;
      const count=active?.counters[pool];
      const x=raw.call(this);
      const word=x*4294967296;
      assert.ok(Number.isInteger(word)&&word>=0&&word<4294967296);
      if(active){
        assert.equal(active.counters[pool],count+1);
        const key=['adventure/group/v1',frame.site,frame.seed,frame.scene,active.tag,pool,count];
        assert.equal(word,createHash('sha256').update(JSON.stringify(key)).digest().readUInt32LE());
        bag.push([frame.scene,active.tag,pool,count,word]);
        if(active.tag==='initiative')initiative.push([pool,count,word]);
      }else bag.push(['before',null,pool,null,word]);
      return x;
    };
    die.uniform=watch;
    attached.push(watch);
  }
  return ()=>{
    assert.ok([day.r,...day.rd].every((d,k)=>d===lanes[k]&&d.uniform===attached[k]),'dice source changed');
    assert.ok(initiative.length>0&&bag.length>=initiative.length,'empty formation stream');
    assert.deepEqual(initiative,frame.ledger.flatMap(row=>row.draws),'incorrect initiative transcript');
    return {draws:bag.length,initiative:initiative.length,stream:digest(bag)};
  };
}
