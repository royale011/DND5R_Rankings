// Chapter 8 authority. Only seat(id) and its local observations go to a player.
import {readFileSync} from 'node:fs';
import {openParty} from './party_source.mjs';
import {Dice} from './native.mjs';
import {AdventureSession} from './session_core.mjs';
import {createCastingInventory} from './casting_inventory.mjs';
import {createInformationResolver, createInformationState} from './information.mjs';
import {cardContract} from './card_contracts.mjs';
import {evaluateObjectives} from './objectives.mjs';

const {rules, projectCard} = JSON.parse(readFileSync(new URL('./avernus-rules.json', import.meta.url)));
const ref = key => rules[key].ref.sourceId;
const project = 'P2:4E17-avernus-local-fixture';
const contract = cardContract('4E', 17);
// N5's ledger zone is called Avernus for the existing level-17 contract.
// No other Avernus room is this acquisition site.
const RAID = 'palanquin-site', CLIFF = 'cliff-doorway', BASE = 'cliff-base', WASTE = 'wastes';
const LOBBY = 'Red Belvedere', MAZE = 'Stygian Maze foyer', DEN = 'Viridian Den';
const CLUB = "Dragon's Pride", OFFICE = 'N4', VAULT = 'Avernus', SAFE = 'Sigil';
const NYKAIA = 'Nykaia', DRIVER = 'Kypris', MYKALE = 'Mykale', STERLING = 'unicorn', PALANQUIN = 'Goristro’s palanquin';
const KAYLAN = 'Kaylan', CASHIER = 'Exchange desk', GUARD = 'N4 key guard', WIZARDS = 'Sigil reception';
const FRAGMENT = 'fragment7', KEY = 'N4-key', RING = 'trade-ring', GOGGLES = 'trade-goggles';
const COINS = [1,2,3,4].map(n => `soul-coin:${n}`);
const REWARD = 'Kaylan:1500-talons', EXCHANGE = 'desk:1200-talons';
const ids = ['Bard', 'Rogue'];
const PLOT = 'Vecna means to unmake the Material Plane and remake the multiverse. The seventh piece is needed to stop him.';
const need = (ok, why) => { if (!ok) throw Error(why); };
const copy = structuredClone;
const yes = () => ({ok:true});
const read = (subject, field, value) => ({kind:'observed',subject,field,value});
const same = (a,b) => Object.keys(a).length === Object.keys(b).length && Object.keys(a).every(k => a[k] === b[k]);

