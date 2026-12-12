// Referee effects for bounded expedition fixtures. Coordinates are feet;
// durations use the controlled scheduler's seconds. No historical panel values.
import {civilMethods} from './controlled_policy.mjs';

const fixture = 'project:controlled-expedition-v2';
export const recipients = ['garrison','depot','quartermaster','registrar','keeper'];
const clone = structuredClone;
const insist = (ok, why) => { if (!ok) throw Error(why); };

// Issued before opening ANY task. No equipment/charges/preparations are added
// by the solver, and the other stone is not assigned by the requested addressee.
export function equipment(rule, kit, bearer) {
  const item = (id, holder, name, extra={}) => ({id:'exp:'+id,holder,kind:'plain',
    sourceRef:name ? rule(name).ref : fixture, label:name??id, ...extra});
  const stock = [item('receiving-cask','quartermaster','Barrel',{fifths:0,capacity:200}),
    item('cloak','quartermaster',null,{fabric:'linen',tear:true}),
    item('clearance','keeper',null,{issuer:null,grantee:null})];
  if (!kit) return stock;
  const mat = rule('Scrying').row.components.m;
  const dust = rule('Greater Restoration').row.components.m;
  insist(dust.consume===true&&dust.cost===10000,'unverified diamond dust cost');
  stock.push(item('diamond-dust','Cleric',null,{kind:'material',quantity:1,valueCp:dust.cost,componentText:dust.text}));
  stock.push(item('interpreter','Wizard','Helm of Comprehending Languages',{worn:true}),
    item('reader','Warlock','Helm of Telepathy',{worn:true,attunedTo:'Warlock'}),
    item('ring','Rogue','Ring of Animal Influence',{worn:true,charges:rule('Ring of Animal Influence').row.charges}),
    item('picks','Rogue',"Thieves' Tools"), item('loom','Rogue',"Weaver's Tools"),
    item('chime','Wizard','Chime of Opening',{charges:10}),
    item('jug','Cleric','Alchemy Jug',{liquid:null,remaining:40}), // fifths of a gallon
    item('stone-a','Cleric','Sending Stones',{pair:'relay',spent:false}),
    item('stone-b',bearer,'Sending Stones',{pair:'relay',spent:false}),
    item('mirror','Warlock','Scrying',{kind:'material',componentText:mat.text,valueCp:mat.cost}),
    item('scribe-funds','Wizard',null,{kind:'gold',valueCp:100,quantity:25}),
    ...Array.from({length:8},(_,i)=>item('sample-'+(i+1),'Wizard',null,
      {fromPost:i+1,takenAt:-86400,plane:'Material'})));
  return stock;
}

// This capability is installed only on the referee's physical service. All
// edits touch its actual stock; Actor IO versions change with every mutation.
export function civilStock({stock,insert,notify,free}) {
  const live = key => {const x=stock.get('exp:'+key);return x?.alive?x:null;};
  const read = key => clone(live(key));
  function update(key, holder, change) {
    const x=live(key);
    if (!x || x.holder!==holder) return false;
    change(x); notify('expedition-item',{itemId:x.id}); return true;
  }
  return Object.freeze({read, update, free,
    carried:id=>[...stock.values()].filter(x=>x.alive&&x.id.startsWith('exp:')&&x.holder===id).map(x=>clone(x)),
    make(raw){insist(raw.id.startsWith('exp:')&&!stock.has(raw.id),'duplicate expedition product');
      insert(raw);notify('expedition-product',{itemId:raw.id});},
  });
}

