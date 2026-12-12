// Project task outcomes, not simulator adapters, priors, class measurements or
// new scoring coordinates. Symbols name entities/zones/groups in the reviewed
// scene binding. `party` is derived from enrolled actors (never a controller's
// list of survivors). Named clock points are authored seconds on that Session.
// A safe destination or reception zone is on the *admitted* side of its
// intake, not the landing pad. Distinct canonical entity IDs must not be
// re-used for another vehicle, person, evidence origin, or artifact.
const n=(op,...args)=>[op,...args];
const S=(s,f,v)=>n('state',s,f,v), R=(s,f,v)=>n('read',s,f,v);
const at=(s,z)=>n('at',s,z), arrive=(s,z)=>n('arrive',s,z);
const heldBefore=(s,h)=>n('heldBefore',s,h), receive=(s,h)=>n('receive',s,h), gave=(s,h)=>n('gave',s,h);
const all=(...xs)=>n('all',...xs), any=(...xs)=>n('any',...xs), mean=(...xs)=>n('mean',...xs);
const ever=x=>n('ever',x), past=x=>n('past',x), before=t=>n('before',t), from=t=>n('from',t);
const members=(mode,g,x,count=0)=>n('members',mode,g,count,x), M='$member', A='$actor';
const allParty=x=>members('all','party',x), someParty=x=>members('any','party',x);
const main=n('main'), paid=c=>n('paid',c), partyAction=n('partyAction');
const safeArr=(id,zone,...when)=>ever(all(arrive(id,zone),...when));
const transfer=(id,holder,...when)=>ever(all(receive(id,holder),...when));
const part=(id,w,test)=>({id,weight:Array.isArray(w)?w:[w,1],test});
const cards={};
function card(id,line,source,room,counterconditions,...parts){
  cards[id]={id,sourceRef:`docs/work-notes/tier-adventure-days/cards.md:L${line}`,reviewRef:`docs/work-notes/2026-12-09-adventure-task-review.md: ${id}`,
    chapterRef:`5etools-src/data/adventure/adventure-${source}.json: ${room}`,counterconditions,parts};
}
const both=fn=>mean(fn(1),fn(2));
const exit=id=>safeArr(id,'shelter');
card('1A',9,'pabtso','Goblin Ambush','Independent cargoes/routes and crossing times; incapacitated is not dead; rescue without return.',
  part('cargo',75,both(i=>safeArr('cart'+i,'past-junction',S('cart'+i,'cargo','intact')))),
  part('guide',25,safeArr('guide','village',n('living','guide'))));
// Work/payment/reach belong to the actual obstruction mechanism. A proven
// alternative may clear it remotely or in fewer actions; an action count is
// neither proof of clearance nor a universal restriction on lawful methods.
card('1B',21,'dosi','Interacting with Myconids','Actual open vent and clear air, legal rest, changed tides and next-morning gift timing. Healing is not handover.',
  part('vent-access',35,someParty(safeArr(M,'vent',S('vent','approach','safe')))),
  part('smoke',[65,2],all(S('vent','obstruction','cleared'),S('cave','air','clear'))),
  part('supplies',[65,2],someParty(transfer('supplies',M,gave('supplies','myconid'),before('supply-window')))));
card('1C',33,'kftgv','The Clock Is Ticking','Moving receiver, changed exit, downed carrier, missed midnight/hatch. Test detention of every companion, not their location.',
  part('handoff',75,transfer('egg','receiver',before('midnight'),S('egg','shell','unhatched-intact'))),
  part('escape',25,allParty(S(M,'detention','free'))));
// The shorthand says before breach, but the explicit recovery branch allows
// the second batch out the rear *after* a front breach. Breach and rear-road
// closure affect lawful movement/hazards; neither is a global veto on actual
// shelter admissions. Never infer a second batch from the first receipt.
card('1D',43,'hotdq','Sanctuary','Batches travel separately; rear-route recovery after front breach; guard may depart before message.',
  part('villagers',90,both(i=>exit('batch'+i))),
  part('appeal',10,ever(all(R('garrison','received','appeal'),S('garrison','deployment','available')))));
