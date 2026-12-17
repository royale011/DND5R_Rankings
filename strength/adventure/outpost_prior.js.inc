  const veil=cast('outer-invisibility','Invisibility',o=>phase==='prior'&&
      roster.every(x=>able(x)&&at(x)==='prior')?['party']:[],ctx=>{
    need(ctx.attempt.rank>=4,'not enough destinations');
    return {ok:true,apply:true};
  },()=>{});
  const priorAction=(id,key,channel)=>({...baseAdapter(id,key),
    propose:o=>phase==='prior' && active===o.actorId && able(o.actorId) &&
      (channel==='main'?openMain(active):member(active).actor.bonus&&turns.actionAllowed(active,{channel:'bonus',occupancy:0}))?[{}]:[],
    precheck(o,d){
      need(this.propose(o).length===1,'action budget');
      return {channel,duration:0,payment:null};
    },resolve:()=>({ok:true,apply:true}),apply(ctx){
      if(channel==='bonus')member(ctx.actorId).actor.bonus=false;
    }});
  const bindGate=cast('outer-web','Web',o=>phase==='prior'&&o.actorId==='wizard'?['11b-floor']:[],
    ()=>({ok:true,apply:true}),()=>{});
  const beforeDoors=[bindGate,veil,priorAction('extinguish','Oil','main'),priorAction('outer-hide','Hide','main'),priorAction('take-aim','Steady Aim','bonus'),
    priorAction('shoot-guard','Shortbow','main'),priorAction('search-tile','Search','main'),
    priorAction('lamp','Tinderbox','bonus')];
  function waitOutside(seconds){
    need(phase==='prior'&&!active&&!pending&&seconds>0&&seconds%6===0,'elapsed');
    session.advanceTo(clock()+seconds);
  }
