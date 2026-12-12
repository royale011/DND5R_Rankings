// Sins of Our Elders: city investigation, remembrance and public correction.
import {readFileSync} from 'node:fs';
import {createHash} from 'node:crypto';
import {basename} from 'node:path';
import {fileURLToPath} from 'node:url';
import {isDeepStrictEqual as equal} from 'node:util';
import {evaluateObjectives} from './objectives.mjs';
import {cardContract} from './card_contracts.mjs';

const root = new URL('./', import.meta.url);
const read = name => readFileSync(new URL(name, root));
const sha = bytes => createHash('sha256').update(bytes).digest('hex');
function check(ok, message) { if (!ok) throw Error(message); }
const manifest = read('manifest.json'), edition = sha(manifest);
check(edition === basename(fileURLToPath(root)), 'wrong 2C edition');
for (const [name, hash] of Object.entries(JSON.parse(manifest))) check(sha(read(name)) === hash, 'changed 2C member: '+name);
const {parent, sources} = JSON.parse(read('hearing.json'));
check(/^[a-f0-9]{64}$/.test(parent), 'invalid memory parent');
const {openMemoryScene} = await import(new URL(`../${parent}/memory.mjs`, root));
const project = sources.card.sourceId;
const ref = key => sources[key].sourceId;
const tests = ['tests/test_adventure_memory_hearing.py', 'tests/adventure_memory_hearing.mjs'];

export const times = Object.freeze({dusk: 13*3600, retreat: 13*3600+240, fade: 13*3600+300,
  dawn: 21*3600, midnight: 39*3600, end: 39*3600+600});
export const people = Object.freeze({magistrate: 'hearing', overseer: 'Hwang Jung-Soon', proprietor: 'Bi Chin-Hae',
  noble1: 'Nah Dae-Shim', noble2: 'Da Ju-Won', adviser: 'Young-Gi', spirit: 'spirit'});
const {magistrate, overseer, proprietor, noble1, noble2, adviser, spirit} = people;
const PC = 'cleric', tiger = 'retreating-tiger';
const audience = ['Tiger delegates','Phoenix delegates','Haetae delegates'];
const tokens = ['record1', 'record2', 'amulet']; // actual lantern, cup, amulet
const folios = ['folio-a', 'folio-b', 'folio-copy'];
const history = {tiger: 'verifiable-history1', phoenix: 'verifiable-history2'};
const tokenOrigin = {record1: 'tiger', record2: 'phoenix'};
const messages = {
  tiger: 'I read Won-Ha’s memorial at the Tiger shrine: Dae Won-Ha, Warrior for the People. Please enter this firsthand report in your inquiry.',
  phoenix: 'Bi Chin-Hae remembers Won-Ha as a regular patron, magistrate and benefactor. He identified her named cup. Please enter his testimony in your inquiry.',
};
const roads = [
  ['seat', 'worksite', 1800], ['worksite', 'trailhead', 60], ['trailhead', 'shrine', 400],
  ['seat', 'tea', 1200], ['tea', 'baduk', 900], ['tea', 'estate', 1200], ['seat', 'annex', 600],
  ['seat', 'park', 900], ['annex', 'park', 600],
].flatMap(([a,b,feet]) => [{from:a,to:b,feet}, {from:b,to:a,feet}]);
roads.push({from:'garden',to:'estate',feet:30});
const district = {worksite:'tiger', trailhead:'tiger', shrine:'tiger', tea:'phoenix', baduk:'phoenix', estate:'phoenix', garden:'phoenix'};
const safeRest = new Set(['seat','annex','tea']);
const actorRows = {[magistrate]:'seat', [overseer]:'worksite', [proprietor]:'tea', [noble1]:'baduk', [noble2]:'baduk',
  [adviser]:'garden', [spirit]:'unseen', [tiger]:'unseen', ...Object.fromEntries(audience.map(id=>[id,'annex']))};
const itemRows = [{id:tokens[0],zone:'shrine'}, {id:tokens[1],holder:proprietor}, {id:tokens[2],holder:adviser},
  ...folios.map(id=>({id,holder:PC}))];