const entered=allParty(safeArr(M,'fort',S('entrance','access','party-width')));
card('1E',55,'tftyp-tfof','The Mountain Door','Reinforcement or reseal before the slow or incapacitated rearguard. The same roster must come out.',
  part('entrance',50,entered),part('retreat',50,allParty(all(safeArr(M,'outside',past(entered),S('retreat','passage','protected')),at(M,'outside')))));
card('2A',68,'skt','Attack on Triboar','Carrier departs in round five; recovery in pursuit still counts. End the observation at the close of pursuit. Trips and receipt by city defense separate.',
  part('relic',45,all(any(at('relic','dig'),at('relic','recovered')),S('relic','control','town'))),
  part('evacuations',45,both(i=>exit('evac'+i))),part('approach',10,ever(R('city-defense','received','raiders-approach'))));
card('2B',80,'kftgv','Planning the Heist','Moved key and damaged controller. Later shutdown cannot retroactively admit residents who missed their lane.',
  part('lanes',55,mean(...[1,2,3].map(i=>safeArr('residents'+i,'past-lane'+i,S('lane'+i,'hazard','safe'),before('lane'+i+'-window'))))),
  part('control',45,S('town-controller','mode','permanent-control')));
// The source curse removes selected memories, not written objects. A lawful
// source binding can certify retained/restored testimony. `hearing` identifies
// the actual authorized recipient, not a mandatory meeting zone. Its testimony
// reading is emitted ONLY after a genuine accepted receipt: the source mechanism
// owns timing, range, knowledge, language and target checks. A declaration,
// sender-side utterance or merely restored memory is not this reading. Ordinary
// speech and source-qualified remote delivery need not share a channel/location.
const record=i=>any(
  transfer('record'+i,'hearing',S('record'+i,'provenance','verifiable-history'+i),
    any(S('record'+i,'medium','artifact'),S('record'+i,'medium','durable-record'))),
  ever(all(R('hearing','testimony','verifiable-history'+i),
    S('record'+i,'provenance','verifiable-history'+i),S('record'+i,'medium','verified-testimony'))));
card('2C',92,'jttrc','Gwishin of Dae Won-Ha','Visits, utterances and unverified recollections are not accepted receipts. The fog targets selected memories, not writing; qualified delivery must actually reach the authorized recipient by a source-legal mechanism, including a moved recipient or supported remote route.',
  part('witnesses',50,both(record)),part('correction',50,ever(all(R('spirit','response','accepted-correction'),S('public-record','history','corrected')))));
card('2D',102,'drde-bts','Rescue the Villagers','One fire, distinct victims, actual positions and initiative; variable collapse. Both gems acquired is not installation.',
  part('rescues',65,mean(...['pinned','unconscious','kitchen'].map(p=>safeArr(p,'fire-safe',before('collapse'),S(p,'vitality','alive'))))),
  part('vane',35,ever(all(before('nightfall'),...['B6-gem','B13-gem'].map(g=>all(at(g,'vane'),S(g,'mount','installed')))))));
const reusable=S('passage','access','reusable');
card('2E',114,'tftyp-dit','Alert Level','Wrong key holder and patrol changes. Disabled nodes do not prove an open exit or delivery to the follow-up party.',
  part('nodes',90,both(i=>S('node'+i,'power','disabled'))),part('follow-up',10,all(reusable,ever(all(R('follow-up','received','usable-route'),reusable)))));
