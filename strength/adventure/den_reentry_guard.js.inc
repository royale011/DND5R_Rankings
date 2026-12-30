    snapshotPosts:()=>({
      enemies:rear.map(v=>({id:v.id,zone:v.zone,at:v.xy.slice(),hp:v.e.hp,
        alive:v.e.hp>0&&!v.escaped&&!v.out,blades:v.spears??null})),
      sentries:sentries.map(v=>({id:v.id,hp:v.e.hp,zone:v.zone,out:!!v.out})),
      bridge:lookout.e.hp,snake:snake.e.hp,
      den:den.map(v=>({id:v.id,hp:v.e.hp,at:v.xy.slice(),zone:v.zone})),
    }),
    resetForSecondVisit({clock,alarm,picket}){
      need(roomState.exit&&roomState.separated&&!roomState.escaped&&!roomState.runner&&
        encounters.h8?.started&&!encounters.h8.finished&&!encounters.h7,'no eligible withdrawal');
      const old=roomState.exit.at,posts=[];
      const anchors={Klarg:[24,14],Ripper:[23,14],'guard-a':picket?[20,11]:[24,15],'guard-b':[25,13]};
      const floor=data.floor.h8;
      let elapsed=0;
      // Re-form with the survivors. No replacement in an abandoned post.
      for(const t of fighters('h8')){
        const start=t.xy.slice(),to=anchors[t.id];
        need(to&&!t.out,'unexpected guard');
        const result=findPath(floor,deal.grid,start,to,[pit],120,0);
        need(!distCell(result.p,to),'unpaid repositioning');
        const seconds=6*Math.max(1,Math.ceil(result.used/t.e.m.speed));
        elapsed+=seconds;
        posts.push({id:t.id,hp:t.e.hp,start,to,seconds,speed:t.e.m.speed,steps:result.path,paid:result.used});
        t.xy=to.slice();t.reaction=true;t.speedUntil=null;
      }
      need(clock>=old+elapsed&&posts.length===4,'no time to post watch');
      need(!snake.e.hp&&!sentries.some(t=>t.e.hp>0&&!t.out),'approach no longer clear');
      const before=lookout.xy.slice();
      if(lookout.e.hp>0)lookout.xy=[14,4,4];
      delete encounters.h8;
      roomState={warned:alarm,runner:false,escaped:false,bound:false,entry:null,alertAt:null};
      arrived.clear();queueOrder=null;shaftState=null;
      shieldOn=false;frostUntil=0;
      return {old,elapsed,posts,alarm,picket,before,bridge:lookout.xy.slice()};
    },
    stagesForStairs(){
      // The stair entrance is reached as a group. There is no upper
      // shaft, no peek or second copy of a rear guard here.
      const line=marchOrder();
      shaftState={kind:'Light',below:Object.fromEntries(line.map(id=>[id,{depth:0,ready:true}])),
         cues:{aware:[]},brief:[],contact:null};
    },

    liveBridge:()=>lookout.zone==='threshold'&&lookout.e.hp>0,
    postBridge(now){
      const at=[20,8];
      need(lookout.e.hp>0&&lookout.zone==='threshold'&&data.floor.h7.some(p=>!distCell(p,at))&&
        !fighters('h7').some(t=>!distCell(t.xy,at)),'unavailable bridge defender');
      const point=lookout.xy.slice();
      lookout.zone='h7';lookout.xy=at;
      return {now,point,at,hp:lookout.e.hp,seconds:18};
    },
    relayLeg(id,from,to){
      const r=figure(id);
      need(r&&r.e.hp>0&&!r.out&&r.zone===from,'inactive reporter');
      r.zone=to;
    },
