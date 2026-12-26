    const orders=()=>({
      players:crew.map(id=>({id,point:spot(id),hp:hero(id).hp,dead:hero(id).dead,stable:hero(id).stable})),
      enemies:sentries.map(r=>({id:r.id,point:pos(r),hp:r.e.hp})),
      kit:stock.kit,arrows:stock.arrows,reserve:stock.reserve??null
    });
    function assess(){
      const rd=frame.boundary.round;
      if(!rd||note.stop)return;
      if(frame.boundary.kind==='round-end'&&rd===1){
        for(const shot of observedPost.shots)if(shot.amount)sentries.find(g=>g.id===shot.id).shown=true;
        for(const entry of observedPost.replies)if(entry.action==='Healing Word')tempers.add(entry.id);
        observedPost.initial={...orders(),at:frame.now,slots:ids.map(id=>hero(id).slots.slice())};
      }
      if(rd<2&&style!=='straight')return;
      if(frame.boundary.kind==='round-end'&&rd===limit)log('cutoff',{});
      if(!up().length){
        if(crew.every(k=>hero(k).dead||hero(k).stable))endNow('down');
        return;
      }
      if(recall&&squad().every(id=>able(hero(id))&&board.rally(spot(id)))){endNow('back');return;}
      if(frame.boundary.kind==='round-end'){
        // Continue only on actual evidence that the balance has changed.
        const ableCount=up().length;
        continuing=ableCount===3&&up().filter(i=>hero(i).hp*2>hero(i).p.hp).length>=2&&
          hostiles(up()[0]).some(r=>r.e.hp*2<=r.e.m.hp);
      }
      if(!living().length){
        if(!squad().every(k=>able(hero(k))||hero(k).stable))return;
        if(note.held!==null&&up().some(k=>board.atPost(spot(k))))endNow('controlled');
      }
    }