// Current, user-confirmed 3A interpretation (2026-12-11): the next stronghold
// in this case is the Frost Rift. The legacy card/source text stays unchanged.
// Bind locator-evidence to actual maps, records or knowledgeable creatures.
// target + evidence certify reliable locating content, not a place name or a
// guide's self-report. A receipt must name that SAME evidence instance and
// certify usable information accepted by the actual authorized recipient.
// Both receipt readings are fresh in one committed event. Acquiring/arriving,
// speaking, declaring success or merely having reliable evidence elsewhere
// cannot substitute for it. A real mechanism proves acquisition/knowledge,
// readability, custody or communication, range, time and recipient access.
// No fixed action channel or base-zone requirement is added to legal remote
// delivery. These outcome semantics do not implement that delivery mechanism.
const receivedLocator=members('any','locator-evidence',ever(all(
  S(M,'locator-target','frost-rift'),S(M,'locator-evidence','reliable-location'),
  n('readMember','locator-recipient','accepted-locator-source',M),
  R('locator-recipient','locator-receipt','accepted-usable-location'))));
card('3A',127,'tftyp-atg','Steading of the Hill Giant Chief','Independent departures (quiet/alarmed) and pursuit windows. A barricade must actually stop each force. Ordinary orders, the Steading location/floor/raid maps, a self-reported guide and acquisition without accepted usable delivery do not prove a Frost Rift locator.',
  part('stopped',90,both(i=>all(S('force'+i,'march','halted'),ever(all(R('force'+i,'march','halted'),before('force'+i+'-last-intercept')))))),
  part('locator',10,receivedLocator));
cards['3A'].criteriaRevision={id:'3A-reliable-next-locator-v1',confirmedOn:'2026-12-11',
  nextStronghold:'frost-rift',authority:'user-confirmed project interpretation',
  sourceBoundary:'Dungeon 33 locates the Frost Rift; it does not add a locator to the ordinary raid orders.',
  executionBound:false};
const checkedSpread=all(from('next-day'),R('region','spread','ceased'),S('source','reservoir','severed'));
card('3B',139,'cm',"Xanthoria's Defeat",'Production is not a delivered supply line. Guard suppression is not extraction. Consent, actual performance, next-day spread and later recurrence are different.',
  part('guardian',[65,2],ever(R('source-guard','threat','safely-suppressed'))),part('extraction',[65,2],safeArr('investigators','out-of-contact')),
  part('supply',[35,3],any(...['medicine','provisions'].map(id=>safeArr(id,'front',before(id+'-window'))))),
  part('regional-source',[70,3],all(S('source','reservoir','severed'),S('region','spread','ceased'),S('source','recurrence','prevented'),
    ever(all(ever(checkedSpread),from('recurrence-check'),R('source','recurrence','prevented'))))));
card('3C',151,'aud','Recruit the Pirates','Meeting/permission without dispatch or a working route; different sailing windows and occupied shared transport.',
  part('route',50,ever(R('allied-transit','passage','opened-for-party'))),part('ships',50,both(i=>ever(all(R('transport'+i,'voyage','intercepted'),before('ship'+i+'-window'))))));
const opening=R('rift','passage','opened'), protectedOpen=all(opening,R('opener','ritual','completed-under-protection'));
// Register each actual entrant (including an authenticated initial danger-side
// snapshot), and reset only that member on real re-entry. Opening another route
// does not send safe companions back into danger or invalidate their return.
// The source handler certifies the route/carry/arrival; it need not use this rift.
const returned=members('all','danger-team',all(
  n('since',R(M,'evacuation','entered-danger'),safeArr(M,'home-side')),at(M,'home-side')));
card('3D',161,'jttrc','The Portal Ritual','Finding a route does not open it. Invalid materials or interrupted rite, last member still across, closure too early or within last return round.',
  part('opener',[55,2],ever(protectedOpen)),part('extraction',[55,2],returned),part('origin',[45,2],ever(R('investigation','identified','erosion-source'))),
  part('seal',[45,2],all(S('rift','passage','sealed'),n('lastWhen',R('rift','passage','sealed'),n('previousRound','ritual-origin',returned)))));
