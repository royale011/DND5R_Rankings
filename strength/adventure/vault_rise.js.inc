  // Reserve outside the numbered rooms. A cue is not a sighting. The
  // adjudicator arms the entry only at an actual rise inside room 32.
  const sweep=opt.picket, incoming=sweep.people.map(h=>h.id);
  const threshold='west-of-court',stage='waiting-west';
  loc(stage,'reserve-west','reserve',[-60,0,0]);
  loc(threshold,'32',B,[-30,0,0]);
  link(stage,threshold,30);link(threshold,'area32',30);
  let warnedAt=null,firstSeen=null,varAt=null;
  function issueCue(hear){
    if(warnedAt!==null||w.book()!==1||at('wizard')!=='area32'||!able('wizard'))throw Error('no rise');
    warnedAt=clock();
    const listeners=pcIds.filter(x=>able(x)&&(area(x)==='32'||(hear&&area(x)==='31')));
    note('west-warning',{listeners,reason:'alert-1',book:w.book()});
    enqueue(clock()+6);
    return listeners;
  }
  function installMarch(npcAction,yes){
    npcAction('west-entry','area32',id=>warnedAt!==null&&clock()===warnedAt+6&&
        incoming.includes(id)&&at(id)===stage&&able(id)&&body(id).speed>=30?[{}]:[],
      ctx=>yes([move([ctx.actorId],stage,threshold)]),
      ctx=>{hostile.get(ctx.actorId).ready=true;
        note('west-arrival',{actor:ctx.actorId,from:stage,to:threshold,feet:30});},'movement');
  }
  function westArrival(){
    if(warnedAt===null||clock()<warnedAt+6||firstSeen!==null)return;
    for(const id of incoming)act(id,['west-entry']);
    if(!incoming.every(i=>at(i)===threshold))throw Error('missed west');
    firstSeen=clock();
    if(combatAt===null)combatAt=clock();
    enqueue(clock()+18);
  }
  function varWarning(){
    if(firstSeen===null||clock()<firstSeen+18||varAt!==null)return;
    const live=incoming.filter(i=>kind(i)==='Dread Warrior'&&able(i));
    if(!live.length)return;
    varAt=clock();
    w.signalLink();
    note('west-link',{live,first:firstSeen,book:w.book()});
  }
