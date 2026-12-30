  // A public reconnaissance and brief encouragement, paid before
  // taking separate hiding places. No extra fight or rest in that hour.
  const song=rr.song, bard=member('one'), giver=bard.actor;
  const grant='XPHB:5etools-src/data/class/class-bard.json#/classFeature/28';
  let gift=null;
  need(bard.sourceInventory.some(s=>s.resource==='Bardic Inspiration'&&s.sourceRef.sourceId===grant)&&
    giver.p.cls==='Bard'&&giver.p.level===1&&giver.p.inspire===6&&traveler==='three'&&
    giver.inspire===3,'missing L1 source');
  action('recap',6,o=>o.actorId==='one'&&o.now===song.start&&o.now<close&&
    o.visible.at==='gallery'&&o.visible.people.includes(traveler)&&briefed&&
    !gift&&giver.bonus&&giver.inspire>0&&able(traveler)?[{}]:[],
    {sourceRef:grant,resolve:apply,apply(ctx){
      need(able('one')&&at(traveler)===at('one')&&at('one')==='gallery','apart');
      const before=giver.inspire;
      giver.inspire--;
      giver.bonus=false;
      gift={given:clock(),until:clock()+3600,source:grant,target:traveler,
        die:giver.p.inspire,before,after:giver.inspire,spent:null};
    }},{channel:'bonus'});
  // The only late moves authorized by this experimental schedule are
  // to a surveyed hiding place and to the public exit.
  action('split-after-survey',o=>o.actorId===guide?60:o.actorId===traveler?6:30,
    o=>gift&&o.now+60<close&&o.visible.at==='gallery'&&actualDoor(o.actorId)?
      [{to:o.actorId===guide?'V15':o.actorId===traveler?'bay':'street'}]:[],{
    sourceRef:book+'02a',
    resolve:ctx=>({ok:true,effects:[transfer(ctx,ctx.actorId,ctx.attempt.to)]})});
  if(song.roll){
    world('augment',grant,ctx=>{
      const [when,,test,score,add,dc,extra,ok]=song.roll;
      need(gift&&gift.spent===null&&gift.target===traveler&&at(traveler)==='gallery'&&
         when===clock()&&clock()<gift.until&&clock()>=gift.given&&score+add<dc&&
         Number.isInteger(extra)&&extra>=1&&extra<=gift.die&&ok===(score+add+extra>=dc),
         'illegal or expired die');
      return {ok:true,apply:true,payload:song.roll,information:[{sourceRef:grant,test,extra}]};
    },(_ctx,d)=>{gift.spent=d.payload;});

  }
