// No simultaneous tasks or chase in this control. One turn per movement
// declaration. Keep custody until every foot of the road has been traversed.
export function travel(road,rule){
  const actions=[];
  let left=road;
  if(!Number.isSafeInteger(road)||road<1||!rule)throw Error('missing travel extent or rule');
  return Object.freeze({
    finish(speed){
      if(left<=0||!Number.isSafeInteger(speed)||speed<=0)throw Error('invalid movement');
      return left<=speed*2;
    },
    advance(at,speed){
      if(left<=0||!Number.isSafeInteger(speed)||speed<=0||
         (actions.length&&at!==actions.at(-1).at+6))throw Error('invalid travel turn');
      const dash=left>speed,from=road-left;
      left-=Math.min(left,(dash?2:1)*speed);
      actions.push({at,from,to:road-left,speed,dash,source:dash?rule:null});
    },
    log:()=>structuredClone(actions),
  });
}
