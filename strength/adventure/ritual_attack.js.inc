  function npcTurn(){
    if(!confronted||!alive()||asleep)return;
    const old=attention==='order'||attention==='draw';
    let travel=row.speed.walk, last=null;
    const decide=part=>{
      const options=ids.filter(id=>see(id)&&pc(id).hp>0).map(id=>({
        id,feet:range(id),rod:held(id,'rod'),chime:held(id,'chime')
      }));
      return observer.decide(round,part,options,travel,last);
    };
    if(npcPolicy==='rotten-fate'){
      const target=decide('fate');
      if(!target)return;
      const result=check20(dice.begin('rotten',target),target)+saves(target,2), raw=dice.sum(8,8)+60;
      const applied=harm(target,result>=22?Math.floor(raw/2):raw);
      note('rotten-fate',{target,raw,applied,result,dc:22});
      last=target;
    }
    for(let i=0;i<(npcPolicy==='rotten-fate'?2:1);i++){
      const target=old&&last?last:decide('blade'+i);
      if(!target)return;
      if(range(target)>5){
        const from=x;
        if(ids.some(id=>see(id)&&pc(id).hp>0&&range(id)<=5))return;
        x=at(target)+Math.sign(x-at(target))*5;
        travel-=Math.abs(from-x);
        if(travel<0||range(target)>5)throw Error('movement exceeded');
        note('vecna-move',{from,to:x,travel});
      }
      if(!see(target)||pc(target).hp<=0)return;
      const test=attack(dice.begin('blade',target,i),13,armor(target),foreseen(target)), n=test.critical?2:1;
      const raw=test.hit?dice.sum(n,4)+5+dice.sum(2*n,8):0;
      harm(target,raw,test.critical);if(test.hit)entropic.add(target);
      note('afterthought',{target,...test,raw});
      last=target;
    }
  }
