  // Bind the two actual V12 watch IDs to the witnessed aisle, retiring
  // their routine patrol tickets while this short contact is under way.
  const sentries=['predators-guard','predators-partner'];
  for(const g of sentries)sceneEdges.push([g+'-post','east-aisle']);
  world('aisle-duty',CARD,ctx=>{
    need(sentries.every(g=>at(g)===g+'-post' && stages.get(g).phase==='routine'),
      'guard has a competing assignment');
    return {ok:true,apply:true,effects:sentries.map(g=>transfer(ctx,g,'east-aisle'))};
  },()=>{for(const g of sentries)stages.set(g,{phase:'aisle'});});
  timed(7500,'aisle-duty',CARD);
