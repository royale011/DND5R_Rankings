  const prefix={actions:[],hide:[],member:{},shots:[],fuel:{},timeline:[],doors:[],known:[],spells:[]};
  const now=()=>h.result().at;
  const mark=(tag,details={})=>prefix.timeline.push([now(),tag,details]);
  const m=id=>h.party.actors.find(v=>v.id===id);
  const perform=(id,tag,property=()=>true)=>{
    const d=h.player.view(id).attempts.find(v=>v.adapterId===tag&&property(v));
    assert.ok(d,'missing '+tag+' for '+id);
    const [ticket]=h.quotes(id,d);
    const token=h.commit(ticket);
    prefix.actions.push([now(),id,token,tag,d.itemId??null]);
    return token;
  };
  const round=(id,fn)=>{
    const at=now();h.begin(id);fn();h.end();assert.equal(now(),at);h.waitOutside(6);
  };
  const change=(id,way,item)=>round(id,()=>perform(id,'inventory:'+way,v=>v.itemId===item));
  const unopened=(reason)=>{
    prefix.reason=reason;prefix.at=now();prefix.end=start(h);
    return {observation:{prefix,before,preparation,paid:h.result().payments.map(e=>[e.id,e.actor,e.at,e.cost.slotRank,e.cost.spell])},decisions:[]};
  };
  // A prior visit, observation of the name and recollection before this
  // mission are explicit conditions. Unlabelled gallery portraits do not suffice.
  if(q.history==='tapestry')prefix.known.push('51b');
  assert.equal(q.memory,prefix.known.length?'51b':'name');
  mark('staging-8');
  h.waitOutside(6);
  for(const actor of h.party.actors){
    const p=actor.actor.p;
    prefix.member[actor.id]={modifier:p.mod.Stealth,floor:p.floor.Stealth??1,advantage:!!p.adv.Stealth,
      armor:h.kit(actor.id).armor==='Plate Armor',speed:p.speed};
  }
  // The caster touches each willing ally here. Cast before hiding.
  const caster=q.payer;
  round(caster,()=>{
    prefix.veil={id:perform(caster,'outer-invisibility',d=>d.rank===5),at:now(),caster};
  });
  let covered=new Set();
  for(let attempt=1;attempt<=q.windows&&covered.size<4;attempt++){
    for(const id of Object.keys(prefix.member)){
      if(covered.has(id))continue;
      h.begin(id);
      const key=perform(id,'outer-hide');
      h.end();
      const result=stealth(q.seed,id,attempt,prefix.member[id]);
      prefix.hide.push({at:now(),id,key,attempt,...result});
      if(result.hidden)covered.add(id);
    }
    h.waitOutside(6);
  }
  if(covered.size!==4)return unopened('not-ready');
  const pace=Math.min(...Object.values(prefix.member).map(v=>v.speed));
  for(const [zone,feet]of q.approach){
    // The route is an explicit conditional lane with enough unoccupied width;
    // no creature or aura can be crossed for free. No Dash through the gallery.
    const steps=Math.ceil(feet/pace);
    h.waitOutside(6*steps);mark(zone,{feet,pace,steps});
    if(zone==='10b') {
      const masked=now()<prefix.veil.at+3600 && covered.size===4;
      prefix.perimeter={at:now(),masked,quiet:!q.alarm,skulls:7,threat:q.alarm?'loud-at-gallery':'on-sight'};
      if(q.alarm||!masked)return unopened('alert');
    }
  }
  prefix.doors.push([now(),'11a-south','close']);
  h.waitOutside(6);
  mark('end-veil');
  // No casting, attack, or damage before the caster dismisses the spell.
  assert.ok(now()<prefix.veil.at+3600);
  const rogue=m('rogue').actor;
  assert.ok(rogue.p.cls==='Rogue'&&rogue.p.level===17&&rogue.p.pb===6&&rogue.p.stat[1]===5);
  const tools=h.kit('rogue').items.map(r=>r[0]);
  assert.ok(["Burglar's Pack","Shortbow","Quiver","Arrows (20)"].every(v=>tools.includes(v)));
  // Stow before using the pack. Filling and setting out the lantern
  // takes time, as does picking it back up for the wall search.
  change('rogue','stow','knife');
  h.waitOutside(12);
  round('rogue',()=>{prefix.fuel.rogue={at:now(),flasks:6,until:now()+21600,kind:'hooded',action:perform('rogue','lamp')};});
  h.waitOutside(6);
  change('rogue','hold','rogue-5');
  prefix.doors.push([now(),'11a-north','open']);
  h.waitOutside(6);
  mark('11b-contact');
  const enemies={west:94,east:94};let arrows=20;
  const caught=new Set();
  const guard=()=>enemies.west?'west':enemies.east?'east':null;
  const canAim=()=>h.inventory.forActor('rogue').read().held.length===1&&
    h.inventory.forActor('rogue').read().held[0].id==='rogue-5';
  while(guard()){
    const target=guard();
    const act=command({guard:target,arrows,ready:canAim(),canSee:q.guard!=='withdraw',hasLight:now()<prefix.fuel.rogue.until,found:false});
    if(act!=='aim'){prefix.enemies=enemies;return unopened('guards-'+act);}
    assert.ok(canAim());
    // If the sentries visibly dodge, the wizard can cover the doorway
    // with Web after watching the first exchange. The shooter does not
    // know future saves or use the opponent's exact hit points.
    if(q.guard==='adapt' && arrows===19){
      h.begin('wizard');
      prefix.web={id:perform('wizard','outer-web',d=>d.rank===2),at:now(),dc:m('wizard').actor.p.dc,turns:[]};
      h.end();
    }
    // The guards take their own turn before the marksman in this held
    // position. A successful breakout still costs their action.
    let dodge=['adapt','dodge'].includes(q.guard);
    if(prefix.web){
      for(const who of ['west','east']){
        if(!enemies[who])continue;
        const n=21-arrows;
        const save=face(q.seed,20,'web',n,who,'dex');
        const prior=caught.has(who);
        const saveTotal=prior?Math.min(save,face(q.seed,20,'web',n,who,'dis')):save;
        const stuck=prior||saveTotal<prefix.web.dc;
        const struggle=stuck?face(q.seed,20,'web',n,who,'break'):null;
        if(stuck&&struggle+4<prefix.web.dc)caught.add(who);
        else caught.delete(who);
        if(target===who)dodge=!stuck;
        prefix.web.turns.push({n,who,prior,save,saveTotal,struggle,bound:caught.has(who)});
      }
    }
    round('rogue',()=>{
      const aim=perform('rogue','take-aim'),shot=perform('rogue','shoot-guard');
      const number=21-arrows--;
      const draw=shoot(q.seed,number,target,rogue.p.stat[1],rogue.p.pb,dodge,q.cover);
      const hp=enemies[target];
      enemies[target]=Math.max(0,hp-draw.damage);
      prefix.shots.push({at:now(),aim,shot,target,number,dodge,arrows,hp,after:enemies[target],...draw});
    });
  }
  prefix.enemies=enemies;
  mark('11b-clear');if(prefix.web)prefix.web.dismissed=now();
  change('rogue','stow','rogue-5');
  // Keep the 20-round expenditure real. No automatic recovery from the floor.
  prefix.arrows=arrows;
  h.spendShots(20-arrows);
  h.waitOutside(6);
  prefix.doors.push([now(),'11a-north','left-open']);
  h.waitOutside(6*Math.ceil(q.stair/rogue.p.speed));
  // Scan all four faces, including the lower row. Four paid Search actions
  // around a 40 by 50 foot room. No occult knowledge of the east wall.
  const inspected=[];
  for(const side of ['west','north','east','south']){
    const distance=side==='north'||side==='south'?40:50;
    const turns=Math.ceil(distance/rogue.p.speed);
    h.waitOutside(6*turns);
    round('rogue',()=>{
      const actor=rogue.p,modifier=actor.mod.Perception,floor=actor.floor.Perception??1;
      const key=perform('rogue','search-tile');
      const die=face(q.seed,20,'search',side);
      const total=Math.max(die,floor)+modifier;
      assert.ok(now()<prefix.fuel.rogue.until);
      inspected.push({at:now(),side,key,die,modifier,floor,total,found:side==='east'&&total>=20});
    });
  }
  prefix.search=inspected;
  if(!inspected.some(s=>s.found))return unopened('no-door');
  // Return from the south edge to the seam, open it, light the destination
  // and agree on the two duties before anyone attacks.
  h.waitOutside(12);
  prefix.doors.push([now(),'11c','open']);
  h.waitOutside(6);
  mark('reveal-11c');
  if(!h.kit('wizard').items.some(t=>t[0]==="Scholar's Pack"))return unopened('no-second-lamp');
  h.waitOutside(12);
  round('wizard',()=>{
    prefix.fuel.wizard={at:now(),flasks:9,until:now()+21600,kind:'lamp',action:perform('wizard','lamp')};
  });
  change('rogue','hold','knife');
  // The lamp at the staging point is extinguished with a Utilize
  // action. The fuel is retained; the new light is lit after cover.
  round('wizard',()=>{prefix.fuel.wizard.off=perform('wizard','extinguish');});
  // Distinct retreat lanes with lamps set down. The primary agreement
  // does not assume the body will wake or predict an enemy's next turn.
  // A separate concentration, after the guards and tile search.
  // The 11a south exit crosses the open east sight line of the skulls.
  // The rogue stays on the north side behind the two-room corner.
  round(caster,()=>{
    const rank=caster==='warlock'?5:4;
    prefix.screen={id:perform(caster,'outer-invisibility',d=>d.rank===rank),at:now(),caster,rank};
  });
  const across=new Set();
  for(let attempt=1;attempt<=q.windows&&across.size<3;attempt++){
    for(const id of ['wizard','cleric','warlock']){
      if(across.has(id))continue;
      h.begin(id);const key=perform(id,'outer-hide');h.end();
      const result=stealth(q.seed,id,attempt+1000,prefix.member[id]);
      prefix.hide.push({at:now(),id,key,attempt:attempt+1000,...result});
      if(result.hidden)across.add(id);
    }
    h.waitOutside(6);
  }
  if(across.size!==3)return unopened('south-not-ready');
  prefix.doors.push([now(),'11a-south','open']);
  h.waitOutside(6*Math.ceil(q.deploy/pace));
  // End the escort effect behind cover before a deliberate engagement.
  // Light is not carried through the skulls' sight line.
  assert.ok(now()<prefix.screen.at+3600);
  prefix.screen.end=now();
  mark('turn-corner');
  h.waitOutside(6);
  round('wizard',()=>{prefix.fuel.wizard.relit=perform('wizard','lamp');});

  prefix.doors.push([now(),'13-west','open']);
  mark('inner');prefix.at=now();prefix.reason='entered';prefix.spells=h.result().payments.map(e=>[e.id,e.actor,e.at,e.cost.slotRank,e.cost.spell]);
  assert.ok(prefix.at<28800 && prefix.at<prefix.fuel.wizard.until &&prefix.at<prefix.fuel.rogue.until);
