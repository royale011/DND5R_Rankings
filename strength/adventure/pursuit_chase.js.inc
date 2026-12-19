  // Session zones separate the actual two destinations even where the
  // previous local movement model used one common internal stop label.
  const site=id=>c.session.position(id).at;
  const arrived=id=>site(id)==='11a';
  const landing=id=>site(id)===SAFE;
  const stable=id=>!actor(id).dead&&(actor(id).hp>0||actor(id).stable);
  const bell=watch(c.plan.clock);
  let sawExit=false, pursuitFront=0, closing=false, observedNorth=false;
  let offset=0, stood=false, lastPursuit=-1;
  const southern=id=>site(id)==='passage-13'||landing(id);
  const position=id=>landing(id)?20+c.plan.tail:20+(aid.progress.get(id)??0);
  const quarry=()=>c.roster.filter(southern).map(id=>({id,dead:!!actor(id).dead,place:position(id)}));
  const ordinary=()=>world().spirit!=='shell'&&world().shell.hp>0;
  const following=()=>ordinary() && c.plan.chase && sawExit;
  const danger=()=>world().status==='awake-action-capable' && observedNorth;
  function recordLoss(id,edge) {
    if(edge.from==='13'){
      sawExit=true;
      logAt('last-sight',{id,room:edge.from,corner:20});
    }else if(edge.from==='11c'){
      observedNorth=world().status==='awake-action-capable';
      // Only the scout left with a free hand and interaction here.
      closing=id==='rogue'&&inventory.forActor(id).read().held.length<2;
      logAt('panel',{observedNorth,closing});
    }
  }
  function pursuitTurn(id) {
    const w=world();
    if(id===SHELL && following() && !visible(id).length && quarry().length){
      const approach=Math.max(0,shellDistance()-5);
      const data=intercept({front:Math.max(front,pursuitFront),approach,narrow:c.plan.narrow,seen:sawExit,runners:quarry()});
      return {move:'track',data};
    }
    if(id===MAGE && danger() && !w.mage.mainUsed && site('rogue')!=='11c'){
      const distance=site('rogue')==='passage-11c'?10+(aid.progress.get('rogue')??0):c.route11[0]+c.route11[1];
      const data=pursuit({at:offset,remaining:Math.max(0,distance-offset),stood,closed:closing,light:true});
      if(data.sees && !actor('rogue').dead){
        const rank=ranks('Blight','main')[0];
        if(rank)return {move:'north',data,rank,target:'rogue'};
      }
      return {move:'north',data};
    }
    return null;
  }
  function pursue(id,choice){
    const p=choice.data;
    if(choice.move==='track'){
      need(id===SHELL&&p.used+p.approach<=30,'excess move');
      shellFeet=5;
      pursuitFront=p.front;
      const attacks=[];
      if(p.strike)for(let k=0;k<2&&!actor(p.id).dead;k++)attacks.push(stats.sword(p.id,p.reach,true));
      logAt('pursuit',{actor:id,...p,attacks});
    } else {
      need(choice.move==='north'&&id===MAGE&&p.spent<=p.allowance,'excess stride');
      offset+=p.spent;lastPursuit=clock();
      if(p.opened)closing=false;
      let effect=null;
      if(choice.rank){
        need(p.sees&&p.feet<=30,'cannot see quarry');
        const tag='track-blight-'+round;
        npc.spendSpell(rule('Blight'),refOf('Blight'),'main',key(),choice.rank,tag);
        effect=stats.spell({spell:'Blight',rank:choice.rank,target:'rogue'},tag);
      }
      logAt('north',{id,pace:p,rank:choice.rank??null,effect,offset,left:wizardBalance()});
    }
    return {actor:id,choice,room:choice.move==='north'?'north-route':'south-route'};
  }
  const wizardBalance=()=>world().mage.slots;
  function localView(){
    return {sites:c.roster.map(site),following:!!following(),sawExit,
      embodied:world().status==='awake-action-capable',observedNorth,offset,
      spirit:world().spirit,approach:pursuitFront,slots:wizardBalance()};
  }