const journals = new WeakMap();
function scene(w,t,option) {
  const id=w.subject, at=w.at, actor=w.actor(id), bag=w.civil;
  let memory=journals.get(w);
  if (!memory) journals.set(w,memory=new Map());
  const journal=who=>{if (!memory.has(who)) memory.set(who,new Map());return memory.get(who);};
  const x=()=>w.s(id).x, near=(target,r=5)=>Math.abs(x()-target)<=r;
  const turn=fn=>w.round({[id]:fn});
  const step=(to,r=0)=>w.approach(id,to,1,r);
  const action=(name,details={})=>w.useMain(id,name,details);
  const own=key=>{const v=bag.read(key);return v?.holder===id?v:null;};
  const gain=(who,key,value,via,from)=>{
    const record={key,value,via,from,at:at()};journal(who).set(key,record);
    w.emit('fact-received',{who,...record});
  };
  const recall=(who,key)=>journal(who).get(key);
  const tell=(from,to,key,via)=>{
    const known=recall(from,key);if (!known) return false;
    gain(to,key,known.value,via,from);return true;
  };
  const choose=(request,extra={})=>{
    const view={request,gear:bag.carried(id).map(x=>x.label),prepared:[...actor.prepared],...extra};
    const declared=civilMethods(view);w.emit('civil-intent',{id,view,declared});return declared;
  };
  const handoff=(key,holder,to,atX,allowed)=>{
    if (!w.able(id)||!near(atX)||!allowed||!bag.update(key,holder,o=>{o.holder=to;o.held=false;}))return false;
    w.emit('handoff',{key,holder,to,x:atX});return true;
  };
  // Consume normal world time, not a rest. Never jump over outstanding
  // death saves. Native stable recovery and timed concentration still expire.
  const wait=seconds=>{
    const end=at()+seconds;
    while(at()+6<=end&&w.ids.some(i=>{const a=w.actor(i);return a.hp===0&&!a.dead&&!a.stable;}))w.round();
    w.elapsed(end-at());
  };
  return {w,id,actor,t,alt:option==='alternate',hard:w.variant==='structural',bag,at,x,near,own,
    gain,recall,tell,choose,turn,step,action,handoff,wait,emit:w.emit};
}
const result=(observed,why)=>({observed,why});

// Cast-from-item is distinct from a prepared slot. These four printed casts
// all take one action. Activation still needs this actual instance and user.
function itemCast(c,key,spell,{wear=false,charges=false,targets=[]}={}) {
  const item=c.own(key);
  if (!item || (wear?!item.worn:c.bag.free(c.id)<1&&!item.held) || charges&&item.charges<1) return false;
  if (!c.action('Magic: '+item.label,{item:item.id,spell,targets}))return false;
  if (charges)c.bag.update(key,c.id,o=>o.charges--);
  c.emit('item-cast',{id:c.id,item:item.id,spell,targets,remaining:c.own(key).charges??null,source:item.sourceRef});
  return true;
}

// Only a creature/sensor actually in the observation footprint acquires the
// mark. Subsequent statements copy what the speaker learned, not the oracle.
function signal(c,who,observerX,signalX,visible,key) {
  const value=c.w.dice.die(6);
  c.emit('world-signal',{key,value,x:signalX});
  if (visible&&Math.abs(observerX-signalX)<=30)c.gain(who,key,value,'sight',signalX);
  return value;
}
function report(c,key,value,recipient='registrar',desk=15) {
  c.turn(()=>{if(c.step(desk,5)&&c.recall(c.id,key)&&c.action('report',{recipient,key}))
    c.tell(c.id,recipient,key,'spoken report');});
  return c.recall(recipient,key)?.value===value;
}

