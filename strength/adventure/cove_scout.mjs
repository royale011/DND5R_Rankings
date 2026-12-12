// A witnessed lock, a face-to-face report and a single short-rest swap. This
// module owns neither the clock nor a copy of a character's spell budget.
import {isDeepStrictEqual as equal} from 'node:util';

const wizard='wizard', scout='rogue', first='B5-lock', second='B6-door';
const door='Dimension Door', knock='Knock';
const need=(v,msg)=>{if(!v)throw Error(msg);};
const lockFrom=z=>z===first?'B5':z===second?'B6':null;

export function fieldChoices(input){
  const options={book:'carried',opening:'standard',study:'keep',...input};
  need(Object.keys(options).length===3&&['carried','lodging'].includes(options.book)&&
    ['standard','locks'].includes(options.opening)&&['keep','survey','report'].includes(options.study),
    'unbound Cove preparation');
  return Object.freeze(options);
}

function chooseStudy({ordinary,book,window,opening,study,survey,message}){
  let choice=null;
  if(window==='long-rest'&&opening==='locks')choice=[door,knock];
  if(window==='short-rest'&&study==='survey'&&survey)choice=[knock,door];
  if(window==='short-rest'&&study==='report'&&message?.lock==='B5')choice=['Invisibility',knock];
  if(!choice||!ordinary.includes(choice[0])||ordinary.includes(choice[1])||!book.includes(choice[1]))return null;
  return choice;
}

export function bindScout(h,options,locks){
  const {at,member,clock,operation,action,channelFree,leaseFor,clean,hidden,able,missing,
         contactLog,unbound,ref,canReadBook}=h;
  let observation=null,report=null;
  const periods=[],sounds=[];
  function study(window){
    need(window?.actorId===wizard&&window.at===clock()&&window.completed&&
         window.origin==='physical-period','no real study period');
    const who=member(wizard), access=who.access(), ordinary=[...access.ordinaryPrepared];
    const readable=canReadBook(wizard);
    const short=window.kind==='short-rest';
    const book=readable?(short?access.shortBook:access.longBook):[];
    const survey=!!locks.survey(wizard);
    const message=report&&report.at<=clock()?report:null;
    const choice=chooseStudy({...options,window:window.kind,ordinary,book,survey,message});
    if(choice){
      const [drop,add]=choice;
      who.prepare(window,ordinary.map(x=>x===drop?add:x));
      need(who.actor.prepared.has(add)&&!who.actor.prepared.has(drop),'uncommitted study');
    }
    periods.push({at:clock(),window:window.kind,id:window.id,readable,survey,
      report:message?.actionId??null,before:ordinary,after:[...who.access().ordinaryPrepared],choice,
      sourceRef:locks.source(short?'memorize':'spellbook')});
  }
  // B5 is visible at the padlock. No clairvoyant knowledge of the inner lock.
  const inspect=action('inspect-lock',locks.source('B5'),o=>
    o.actorId===scout&&o.visible.at===first&&locks.engaged('B5')&&channelFree(scout,'main')?[{}]:[],
    ()=>({ok:true,apply:true,information:[{sourceRef:locks.source('B5'),lock:'B5',state:'locked'}]}),
    ctx=>{observation={at:clock(),actionId:ctx.actionId,lock:'B5'};});
  const together=()=>at(scout)==='square'&&at(wizard)==='square'&&able(scout)&&able(wizard);
  const tell=operation('report-lock',locks.source('B5'),{
    propose:o=>o.actorId===scout&&together()&&observation&&report?.source!==observation.actionId?[{}]:[],
    precheck(o,d){
      need(this.propose(o).some(x=>equal(x,clean(d))),'no shared lock report');
      return {channel:'exclusive',duration:6,payment:null};
    },
    resolve(){return together()?{ok:true,apply:true,information:[{from:scout,to:wizard,
      sourceRef:locks.source('B5'),observation:observation.actionId,lock:observation.lock}]}:
      {ok:false,reason:'listener departed'};},
    apply(ctx){report={at:clock(),actionId:ctx.actionId,source:observation.actionId,lock:observation.lock};}
  });
  function offers(o){
    const id=o.actorId, target=lockFrom(o.visible.at);
    if(!target||id!==wizard||!locks.engaged(target)||!channelFree(id,'main')||!leaseFor(id))return [];
    const m=member(id);
    return m.sourceInventory.filter(g=>g.resource===knock&&g.families.includes('slot')&&
        g.printRef.path+'#'+g.printRef.pointer===ref(knock))
      .flatMap(g=>m.io.enumerate({actorId:id,claim:{spell:knock,grantId:g.grantId,route:'slot'}},m.io.snapshot()))
      .filter(q=>q.cost.channel==='main'&&q.cost.duration===6)
      .map(({cost:{grantId,rank,route}})=>({grantId,rank,route,target}));
  }
  const cast=operation('cast:'+knock,ref(knock),{
    propose:offers,
    precheck(o,d){
      need(offers(o).some(x=>equal(x,clean(d))),'unavailable Knock');
      const {grantId,rank,route}=d;
      return {channel:'main',duration:0,occupancy:0,turn:leaseFor(o.actorId).token,
        payment:{timing:'start',claim:{spell:knock,grantId,rank,route}}};
    },
    resolve(ctx){
      const {target}=ctx.attempt;
      need(ctx.paid&&lockFrom(at(ctx.actorId))===target&&locks.engaged(target),'no paid local lock');
      return {ok:true,apply:true,information:[{target,rangeFt:300,sourceRef:ref(knock)}]};
    },
    apply(ctx){
      const {target}=ctx.attempt;
      locks.unlock(target);
      hidden.delete(ctx.actorId);
      // The noise originates at the object. Hearing it does not by itself
      // prove who was noticed or that the party won/lost a subsequent fight.
      const sound={at:clock(),actionId:ctx.actionId,actorId:ctx.actorId,target,
        zone:at(ctx.actorId),rangeFt:300,sourceRef:ref(knock)};
      sounds.push(sound);
      contactLog.push({...sound,trigger:'Knock',contacts:[],uncertain:true});
      unbound();
      missing(target+': Knock was audible. Search, identification and any combat after the sound are unbound.');
    }
  });
  return {
    adapters:[inspect,tell,cast],study,
    view:id=>({saw:id===scout?observation:null,heard:id===wizard?report:null}),
    report:()=>structuredClone({observation,report,periods,sounds}),
  };
}
