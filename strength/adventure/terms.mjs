// Decisions consume observations. No future rolls, other actors' HP or utility weights.
export function assess({able,canTalk,exits,injury,seen,threatenedBy,openKey,confident,terms,breach,strict}){
  const near=seen.filter(id=>threatenedBy.includes(id));
  const danger=!!(able&&near.length&&(strict?injury.bloodied:injury.repeatedCouldDrop||seen.length>=2));
  const route=exits.find(e=>e.possible);
  const clear=!!(route&&(confident||!openKey));
  let answer;
  if(!able)answer='incapacitated';
  else if(!canTalk)answer='unheard';
  else if(!danger)answer='no urgent bargain';
  else if(clear)answer='prefer flight';
  else if(!terms||breach)answer='no assurance';
  else answer='hesitant';
  return {danger,clear,route:route?.id??null,answer};
}
export function influence({answer,hostile,assist,intelligence,modifier,minimum,faces}){
  const n=answer==='hesitant'?1+Number(!!hostile!==!!assist):0;
  if(faces.length!==n||faces.some(k=>!Number.isInteger(k)||k<1||k>20))throw Error('invalid social roll');
  if(n===0)return {trust:false,dc:null,face:null,total:null};
  const dc=Math.max(15,intelligence);
  const face=hostile?Math.min(...faces):Math.max(...faces);
  const total=Math.max(minimum,face)+modifier;
  return {trust:total>=dc,dc,face,total};
}
