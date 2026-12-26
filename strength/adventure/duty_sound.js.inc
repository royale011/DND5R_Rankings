    // A single noise cue at the patient, never a moving beacon on the helper.
    const signs=new Map();
    function hearAid(patient,by,rd){
      if(!pack.arrival)return;
      const point=spot(patient);
      for(const w of teeth()){
        const loc=pos(w);
        if(!w.freed||!w.e.hp||signs.has(w.id)||dist(loc,point)>5||
           !board.line(loc,point,true)||dist(loc,spot(by))>10||
           up().some(k=>wolfLine(loc,spot(k))||dist(loc,spot(k))===5&&board.line(loc,spot(k),true)))continue;
        const rolls=[0,1].map(j=>dice(20,'listen-aid',w.id,j));
        const heard=Math.max(...rolls)+3>=15;
        signs.set(w.id,{point,heard,rd,checked:false});
        log('hear-aid',{id:w.id,by,point,loc,rolls,heard});
      }
    }