// This is the location alternative only (not a creature save). The visited
// quay and sight line are referee conditions. Each casting turn pays Magic;
// a fresh native quote, including the priced focus, is committed at the end.
function remote(c) {
  const {w,id,actor}=c, spell='Scrying', site=50000, key='quay pennant';
  const seenSite='surveyed quay';c.gain(id,seenSite,site,'prior personal visit',fixture);
  const quote=()=>w.options(id,spell,'slot').find(q=>q.ticket.cost.channel==='exclusive');
  const q=quote();if (!q||actor.con)return result(null,'没有可用的探知术付款，或已有专注未放弃');
  const start=c.at(),duration=q.ticket.cost.duration,marker='casting:'+spell;
  let paid=false;
  for(let i=0;i<duration/6;i++){
    let worked=false;
    c.turn(()=>{
      if(i===0)actor.con=marker;
      if(actor.con!==marker||!c.action('Magic: sustain casting',{spell}))return;
      worked=true;
      if(i+1===duration/6){const end=quote();paid=!!end&&w.member(id).io.commit(end.req,end.ticket);
        if(paid){actor.con=spell;w.fillFocus(id,spell,[id],606);
          c.emit('payment',{id,spell,rank:end.ticket.cost.rank,route:'slot',channel:'exclusive',source:w.rule(spell).ref});}}
    });
    if(!worked)break;
  }
  if(actor.con===marker)actor.con='';
  if(!paid)return result(null,'未完成持续施法');
  const sensor=c.recall(id,seenSite).value;
  c.emit('sensor',{site:sensor,start,completed:c.at()});
  const value=signal(c,id,sensor,site+10,!c.hard,key);
  return result(report(c,key,value),'传感器从亲访地点观察；报告须实际送到登记人');
}
function witness(c) {
  if(c.t===4)return remote(c);
  if(c.t!==1)return result(null,'本阶的鹰眼／死者见证没有接入');
  const animal='quay dog',key='departing ferry mark',value=signal(c,animal,c.hard?120:20,15,true,key);
  // The past event was not visible to the arriving investigator. The animal
  // comes to the landing *after* it; proximity now cannot create a memory.
  let until=0;
  c.turn(()=>{for(const m of c.choose('interview animal')){
    if(m==='ring'?itemCast(c,'ring','Speak with Animals',{wear:true,charges:true}):c.w.cast(c.id,m)){
      until=c.at()+600;break;}
  }});
  c.turn(()=>{if(c.step(20,5)&&c.at()<until&&c.action('ask animal',{animal,key}))c.tell(animal,c.id,key,'verbal interview');});
  return result(report(c,key,value),'已到场的动物只能报告自己目睹的标记');
}

function document(c,filing=false) {
  if(!filing&&c.t>2)return result(null,'本阶问道或回望历史事件未接入');
  const key=filing?'customs entry':'port entry',desk=10;
  // One literal sentence on one page. The semantic annotation belongs to the
  // fixture document; it is never an input to the casting/reading policy.
  const page={x:desk,entry:c.w.dice.die(12),script:'Dwarvish',cipher:c.hard};
  let until=0,seconds=0;
  c.turn(()=>{for(const m of c.choose('read page')){
    if(m==='helm'?itemCast(c,'interpreter','Comprehend Languages',{wear:true}):c.w.cast(c.id,m)){
      until=c.at()+3600;break;}
  }});
  if(until)for(let i=0;i<10;i++)c.turn(()=>{
    if(c.step(page.x)&&c.near(page.x,0)&&c.at()+6<=until&&c.action('read in contact',{script:page.script}))seconds+=6;
  });
  if(seconds===60&&!page.cipher)c.gain(c.id,key,page.entry,'literal reading',page.script+' manifest');
  c.emit('page-reading',{seconds,cipher:page.cipher,key});
  const received=report(c,key,page.entry);
  if(!filing)return result(received,'触及并读完一页的字面意思；不能破解密文');
  // The nominated original signer, not the translator, receives the text
  // and decides whether to sign. A telepathic exchange never enters here.
  const filed=received&&c.w.dice.die(20)+2>=[12,15,17,19][c.t-1];
  if(filed)c.gain('registrar','signed form',c.recall('registrar',key).value,'filed','registrar');
  c.emit('filing',{signer:'registrar',received,filed});return result(filed,'原代理人收译文后单独申报');
}

