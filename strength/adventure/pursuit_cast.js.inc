  // Pilot routes have explicitly agreed on the same destination, caster,
  // group and uninterrupted evacuation. No automatic consent from strangers.
  const south=['wizard','cleric','warlock'];
  let shard=null;
  function collect() {
    const bag=binding.stock.wizard;
    need(phase==='prior'&&!active&&!shard&&travel(binding.stock,inventory,'wizard').hands>0,'no collection');
    // Weight in hundredths of a pound. A piece of loose scrap from 11a,
    // taken during this visit, stowed in the wizard's own pack.
    need(travel(binding.stock,inventory,'wizard').mass+25<=bag.strength*1500,'over capacity');
    bag.shard=25;
    shard={at:clock(),name:'11a-bench',carrier:'wizard',mass:25};
    return {...shard};
  }
  const local=id=>zone(id)==='13'&&!exit.inPassage(id)&&!blockedSight['13']?.includes(id);
  const partyHop=cast('linked-return','Teleport',o=>
    phase==='segment'&&o.actorId==='wizard'&&shard && shard.at<clock() &&
    clock()-shard.at<28800 && (south.every(local)||south.every(id=>zone(id)==='retreat-safe')) && south.every(id=>!member(id).actor.dead)
      ? ['11a']:[],ctx=>{
    need(ctx.attempt.rank>=7&&shard.carrier===ctx.actorId,'unavailable anchor');
    return {ok:true,apply:true,effects:south.map(id=>doorMove(id,'11a'))};
  },()=>{});
  const cornerHop=cast('corner-pair','Dimension Door',o=>{
    const id=o.actorId;
    if (phase!=='segment'||zone(id)!=='retreat-safe'||!able(id)) return [];
    return south.filter(t=>zone(t)==='retreat-safe'&&!member(t).actor.dead);
  },ctx=>{
    const id=ctx.actorId,t=ctx.attempt.target;
    return {ok:true,apply:true,effects:[...new Set([id,t])].map(k=>doorMove(k,'11a'))};
  },()=>{});
  const veilPass=cast('border-route','Etherealness',o=>phase==='prior'&&
    o.actorId==='wizard'&&south.every(able)?['south']:[],ctx=>{
    need(ctx.attempt.rank===8,'three travellers including the caster');
    return {ok:true,apply:true};
  },()=>{});
  const hush=cast('hush-guard','Silence',o=>phase==='prior'&&o.actorId==='cleric'?
    ['firing-line']:[],ctx=>({ok:true,apply:true}),()=>{});
