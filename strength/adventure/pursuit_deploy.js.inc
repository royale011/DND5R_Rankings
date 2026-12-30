  if(q.method==='linked'||q.method==='rally') {
    // Separate turn to pocket the scrap after clearing the workshop approach.
    // The wizard returns to the workbench already visited in 11a.
    h.waitOutside(12);
    prefix.shard=h.collect();
    h.waitOutside(6);
  }
  if(q.border){
    // This arm requires the group to be able to see the last clear alcove
    // and navigate the passage. The entire scouting party stays together.
    round('wizard',()=>{
      prefix.border={at:now(),id:perform('wizard','border-route',d=>d.rank===8),
        group:['wizard','cleric','warlock'],distance:q.deploy,visibility:30};
    });
    h.waitOutside(6*Math.ceil(q.deploy/pace));
    prefix.border.end=now();
    assert.ok(now()-prefix.border.at<28800);
  }else{