function influence(c,npc,request) {
  if(!c.near(npc.x,30)||!npc.hears||!npc.common||!c.action('Influence',{target:npc.id,request}))return false;
  const agrees=npc.stance==='willing'||npc.stance==='hesitant'&&c.w.rollCheck(c.id,'Persuasion',5,npc.dc,request);
  c.emit('decision',{who:npc.id,request,stance:npc.stance,agrees});return agrees;
}
function testimony(c) {
  const w=c.w, npc={id:'dock witness',x:15,common:true,hears:true,stance:c.alt?'hesitant':'willing',dc:[15,18,20,22][c.t-1]};
  const desk=55,key='docket marker',value=signal(c,npc.id,npc.x,c.hard?120:25,true,key);
  let obey=false,charmed=false,asked=false;
  for(let i=0;i<2&&!obey;i++)c.turn(()=>{
    for(const m of c.choose('obtain testimony',{refused:asked})){
      if(m==='ask'){asked=true;obey=influence(c,npc,'testify at desk');}
      else if(npc.common&&npc.hears&&c.near(npc.x,30))w.cast(c.id,m,{target:npc.id,range:Math.abs(c.x()-npc.x),preserve:true,apply(){
        const face=w.dice.die(20),dc=8+c.actor.p.pb+c.actor.p.prime,mod=c.t;
        obey=charmed=face+mod<dc;c.emit('witness-save',{face,mod,dc,charmed});
        c.actor.con=charmed?m:'';if(charmed)w.fillFocus(c.id,m,[npc.id],8*3600);
      }});
    }
  });
  for(let i=0;i<2&&obey;i++)w.round({},()=>{
    if(charmed&&c.actor.con!=='Suggestion')return;
    const from=npc.x;npc.x=Math.min(desk,from+30);c.emit('witness-walk',{from,to:npc.x});
    if(npc.x===desk){c.tell(npc.id,'registrar',key,'testimony at desk');if(charmed)c.actor.con='';}
  });
  return result(c.recall('registrar',key)?.value===value,'同意或受暗示不等于履约；须到桌前并提供自己所知的证词');
}
function exchange(c) {
  if(c.alt)return document(c,true);
  const guest={id:'envoy',x:25,language:'Dwarvish',willing:!c.hard,incapacitated:false};
  c.gain(c.id,'audience language',guest.language,'public briefing',fixture);
  const mark=signal(c,guest.id,guest.x,guest.x+5,true,'envoy berth');
  c.gain(c.id,'question','Which berth?', 'commission','registrar');
  c.turn(()=>{
    for(const m of c.choose('exchange mentally')){
      const helm=c.own('reader');
      if(!helm?.worn||helm.attunedTo!==c.id||!c.near(guest.x,30)||!guest.willing||!guest.language||guest.incapacitated)continue;
      // Telepathy itself has no action cost; the envoy can reply only after
      // the wearer initiates the conversation. No written-language grant.
      if(c.tell(c.id,guest.id,'question',m))c.tell(guest.id,c.id,'envoy berth',m);
    }
  });
  return result(c.recall(guest.id,'question')!==undefined&&c.recall(c.id,'envoy berth')?.value===mark,'自愿的具名对象收到问题，再用同一心灵联系回答');
}

