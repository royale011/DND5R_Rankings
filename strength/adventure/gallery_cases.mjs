// V13 and V9. A communicated comparison is a lead. Only a character at
// the exhibit can open it, and only the holder can hand over a real stone.
import {relay} from './report_contact.mjs';
export function cases(ctx){
  const {ids,clock,close,reserve,at,pos,available,able,action,checked,no,
      custody,jade,transfer,edges,stock,opened,unlock,ref}=ctx;
  const discoveries=new Map(),news=new Map(),letters=[];
  const local=(a,b)=>available(a)&&available(b)&&able(a)&&able(b)&&at(a)===at(b);
  const owns=id=>pos(jade).holder===id;
  const tools=id=>stock.some(x=>pos(x.id).holder===id);
  const informed=(id,topic)=>discoveries.has(id+'/'+topic)||news.has(id+'/'+topic);
  function found(id,topic){
    discoveries.set(id+'/'+topic,{at:clock(),witness:id,topic});
  }
  for(const a of ids)found(a,'saw exhibit'); // All four start in V13 at admission.
  function ready(o,t){return o.now+t<=reserve && o.visible.at==='gallery';}
  for (const [from,to]of [['gallery','ore'],['ore','gallery'],['gallery','street']]) {
    if(!edges.some(([a,b])=>a===from&&b===to))edges.push([from,to]);
  }
  // The public approaches are available before the visitor cutoff only.
  action('public-visit',30,o=>o.now+30>reserve?[]:
    ({gallery:['ore','street'],ore:['gallery']}[o.visible.at]??[]).map(to=>({to})),{
    sourceRef:ref.public,
    resolve(ctx){return {ok:true,effects:[transfer(ctx,ctx.actorId,ctx.attempt.to)]};}
  });
  action('study-pedestal',60,o=>ready(o,60)&&!discoveries.has(o.actorId+'/defense')?[{}]:[],{
    sourceRef:ref.security,
    resolve(ctx){const roll=checked(ctx.actorId,'arcana',12);return {ok:true,apply:true,payload:roll,information:[roll]};},
    apply(ctx,d){found(ctx.actorId,'defense');if(d.payload.success)found(ctx.actorId,'lock');}
  });
  action('compare-stones',6,o=>o.visible.at==='ore'&&o.visible.sample&&informed(o.actorId,'saw exhibit')&&
    !discoveries.has(o.actorId+'/jade')?[{}]:[],{
    sourceRef:ref.glass,resolve:()=>({ok:true,apply:true}),apply(ctx){found(ctx.actorId,'jade');}
  });
  action('describe-finding',6,o=>o.visible.people.filter(to=>to!==o.actorId&&ids.includes(to)).flatMap(to=>
     ['defense','lock','jade'].filter(topic=>discoveries.has(o.actorId+'/'+topic)&&!informed(to,topic)).map(topic=>({to,topic}))),{
    sourceRef:ref.speech,resolve(ctx){
      const {actorId:from,attempt:{to,topic}}=ctx;
      const claim=discoveries.get(from+'/'+topic);
      const e=relay({from,to,claim,channel:'voice',at:clock(),canSend:able(from),canReceive:local(from,to),understood:true});
      return e?{ok:true,apply:true,payload:e}:no('separated before the report finished');
    },
    apply(ctx,d){const e=d.payload;news.set(e.to+'/'+e.topic,e);letters.push(e);}
  });
  action('pick-jade',6,o=>o.now>=close&&o.visible.at==='ore'&&!opened()&&o.visible.sample&&informed(o.actorId,'jade')&&tools(o.actorId)?[{}]:[],{
    sourceRef:ref.glass,resolve(ctx){
     const id=ctx.actorId;
     if(at(id)!=='ore'||!tools(id)||opened()||pos(jade).holder!==null||pos(jade).at!=='ore')return no('wrong cabinet or kit');
     const r=checked(id,'tools',10);
     return {ok:r.success,apply:r.success,information:[r],reason:'still locked'};
    },apply(){unlock();}
  });
  action('pass-jade',6,o=>owns(o.actorId)?o.visible.people.filter(to=>ids.includes(to)&&to!==o.actorId).map(to=>({to})):[],{
    sourceRef:ref.glass,resolve(ctx){const id=ctx.actorId,to=ctx.attempt.to;
      return local(id,to)&&owns(id)?{ok:true,effects:[custody(jade,at(id),id,to)]}:no('no change of custody');}
  });
  return {letters,view(id){return {tool:tools(id),defense:informed(id,'defense'),lock:informed(id,'lock'),
    match:informed(id,'jade'),openCase:at(id)==='ore'?opened():null,jade:owns(id)};}};
}
