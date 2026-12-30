  const prepLedger={ritual:null,prayer:null};
  const beforeWard=()=>phase==='prior'&&member('wizard').actor.con==='Wall of Force'&&
    roster.every(id=>zone(id)==='prior'&&able(id));
  function improve(tag,spell,route,caster,hitDice){
    const support=unusual(tag,spell,route,caster,
      ()=>beforeWard()&&!prepLedger.prayer,'muster');
    support.apply=ctx=>{
      need(ctx.paid&&beforeWard()&&!prepLedger.prayer,'unpaid or repeated recovery');
      const source=member(caster).actor;
      const prayer=spell==='Prayer of Healing';
      const charge=route==='wish'?source.slots[8]===0:source.di===false;
      need(charge&&ctx.attempt.rank===(prayer?2:5),'incorrect payment');
      const dice=Array.from({length:prayer?2:5},(_,j)=>musterRoll(seed,8,'screen-recovery',spell,j));
      const amount=dice.reduce((a,b)=>a+b,prayer?0:source.p.prime);
      const sheets=[];
      for(const id of roster){
        const a=member(id).actor;
        const faces=a.p.hitDieFaces;
        const con=a.p.stat[2];
        const initial=[a.hp,a.hd,a.slots.slice(),a.con];
        healAmount(a,amount);
        const spent=[];
        if(prayer){
          // These actors have not received the spell earlier today.
          // This is not an hour of downtime. Do not clear concentration,
          // restore reactions, or award activities requiring real time.
          if(id==='warlock'){
            need(a.p.slots[4]===4&&a.slots[4]<=4,'different pact');
            a.slots[4]=a.p.slots[4];
          }
          need([6,8].includes(faces)&&a.hd===17&&a.hp>0,'unproved Hit Dice');
          if(hitDice){
            while(a.hd>0&&a.p.hp-a.hp>=con+1){
              const v=musterRoll(seed,faces,'screen-hit',id,a.hd);
              a.hd--;
              spent.push(v);
              healAmount(a,v+con);
            }
          }
        }
        sheets.push({id,initial,maximum:a.p.hp,faces,con,spent,after:[a.hp,a.hd,a.slots.slice(),a.con]});
      }
      prepLedger.prayer={tag,spell,route,caster,key:ctx.actionId,at:clock(),dice,amount,sheets};
    };
    return support;
  }
  const riteEntry=member('warlock').magicalCunning;
  function startRite(){
    need(beforeWard()&&!prepLedger.ritual,'unsecured rite');
    const q=riteEntry.view();
    if(!q.available||!q.wouldRecover)return;
    const [offer]=session.quotes('warlock',{adapterId:'magical-cunning:warlock'});
    need(offer?.duration===60,'wrong duration');
    const at=clock();
    const action=session.start(offer);
    prepLedger.ritual={at,action,prior:q.slots};
    need(riteEntry.view().pending?.due===at+60,'pending activity missing');
  }
  function finishRite(){
    if(!prepLedger.ritual)return;
    const r=prepLedger.ritual;
    const v=riteEntry.view();
    need(beforeWard() && clock()>=r.at+60&&v.usage==='used'&&!v.pending&&
      v.slots===r.prior+Math.min(4-r.prior,2),'unwitnessed recovery');
    r.verifyAt=clock();r.after=v.slots;r.events=riteEntry.audit();
  }
  const fieldAid=[
    improve('pray','Prayer of Healing','intervention','cleric',true),
    improve('pray-save','Prayer of Healing','intervention','cleric',false),
    improve('copy-pray','Prayer of Healing','wish','wizard',true),
    improve('copy-save','Prayer of Healing','wish','wizard',false),
    improve('copy-wave','Mass Cure Wounds','wish','wizard',false),
  ];