function openLock(c,lock,quiet) {
  const {w,id,actor}=c;
  c.turn(()=>{for(const m of c.choose('open lock',{quiet})){
    if(lock.bolts===0)break;
    if(m==='pick'){
      const picks=c.own('picks');
      if(!picks||!c.step(lock.x,5)||!c.action('Utilize: pick',{item:picks.id}))continue;
      // The historical profile omits Sleight from the condensed mod table.
      // cards.py: the Rogue trained Sleight, specializing at 6. XPHB tool
      // proficiency grants advantage here, NOT a second proficiency bonus.
      const rogue=actor.p.cls==='Rogue', faces=[w.dice.die(20)];
      if(rogue)faces.push(w.dice.die(20));
      const floor=rogue&&w.features(id,'Reliable Talent')?10:1;
      const mod=actor.p.stat[1]+(rogue?actor.p.pb*(1+Number(actor.p.level>=6)):0)-2*actor.exhaust;
      const ok=Math.max(floor,...faces)+mod>=15;
      c.emit('pick-check',{id,faces,floor,mod,dc:15,ok});if(ok)lock.bolts--;
    }else{
      const range=Math.abs(c.x()-lock.x);if(range>w.rule('Knock').row.range.distance.amount||!lock.visible)continue;
      const cast=m==='chime'?itemCast(c,'chime','Knock',{charges:true,targets:[lock.id]}):w.cast(id,'Knock',{range,target:lock.id});
      if(cast){lock.bolts--;const source=m==='chime'?c.x():lock.x;
        lock.heard=Math.abs(source-lock.listener)<=300;c.emit('sound',{source,listener:lock.listener,heard:lock.heard});}
    }
  }});
  c.emit('lock-state',{...lock,quiet});return !lock.bolts&&(!quiet||!lock.heard);
}
const latch=(id,bolts=1)=>({id,x:20,visible:true,listener:100,bolts,heard:false});
function locks(c){return result(openLock(c,latch('chest',c.hard?2:1),c.alt),'指定锁的栓数与守听者实际听到的响声分别结算');}
function clearance(c){
  const lock=latch('custody gate'),gate=openLock(c,lock,false);
  const npc={id:'keeper',x:45,hears:true,common:true,stance:c.hard?'unwilling':'willing',dc:18};
  let granted=false;
  if(gate)c.turn(()=>{if(c.step(npc.x,5)&&influence(c,npc,'release clearance')){
    granted=c.bag.update('clearance',npc.id,p=>{p.issuer=npc.id;p.grantee=c.id;});
  }});
  if(granted)c.turn(()=>{if(c.action('receive clearance'))c.handoff('clearance',npc.id,c.id,npc.x,granted);});
  const permit=c.own('clearance');return result(gate&&permit?.issuer===npc.id&&permit.grantee===c.id,'越过实际封锁，由有权交接的人签发并交给指定人');
}

