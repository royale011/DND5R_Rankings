  // The concession is concrete: end the attack on Kelson, tell the party
  // what she knows about the vault and leave with her own pendant.
  const face='warlock';
  const plan=options.approachPlan;
  const group=others.slice(0,3);
  function propose(id,v){
    if(id==='cleric'&&plan==='help')return v.attempts.find(is('support-terms'))??null;
    if(id===face)return v.attempts.find(is('offer-terms'))??null;
    if(id==='cleric'&&plan==='support'&&v.visible.enemies.some(e=>e.id==='phaia'&&!e.down&&!e.bloodied))
      return v.attempts.find(is('cast-sacred-flame',{target:'phaia'}))??null;
    return null;
  }
  const arrived=march(p,['area32','area31'],group,propose);
  // Honouring the offer has a real consequence even if a companion is
  // delayed. The speaker has no veto over the NPC's move on her own turn.
  for(let i=0;i<3&&!p.view('wizard').visible.laboratoryCeasefire;i++)p.waitRound();
  if(!p.view('wizard').visible.laboratoryCeasefire)return 'unsafe laboratory';
  const told=heard(p.view(face),'phaia');
  if(told&&!chooseOne(p,face,d=>d.adapterId==='report'&&d.to==='wizard'))return 'relay lost';
  if(!chooseOne(p,'cleric',is('cast-healing-word',{target:'kelson',route:'slot'})))return 'Kelson';
  if(!arrived)return 'laboratory companions';
  if(!told)return 'no bargain';
  if(!select(p,'wizard','interview',{target:'kelson'})||!heard(p.view('wizard'),'kelson'))return 'Kelson';
