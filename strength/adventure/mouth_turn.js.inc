    // One scheduled list, including the sentries. No decision reads it ahead.
    const crewMode=deal.handcall;
    const lead=line[0],memo=Object.fromEntries(line.map(id=>[id,{message:null,noise:null}]));
    const declared=shaftState.brief;
    const moves=[];
    if(crewMode)roomState.calls=moves;
    const attacks=new Set(),payDown=new Map();
    let emitted=null,backRound=0,issued=false,escaped=false;
    function noteCall(type,facts){
      moves.push({type,at:frame.now,rd:frame.boundary.round,ord:frame.boundary.ordinal,seat:frame.boundary.index,...structuredClone(facts)});
    }
    function shape(){
      return line.map(id=>({id,hp:sheet(id).hp,dead:!!sheet(id).dead,depth:arrived.has(id)?0:rung(id).depth,
         stage:arrived.has(id)?'top':atFoot.has(id)?'base':'shaft',slow:rung(id).holdUntil??null}));
    }
    function announce(word,who,xy){
      const rd=frame.boundary.round,at=frame.now,ord=frame.boundary.ordinal;
      const spoken=word!=='clash';
      if(spoken){
        need(who===lead&&frame.boundary.index===indexOf(lead)&&able(sheet(lead))&&arrived.has(lead),'unpaid signal');
        emitted=word;issued=true;
        if(word==='back')backRound=rd;
      }
      const dice=[0,1].map(i=>face(deal.seed,6,'h8-acoustic',who,rd,word,i));
      const reach=10*(dice[0]+dice[1]);
      const horizontal=range(xy,summit);
      const receipts=[];
      for(const id of line.slice(1)){
        if(!able(sheet(id))||arrived.has(id))continue;
        const depth=rung(id).depth;
        const far=depth===30||crewMode==='muffled';
        const die=far?face(deal.seed,20,'h8-listen',who,rd,word,id):null;
        const bonus=sheet(id).p.mod.Perception;
        const heard=audible(horizontal+depth,reach,far,(die??0)+bonus);
        receipts.push({id,depth,far,die,bonus,heard});
        if(heard)memo[id][spoken?'message':'noise']={word,at,rd,ord};
      }
      noteCall('heard',{who,word,xy,horizontal,dice,reach,receipts});
    }
    function presentAtRim(id){
      // Only the first occupied rung, in actual light, sees the exit.
      return !onFloor(id)&&rung(id).depth===5&&lit(summit)&&arrived.has(lead)&&!distCell(pc[indexOf(lead)],summit);
    }
    function allyStanding(){
      return standing().some(u=>u.id!==lead&&lit(u.xy));
    }
    function situation(){
      const a=sheet(lead);
      const visible=activeEnemies().filter(t=>lit(t.xy)&&(!flag||attacks.has(t.id)||adjacent(t.xy,summit)));
      return {bloodied:2*a.hp<=a.p.hp,known:visible.length,beside:visible.filter(t=>adjacent(t.xy,summit)).length,
         joined:allyStanding(),fit:declared.filter(v=>v.fit).length,hasWord:declared.some(v=>v.aid),
         slow:!!rung(lead).holdUntil};
    }
    function safeExitDepth(id,budget,limit=25){
      const taken=here().filter(t=>t.id!==id&&!t.foot&&!t.above&&t.ready).map(t=>t.depth);
      return vacancy({depth:rung(id).depth,budget,taken,narrow:crewMode==='tight',allowEdge:crewMode==='edge',maximum:limit});
    }
    function dodgeAtTop(i,why){
      const b=rung(lead);
      if(prone.delete(lead))witness('stand',{id:lead,feet:sheet(lead).p.speed/2});
      own(i,lead,'Dodge',ref('well-dodge'),()=>{b.covered=true;return {id:lead,why,atMouth:true};});
      noteCall('cover',{id:lead,why});
    }
    function descend(id,rd,top){
      const i=indexOf(id),b=rung(id),a=sheet(id),p=a.p;
      const rise=prone.has(id)?Math.floor(p.speed/2):0;
      const from=b.depth;
      need(able(a)&&!atFoot.has(id)&&arrived.has(id)===top&&b.ready,'invalid descent');
      if(b.holdUntil){noteCall('slow-wait',{id,due:b.holdUntil});return;}
      const atRisk=top&&activeEnemies().some(t=>adjacent(t.xy,summit));
      const bonus=atRisk&&i===3&&day.lv>=2&&a.bonus;
      const race=top&&atRisk&&crewMode==='hurry'&&!bonus;
      const canDash=!atRisk||bonus||race;
      const base=p.speed-rise;
      // Keep the head inside the shaft until the signal has been acted on.
      // The last follower may have to step onto the floor.
      const limit=top?25:atFoot.size?25:30;
      let to=safeExitDepth(id,base,limit);
      let dash=false;
      if(to===from&&canDash){
        to=safeExitDepth(id,base+p.speed,limit);
        dash=to>from;
      }
      const start=shape();
      if(to===from){
        noteCall('blocked',{id,from,rise,base,atRisk,canDash,start});
        if(top)dodgeAtTop(i,'no-sheltered-stop');
        return;
      }
      if(rise){prone.delete(id);witness('stand',{id,feet:rise});}
      const ward=atRisk&&!(dash&&race);
      if(ward)leave(i,bonus?'bonus':'main','climb-away');
      if(dash)own(i,id,'Dash',ref('Dash'),()=>({id,extra:p.speed,downward:true}));
      if(top){
        for(const hostile of activeEnemies().filter(t=>t.reaction&&adjacent(t.xy,summit))){
          noteCall('reaction-window',{id,who:hostile.id,ward,by:hostile.xy});
          if(!ward)answerGuard(hostile,i,summit,'shaft','descent');
          if(!able(a)||prone.has(id)){noteCall('stopped',{id,by:hostile.id,hp:a.hp,prone:prone.has(id)});return;}
        }
      }
      const attempt=(payDown.get(id)??0)+1;
      roomState.downChecks??={};roomState.downChecks[id]=attempt;
      payDown.set(id,attempt);
      const die=face(deal.seed,20,'crag-deal','shaft','down',id,attempt);
      const total=die+p.mod.Athletics;
      const kind=total<=5?'fall':total<10?'slow':'move';
      noteCall('descent',{id,from,to,rise,base,atRisk,canDash,dash,ward,bonus:!!bonus,die,attempt,modifier:p.mod.Athletics,kind,
        fee:kind==='move'?2*(to-from):0,start});
      if(kind==='slow'){
        b.holdUntil=frame.now+600;
        // An aborted descent is felt by the leader. A second short
        // word can still fail to reach someone who heard the first one.
        if(warn({mode:crewMode,top,result:kind,order:emitted})){
          noteCall('word',{id,report:situation(),word:'help',revision:true});
          announce('help',id,summit);
          b.holdUntil=null;
        }
        if(top&&!frame.used.has('main'))dodgeAtTop(i,'slow-climb');
        return;
      }
      if(top)arrived.delete(id);
      if(kind==='fall'){
        down(id,'missed-descent');
        noteCall('landing',{id,atBase:atFoot.has(id),after:shape()});
        return;
      }
      b.depth=to;b.exposed=to===5;b.waiting=false;b.descended=true;
      if(to===30){
        b.landing=false;b.ready=false;b.lands=frame.now;atFoot.add(id);
        roomState.base=[...atFoot];
      }
      noteCall('lower',{id,to,after:shape()});
    }
    function onWatch(id,rd){
      const b=rung(id),i=indexOf(id);
      if(!crewMode||!boss)return false;
      if(id===lead){
        b.covered=false;
        if(!arrived.has(id)){
          if(atFoot.has(id)){waitBelow(id);return true;}
          if(b.depth===5){
            // Still at a contested handhold. Continue the same descent;
            // never buy another attempt to replace the earlier result.
            const taken=here().filter(t=>t.id!==id&&!t.above&&!t.foot).map(t=>t.depth);
            const guard=guardAtLip(),rise=prone.has(id)?15:0;
            const go=safeExitDepth(id,30-rise);
            if(go>5){
              if(guard)leave(i,'main','below-rim');
              if(rise)prone.delete(id);
              b.depth=go;b.exposed=false;
              noteCall('deeper',{id,to:go,rise,taken,guard:guard?.id??null});
            }else{
              own(i,id,'Dodge',ref('well-dodge'),()=>{b.dodge=true;return {well:true,id};});
              noteCall('hold-rung',{id});
            }
          }
          return true;
        }
        if(!issued||emitted==='back'&&rd>backRound){
          const report=situation();
          if(issued&&!report.joined&&!report.slow&&rd===backRound+1){
            const budget=sheet(id).p.speed-(prone.has(id)?15:0);
            if(safeExitDepth(id,budget)>0||(!report.beside&&safeExitDepth(id,budget+30)>0)){
              descend(id,rd,true);return true;
            }
          }
          const word=issued?'help':call(report,crewMode);
          noteCall('word',{id,report,word,revision:issued});
          announce(word,id,pc[i]);
          if(word==='back'){
            descend(id,rd,true);
            return true;
          }
          b.holdUntil=null;
        }
        return false;
      }
      if(arrived.has(id))return false;
      if(atFoot.has(id)){
        const msg=memo[id].message;
        if(msg?.word==='help'&&b.descended&&!b.landing){
          b.ready=false;b.descended=false;b.depth=30;atFoot.delete(id);roomState.base=[...atFoot];
          noteCall('rejoin',{id,stage:'base'});
        }else{waitBelow(id);return true;}
      }
      // A witnessed fall is not a call to ascend into an empty upper post.
      if(alarm.has(id)&&!arrived.size&&atFoot.has(lead)){
        noteCall('witnessed-fall',{id});
        if(!b.descended)descend(id,rd,false);
        return true;
      }
      if(b.exposed||b.returning)return false;

      const box=memo[id],msg=box.message,sound=box.noise;
      const afterOrder=!!(sound&&msg&&(sound.rd>msg.rd||sound.rd===msg.rd&&sound.ord>msg.ord));
      const facts={message:msg?.word??null,clash:!!sound,afterOrder,
        expired:msg?frame.now-msg.at>=12:frame.now-now>=6,
        visibleDown:presentAtRim(id)&&!able(sheet(lead)),seenReturn:!onFloor(lead)&&rung(lead).depth>=10&&b.depth===rung(lead).depth+5};
      let answer=respond(facts,crewMode);
      // A person who hears a fight can check the lit opening. No one
      // below them sees through the other climber.
      const nearest=ahead()===id;
      let moved=0;
      if(answer==='look'&&nearest&&b.depth>5&&b.ready&&b.depth<=15&&!prone.has(id)){
        moved=2*(b.depth-5);b.depth=5;b.checked=true;
        const downed=presentAtRim(id)&&!able(sheet(lead));
        noteCall('look',{id,moved,downed,seen:presentAtRim(id)});
        if(downed)answer='check';
      }
      noteCall('answer',{id,facts,answer,moved,depth:b.depth,after:shape()});
      if(answer==='lower'){
        if(!b.descended)descend(id,rd,false);
        return true;
      }
      if(answer==='hold'||answer==='look')return true;
      if(b.holdUntil||b.descended){
        noteCall('rejoin',{id,stage:b.holdUntil?'slow':'shaft'});
        b.ready=false;b.holdUntil=null;b.descended=false;
      }
      if(moved)b.depth+=moved/2; // the entry code pays the complete path, once
      return false;
    }
    function separate(){
      if(escaped)return true;
      if(!crewMode||!boss||emitted!=='back')return false;
      if(line.some(id=>arrived.has(id)&&!sheet(id).dead||!onFloor(id)&&rung(id).depth<10))return false;
      if(line.some(id=>!sheet(id).hp&&!sheet(id).dead&&!sheet(id).stable))return false;
      const descent=line.filter(id=>!sheet(id).dead);
      if(!descent.length)return false;
      roomState.exit={at:frame?.now??null,order:descent.map(id=>({id,depth:rung(id).depth,due:rung(id).holdUntil??null,
         reached:atFoot.has(id),paid:!!rung(id).descended})),pay:[...payDown],people:shape()};
      roomState.base=[...atFoot];roomState.separated=true;escaped=true;
      return true;
    }