const reading = (subject,field,value) => ({kind:'observed',subject,field,value});
const fact = sense => (subject,predicate,value=true) => ({sense,subject,predicate,value});
const seeing = fact('sight'), heard = fact('hearing');
const yes = (effects=[],payload={},information=[]) => ({ok:true,apply:true,effects,payload,information});
const no = (reason,information=[]) => ({ok:false,reason,information});
const offer = condition => condition ? [{}] : [];
const work = (duration=6,channel='exclusive') => ({duration,channel,payment:null});
const fields = ['provenance','medium','testimony','history','response','fog','danger','pursuit','publication'];

export function openMemoryHearing({level=6,seed=1,dust=1,copperWire=true,receiving=['tiger','phoenix'],moveRecipientAt=times.dawn}={}) {
  check(typeof copperWire==='boolean' && Array.isArray(receiving) && receiving.every(x=>Object.hasOwn(history,x)) &&
    new Set(receiving).size===receiving.length && (moveRecipientAt===null || Number.isSafeInteger(moveRecipientAt) &&
    moveRecipientAt>0 && moveRecipientAt<times.midnight), 'invalid authored hearing setup');
  return openMemoryScene({level,seed,dust}, {start:'seat',resident:proprietor,targets:[proprietor,overseer,magistrate],
    copperWire,restAt:at=>safeRest.has(at),bind:core=>bindHearing(core,new Set(receiving),moveRecipientAt)});
}

