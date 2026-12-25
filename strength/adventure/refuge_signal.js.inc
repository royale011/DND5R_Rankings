  // A note on the table, not a transmission of the outside combat log.
  const kitRef='XPHB:items.json#/item/1994';
  let parts=0;
  const memo='ward-note';
  ordinary('ward-write',kitRef,o=>{
    const author=o.actorId;
    if(!proposal.message||author!=='warlock'||at(author)!=='area31'||at(patient)!=='area31'||!channel(author,'main')||
      !handFree(author)||!onPerson(memo,author)||!onPerson('ink-and-pen',author)||parts>=4||
      !full.view(author).laboratoryCeasefire||examined.get(author)?.get(patient)!=='stable')return [];
    return [{part:parts}];
  },ctx=>yes(parts===3?[custody(memo,'warlock',null,'area31')]:[],{part:parts,actor:ctx.actorId}),
     (ctx,{payload:d})=>{parts++;notes('relief-writing',d);});
  ordinary('ward-read',kitRef,o=>{
    const id=o.actorId;
    return id===patient&&at(id)==='area31'&&channel(id,'main')&&parts===4&&position(memo).holder===null&&
      at(memo)===at(id)&&!full.view(id).enemies.some(g=>!g.down)?[{}]:[];
  },()=>yes(),ctx=>{
    observe(ctx,patient,[{sense:'sight',subject:'door-to-court',predicate:'covering-nearby',value:'posted by the courtyard entrance'}],kitRef);
    notes('relief-read',{actor:patient,source:memo,point:at(patient),hp:body(patient).hp});
  });
