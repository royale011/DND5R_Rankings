  if(!arrived)return 'laboratory companions';
  if(!select(p,'wizard','interview',{target:'kelson'})||!heard(p.view('wizard'),'kelson'))return 'Kelson';
  if(!told){
    const id='wizard',get=()=>p.view(id);
    const know=()=>get().facts.some(e=>(e.predicate==='reportedClaim'?e.value:e).predicate==='need-disruption');
    // Their expressed objective is the vault. Kelson's two answers are
    // incomplete. The party remembers closed rooms, not a guaranteed library.
    const saw=get().facts.some(e=>e.subject==='court'&&e.predicate==='doors-seen');
    if(!saw||!get().facts.some(f=>f.predicate==='reportedClaim'&&f.value.subject==='vault'))return 'no search reason';
    if(lastCourtHostile)return 'occupied return';
    const peaceful=()=>!get().visible.enemies.some(e=>!e.down);
    if(!march(p,['area31','survey-north'],[id])||!peaceful())return 'contact on return';
    const lead=get().facts.find(f=>f.predicate==='suggested-door')?.value;
    function travelTo(door){
      const point=get().visible.at;
      if(!point.startsWith('survey-'))return false;
      const visits=travel(point.slice(7),door).map(k=>'survey-'+k);
      // Each leg rechecks movement and observed dangers before going on.
      for(let j=1;j<visits.length;j++){
        if(!peaceful()||!march(p,[visits[j-1],visits[j]],[id]))return false;
      }
      return peaceful();
    }
    for(const door of order(options.clockwise,lead)){
      if(!travelTo(door))return 'perimeter contact';
      if(!select(p,id,'open-quarter',{door}))return 'door not opened';
      const seen=get().facts.find(e=>e.subject===door&&e.predicate==='inside-room');
      if(!seen)return 'interior not observed';
      if(seen.value==='desk'&&!select(p,id,'check-desk',{door}))return 'desk not examined';
      if(seen.value!=='library')continue;
      const post='survey-'+door,room='shelf-'+door;
      if(!march(p,[post,room],[id]))return 'shelf entry';
      const read=get().attempts.find(is('read-quarter',{door}));
      if(!read)return 'no time to study';
      p.execute(id,read);
      if(!peaceful())return 'research contact';
      if(!march(p,[room,post],[id]))return 'shelf exit';
      if(know())break;
    }
    if(!travelTo('north')||!march(p,['survey-north','area31'],[id]))return 'not reunited';
    if(!know())return 'more sources needed';
  }
