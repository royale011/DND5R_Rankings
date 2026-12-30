  const pos=id=>s.session.position(id);
  const gem='B13-gem';
  const firstStone='B6-gem';
  const ids=['wizard','cleric','warlock','rogue'];
  const cargo=()=>[firstStone,gem].map(x=>[x,pos(x).at,pos(x).holder]);
  const end=team(s);
  const carrier=pos(gem).holder;
  const before=cargo();
  let depart=null,returned=null,installed=false;
  if (carrier&&pos(gem).at==='cove'&&pos(firstStone).at==='cove'&&end.every(x=>x.where==='cove'&&x.hp>0)){
    s.session.advanceTo(Math.max(s.session.now,...ids.map(x=>s.session.nextOwnTurnAt(x))));
    if(s.session.now<first.night){
      depart=s.session.now;
      s.journey(ids,'square');
      returned=s.session.now;
      for(const item of [firstStone,gem]){
        const who=pos(item).holder;
        if(pos(who).at!=='vane')s.sceneTurn(who,v=>pos(who).at==='vane'?null:
          v.attempts.find(x=>x.adapterId==='move'&&x.to==='vane')??v.attempts.find(x=>x.adapterId==='dash'));
        assert.equal(pos(who).at,'vane');
        s.sceneTurn(who,v=>v.attempts.find(x=>x.adapterId==='install'&&x.item===item&&x.channel==='free'));
        assert.ok(!pos(item).holder&&pos(item).at==='vane');
      }
      installed=true;
    }
  }
  const timeline=s.session.audit().slice(marker).filter(e=>e.type==='completion'||e.adapterId==='haul-drop'&&e.type==='world')
     .map(e=>[e.at,e.actionId,e.actorId,e.adapterId,e.channel,e.startedAt,e.declaration?.to??null,
        e.changes.filter(x=>ids.includes(x.id)||x.id===gem||x.id===firstStone).map(x=>[x.id,x.from,x.at,x.oldHolder,x.holder])]);
  const status=s.session.assessment().executionFaults;
  assert.deepEqual(status,[]);
  console.log(JSON.stringify({seed:world.seed,first,released,route,escape,rescue,later:null,final:end,visit:null,
    carrierTest:{plan:world.situation.haul,room:takeout,before,after:cargo(),depart,returned,installed,timeline,at:s.session.now,rankEligible:false}}));
}
