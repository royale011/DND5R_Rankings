  // A projection of the open eastern lane. This is an aim point, not
  // another entrance or a movement option. The held point and the acquired
  // target are separate, and only the latter must be an occupied space.
  let spentGift=false;
  const edgePoint='court-east-aim';
  loc(edgePoint,'32',B,[20,0,0]);
  const lineSeats={wizard:[0,-5,0],warlock:[0,0,0],rogue:[0,5,0],cleric:[5,0,0]};
  const firePosition=(g,point)=>(point===edgePoint||point==='area32')&&at(g)==='area32'&&lineSeats[g]?lineSeats[g]:coords(g);
  const fireFeet=(g,point)=>rule.distance(firePosition(g,point),place(point).xyz);
  function aimFor(id){
    const foes=intruders.filter(g=>able(g)&&visible(id,g)&&dist(id,g)<=120);
    const friends=[...hostile.keys()].filter(h=>able(h)&&area(h)===area(id)&&(h===id||visible(id,h)));
    const seen=[...foes,...friends].map(g=>({id:g,at:at(g),position:firePosition(g,at(g))}));
    const point=foes.length?at(foes[0]):null;
    const choices=[...new Set(foes.map(at))];
    if(opt.rule==='edge'&&area(id)==='32'&&meter(id,edgePoint)<=150)choices.push(edgePoint);
    const options=choices.map(where=>{
      const cluster=foes.filter(g=>fireFeet(g,where)<=20);
      const allies=friends.filter(h=>fireFeet(h,where)<=20);
      return {where,cluster,allies,centre:place(where).xyz};
    });
    const clean=options.filter(x=>x.cluster.length>=2&&!x.allies.length).sort((a,b)=>b.cluster.length-a.cluster.length)[0];
    const mixed=options.find(x=>x.cluster.length>=3&&x.allies.length===1&&kind(x.allies[0])==='Wight');
    // Comparable firing lanes always take precedence over hitting a friendly.
    const pick=clean??(opt.rule==='risk'?mixed:null);
    return {point,seen,options,chosen:pick?.where??null};
  }
  function spellProposal(id){
    if(!canBorrow(id))return [];
    const visibleFoes=intruders.filter(g=>able(g)&&visible(id,g)&&dist(id,g)<=120);
    const rank=[3,4,5].find(x=>reserve[x-1]);
    const plan=aimFor(id),where=plan.chosen;
    if(rank&&where){
      const target=plan.options.find(x=>x.where===where).cluster[0];
      return [{name:'Fireball',rank,point:where,target}];
    }
    const ray=reserve[1]&&!visibleFoes.some(g=>dist(id,g)<=5);
    return [{name:ray?'Scorching Ray':'Fire Bolt',rank:ray?2:0,target:choose(id,visibleFoes,0)}];
  }
