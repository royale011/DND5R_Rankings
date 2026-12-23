  if(!told){
    // A glimpse back at living enemies is a reason not to split again.
    // An apparently quiet room is checked again on arrival.
    if(lastCourtHostile)return 'occupied return';
    const id='wizard',check=()=>p.view(id),here=()=>check().visible.at;
    const peaceful=()=>!check().visible.enemies.some(e=>!e.down);
    const know=()=>check().facts.some(e=>(e.predicate==='reportedClaim'?e.value:e).predicate==='need-disruption');
    if(!march(p,['area31','area32'],[id])||!peaceful())return 'contact on return';
    if(!march(p,['area32','near32','post32'],[id])||!peaceful())return 'approach interrupted';
    for(const room of ['west-alcove','east-alcove']){
      if(!select(p,id,'check-quarter',{room})||!check().facts.some(f=>f.subject===room&&f.predicate==='library'))return 'unexamined door';
      if(!march(p,['post32',room],[id])||here()!==room||!peaceful())return 'library entry';
      const read=check().attempts.find(is('consult-books',{room}));
      if(!read)return 'insufficient quiet';
      p.execute(id,read);
      if(!march(p,[room,'post32'],[id])||!peaceful())return 'exit interrupted';
      if(know())break;
    }
    if(!march(p,['post32','near32','area32','area31'],[id]))return 'not reunited';
    if(!know())return 'more sources needed';
  }