cards['3D'].criteriaRevision={id:'3D-member-danger-entry-v1',confirmedOn:'2026-12-11',executionBound:false,
  historyAnchor:'Each fixed danger-team member: evacuation/entered-danger from actual entry or an authenticated initial danger-side snapshot.',
  returnReceipt:'Actual source-qualified arrival by any lawful route, after that member\'s latest danger entry, and currently at home-side.',
  preservedTiming:'Three-round protected ritual; actual final closure in a later real round than the last return.',
  sourceBoundary:'The scene must prove full identity roster, action/material/cooldown/route/carry and a genuine open-to-closed completion before its actual deadline. Queries, declarations and a repeated closed-state report grant no receipt.',
  goalMapping:{userConfirmedOn:'2026-12-11',main:'travel-passage-closure-after-safe-extraction',regionalCure:'P2-variant-only',
    sourceDistinction:'Closing the travel passage does not restore the Sleeping Stone or end the regional calamity. Investigation of the erosion source remains its own existing objective.'}};
card('3E',173,'rot','Performing the Ritual','Ten effective rounds, five different actual NPCs spending their own actions per round, reset after two insufficient rounds. The Session deadline must be the authored cutoff, not a simulation iteration limit.',
  part('prisoners',30,members('all','prisoners',safeArr(M,'safe',n('ritualPending')))),part('stop',60,n('ritualStopped')),
  part('reinforcement',10,ever(all(R('allies','engagement','reinforcements'),past(ever(all(before('assault'),R('allies','received','intelligence'))))))));
const dragon=all(n('living','dragon'),S('dragon','bonds','unbound'));
card('4A',186,'icc','F2: Frostwing Hall','Preserve actual damage, healing and unbinding initiative; dead guards are not a living dragon or an item handoff.',
  part('dragon',45,dragon),part('threat',45,S('chamber','hostile-threat','removed')),
  part('quest-item',10,transfer('quest-item','next-executor',any(all(gave('quest-item','dragon'),dragon),past(ever(all(gave('quest-item','dragon'),dragon)))))));
const truce=all(...['trade-authority','hostage-authority'].map(id=>n('issued',id,'orders','ceasefire-in-force',id)));
// A delegate's current, task-specific authorization is a reading ON that actor,
// issued by the actual authority (not a declaration or the delegate's own claim).
// The source binding records agreed scope and every expiry/revocation. A granted
// permission still needs the matching actual outcome, in its own time window.
const authorized=(authority,permission)=>any(n('actorIs',authority),
  n('issued',A,permission,'agreed-scope-in-force',authority));
card('4B',198,'aud',"A Coward's Proposal",'Trade requires full, timely performance by the actual authority or its currently authorized delegate. Hostages must actually leave custody before their window; direct rescue needs no faction authorization. Mere access, promises, illusions, claims and partial release do not count. Both actual ceasefires and next-day agreed-scope safety remain required.',
  part('trade',25,ever(all(authorized('trade-authority','trade-authorization'),R('trade-road','access','agreed-scope'),before('trade-window')))),
  part('hostage',25,ever(all(R('hostage','custody','released'),before('hostage-window')))),
  part('truce',50,all(truce,ever(all(truce,from('next-day'),R('protected-area','inspection','safe-agreed-scope'))),S('protected-area','inspection','safe-agreed-scope'))));
cards['4B'].criteriaRevision={id:'4B-actual-hostage-release-v1',confirmedOn:'2026-12-11',
  authority:'user-confirmed project interpretation',executionBound:false,
  hostageOutcome:'A committed hostage/custody/released reading before hostage-window certifies actual release of the full agreed scope, whether by direct rescue or release by the faction or its delegate.',
  sourceBoundary:'The scene mechanism must verify actual identities, the full agreed hostage roster, and actual escape from custody, including relevant locks, guards and transport. Access alone, declarations and ordinary or undelivered messages cannot produce this reading.',
  independentTruce:'Hostage release does not prove either faction actually kept the ceasefire or the agreed area was safe the next day.'};
