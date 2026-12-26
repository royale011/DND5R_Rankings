  if(!chooseOne(p,'cleric',is('cast-healing-word',{target:'kelson',route:'slot'}))){
    options.check('patient');
    const id='wizard';
    if(!p.view(id).own.state.hp||p.view(id).visible.enemies.some(e=>!e.down)||!p.view(id).visible.laboratoryCeasefire)return 'no clearance';
    if(!walkTo(p,id,'area32'))return 'court inaccessible';
    const stop=tend(p,id,options);
    if(stop){
      if(stop!=='requested'||!told||!p.view(id).visible.assessed.some(([who,how])=>who==='cleric'&&how==='dead'))return stop;
      if(!walkTo(p,id,'area32')||!walkTo(p,id,'area31'))return 'return to kelson';
      const waited=p.lookout(id,options.quietClock);
      if(waited!=='update')return waited;
    }else if(!march(p,['area32','area31']))return 'not regrouped';
    const awake=()=>p.view(id).visible.people.some(e=>e.id==='kelson'&&e.conscious);
    if(!awake())chooseOne(p,'cleric',d=>!awake()&&is('cast-healing-word',{target:'kelson',route:'slot'})(d));
    if(!awake())return 'Kelson';
  }else if(!arrived)return 'laboratory companions';