function water(c){
  const who='quartermaster',key='receiving-cask',stand=30,need=[4,12,20,30][c.t-1]*5;
  const entry=c.bag.read(key).fifths,deadline=c.at()+(c.hard?60:270);
  let flowing=false;
  c.turn(()=>{
    const jug=c.own('jug');if(!jug||!c.step(stand,5)||c.bag.free(c.id)<1)return;
    if(c.action('Magic: name fresh water',{item:jug.id}))c.bag.update('jug',c.id,x=>{x.liquid='fresh water';x.held=true;});
  });
  c.turn(()=>{if(c.own('jug')?.liquid==='fresh water'&&c.near(stand)&&c.action('Utilize: uncork jug'))flowing=true;});
  // At 2 gal/min a six-second interval pours one fifth of a gallon. The
  // receiving vessel is in the recipient's custody, not a counter of casts.
  while(flowing&&c.at()+6<=deadline&&c.bag.read(key).fifths-entry<need){
    const jug=c.own('jug'),cask=c.bag.read(key);
    if(!c.w.able(c.id)||!jug?.held||!jug.remaining||!c.near(stand)||cask.holder!==who||cask.fifths>=cask.capacity)break;
    c.w.round();c.bag.update('jug',c.id,x=>x.remaining--);c.bag.update(key,who,x=>x.fifths++);
    c.emit('pour',{from:jug.id,to:cask.id,who,liquid:jug.liquid,fifths:cask.fifths+1});
  }
  if(c.own('jug')?.held)c.turn(()=>{if(c.action('stow jug'))c.bag.update('jug',c.id,x=>{x.held=false;});});
  const received=c.bag.read(key).fifths-entry;c.emit('water-receipt',{received,need,unit:'1/5 gallon',who,deadline});
  return result(received>=need,'以指定收件桶实际增加的淡水计；高阶可能只交一部分');
}
function scroll(c){
  const desk=10,spell=c.actor.prepared.has('Shield')?'Shield':'Cure Wounds',product='scroll-'+spell;
  const row=c.w.rule(spell).row, table=c.w.rule('Scribing Spell Scrolls').row.entries.at(-1).rows[row.level];
  const gp=parseInt(table[2],10),duration=parseInt(table[1],10)*8*3600;
  const deadline=c.at()+duration+(c.hard?-60:60);
  const qualified=()=>c.actor.p.trained.has('Arcana')&&c.actor.prepared.has(spell)&&!row.components.m;
  let start=null;
  c.turn(()=>{
    if(!c.step(desk)||!qualified()||(c.own('scribe-funds')?.quantity??0)<gp||!c.action('inscribe commissioned scroll',{spell}))return;
    start=c.at();c.bag.update('scribe-funds',c.id,x=>{x.quantity-=gp;if(!x.quantity){x.alive=false;x.holder=null;}});
    c.emit('scribe-cost',{gp,spell,start,deadline});
  });
  if(start!==null){
    c.wait(Math.min(start+duration,deadline)-c.at());
    const worked=c.at()-start;c.emit('bench-work',{spell,worked,duration,x:c.x()});
    if(worked===duration&&qualified()&&c.w.able(c.id)&&c.near(desk,0)){
      c.bag.make({id:'exp:'+product,kind:'spell-scroll',label:product,uid:'Spell Scroll (Level 1)|XDMG',scrollLevel:1,
        spellUid:spell+'|XPHB',holder:c.id,scribe:c.id,saveDC:8+c.actor.p.pb+c.actor.p.prime,attack:c.actor.p.pb+c.actor.p.prime,
        sourceRef:c.w.rule('Scribing Spell Scrolls').ref});
      c.turn(()=>{if(c.at()<deadline&&c.action('deliver commission'))c.handoff(product,c.id,'registrar',desk,true);});
    }
  }
  return result(c.bag.read(product)?.holder==='registrar','限一工作日的委托；仅交回制成的实际一环卷轴');
}
function repair(c){
  const wearer='quartermaster',site=20,key='cloak';
  // A distinct, newly presented damage site. A structural sample has a
  // broken metal clasp in addition to the fabric tear; sewing fixes only one.
  c.bag.update(key,wearer,o=>{o.brokenClasp=c.hard;});
  c.turn(()=>{const tool=c.own('loom'),o=c.bag.read(key);
    if(o.holder===wearer&&o.fabric==='linen'&&o.tear&&tool&&c.step(site,5)&&c.action('Utilize: mend clothing',{item:tool.id,key})&&
       c.w.rollCheck(c.id,'untrained weaving',1,10,'mend tear'))c.bag.update(key,wearer,x=>{x.tear=false;});
  });
  const o=c.bag.read(key);c.emit('repair-inspection',{key,tear:o.tear,brokenClasp:o.brokenClasp});
  return result(!o.tear&&!o.brokenClasp,'使用织工工具修衣，不能把布面修好当作金属扣也已修好');
}