card('4C',210,'tofw','Portal to Xaos','Lead/rear units are separate from 1,000 distinct main passengers. Capacity, return trips and admission matter, not nominal spell capacity.',
  part('guards',55,mean(...['vanguard','rearguard'].map(id=>safeArr(id,'safe-destination',S(id,'transit','safe'))))),
  {...part('main',45,members('mean','main-column',all(safeArr(M,'reception',n('withinDay','evacuation-start')),at(M,'reception')),1000)),
    roster:{group:'main-column',kind:'passenger',exclude:['vanguard','rearguard']}});
card('4D',222,'wdmm','13. The Metal Mage','Five-round workshop window, surviving ordinary golem, blocked last member, and awakened body in 11c independently.',
  part('workshop',[85,2],ever(all(before('withdrawal-end'),R('room13','golem','no-spellcasting-golem')))),
  part('retreat',[85,2],allParty(safeArr(M,'retreat-safe',before('withdrawal-end')))),part('mage',15,S('mage-11c','freedom','prevented')));
// VEoR p.192 / entry 4e1: the toucher and payer can be different characters.
// Sample contact with its actual member ID at dismantling, before ejection;
// the payment claim binds 1 rod charge or an eligible (7th+) spell slot.
const plane=i=>ever(all(partyAction,n('atBefore',A,'demiplane'+i),someParty(all(n('atBefore',M,'demiplane'+i),n('readMember','secret'+i,'contact',M))),
  any(paid('eligible-slot'),all(paid('rod-charge'),heldBefore('rod',A))),R('demiplane'+i,'structure','dismantled')));
const planes=all(...[1,2,3].map(plane));
card('4E',236,'veor','Chapters 8–11; Dismantling an Unreality','Never pool levels. Real custody, pursuit after theft, seal, then at 20 only one joint outcome: actual touches/payments, no dawn refresh, threshold, sight and paid chime action.');
delete cards['4E'].parts;
cards['4E'].levels={
  17:[part('fragment',70,someParty(transfer('fragment7',M,at(M,'Avernus')))),part('unicorn',30,ever(R('unicorn','transport-custody','rescued')))],
  18:[part('pursuit',70,someParty(safeArr(M,'Carapace-Ridge',past(ever(all(arrive(M,'Outlook'),past(ever(R('artifact','custody','stolen-by-Kas'))))))))),
    part('secret',30,ever(R('Malaina-secret','knowledge','available-to-party')))],
  19:[part('location',70,ever(all(R('party','knowledge','ritual-location'),ever(all(S('Kas','contact','located'),R('Kas','condition','banishable')))))),
    part('Miska',30,S('Miska','binding','resealed'))],
  20:[part('banishment',100,ever(all(past(planes),S('cave-expedition','dawn','no-dawn-since-entry'),partyAction,main,n('atBefore',A,'Cave-of-Shattered-Reflection'),
    n('atBefore','Vecna','Cave-of-Shattered-Reflection'),n('hpAtMost','Vecna',50),heldBefore('chime',A),R('Vecna','visibility','clearly-seen-by-acting-holder'),paid('chime-use'),R('Vecna','plane','banished'))))]
};
function freeze(o){ if(o && typeof o==='object'){Object.values(o).forEach(freeze);Object.freeze(o);} return o; }
export const cardContracts=freeze(cards);
const dismantlings=freeze([1,2,3].map(i=>({id:'demiplane'+i,test:plane(i)})));
export function cardContract(id,level){
  if(!Object.hasOwn(cardContracts,id)) throw Error('unknown card: '+id);
  const card=cardContracts[id]; if(!card.levels)return card;
  if(!Number.isInteger(level)||!Object.hasOwn(card.levels,level))throw Error('4E requires its actual level (17–20)');
  const {levels,...base}=card; return Object.freeze({...base,level,parts:levels[level],...(level===20?{progress:dismantlings}:{})});
}
