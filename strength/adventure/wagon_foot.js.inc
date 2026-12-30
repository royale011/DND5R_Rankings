  // H8 also denotes the inside of the vertical passage before a breach.
  // This edge starts at its foot, never in the occupied summit room.
  let atFoot=false;
  localTask('leave-kennel','H3',i=>atFoot&&groupAt('h8')&&foot()&&at(i)==='h8'&&
      !npc.interior().entry&&light>s.now+36,
    ctx=>apply([transfer('h8','threshold',mobile(),ctx.positions)],{crew:mobile()}),
    (ctx,{payload})=>{
      npc.relocated('threshold',payload.crew);
      trip.leftShaft=ctx.now;
      record('cleared-side-passage',{crew:payload.crew,feet:120,seconds:36});
    },36,'exclusive');