function dispatch(c){
  const key='duty order',recipient='garrison',text='Report to berth '+c.w.dice.die(12),runner={x:10,mandate:!c.hard};
  const destination=c.alt?70:6000,deadline=c.at()+18;
  c.gain(c.id,key,text,'dispatch brief','registrar');let sent=false;
  c.turn(()=>{for(const method of c.choose('send dispatch')){
    if(method==='Sending'){
      // Same plane; the sender met the named receiver at the public muster.
      if(c.w.cast(c.id,method,{target:recipient,apply(){sent=c.tell(c.id,recipient,key,method);}}))break;
    }else if(method==='stone'){
      const a=c.own('stone-a'),b=c.bag.read('stone-b');
      if(!a||!b?.holder||b.pair!==a.pair||a.spent||b.spent||text.split(/\s+/).length>25)continue;
      if(itemCast(c,'stone-a','Sending',{targets:[b.holder]})){
        for(const [k,h] of [['stone-a',c.id],['stone-b',b.holder]])c.bag.update(k,h,x=>{x.spent=true;});
        c.tell(c.id,b.holder,key,'paired Sending Stones');sent=true;break;
      }
    }else if(c.step(runner.x,5)&&c.action('entrust order')&&runner.mandate){c.tell(c.id,'courier',key,'spoken order');break;}
  }});
  while(!sent&&c.recall('courier',key)&&c.at()+6<=deadline){
    c.w.round();const from=runner.x;runner.x=Math.min(destination,runner.x+30);c.emit('courier-walk',{from,to:runner.x});
    if(runner.x===destination){sent=c.tell('courier',recipient,key,'courier arrived');break;}
  }
  return result(c.recall(recipient,key)?.value===text,'传讯石只联系另一石的实际持有人；替代路线须由受托者及时跑到驻地');
}
function travel(c){
  if(c.t===1){
    const dest=c.hard?150:60;let pass=false;
    c.turn(()=>{pass=c.step(10)&&c.action('survey crossing')&&c.w.rollCheck(c.id,c.alt?'Athletics':'Survival',c.alt?0:4,12,'crossing');});
    for(let i=0;i<2&&pass;i++)c.turn(()=>c.w.walk(c.id,dest));
    return result(pass&&c.near(dest,0),'低阶为本人渡口路线；判定后须走到出口');
  }
  const posts=c.alt&&c.t>=3?8:1,party=c.w.ids;
  let arrived=0;
  for(let i=1;i<=posts;i++){
    const x=i*60000,token=c.own('sample-'+i);
    // Locations are public destinations. Only the linked-object outcome is
    // implemented: an unverified token must not silently imply a perfect hit.
    let landed=false;
    c.turn(()=>{
      const visible=party.filter(j=>j===c.id||!c.hard&&c.w.distance(c.id,j)<=10);
      const linked=token?.fromPost===i&&token.plane==='Material'&&c.at()-token.takenAt<180*86400;
      c.emit('boarding',{post:i,visible,linked:!!linked});
      if(!linked||visible.length!==party.length||!party.every(j=>c.w.able(j)))return;
      c.w.cast(c.id,'Teleport',{targets:party,apply(){
        for(const j of party)c.w.s(j).x=x;
        landed=true;c.emit('convoy-arrived',{post:i,x,ids:party,token:token.id});
      }});
    });
    if(!landed||!party.every(j=>c.w.s(j).x===x))break;
    arrived++;
  }
  c.emit('itinerary',{arrived,posts});return result(arrived===posts,'检验原乘员、关联物和每一跳的实际到达；不能按最高法术环数推算');
}

export const routes = Object.freeze({
  '6.1':{run:witness,gap:'限一阶动物和四阶亲访地点；其他见证、遥视与隐蔽方式未补齐'},
  '6.2':{run:document,gap:'限低阶字面译读；没有通神、异界回答或历史回望'},
  '7.2':{run:testimony,gap:'限到场作证与无害暗示；诚实之域、免疫及其他抗力未穷举'},
  '7.3':{run:exchange,gap:'心灵互答与书面申报分开；不模拟长休改语种或所有语言能力'},
  '8.2':{run:locks,gap:'限普通锁、工具和敲击；没有穷举多重封锁、向导和其他无声办法'},
  '9.1':{run:water,gap:'限持壶向收件桶倒水；不代表造水法术或所有高阶需求'},
  '9.2':{run:scroll,gap:'限一环卷轴的单日委托；整扇栅门、造绳和其他工期未核完'},
  '9.3':{run:repair,gap:'限织工工具修布；其他材质和修复术未接'},
  '10.0':{run:dispatch,gap:'限同位面驻地、既定石对和短程受托人；未穷举跨位面或其他代理'},
  '10.1':{run:travel,gap:'只跑低阶渡口、同位面关联物及八站；跨位面、法阵等未接'},
  '10.3':{run:clearance,gap:'限普通封锁及真实具权交接者；复杂封锁、委派链未接'},
});
export function perform(w,code,t,option){return routes[code].run(scene(w,t,option));}
