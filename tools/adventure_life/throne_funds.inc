  const ledger=[],effects=[],decisions=[];
  const life=hero.features.includes("Disciple of Life"), sup=hero.features.includes("Supreme Healing");
  const blessed=hero.features.includes("Blessed Healer"), preserve=hero.features.includes("Preserve Life");
  const grant=(spell,via)=>hero.grants.find(g=>g[0]===spell&&g[1]===via);
  const remaining=hero.slots.slice();
  let channel=hero.channel,cooldown=entryWait,tempAbsorbed=0;
  let sawWard=false, observedNewTurn=false,harmed=0,storm=0;
  const cooldownFaces=[];
  const initiallyReady=entryWait===0;
  const allowed=(name,via)=>{
    if(via==='channel')return !!(channel>0&&((name==='Preserve Life'&&preserve)||name==='Divine Spark'));
    const g=grant(name,via);
    if(!g)return false;
    if(via==='slot')return remaining[g[2]-1]>0;
    return cooldown===0&&(via==='intervention'||via==='grand'&&allowGrand);
  };
  const pay=(spell,via,target,blocked=false)=>{
    assert.ok(!reserve&&allowed(spell,via));
    const g=grant(spell,via);
    const level=g?.[2]??0, prior=[remaining[level-1]??null,channel,cooldown];
    if(via==='channel')channel--;
    else if(via==='slot'){if(!blocked)remaining[level-1]--;}
    else{
      assert.equal(cooldown,0);
      if(via==='grand'){
        // A separate address. Taking this choice never advances ordinary damage, boss or initiative dice.
        cooldownFaces.push(die(HERO,70,4),die(HERO,70,4));cooldown=cooldownFaces[0]+cooldownFaces[1];
      }else{assert.equal(via,'intervention');cooldown=1;}
    }
    ledger.push([turn,spell,via,target,blocked,level,prior,[remaining[level-1]??null,channel,cooldown],g?.[4]??spell]);
    records.push(['cost',ledger.at(-1)]);
    return level;
  };
  if(!reserve){
    // Existing two unopposed actions before contact. The characters have not observed the enemy's spell denial or area threat yet.
    if(allowed('Aid','slot')){
      pay('Aid','slot',[0,1,HERO]);
      for(const i of [0,1,HERO]){members[i].max+=20;members[i].hp+=20;}
    }
    if(allowed('Death Ward','slot')){pay('Death Ward','slot',HERO);priest.ward=true;}
  }
  for(const a of members)a.temp=0;
