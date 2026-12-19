    const prior=failedPush.get(i);
    let nextPush='first';
    if(prior){
      // An injury changes the cost of lingering in this exposed passage.
      // A closed door says nothing about actions taken in the other room.
      const action='force-door', place='outside', target='bar';
      const now=observed.at;
      nextPush=decideDoor({who:observed.id,action,place,target,sequence:prior.count,
          at:prior.at,signal:'failure'},{
        who:observed.id,place,target,count:prior.count,mode:RETRY_STYLE,
        same:observed.point>=75&&observed.point<90&&observed.door.distance<=5,
        changed:prior.hp!==a.hp || prior.modifier!==a.p.stat[0],
        available:observed.own.able && observed.door.blocked,now,next:prior.at+6,
        cost:6,pressure:'live',possible:!prior.exhausted,renew:true
      });
    }
    const v=freeze({...observed,nextPush,exhaustedPush:!!prior&&nextPush!=='retry',
        waitAtDoor:prior!==undefined&&observed.at<=prior.at+12}),choice=chooseMountainAction(v);
