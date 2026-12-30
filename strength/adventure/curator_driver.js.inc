  const planDoor=x.expedition.detour;
  const firstReading=close+(planDoor.trade?84:0);
  let reading=false;
  const studyWhenReady=()=>{
    if(planDoor.study&&!reading&&p.now()>=firstReading){
      assert.ok(p.now()+60<=7470);
      begin(traveler,'read-roster');reading=true;
    }
  };
  while(!p.stopped()){
    studyWhenReady();
    if(!take(p,guide,'prepare-exit'))break;
  }
  assert.ok(!p.stopped());
  if(planDoor.study&&!reading){
    p.wait(firstReading);
    studyWhenReady();
  }
  assert.equal(reading,planDoor.study);
  p.wait(7470);
  assert.ok(take(p,traveler,'stage-aisle'));
  while(take(p,traveler,'hide-before-door')){}
  p.wait(7494);
  assert.ok(take(p,traveler,'unlock-gallery'));
  assert.equal(p.now(),7500);
