  const bard=member(guide), source='XPHB:5etools-src/data/class/class-bard.json#/classFeature/28';
  need(guide==='one'&&bard.actor.p.inspire===6&&bard.actor.inspire===3&&
    bard.sourceInventory.some(s=>s.resource==='Bardic Inspiration'&&s.sourceRef.sourceId===source),
    'not a Bard');
  let song=null;
  action('bring-out',6,o=>o.actorId===traveler&&o.now===close&&areaMeasured&&able(traveler)&&
    at(guide)==='V15'&&at(traveler)==='stall'&&at('owl')==='pocket'&&caster.used.has('recovery')?[{}]:[],
    {sourceRef:book+'02a',resolve:ctx=>({ok:true,effects:[{kind:'transfer',mode:'teleport',from:'pocket',to:'V15',
      ids:['owl'],capacity:1,loads:[{id:'owl',units:1}]}]})},{channel:'main'});
  action('inspire-owl',6,o=>o.actorId===guide&&o.now===close+6&&able(guide)&&
    at('owl')===at(guide)&&bard.actor.bonus&&!song?[{}]:[],{sourceRef:source,resolve:apply,apply(){
        bard.actor.bonus=false; bard.actor.inspire--;
        song={start:clock(),until:clock()+3600,target:'owl',die:6,remaining:bard.actor.inspire,spent:null};
    }},{channel:'bonus'});
  action('return-to-pocket',6,o=>o.actorId===traveler&&o.now===close+12&&song&&able(traveler)&&
    at('owl')==='V15'&&at(traveler)==='stall'?[{}]:[],
    {sourceRef:book+'02a',resolve:ctx=>({ok:true,effects:[{kind:'transfer',mode:'teleport',from:'V15',to:'pocket',
      ids:['owl'],capacity:1,loads:[{id:'owl',units:1}]}]})},{channel:'main'});
  world('resist-hold',source,ctx=>{
    const [t,face,boost]=rr.owlDie;
    need(song&&song.until>clock()&&song.spent===null&&clock()===t&&
      at('owl')==='gallery'&&pos(egg).holder==='owl'&&face+1<11&&boost>=1&&boost<=6,
      'wrong defender or roll');
    return {ok:true,apply:true,payload:[t,face,boost,face+1+boost>=11]};
  },(_ctx,d)=>{song.spent=d.payload;});
  for(const [t,k]of rr.path){
    timed(t,'roof-step',CARD);
    if(k==='take'&&rr.owlDie)timed(t,'resist-hold',source);
  }