export function openAvernus(options = {}) {
  need(Object.keys(options).every(k => ['entry','offers','soulCoins','hearing','seed'].includes(k)), 'unknown host condition');
  const {entry='after-raid', offers='ring-and-goggles', soulCoins=4, hearing='early-audience', seed=1} = options;
  need(['after-raid','cliff'].includes(entry) && ['ring-and-goggles','goggles','none'].includes(offers) &&
    Number.isInteger(soulCoins) && soulCoins >= 0 && soulCoins <= 4 &&
    ['early-audience','printed-trigger'].includes(hearing) && Number.isInteger(seed) && seed>=0 && seed<=0xffffffff,
    'unreviewed host condition');

  const dice = new Dice(seed), deadline = 12 * 3600;
  let session;
  const clock = () => session?.now ?? 0;
  const pos = id => session.position(id);
  const zone = id => pos(id).at;
  const held = (item,id) => pos(item).holder === id;
  const ownsCoins = id => COINS.filter(c => held(c,id));
  const talons = id => Number(held(REWARD,id))*1500 + Number(held(EXCHANGE,id))*1200;
  const atSite = id => ids.filter(other => zone(other) === zone(id));
  const notes = [], knowledge = new Map(ids.map(id => [id, []]));
  const tell = (audience, subject, value, source, ctx) => {
    for (const id of audience) knowledge.get(id).push({subject,value,sourceRef:source,at:clock(),actionId:ctx.actionId});
  };
  const knows = (id, subject) => knowledge.get(id).some(f => f.subject === subject);
  const last = (id, subject) => knowledge.get(id).findLast(f => f.subject === subject)?.value;
  const gaps = [];
  const gap = (part, reason, source) => gaps.push({part,reason,sourceRef:ref(source)});
  const inventories = createCastingInventory({actors:ids.map(id => ({id,hands:2,canSpeak:true,sourceRef:project})),
    items:[],clock,locate:zone,withinReach:()=>false,accepts:()=>false});
  const party = openParty({clock,dice,createInformationState,
    bindInformation:state => createInformationResolver({state,adapters:{now:clock}}),
    members:ids.map(id => ({id,pick:`${id}:17:0:0:0:0`,inventory:inventories.forActor(id),lastLongRestFinished:null}))});
  const member = id => party.actors.find(m => m.id === id);
  for (const {actor:a} of party.actors) {
    need(a.p.level === 17 && !a.p.gear.size && !a.p.skillTraits.length && a.exhaust === 0, 'changed scene roster');
  }
  need(member('Bard').actor.p.stat[2] >= soulCoins, 'unbound penalties for carrying this many Soul Coins');

  const entities = [];
  const person = (id,where,holder=null) => entities.push({id,kind:'passenger',zone:where,holder});
  const item = (id,where,holder=null) => entities.push({id,kind:'item',zone:where,holder});
  for (const id of [NYKAIA,DRIVER,MYKALE]) person(id,entry==='after-raid'?RAID:BASE);
  if (entry==='cliff') person(PALANQUIN,RAID);
  person(STERLING,null,entry==='after-raid'?NYKAIA:PALANQUIN);
  person(KAYLAN,MAZE); person(CASHIER,LOBBY); person(GUARD,CLUB); person(WIZARDS,SAFE);
  item(FRAGMENT,VAULT); item(KEY,null,GUARD);
  item(RING,offers === 'ring-and-goggles' ? null : SAFE,offers === 'ring-and-goggles' ? 'Bard' : null);
  item(GOGGLES,offers !== 'none' ? null : SAFE,offers !== 'none' ? 'Bard' : null);
  COINS.forEach((id,i) => item(id,i < soulCoins ? null : SAFE,i < soulCoins ? 'Bard' : null));
  item(REWARD,null,KAYLAN); item(EXCHANGE,null,CASHIER);
  const pieces = new Map([[RING,'rare'],[GOGGLES,'uncommon']]);
  const rare = id => ['rare','very rare','legendary','artifact'].includes(rules[pieces.get(id)]?.rarity);
  const move = (from,to,roots,capacity) => {
    const root = id => pos(id).holder === null ? id : root(pos(id).holder);
    const loads = [...ids,...entities.map(e => e.id)].filter(id => roots.includes(root(id)))
      .map(id => ({id,units:pos(id).kind === 'item' ? 0 : id === STERLING ? 2 : 1}));
    return {kind:'transfer',mode:'movement',edgeId:`${from}>${to}`,from,to,ids:roots,capacity,loads};
  };
  const handoff = (id,to,at=zone(id)) => ({kind:'custody',entityId:id,fromHolder:pos(id).holder,toHolder:to,at});
  const roll = (id, skill, dc, advantage=false) => {
    const a = member(id).actor, p = a.p;
    const ability = p.stat[{Persuasion:5,Investigation:3,Survival:4}[skill]];
    const trained = p.trained.has(skill), bonus = p.mod[skill]-ability, floor = p.floor[skill];
    need(bonus === (trained ? p.pb : p.cls === 'Bard' ? Math.floor(p.pb/2) : 0) || trained && bonus === 2*p.pb,
      'skill modifier not explained by the source profile');
    const faces = [dice.die(20)];
    if (advantage) faces.push(dice.die(20));
    const total = Math.max(floor,...faces) + p.mod[skill] - 2*a.exhaust;
    return {skill,dc,faces,advantage,ability,trained,proficiencyBonus:p.pb,skillBonus:bonus,floor,total,success:total>=dc,
      ruleRefs:['checks','proficiency',...(advantage?['advantage']:[]),...(floor>1?['rogue-reliable']:[]),
        ...(bonus===2*p.pb?['expertise',p.cls==='Bard'?'bard-expertise':'rogue-expertise']:[]),
        ...(!trained && bonus ? ['bard-jack']:[])].map(ref)};
  };

  function sense({actorId:id}) {
    const here = zone(id), escort = held(STERLING,id), marked = knows(id,'club-mark');
    return {here,title:here === VAULT ? 'N5: Ruby Sanctum (Avernus)' : here,
      partyHere:atSite(id), escort, marked,
      carriedItems:[RING,GOGGLES,...COINS,KEY,FRAGMENT].filter(i => held(i,id)),
      talons:talons(id), talonCurse:talons(id)>0 ? 'disadvantage on Intelligence and Wisdom saves' : null,
      ...(here === BASE && {crew:'Nykaia offers passage in return for help raiding the goristro.'}),
      ...(here === RAID && {cage:held(STERLING,NYKAIA) ? 'Sterling, living and captive' : 'empty',
        terms:last(id,'Sterling’s terms') ?? null, declined:notes.some(e => e.kind === 'negotiation' && e.rolled),
        ride:zone(DRIVER)===RAID}),
      ...(here === WASTE && {directions:knowledge.get(id).filter(f => f.subject === 'directions').length}),
      ...(here === LOBBY && {casinoTerms:last(id,'pit masters') ?? null}),
      ...(here === CLUB && {keyedAudience:last(id,'audience') ?? null}),
      ...(here === OFFICE && {secretDoor:knows(id,'secret door')}),
      ...(here === VAULT && {fragment:pos(FRAGMENT).holder === null ? 'floating between the stone points' : 'removed',
        reply:last(id,'Tiamat’s reply') ?? null})};
  }

  const adapters = [], edges = [];
  // Commands are offered from the same observed data that seats see. On a race
  // between seats the completion rechecks; no second exchange or handoff.
  function action(id, source, seconds, choices, resolve, apply, observes=[], channel='main') {
    const allows = (o,d) => choices(o).some(c => same(d,{adapterId:id,...c}));
    adapters.push({id,sourceRef:ref(source),edition:'avernus-17-v1',testRefs:['tests/adventure_avernus.mjs'],observes,
      propose:choices, precheck(o,d) {
        need(allows(o,d),'not a current local action: '+id);
        // Nonmagical exchanges debit the actual instance(s) through the Session
        // custody ledger, not a synthetic Actor IO cost; time is always paid.
        return {duration:seconds,channel,payment:null};
      },begin:yes, resolve(ctx) {
        const o = session.view(ctx.actorId).observation;
        if (!allows(o,ctx.attempt)) return {ok:false,reason:'local conditions changed'};
        return {ok:true,apply:!!apply,...resolve(ctx,o)};
      },...(apply && {apply(ctx,d) { apply(ctx,d.payload); }})});
  }
  const when = check => o => check(o.visible,o.actorId) ? [{}] : [];
  const edge = (from,to,source) => edges.push({id:`${from}>${to}`,from,to,sourceRef:ref(source)});
  function travel(id,source,from,to,seconds,gate=()=>true) {
    edge(from,to,source);
    action(id,source,seconds,when((v,a) => v.here === from && gate(v,a)),
      (ctx,o) => ({effects:[move(from,to,[ctx.actorId],o.visible.escort ? 3 : 1)]}),undefined,[],'exclusive');
  }
  travel('descend','approach',CLIFF,BASE,300,(_v,id) => !knows(id,'raid trail'));
  travel('bypass-crew','directions',BASE,WASTE,60);
  travel('return-to-raid','raid',CLIFF,RAID,1800,(v,id) => !v.escort && knows(id,'raid trail'));
  travel('walk-back-to-cliff','return',LOBBY,CLIFF,1800);
  travel('visit-Kaylan','maze',LOBBY,MAZE,60,v => !!v.casinoTerms);
  travel('leave-maze-foyer','maze',MAZE,LOBBY,60);
  travel('visit-Rezran','rezran',LOBBY,DEN,60,v => !!v.casinoTerms);
  travel('leave-den','rezran',DEN,LOBBY,60);
  travel('take-marked-lift','mark',LOBBY,CLUB,60,v => v.marked);
  travel('up-lift','mark',CLUB,LOBBY,60,v => v.marked);
  travel('use-guard-key','office',CLUB,OFFICE,6,v => v.carriedItems.includes(KEY));
  travel('leave-office','office',OFFICE,CLUB,6);
  travel('enter-ruby-sanctum','secret-door',OFFICE,VAULT,6,v => v.secretDoor);
  travel('leave-ruby-sanctum','return',VAULT,OFFICE,6);
  travel('return-through-portal','return',CLIFF,SAFE,6,v => !v.escort && v.carriedItems.includes(FRAGMENT));
  travel('back-through-portal','approach',SAFE,CLIFF,6,(_v,id) => knows(id,'raid trail') && !held(FRAGMENT,id));

  edge(WASTE,LOBBY,'directions');
  action('navigate-hour','directions',3600,when(v => v.here === WASTE),(ctx,o) => {
    const check = roll(ctx.actorId,'Survival',20);
    // The reviewed table's signpost entry is this local route condition. Other
    // helpers (e.g. the imp accompanying the group for an hour) are not sampled.
    const arrival = check.success && o.visible.directions === 3;
    return {payload:check,effects:arrival ? [move(WASTE,LOBBY,[ctx.actorId],1)] : [],
      information:[{sourceRef:ref('directions'),...check}]};
  },(ctx,check) => { if (check.success) tell([ctx.actorId],'directions','iron signpost',ref('directions'),ctx); },[],'exclusive');

  action('ask-about-sterling','sterling',12,when(v => v.here===RAID && v.cage!=='empty' && !v.terms),
    ctx => ({payload:atSite(ctx.actorId),effects:[read(STERLING,'demand','horn for infernal war leaders')]}),
    (ctx,audience) => tell(audience,'Sterling’s terms',{
      demand:'Mykale values the living unicorn’s horn as a ritual ingredient.',
      request:'Sterling asks to be freed. Nykaia might release the cage for a sufficiently persuasive request; a rare or rarer item helps.',
      language:'Local telepathy with the erinyes (120 ft.) and Sterling (60 ft.); each contacts the listeners in turn.',
      sources:[ref('erinyes'),ref('unicorn')]},ref('sterling'),ctx),['demand']);
  action('persuade-erinyes','sterling',6,o => {
    const v=o.visible;
    return v.here===RAID && v.cage!=='empty' && v.terms && !v.declined ?
      ['none',...v.carriedItems.filter(i => pieces.has(i) && !knows(o.actorId,'rejected:'+i))].map(offer => ({offer})) : [];
  },ctx => {
    const id=ctx.actorId, {offer}=ctx.attempt, audience=atSite(id);
    // Offering a lower-rarity article is an observed refusal before a check.
    if (offer!=='none' && !rare(offer)) return {payload:{audience,offer,check:null}};
    const check=roll(id,'Persuasion',30,offer!=='none');
    const effects=check.success ? [handoff(STERLING,id),read(STERLING,'transport-custody','released-on-site')] : [];
    if (check.success && offer!=='none') effects.unshift(handoff(offer,NYKAIA));
    return {effects,payload:{audience,offer,check},information:[{sourceRef:ref('sterling'),actionRef:ref('influence'),...check}]};
  },(ctx,{audience,offer,check}) => {
    notes.push({kind:'negotiation',actor:ctx.actorId,actionId:ctx.actionId,at:clock(),offer,rolled:!!check});
    tell(audience,check?'Erinyes’ reply':'rejected:'+offer,check?.success ? 'The erinyes opened the cage and released Sterling.' :
      check ? 'The erinyes refused. They will not hear the same appeal again today.' : 'This item is not rare enough.',ref('sterling'),ctx);
  },['transport-custody']);

  edge(RAID,CLIFF,'approach');
  action('escort-to-cliff','unicorn',1800,when(v => v.here===RAID && v.escort),
    ctx => ({effects:[move(RAID,CLIFF,[ctx.actorId],3)]}),undefined,[],'exclusive');
  // Same pre-existing return aperture. This project binds a window before the
  // fragment returns and an attendant willing to receive Sterling on the far side.
  action('escort-through-portal','return',6,when(v => v.here===CLIFF && v.escort),ctx => ({effects:[
    move(CLIFF,SAFE,[ctx.actorId],3),handoff(STERLING,WIZARDS,SAFE),read(STERLING,'transport-custody','rescued')
  ]}),undefined,['transport-custody'],'exclusive');

  edge(RAID,LOBBY,'sterling');
  // The driver's local shuttle does not pick up the still-caged Large creature.
  action('ride-Venatrix','vehicle',1800,when(v => v.here===RAID && v.ride && !v.escort),
    ctx => ({effects:[move(RAID,LOBBY,[ctx.actorId,DRIVER,MYKALE],8)]}),undefined,[],'exclusive');

  action('ask-pit-masters','lobby',30,when(v => v.here===LOBBY && !v.casinoTerms),
    ctx => ({payload:atSite(ctx.actorId)}),(ctx,audience) => tell(audience,'pit masters',{
      Kaylan:'Three Soul Coins earn access and 500 talons each.',
      Rezran:'Carry at least 1,000 talons into the Viridian Den. The desk exchanges 300 per Soul Coin.',
      Khai:'Wins in the Scarlet Coliseum may earn a challenge. The arena fights are not bound here.',
      sources:[ref('maze'),ref('rezran'),ref('soul-exchange'),ref('arena-challenge')]},ref('lobby'),ctx));
  const mark = (ctx,audience,issuer) => tell(audience,'club-mark',issuer,ref('mark'),ctx);
  action('trade-with-Kaylan','maze',30,when((v,id) => v.here===MAZE && !v.marked && ownsCoins(id).length>=3 && held(REWARD,KAYLAN)),
    ctx => ({payload:atSite(ctx.actorId),effects:[...ownsCoins(ctx.actorId).slice(0,3).map(c=>handoff(c,KAYLAN)),handoff(REWARD,ctx.actorId)]}),
    (ctx,audience) => mark(ctx,audience,KAYLAN));
  action('exchange-four-coins','soul-exchange',30,when((v,id) => v.here===LOBBY && !!v.casinoTerms && ownsCoins(id).length===4 && held(EXCHANGE,CASHIER)),
    ctx => ({effects:[...ownsCoins(ctx.actorId).map(c=>handoff(c,CASHIER)),handoff(EXCHANGE,ctx.actorId)]}));
  action('show-Rezran-talons','rezran',6,when(v => v.here===DEN && !v.marked && v.talons>=1000),
    ctx => ({payload:atSite(ctx.actorId)}),(ctx,audience) => mark(ctx,audience,'Rezran'));

  action('request-audience','office',30,when((v,id) => v.here===CLUB && !v.keyedAudience && knows(id,'mission')),ctx => {
    const allowed = hearing === 'early-audience';
    return {payload:{audience:atSite(ctx.actorId),allowed},effects:allowed ? [handoff(KEY,ctx.actorId)] : [],
      information:[{sourceRef:project,bookRef:ref('office'),said:PLOT+' We ask for a hearing with the Dragon Queen.'}]};
  },(ctx,{audience,allowed}) => {
    tell(audience,'audience',allowed ? 'Windfall has authorized the guard’s key and a hearing in N5.' :
      'Windfall refuses a peaceful audience. The published intervention requires Windfall first being reduced to 0 HP.',project,ctx);
    if (!allowed) gap('fragment','Windfall’s published combat trigger is not executed','intervention');
  });
  action('search-office','secret-door',60,when(v => v.here===OFFICE && !v.secretDoor),ctx => {
    const check=roll(ctx.actorId,'Investigation',18);
    return {payload:{check,audience:atSite(ctx.actorId)},information:[{sourceRef:ref('secret-door'),actionRef:ref('study'),...check}]};
  },(ctx,{check,audience}) => { if (check.success) tell(audience,'secret door','The dragon bust hides a doorway to N5.',ref('secret-door'),ctx); });
  action('petition-Tiamat','petition',30,o => o.visible.here===VAULT && !o.visible.reply ?
    [{appeal:'explain-Vecna'},{appeal:'demand-fragment'}] : [],ctx => {
    const allowed = ctx.attempt.appeal === 'explain-Vecna' && knows(ctx.actorId,'mission');
    return {payload:{audience:atSite(ctx.actorId),allowed},effects:[read('Tiamat','leave-with-fragment',allowed?'permitted':'refused')],
      information:[{sourceRef:ref('petition'),actionRef:ref('influence'),said:allowed ? PLOT : 'Give us the fragment.',
        response:allowed ? 'The Material Plane is partly her creation. Leave the casino with the fragment now.' : 'No consent.'}]};
  },(ctx,{audience,allowed}) => tell(audience,'Tiamat’s reply',allowed?'take it and leave':'refused',ref('petition'),ctx),['leave-with-fragment']);
  action('take-fragment','vault',6,when(v => v.here===VAULT && v.reply==='take it and leave' && v.fragment!=='removed'),
    ctx => ({effects:[handoff(FRAGMENT,ctx.actorId)]}));

  adapters.push({id:'entry',edition:'avernus-17-v1',sourceRef:ref('brief'),testRefs:['tests/adventure_avernus.mjs'],observes:['transport-custody'],
    propose:()=>[],world:() => ({ok:true,apply:true,effects:[read(STERLING,'transport-custody',entry==='after-raid'?'caged':'not-encountered')]}),
    apply(ctx) {
      tell(ids,'mission',PLOT,ref('brief'),ctx);
      if (entry==='after-raid') tell(ids,'raid trail','Known walkable return trail to the cliff aperture.',project,ctx);
    }});
  session = new AdventureSession({actors:party.actors.map(({id,io,identity}) => ({id,io,identity,zone:entry==='after-raid'?RAID:CLIFF})),
    entities,zones:[RAID,CLIFF,BASE,WASTE,LOBBY,MAZE,DEN,CLUB,OFFICE,VAULT,SAFE].map(id=>({id,sourceRef:project})),edges,adapters,
    sourceSnapshot:party.sourceSnapshot,verification:{sourceRef:project},deadline:{at:deadline,sourceRef:project},
    briefing:'Recover the seventh fragment at the Red Belvedere. This is a bounded chapter 8 expedition; the assembled rod does not exist in this scene.',
    geometry:{sense},knowledgeView:id=>knowledge.get(id),worldEvents:[{adapterId:'entry',at:0,sourceRef:ref('brief')}]});
  inventories.bindSession(session);
  session.advanceTo(0);

  const seats = new Map(ids.map(id => {
    const tickets = new WeakSet();
    return [id,Object.freeze({view:() => session.view(id),quote(declaration) {
      need(declaration && typeof declaration==='object' && declaration.adapterId!=='entry','not a player declaration');
      const [ticket] = session.quotes(id,declaration);
      need(ticket,'no executable quote');
      tickets.add(ticket); return ticket;
    },start(ticket) {
      need(tickets.delete(ticket),'not this seat’s live ticket');
      return {actionId:session.start(ticket),endsAt:clock()+ticket.duration};
    }})];
  }));
  const advance = to => {
    need(Number.isSafeInteger(to) && to>=clock(),'invalid world time');
    return session.advanceTo(Math.min(to,deadline));
  };
  return Object.freeze({party,now:clock,advance,close:()=>advance(deadline),seat(id) {
    need(seats.has(id),'unknown seat'); return seats.get(id);
  },audit:()=>session.audit(),position:pos,ownsIO:(id,io)=>session.ownsActorIO(id,io),report:()=>copy({
    projectCard,condition:{entry,offers,soulCoins,hearing,seed,sourceRef:project},now:clock(),deadline,
    positions:[...ids,...entities.map(e=>e.id)].map(pos),
    terms:notes,rests:party.rests.history(),resourceGaps:[...party.gaps],
    uncovered:[
      {sourceRef:ref('raid'),reason:'No raid, force against the erinyes, or unknown post-fight carry-in. The captive entry is conditional.'},
      {sourceRef:ref('arena-challenge'),ruleRef:ref('short-rest'),reason:'Arena entry fee, tiers, Khai bout, payouts and the one-hour inter-bout Short Rest are not executed.'},
      {sourceRef:ref('intervention'),reason:'No Windfall combat/revival or victory by force. Early hearing and keyed entry are project rulings.'},
      {sourceRef:ref('office'),reason:'No keyless entry, poison trap, office theft, or alternative effects interacting with the wards.'},
      {sourceRef:ref('maze'),reason:'No maze search, games or other pit masters; Soul Coins are documented project carry-in.'},
      {sourceRef:ref('unicorn'),reason:'No Sterling combat, spellcasting, Teleport or planar spell evacuation.'},
      {sourceRef:ref('rod'),reason:'No artifact assembly, fragment spell, or later chapter.'}
    ],objectives:evaluateObjectives(session,contract,{missing:gaps}),rankEligible:false})});
}