function bindHearing(core,scope,moveRecipientAt) {
  const {party,clock,dice,observe,memoryEffect,available,able} = core;
  const [cleric] = party.actors;
  const adapters = [...core.casts], events = [], notes = new Map();
  let recoveryDistrict = null, gameDone = false, researchAt = null;
  let fog = false, pursuit = 'none', danger = 'continuing', presented = [], response = 'unmanifested';
  const facts = id => core.known(id).facts;
  const pos = (ctx,id) => ctx.positions.find(p=>p.id===id);
  const local = (o,zone) => o.visible.at===zone;
  const here = (ctx,id) => pos(ctx,PC).at===pos(ctx,id).at;
  const held = (ctx,id,holder=PC) => pos(ctx,id).holder===holder;
  const has = (rows,subject,predicate) => rows.some(f=>f.subject===subject&&f.predicate===predicate);
  const asked = (o,id,topic) => has(o.facts,id,topic);
  const known = (o,id) => asked(o,id,'identity');
  const visible = (o,id) => known(o,id) && o.visible.people.some(p=>p.id===id);
  const shown = (o,id) => o.visible.items.some(p=>p.id===id&&p.holder===PC);
  const clue = (rows,origin) => rows.find(f=>origin==='tiger' ? f.subject==='shrine'&&f.predicate==='inscription' :
    origin==='phoenix' ? f.subject===proprietor&&f.predicate==='history' : f.predicate===origin);
  const tell = (ctx,...rows) => observe(ctx,{[PC]:rows});
  const source = key => sources[key]?.sourceId ?? core.rules[key].ref.sourceId;
  const stamp = key => ({edition,sourceRef:source(key),testRefs:tests,observes:fields});
  function action(id,key,offers,resolve,apply=()=>{},time=()=>work()) {
    const propose = o => available() ? offers(o) : [];
    adapters.push({...stamp(key),id,propose,begin:()=>({ok:true}),
      precheck(o,d) {
        const {adapterId,...args}=d;
        check(propose(o).some(x=>equal(x,args)), 'not currently declarable: '+id);
        return time(o,d);
      },resolve,apply});
  }
  function world(id,key,when,decide,apply=()=>{}) {
    const stampRow=stamp(key);
    adapters.push({...stampRow,id,propose:()=>[],world:decide,apply});
    events.push({at:when,adapterId:id,sourceRef:stampRow.sourceRef});
  }
  function roll(skill,dc,advantage=false) {
    const p=cleric.actor.p, modifier=p.mod[skill], minimum=p.floor[skill]??1;
    check(Number.isInteger(modifier), 'unrepresented check: '+skill);
    const faces=Array.from({length:advantage||p.adv[skill]?2:1},()=>dice.die(20));
    const total=Math.max(minimum,...faces)+modifier-cleric.actor.exhaust*2;
    return {skill,dc,modifier,faces,total,success:total>=dc};
  }
  const move = (ctx,id,to) => {
    const from=pos(ctx,id).at;
    return {kind:'transfer',mode:'movement',edgeId:`${from}>${to}`,ids:[id],from,to,capacity:1,
      loads:[{id,units:1},...ctx.positions.filter(p=>p.holder===id).map(p=>({id:p.id,units:0}))]};
  };
  const give = (ctx,id,to) => ({kind:'custody',entityId:id,at:pos(ctx,id).at,fromHolder:pos(ctx,id).holder,toHolder:to});
  const others = (positions,place) => positions.filter(p=>p.kind==='passenger'&&p.at===place&&p.id!==tiger);
  function arrive(ctx,place) {
    const rows=others(ctx.positions,place).map(p=>seeing(p.id,'identity'));
    if (rows.length) tell(ctx,...rows);
  }
  function clearMemory(ctx) {
    for (const id of [overseer,proprietor]) memoryEffect('restore',id,ctx.now);
  }
  world('briefed','briefing',0,()=>yes([
    reading(spirit,'response','unmanifested'),reading('public-record','history','uncorrected'),
    reading(magistrate,'testimony','none'),reading('city','danger','continuing'),reading('city','fog','clear'),
    reading(tiger,'pursuit','none'),...tokens.slice(0,2).flatMap(id=>[reading(id,'provenance','unverified'),reading(id,'medium','unreceived')]),
  ]),ctx=>{
    tell(ctx,seeing(magistrate,'identity'),heard(magistrate,'briefing',['worksite','tea','park','investigate']),
      heard(magistrate,'sending-permission','this inquiry only'));
    // These firsthand memories predate tonight's fog.
    observe(ctx,{[proprietor]:[seeing('Dae Won-Ha','regular-patron'),seeing('record2','named-cup')],
      [adviser]:[seeing('Dae Won-Ha','personal-acquaintance')],[overseer]:[seeing('worksite','setbacks')]});
  });
  world('night-fog','fog',times.dusk,ctx=>yes([move(ctx,tiger,'worksite'),move(ctx,spirit,'tea'),
    reading('city','fog','lightly-obscured'),reading(tiger,'pursuit','at-worksite')]),ctx=>{
    fog=true;pursuit='at-worksite';
    const rows={
      [magistrate]:[seeing('city','night-fog')],
      [overseer]:[seeing('city','night-fog'),seeing(tiger,'attacked-worksite')],
      [proprietor]:[seeing('city','night-fog'),seeing(spirit,'at-tea-in-fog','resembles Dae Won-Ha')],
    };
    if (available()&&able()) rows[PC]=[seeing('city','night-fog')];
    observe(ctx,rows);
  });
  world('last-tiger-retreats','attack',times.retreat,ctx=>yes([move(ctx,tiger,'trailhead'),reading(tiger,'pursuit','retreating')]),ctx=>{
    pursuit='retreating';
    const rows={[overseer]:[seeing(tiger,'fled-toward-trees')]};
    if (['worksite','trailhead'].includes(pos(ctx,PC).at)&&available()&&able()) rows[PC]=[seeing(tiger,'actual-retreat','trailhead')];
    observe(ctx,rows);
  });
  world('fog-disperses','memory',times.fade,ctx=>{
    const checks=[[overseer,'Guard'],[proprietor,'Noble']].map(([target,key])=>{
      const face=dice.die(20),modifier=sources[key].wisdomModifier;
      return {target,face,modifier,dc:16,failed:face+modifier<16,sourceRef:source('memory'),statBlock:ref(key)};
    });
    return yes([move(ctx,tiger,'unseen'),move(ctx,spirit,'unseen'),reading(tiger,'pursuit','vanished'),
      reading('city','fog','clear')],{checks},[...checks,{target:magistrate,immune:true,sourceRef:source('magistrate')}]);
  },(ctx,{payload})=>{
    fog=false;pursuit='vanished';
    recoveryDistrict=district[pos(ctx,PC).at]??null;
    for (const {target,failed} of payload.checks) if (failed) memoryEffect('forget',target,ctx.now,times.dusk,ctx.now);
  });
  if (moveRecipientAt!==null) world('magistrate-moves','card',moveRecipientAt,ctx=>yes([move(ctx,magistrate,'annex')]),ctx=>{
    if (pos(ctx,PC).at==='annex'&&available()&&able()) tell(ctx,seeing(magistrate,'identity'));
  });

  const mayVisit = (to,at) => at<times.fade||!district[to]||recoveryDistrict===null||recoveryDistrict===district[to];
  const exits = o => roads.filter(e=>e.from===o.visible.at&&o.own.state.speed>0&&mayVisit(e.to,clock())&&
    (e.to!=='trailhead'||e.from==='shrine'||has(o.facts,'trailhead','route'))).map(e=>({to:e.to}));
  action('walk','card',exits,ctx=>{
    const {to}=ctx.attempt,from=pos(ctx,PC).at;
    if (!roads.some(e=>e.from===from&&e.to===to)) return no('origin changed');
    if (!mayVisit(to,ctx.now)) return no('second recovery district not in this window');
    return yes([move(ctx,PC,to)],{to});
  },(ctx,{payload:{to}})=>{
    if (ctx.now>=times.fade&&district[to]) recoveryDistrict??=district[to];
    arrive(ctx,to);
  },(o,{to})=>{
    const seconds=Math.ceil(6*roads.find(e=>e.from===o.visible.at&&e.to===to).feet/o.own.state.speed);
    return work(seconds,seconds>6?'exclusive':'movement');
  });
  action('ask-overseer','tiger',o=>offer(visible(o,overseer)&&!asked(o,overseer,'rumor')),ctx=>here(ctx,overseer)?yes():no('overseer not here'),
    ctx=>tell(ctx,heard(overseer,'rumor','workers suspect sabotage; no known culprit')));
  action('search-treeline','shrine',o=>offer(local(o,'worksite')&&!has(o.facts,'trailhead','route')&&!has(o.facts,'trailhead','searched')),()=>{
    const test=roll('Perception',14);
    return yes([],test,[{...test,sourceRef:ref('shrine')}]);
  },(ctx,{payload:{success}})=>tell(ctx,seeing('trailhead','searched'),...(success?[seeing('trailhead','route','found worn stones')]:[])));
  action('follow-tiger','shrine',o=>offer(local(o,'worksite')&&pursuit==='retreating'&&has(o.facts,tiger,'actual-retreat')&&o.own.state.speed>0),ctx=>{
    if (pos(ctx,tiger).at!=='trailhead'||pursuit!=='retreating') return no('tiger has vanished');
    return yes([move(ctx,PC,'trailhead'),reading(PC,'pursuit','trail-followed')]);
  },ctx=>tell(ctx,seeing('trailhead','route','followed actual retreat')),o=>work(Math.ceil(360/o.own.state.speed)));
  action('read-shrine','shrine',o=>offer(local(o,'shrine')&&!clue(o.facts,'tiger')),()=>yes(),
    ctx=>tell(ctx,seeing('shrine','inscription','Dae Won-Ha, Warrior for the People')));
  action('lift-lantern','shrine',o=>offer(local(o,'shrine')&&!!clue(o.facts,'tiger')&&o.visible.items.some(x=>x.id===tokens[0]&&x.holder===null)),
    ctx=>pos(ctx,tokens[0]).at==='shrine'&&held(ctx,tokens[0],null)?yes([give(ctx,tokens[0],PC)]):no('lantern no longer on pedestal'),
    ctx=>tell(ctx,seeing(tokens[0],'memento','blue-flame stone lantern from the shrine')));

  action('wait-for-baduk','baduk',o=>offer(visible(o,noble1)&&visible(o,noble2)&&!gameDone),()=>yes(),()=>{gameDone=true;},()=>work(3*3600));
  action('interrupt-baduk','baduk',o=>offer(visible(o,noble1)&&visible(o,noble2)&&!gameDone&&!asked(o,noble1,'asked-to-pause')),()=>{
    const test=roll('Persuasion',16);return yes([],test,[{...test,sourceRef:ref('baduk')}]);
  },(ctx,{payload:{success}})=>{gameDone=success;tell(ctx,heard(noble1,'asked-to-pause'));});
  action('ask-nobles','nobles',o=>offer(gameDone&&visible(o,noble1)&&visible(o,noble2)&&!asked(o,noble1,'attack-account')),
    ctx=>here(ctx,noble1)&&here(ctx,noble2)?yes():no('nobles have left'),ctx=>tell(ctx,
      ...[noble1,noble2].map(id=>heard(id,'attack-account','saw a strange woman before passing out; neither knows her identity'))));
  action('ask-proprietor','cup',o=>offer(visible(o,proprietor)&&asked(o,noble1,'attack-account')&&!asked(o,proprietor,'history')),
    ctx=>here(ctx,proprietor)&&has(facts(proprietor),'Dae Won-Ha','regular-patron')?yes():no('no firsthand reply'),
    ctx=>tell(ctx,heard(proprietor,'history','Won-Ha was a regular patron and a magistrate remembered for social works'),
      heard(proprietor,'park-lead','saw her likeness at the Park of the Elders near midnight'),
      heard(proprietor,'cup-origin','the cup on his shelf bears her name'),heard(proprietor,'knows-adviser','Young-Gi visits this shop')));
  action('borrow-cup','cup',o=>offer(visible(o,proprietor)&&asked(o,proprietor,'cup-origin')&&o.visible.items.some(p=>p.id===tokens[1]&&p.holder===proprietor)),
    ctx=>here(ctx,proprietor)&&held(ctx,tokens[1],proprietor)?yes([give(ctx,tokens[1],PC)]):no('cup unavailable'),
    ctx=>tell(ctx,seeing(tokens[1],'memento','named teacup pulses at Won-Ha’s name')));
  action('ask-about-fog','memory',o=>[proprietor,overseer].filter(id=>visible(o,id)).map(target=>({target})),ctx=>{
    const {target}=ctx.attempt;
    const actual=facts(target).find(f=>[tiger,spirit].includes(f.subject)&&['at-tea-in-fog','attacked-worksite'].includes(f.predicate));
    return here(ctx,target)&&actual?yes([],{target,value:actual.value,seen:actual.subject}):no('no retained firsthand fog memory');
  },(ctx,{payload:{target,value,seen}})=>tell(ctx,heard(target,'fog-account',{seen,value})));

  action('request-research','research',o=>offer(visible(o,magistrate)&&!!(clue(o.facts,'tiger')||clue(o.facts,'phoenix'))&&researchAt===null),
    ctx=>here(ctx,magistrate)?yes():no('magistrate not present'),ctx=>{researchAt=ctx.now+4*3600;});
  action('hear-research','research',o=>offer(visible(o,magistrate)&&researchAt!==null&&clock()>=researchAt&&!asked(o,magistrate,'research')),
    ctx=>here(ctx,magistrate)?yes():no('magistrate not present'),ctx=>tell(ctx,heard(magistrate,'research',
      'Won-Ha was celebrated; Tiger District honored her with a shrine; close to Young-Gi; eclipsed by Young-Soo')));
  action('request-introduction','estate',o=>offer(visible(o,magistrate)&&!asked(o,magistrate,'intro')&&
    (asked(o,magistrate,'research')||asked(o,proprietor,'knows-adviser'))),ctx=>here(ctx,magistrate)?yes():no('magistrate not present'),
    ctx=>tell(ctx,heard(magistrate,'intro','message to the guards for a meeting with Young-Gi')));
  action('enter-garden','estate',o=>offer(local(o,'estate')&&asked(o,magistrate,'intro')),ctx=>yes([move(ctx,PC,'garden')]),ctx=>arrive(ctx,'garden'));
  action('show-young-gi','estate',o=>offer(visible(o,adviser)&&tokens.slice(0,2).some(id=>shown(o,id))&&!asked(o,adviser,'past')),
    ctx=>here(ctx,adviser)&&tokens.slice(0,2).some(id=>held(ctx,id))&&has(facts(adviser),'Dae Won-Ha','personal-acquaintance')?yes():no('no memento to show'),
    ctx=>tell(ctx,heard(adviser,'past','her work built the city’s prosperity and equality, but was attributed to Young-Soo'),
      heard(adviser,'park-lead','Won-Ha appears at the statue late at night')));
  action('borrow-amulet','estate',o=>offer(visible(o,adviser)&&asked(o,adviser,'park-lead')&&o.visible.items.some(p=>p.id==='amulet'&&p.holder===adviser)),
    ctx=>here(ctx,adviser)&&held(ctx,'amulet',adviser)?yes([give(ctx,'amulet',PC)]):no('amulet unavailable'),
    ctx=>tell(ctx,seeing('amulet','memento','tarnished symbol of office with Won-Ha’s name')));

  // One source trail per physical sheet. Copying it never creates another origin.
  const copyable = ['tiger','phoenix','rumor','fog-account'];
  action('write-record','card',o=>folios.filter(id=>shown(o,id)&&!notes.has(id)).flatMap(item=>
    copyable.filter(origin=>!!clue(o.facts,origin)).map(origin=>({item,origin}))),ctx=>{
    const {item,origin}=ctx.attempt,originFact=clue(facts(PC),origin);
    return held(ctx,item)&&!notes.has(item)&&originFact?yes([],{item,origin,originFact}):no('cannot write a missing source');
  },(ctx,{payload:{item,origin,originFact}})=>notes.set(item,Object.freeze({origin,source:originFact,writtenAt:ctx.now})),()=>work(60));
  action('copy-record','card',o=>folios.filter(id=>shown(o,id)&&notes.has(id)).flatMap(original=>
    folios.filter(id=>shown(o,id)&&!notes.has(id)).map(item=>({item,original}))),ctx=>{
    const {item,original}=ctx.attempt;
    return held(ctx,item)&&held(ctx,original)&&!notes.has(item)&&notes.has(original)?yes([],{item,original}):no('cannot copy without both sheets');
  },(ctx,{payload:{item,original}})=>notes.set(item,Object.freeze({...notes.get(original),copyOf:original,copiedAt:ctx.now})),()=>work(60));
  action('read-record','card',o=>folios.filter(id=>shown(o,id)&&notes.has(id)).map(item=>({item})),ctx=>{
    const {item}=ctx.attempt;return held(ctx,item)&&notes.has(item)?yes([],{item}):no('sheet unavailable');
  },(ctx,{payload:{item}})=>tell(ctx,seeing(item,'durable-copy',notes.get(item))));
  function receipt(origin,via,originFact,effects=[]) {
    if (!Object.hasOwn(history,origin)) return no('not an independent historical source');
    if (!scope.has(origin)) return no('recipient does not accept this scope');
    if (!originFact) return no('no authenticated source to receive');
    const id=tokens[origin==='tiger'?0:1];
    const medium=via==='artifact'?'artifact':'verified-testimony';
    effects.push(reading(id,'provenance',history[origin]),reading(id,'medium',medium));
    if (via!=='artifact') effects.push(reading(magistrate,'testimony',history[origin]));
    return yes(effects,{origin,via,source:originFact},[{sourceRef:ref(origin==='tiger'?'shrine':'cup'),
      recipient:'Kun Ahn-Jun',origin,via,witness:originFact.subject}]);
  }
  function receive(ctx,{payload:{origin,via,source}}) {
    observe(ctx,{[magistrate]:[(via==='record'||via==='artifact'?seeing:heard)(PC,'accepted-history',{origin,via,source})]});
  }
  action('hand-in','card',o=>visible(o,magistrate)?[...tokens.slice(0,2),...folios].filter(id=>shown(o,id)&&
    (notes.has(id)||!!clue(o.facts,tokenOrigin[id]))).map(item=>({item})):[],ctx=>{
    const {item}=ctx.attempt;
    if (!here(ctx,magistrate)||!held(ctx,item)) return no('item did not reach the magistrate');
    const note=notes.get(item),origin=note?.origin??tokenOrigin[item];
    return receipt(origin,note?'record':'artifact',note?.source??clue(facts(PC),origin),[give(ctx,item,magistrate)]);
  },receive,()=>work(6,'main'));
  action('borrow-back','card',o=>visible(o,magistrate)?tokens.slice(0,2).filter(id=>o.visible.items.some(p=>p.id===id&&p.holder===magistrate)).map(item=>({item})):[],
    ctx=>here(ctx,magistrate)&&held(ctx,ctx.attempt.item,magistrate)?yes([give(ctx,ctx.attempt.item,PC)]):no('magistrate cannot return this item'));
  action('report-history','card',o=>visible(o,magistrate)?copyable.filter(origin=>!!clue(o.facts,origin)).map(origin=>({origin})):[],ctx=>{
    const {origin}=ctx.attempt;
    return here(ctx,magistrate)?receipt(origin,'speech',clue(facts(PC),origin)):no('listener moved; nothing received');
  },receive);
  const sendingGrants=cleric.sourceInventory.filter(g=>g.resource==='Sending'&&g.families?.some(f=>['slot','intervention'].includes(f)));
  action('send-history','Sending',o=>known(o,magistrate)&&asked(o,magistrate,'sending-permission')?
    Object.keys(history).filter(origin=>!!clue(o.facts,origin)).flatMap(origin=>sendingGrants.flatMap(g=>
      cleric.io.enumerate({actorId:PC,claim:{spell:'Sending',grantId:g.grantId}},cleric.io.snapshot())
        .filter(q=>q.cost.channel==='main'&&q.cost.duration===6&&['slot','intervention'].includes(q.cost.route))
        .map(q=>({origin,target:magistrate,spell:'Sending',grantId:g.grantId,route:q.cost.route,rank:q.cost.rank})))):[],ctx=>{
    check(ctx.paid,'unpaid Sending');
    const {origin}=ctx.attempt,message=messages[origin];
    check(message.split(/\s+/u).length<=25,'Sending exceeds the word limit');
    const result=receipt(origin,'Sending',clue(facts(PC),origin));
    return {...result,information:[...(result.information??[]),{sourceRef:ref('Sending'),message,recipient:'Kun Ahn-Jun',
      reply:result.ok?'Received for this inquiry.':'I heard you, but cannot accept that scope.'}]};
  },receive,(o,d)=>cleric.io.plan(o,d));

  world('midnight-manifestation','park',times.midnight,ctx=>{
    const present=pos(ctx,PC).at==='park'&&[adviser,proprietor].some(id=>has(facts(PC),id,'park-lead'));
    return yes([...audience.map(id=>move(ctx,id,'park')),...(present?[move(ctx,spirit,'park'),reading(spirit,'response','manifested'),
      reading('city','fog','park-obscured'),reading('park','danger','two-gargoyles')]:[])],{present});
  },(ctx,{payload:{present}})=>{
    if (present) {fog=true;response='manifested';}
    if (pos(ctx,PC).at==='park'&&available()&&able()) tell(ctx,...audience.map(id=>seeing(id,'identity')),...(present?[seeing(spirit,'identity')]:[]));
  });
  world('park-fog-disperses','park',times.midnight+300,ctx=>{
    const hostile=response==='manifested'&&pos(ctx,PC).at==='park';
    return yes([reading('city','fog','clear'),...(hostile?[reading(spirit,'response','hostile')]:[])],{hostile});
  },(_,{payload:{hostile}})=>{fog=false;if(hostile)response='hostile';});
  const spiritLocal=o=>local(o,'park')&&visible(o,spirit);
  const tokenSets=ids=>ids.reduce((sets,id)=>[...sets,...sets.map(set=>[...set,id])],[[]]).slice(1);
  action('present-mementos','park',o=>spiritLocal(o)&&['manifested','calmed'].includes(response)?
    tokenSets(tokens.filter(id=>shown(o,id))).filter(set=>!equal(set,presented)&&presented.every(id=>set.includes(id))).map(items=>({items})):[],ctx=>{
    const {items}=ctx.attempt;
    if (!here(ctx,spirit)||!items.every(id=>held(ctx,id))) return no('mementos not before the spirit');
    return yes([reading(spirit,'response','calmed'),reading('park','danger','gargoyles-vanished'),
      ...(items.length>=2?[reading('city','fog','clear')]:[])],{items});
  },(ctx,{payload:{items}})=>{presented=items;response='calmed';if(items.length>=2)fog=false;});
  action('hear-won-ha','background',o=>offer(spiritLocal(o)&&response==='calmed'&&!asked(o,spirit,'story')),
    ctx=>here(ctx,spirit)?yes():no('spirit not here'),ctx=>tell(ctx,heard(spirit,'story',{
      works:'Won-Ha protected the wilderness and shared the prosperity of Yeonido with laborers and artisans.',
      suppression:'Young-Gi undermined Won-Ha and publicly credited her achievements to Queen Young-Soo.',
    })));
  const restSpirit=ctx=>[reading('city','danger','ended'),reading('city','fog','clear'),move(ctx,spirit,'unseen')];
  const charm=()=>({sourceRef:ref('three'),uncovered:'Memory of the Ancestors charm is not instantiated'});
  action('seek-peace','pledge',o=>response==='calmed'&&spiritLocal(o)&&asked(o,spirit,'story')?
    (presented.length===3?[{method:'three-mementos'}]:[{method:'Persuasion'},{method:'Deception'}]):[],ctx=>{
    if (!here(ctx,spirit)||!presented.every(id=>held(ctx,id))) return no('presented originals are no longer here');
    if (presented.length===3) return yes([reading(spirit,'response','at-rest'),...restSpirit(ctx)],{next:'at-rest'},[charm()]);
    const test=roll(ctx.attempt.method,16,presented.length===2);
    return yes([reading(spirit,'response',test.success?'requests-promise':'hostile')],
      {next:test.success?'requests-promise':'hostile'},[{...test,sourceRef:ref('pledge')}]);
  },(ctx,{payload:{next}})=>{
    response=next;
    if (next==='at-rest') {danger='ended';fog=false;clearMemory(ctx);}
    if (next==='hostile') tell(ctx,seeing(spirit,'attacks'));
  });
  action('make-promise','pledge',o=>offer(spiritLocal(o)&&response==='requests-promise'),ctx=>here(ctx,spirit)?
    yes([reading(spirit,'response','awaits-public-truth')]):no('no promise delivered'),()=>{response='awaits-public-truth';});
  const threeShown=()=>response==='calmed'&&presented.length===3;
  action('public-correction','conclusion',o=>offer(spiritLocal(o)&&audience.every(id=>visible(o,id))&&asked(o,spirit,'story')&&
    (response==='awaits-public-truth'||threeShown()&&presented.every(id=>shown(o,id)))),ctx=>{
    const truth=facts(PC).find(f=>f.subject===spirit&&f.predicate==='story');
    if (!truth||!audience.every(id=>here(ctx,id))||!here(ctx,spirit)) return no('truth not conveyed to the actual audience and spirit');
    if (response!=='awaits-public-truth'&&!(threeShown()&&presented.every(id=>held(ctx,id)))) return no('no basis for the spirit to accept');
    return yes([reading('public-record','history','corrected'),reading('public-record','publication','circulated'),
      reading(spirit,'response','accepted-correction'),...restSpirit(ctx)],{truth},
      [{sourceRef:project,audience,scope:'Won-Ha’s works and Young-Gi’s role'},...(threeShown()?[charm()]:[])]);
  },(ctx,{payload:{truth}})=>{
    observe(ctx,Object.fromEntries(audience.map(id=>[id,[heard(PC,'public-correction',truth.value)]])));
    response='accepted-correction';danger='ended';fog=false;clearMemory(ctx);
  },()=>work(60));

  const extraEdges=[['estate','garden'],['unseen','worksite'],['unseen','tea'],['trailhead','unseen'],['tea','unseen'],['unseen','park'],['park','unseen']];
  const edges=[...roads,...extraEdges.map(([from,to])=>({from,to}))].map(({from,to})=>({id:`${from}>${to}`,from,to,sourceRef:project}));
  const session=core.install({adapters,edges,worldEvents:events,
    zones:[...new Set(edges.flatMap(e=>[e.from,e.to]))].map(id=>({id,sourceRef:project})),
    entities:[...Object.entries(actorRows).map(([id,zone])=>({id,zone,kind:'passenger'})),...itemRows.map(x=>({...x,kind:'item'}))],
    verification:{sourceRef:project,times},deadline:{at:times.end,sourceRef:project},
    briefing:{setting:'Yeonido',recipient:'Kun Ahn-Jun',districts:['Tiger','Phoenix'],clock:times},
    geometry:{sense({actorId,positions}){
      const place=positions.find(p=>p.id===actorId).at;
      return {at:place,people:others(positions,place).map(p=>({id:p.id,distanceFt:5})),
        items:positions.filter(p=>p.kind==='item'&&p.at===place).map(({id,holder})=>({id,holder}))};
    }}});
  function rest(kind,ordinaryPrepared=null) {
    check(ordinaryPrepared===null||kind==='long','preparation needs a long rest');
    if (ordinaryPrepared!==null) return core.restPrepare(ordinaryPrepared);
    const r=party.rests;r.begin(PC,kind);session.advanceTo(r.nextBoundary(PC));
    const result=r.apply(r.finish(PC).recovery);check(result.status==='applied','recovery not applied');
    return result.event;
  }
  const missing=()=>response==='hostile'?
    [{part:'correction',sourceRef:ref('park'),reason:'combat and subsequent manifestation are not bound'}]:[];
  return Object.freeze({session,party,view:core.view,known:core.known,execute:core.execute,cast:core.cast,dust:core.dust,rest,
    state:()=>Object.freeze({fog,pursuit,danger,response,recoveryDistrict}),
    records:()=>structuredClone(Object.fromEntries(notes)),
    result:()=>evaluateObjectives(session,cardContract('2C'),{missing:missing()}),rankEligible:false});
}
