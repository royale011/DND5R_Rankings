  // Conditional on a patrol reaching the last 30 feet of the path.
  // The reserve is outside play. Nobody waits in the shard cavern.
  const group=w.proposal.detail;
  const kinds=new Map(group.people.map(({id,type})=>[id,type]));
  const column=[...kinds.keys()];
  const kind=id=>kinds.get(id);
  const prisoners=column.filter(id=>kind(id)==='Commoner');
  const slow=column.filter(id=>kind(id)==='Zombie');
  const trolls=column.filter(id=>kind(id)==='Troll');
  const herald=column.find(id=>kind(id)==='Dread Warrior');
  const undead=id=>['Wight','Deathlock Wight'].includes(kind(id));
  const troll=id=>id==='troll35'||kind(id)==='Troll';
  const meleeOnly=id=>['Zombie','Troll'].includes(kind(id));
  const entry=id=>prisoners.includes(id)&&group.formation==='apart'?'refuge33':'area33';
  const safeCrowd=(id,point)=>prisoners.every(g=>area(g)!=='33'||
        visible(id,g)&&pointDist(coords(g),place(point).xyz)>20);
  loc('bend34','staged-34','reserve',[0,0,0]);
  loc('refuge33','33',A,[0,25,0]);
  loc('press33','33',A,[-5,0,0]);
  link('bend34','area33',30);link('area33','press33',5);link('bend34','refuge33',30);
  const originals=[33,35].flatMap(n=>['thayan'+n,...old35.map(id=>id.replace('35',String(n)))]);
  originals.push('troll35');
  let visit=null,advanceAt=null,contactAt=null,linkAt=null;
  function postReturn(id,route){
    if(!pcIds.includes(id)||route.from!=='g31'||route.to!=='g33')return;
    if(visit){
      if(visit!==route.portal)throw Error('unsupported second expedition');
      return;
    }
    visit=route.portal;
    const fallen=originals.filter(g=>body(g).dead);
    const covering=guardsIn('33').filter(g=>able(g)&&visible(g,id));
    const level=w.book();
    if(fallen.length*2<=originals.length||level!==0)throw Error('different alert slice');
    const rolled=!covering.length,called=rolled&&column.length>0;
    if(covering.length&&group.kind!=='posted'||!covering.length&&group.kind==='posted')throw Error('wrong post');
    note('return-check',{actor:id,portal:visit,originals,fallen,covering,level,rolled,called});
    if(!called)return;
    advanceAt=clock()+6;
    note('footsteps',{listeners:pcIds.filter(i=>area(i)==='33'&&able(i)),from:'34'});
    enqueue(advanceAt);
  }
  // Dash is a main action. The same actor still has to pay for movement.
  const rush=new Map();
  function movement(npcAction,yes){
    npcAction('rush-path','area34',id=>advanceAt===clock()&&slow.includes(id)&&at(id)==='bend34'
      &&able(id)&&channel(id,'main')?[{}]:[],()=>yes(),ctx=>rush.set(ctx.actorId,clock()));
    npcAction('approach-from-bend','area34',id=>{
      if(advanceAt!==clock()||!column.includes(id)||!able(id)||at(id)!=='bend34')return [];
      const edge=edges.find(e=>e.from===at(id)&&e.to===entry(id));
      const budget=body(id).speed*(rush.get(id)===clock()?2:1);
      return edge&&walkCost(edge)<=budget?[{to:edge.to}]:[];
    },ctx=>yes([move([ctx.actorId],'bend34',entry(ctx.actorId))]),ctx=>{
      const id=ctx.actorId;
      if(!prisoners.includes(id))hostile.get(id).ready=true;
      note('patrol-enters',{actor:id,feet:30,point:at(id),speed:body(id).speed,to:entry(id),dash:rush.get(id)===clock()});
    },'movement');
  }
  function closeDistance(){
    if(advanceAt===null||clock()<advanceAt)return;
    for(const id of column)act(id,['rush-path','approach-from-bend']);
    if(!column.every(i=>at(i)===entry(i)))throw Error('unpaid advance');
    advanceAt=null;
    contactAt=clock();
    if(combatAt===null)combatAt=clock();
  }
  function beforeNext(){
    // Start of round four, before the column could take its next actions.
    if(herald&&contactAt!==null&&clock()>=contactAt+18&&linkAt===null&&able(herald)){
      linkAt=clock();
      w.signalLink();
      note('var-notice',{id:herald,first:contactAt,book:w.book()});
      return false;
    }
    return linkAt===null;
  }
  function withstand(h,hp){
    if(!['Zombie','Dread Warrior'].includes(kind(h.id))||hp===0||h.amount<hp||h.type==='radiant'||h.critical)return;
    const result=save(h.id,'con',5+h.amount);
    h.fortitude=result;
    if(result.passed)h.stand=true;
  }
