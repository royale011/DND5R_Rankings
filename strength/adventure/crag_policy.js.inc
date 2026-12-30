  // Continue on this very Session, never on a rebuilt "full" party.
  function negotiate(){
    const start=body(),began=s.now;
    record('opening',{group:start,stock,light,signs:npc.signs(),kit:held("Healer's Kit"),before:historySize()});
    function historySize(){return h.party.rests.history().length}
    function end(reason){record('finish',{reason,group:body(),stock,stockpile,access:permissions.freed});
      return {reason,began,start,spent:s.now-began,log:structuredClone(log)};}
    function pause(n){
      need(Number.isSafeInteger(n)&&n>=0&&s.now+n<END,'outside observation');
      wait(s.now+n);
    }
    function step(id,key,condition=()=>true){
      if(!id||!able(actor(id)))return false;
      const turn=s.nextOwnTurnAt(id);
      if(turn>s.now)pause(turn-s.now);
      const d=view(id).attempts.find(d=>d.adapterId===key&&condition(d));
      if(!d)return false;
      const elapsed=startAction(id,d);
      pause(elapsed);
      const z=lastAction(id);need(z&&!z.modelError,'incomplete actor action '+key);
      return z.status==='completion';
    }
    const best=skill=>conscious().sort((a,b)=>equipped(b).mod[skill]-equipped(a).mod[skill])[0];
    const someone=(key,predicate)=>conscious().some(i=>step(i,key,predicate));
    const spellLight=()=>light>s.now+480&&able(actor('cleric'))||someone('light')||
      (light>s.now+480&&log.some(v=>v.type==='ignite'&&v.light===light&&able(actor(v.id))))||
      ['wizard','warlock','rogue'].some(id=>step(id,'ignite'));
    const speaker=()=>best('Persuasion');
    function rescue(draughts=false){
      for(let tries=0;tries<26;tries++){
        const living=mobile();
        if(!living.length)return false;
        const needHelp=living.filter(i=>!able(actor(i)));
        if(!needHelp.length)return true;
        const target=needHelp.find(i=>!actor(i).stable)??needHelp[0];
        if(draughts&&someone('drink-draught',d=>d.target===target))continue;
        if(someone('heal',d=>d.target===target))continue;
        if(!actor(target).stable&&someone('stabilize-pc',d=>d.target===target))continue;
        if(needHelp.some(i=>!actor(i).stable))pause(6);
        else if(deal.shelter)pause(900);
        else return false;
      }
      return foot()&&mobile().length>0;
    }
    function rest(){
      const party=mobile();
      if(!party.length||!foot())return false;
      pause(6);
      const before=body(),then=s.now;
      for(const id of party)h.party.rests.begin(id,'short');
      pause(H);
      for(const id of party)need(recoverShortAfter(id),'short rest receipt');
      record('short-rest',{then,before,group:body(),people:party});
      return true;
    }
    function recoverShortAfter(id){
      const r=h.party.rests.finish(id);
      return r.status==='finished'&&h.party.rests.apply(r.recovery).status==='applied';
    }
    function rearm(){
      for(let k=0;k<2;k++){
        if(!step('rogue','retrieve-weapon'))break;
        pause(6);
      }
    }
    function march(from,to){
      if(!foot()||!mobile().length)return false;
      const delay=npc.standingDelay(mobile());
      if(delay){pause(delay);for(const id of mobile())npc.prone.delete(id);record('stand-up',{cost:delay});}
      return someone('march-'+from+'-'+to);
    }
    function fight(room){
      if(!foot()||!mobile().length||!spellLight())return false;
      pause(6);
      record('contact',{room,group:body(),stock});
      const now=s.now;
      need(s.startNative({zone:room,npcOperationId:room}),room+' refused real initiative');
      while(s.nativeActive&&s.now-now<240)pause(1);
      need(!s.nativeActive,'inner encounter over time');
      if(room==='h7'&&npc.interior().runner){
        const report=npc.interior().alertAt;
        need(report<=s.now||report-s.now<=6,'runner timing');
        // An actual runner pays his own travel, even if the fighting lasts longer.
        if(!npc.interior().warned)pause(Math.max(0,report-s.now));
      }
      record('exchange',{room,group:body(),stock,interior:npc.interior()});
      return npc.cleared(room)&&conscious().length>0;
    }
    function shaft(direction){
      // A declared staging comparison. The secured H3 remains open to the
      // party. Nobody starts the summit fight while a companion is halfway up.
      const order=npc.marchOrder();
      if(direction==='up'&&deal.queue)npc.formLine(order);
      for(const id of order){
        for(let n=0;;n++){
          if(npc.prone.delete(id)){pause(3);record('stand-up',{id,cost:3});}
          if(!step(id,'shaft-test'))return false;
          const rolled=log.at(-1);
          need(rolled.type==='shaft'&&rolled.direction===direction,'missing climb');
          if(rolled.damage){
            if(!rescue(direction==='down')||actor(id).dead)return false;
            // A fall puts the character at H3. It completes descent but
            // never an ascent. Any retry pays for standing first.
            if(npc.prone.has(id)){pause(3);npc.prone.delete(id);record('stand-up',{id,cost:3});}
            if(direction==='down')break;
            if(n>=deal.retries||actor(id).hp<=3)return false;
            continue;
          }
          // On a clean climb reserve the last part of the shaft for combat.
          // A slow climber has to pay all ten minutes before deployment.
          const owed=direction==='up'&&deal.queue?10*order.indexOf(id):0;
          const total=rolled.result==='slow'?600:6*Math.ceil((60-owed)/equipped(id).speed);
          pause(total-6);record('shaft-elapsed',{id,total,direction,...deal.queue&&{owed}});
          break;
        }
      }
      written.add(direction==='up'?'h6>h8':'h8>h6');
      return true;
    }
    function reportBack(){
      if(!someone('show-proof'))return end('cannot-present');
      const answer=deal.demand===0?someone('collect-pledge'):step(speaker(),'agree-payment');
      if(!answer||!permissions.freed)return end('terms-open');
      if(!rescue())return end('no-returner');
      if(!spellLight())return end('light-open');
      const escort=returnGuideNow();
      return end(at('guide')==='village'&&!npc.guide.dead?'delivered':escort||'escort-open');
    }
    const checkpoint=npc.status(),terms=checkpoint.h6.gap?.startsWith('Yeemik');
    if(!deal.post&&!terms)return end('no-response');
    if(deal.post){
      if(!checkpoint.h6.lost||!checkpoint.active.length)return end('no-capture');
      if(!meeting()||!mobile().length)return end('no-counterparty');
      // This comparison keeps the captives under guard, with no active
      // assistance, no equipment change or new rest before natural recovery.
      for(let k=0;k<17&&(!foot()||(!npc.guide.hp&&!npc.guide.dead));k++)pause(900);
      if(!foot()||!meeting())return end('no-counterparty');
      if(deal.shelter&&!rest())return end('unable-to-rest');
      const signs=npc.signs(),approved=offer({...signs,mode:deal.review});
      record('reconsider',{signs,approved,group:body()});
      if(!approved)return end('declined');
    }
    if(!meeting()||!conscious().length)return end('no-counterparty');
    if(!deal.post&&!rescue())return end('no-operator');
    if(!step(speaker(),'deal-hear'))return end('no-speaker');
    if(!step(speaker(),'leave-prisoners'))return end('no-gear');
    rearm();
    if(!deal.post&&deal.shelter&&!rest())return end('unable-to-rest');
    if(deal.potion){
      const hurt=mobile().filter(id=>actor(id).hp<actor(id).p.hp).sort((a,b)=>actor(a).hp-actor(b).hp);
      if(hurt.length)step(hurt[0],'loan-draught');
    }
    if(!foot()||!spellLight())return end('no-light');
    let shaftEntry=deal.path==='shaft';
    if(shaftEntry&&!shaft('up'))return end('shaft-open');
    if(!shaftEntry){
      if(!march('h6','h7')||!fight('h7'))return end('pools-open');
      if(!rescue())return end('post-pools-care');
      rearm();
      if(!march('h7','h8'))return end('stairs-open');
    }else if(!march('h6','h8'))return end('shaft-open');
    if(!fight('h8'))return end(npc.interior().blocked?'mouth-open':'cave-open');
    if(!npc.killed())return end('chief-escaped');
    if(!someone('take-proof')||!someone('search-stores'))return end('search-open');
    if(!rescue(true))return end('post-cave-care');
    rearm();
    if(shaftEntry){
      if(!shaft('down')||!march('h8','h6'))return end('descent-open');
    }else if(!march('h8','h7')||!march('h7','h6'))return end('return-open');
    return reportBack();
  }
