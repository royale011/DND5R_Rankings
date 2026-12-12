import {readFileSync} from 'node:fs';
import {openSteading} from './steading.mjs';
import {EPOCH} from './steading_turns.mjs';
import {distance, EPS} from './steading_geometry.mjs';
import {makePitEscape} from './steading_pit.mjs';

const evidence = JSON.parse(readFileSync(new URL('./steading-guide-binding.json', import.meta.url)));
export const MAP = 'd33-rift-map';
const SPIKE = 'd33-shim-spike', RECIPIENT = 'camp-guide-01';
const book = evidence.sources['pit-and-cask'].ref.sourceId;
const action = (kind, label) => ({kind, label});
const same = (a,b) => a && b && distance(a,b) <= EPS;

// Instantiated once in the existing registry, not a second map/actor/clock.
function makeAccess(ctx) {
  const {mode, stock, clock, geometry, knowledge, interrupted, item, own,
    check, navigate, ground, near, visible, illuminated, classify, moveBody,
    note, day, save, damage, byId, blockedSound, silenceAt, doors} = ctx;
  const escape = makePitEscape(ctx,evidence.sources);
  let placed = null, presentation = null;
  const inv = () => stock.inventory;
  const map = () => inv().inspect(MAP);
  const free = r => inv().forActor(r.id).read().freeHand;
  const seen = r => knowledge.get(r.id).search;
  const groundBody = (id, area) => ({id, xy:ground.get(id), width:.1, bodyWidth:.1, height:.1, area});
  const atCask = r => near(r,{xy:geometry.points.cask, width:1, height:1});
  const canTake = (r, opened) => {
    const m = map(), xy = ground.get(MAP);
    return opened && m?.alive && m.holder === null && xy && xy[2] === r.xy[2] &&
      free(r) && near(r,groundBody(MAP,r.area)) && visible(r,groundBody(MAP,classify(xy))) &&
      (r.area !== 'treasure' || seen(r).has('cask'));
  };
  const lastMapChange = () => inv().history().findLast(e => e.itemId === MAP || e.ids?.includes(MAP));
  const liveShim = () => placed && inv().inspect(SPIKE)?.holder === null && same(placed.point,ground.get(SPIKE));
  function menu(r, {node, mapOpened, goal, handling}) {
    if (handling === 'take' && canTake(r,mapOpened)) return [action('paper-take','拾起够得着的原图')];
    if (map()?.holder === r.id && ['drop','stow','hold'].includes(handling))
      return [action('paper-'+handling,'整理实际携带的原图')];
    if (node === 'd33-pit-floor') return ['explore','return'].includes(goal)
      ? [action('pit-recovery','若能施放任意门则退到走过的近岸，否则留在坑底')]
      : [];
    if (goal === 'return' && ['cask','treasure','pitEast'].includes(node)) {
      const to = {cask:'treasure',treasure:'pitEast',pitEast:'pitWest'}[node];
      return [{kind:'foot-route',to}];
    }
    if (mode !== 'foot' || goal !== 'explore') return null;
    if (node === 'pitWest' && seen(r).has('pit')) {
      if (doors.get('pit-cover').open && liveShim()) return [{kind:'foot-route',to:'pitEast'}];
      return doors.get('pit-cover').open && inv().inspect(SPIKE)?.holder === r.id
        ? [action('shim','在查出的翻板边缝放入铁楔')]
        : [action('wait-for-shim','没有可在这道翻板上使用的铁楔；可撤回')];
    }
    if (node === 'pitEast' || node === 'treasure') return [{kind:'foot-route',to:node==='pitEast'?'treasure':'cask'}];
    if (node === 'cask') {
      if (!seen(r).has('cask')) return [action('study-barrel','研究面前的破桶影像')];
      if (!mapOpened) return [action('open-cask','用手打开防水桶')];
      if (map()?.holder === r.id) return [action('read-map','阅读实际持有的原图')];
      if (canTake(r,mapOpened)) return [action('paper-take','取出够得着的原图')];
      return [action('look-for-paper','眼前没有够得着的原图；可撤回或继续找')];
    }
    return null;
  }
  function act(r, choice, budget, state) {
    if (choice.kind.startsWith('paper-')) {
      const op = choice.kind.slice(6);
      if (op==='take' && !canTake(r,state.mapOpened)) return true;
      if (item(r,op,MAP)) state.clearHandling();
      return true;
    }
    if (choice.kind === 'shim') {
      if (!doors.get('pit-cover').open || liveShim() || !seen(r).has('pit') || !same(r.xy,geometry.points.pitWest)) return true;
      item(r,'drop',SPIKE,null,{main:true, source:book, after:()=>{
        const roll = check(r,'Strength',15);
        // A bad shim fails when tread upon, not during a free preview roll.
        placed = {point:[...r.xy], secure:roll.passed};
        return {placementCheck:roll, point:placed.point};
      }});
      return true;
    }
    if (choice.kind === 'foot-route') { navigate(r,[choice.to],budget); return true; }
    if (choice.kind === 'open-cask') {
      if (!state.mapOpened && atCask(r) && free(r) && seen(r).has('cask'))
        own(r,'open cask by hand',book,()=>{state.open(); return {point:[...r.xy]};});
      return true;
    }
    return ['wait-for-shim','look-for-paper'].includes(choice.kind);
  }
  function pit(r, edge, point, budget, rate) {
    if (!doors.get('pit-cover').open || !liveShim()) return false;
    if (placed.secure && budget + EPS < distance(r.xy,point)*rate) return false;
    if (placed.secure) return true; // Existing movement charges the full edge.
    const trigger = r.xy.map((v,i)=>v+(point[i]-v)*(.5/distance(r.xy,point)));
    if (moveBody(r,trigger,budget,{edge,rate}) >= .5-EPS) {
      const fall = trigger.map((v,i)=>i===2?v-30:v);
      r.xy = fall; r.area = 'pit'; r.node = 'd33-pit-floor'; r.segment = null; r.actor.prone=true;
      doors.get('pit-cover').open = false;
      placed = null;
      escape.trap(r);
      const falling=day.rd[r.pc].sum(3,6), spikes=day.rd[r.pc].sum(2,10);
      const resist=save(r,2,15), poison=day.rd[r.pc].sum(4,10);
      note({action:'D33 shim gives way',id:r.id,from:trigger,to:fall,falling,spikes,resist,poison,
        lid:'snapped-shut',sourceRef:book,fallingRef:evidence.sources.falling.ref.sourceId});
      damage(r,falling,{type:'bludgeoning',cause:'D33 fall'});
      damage(r,spikes,{type:'piercing',cause:'D33 spikes'});
      damage(r,resist.passed?Math.floor(poison/2):poison,{type:'poison',cause:'D33 spikes'});
    }
    return false;
  }
  function present(r) {
    const m = map(), receiver = byId.get(RECIPIENT);
    if (r.node !== 'camp' || m?.holder !== r.id || !m.alive || !seen(r).has('frost-rift-locator') ||
        interrupted(receiver) || !visible(r,receiver) || silenceAt(r.xy) || silenceAt(receiver.xy) ||
        blockedSound(r.xy,receiver.xy) || distance(r.xy,receiver.xy)>30) return false;
    if (!item(r,'drop',MAP)) return false;
    presentation = {from:r.id,point:[...r.xy],change:lastMapChange()?.actionId};
    note({action:'present locator',id:r.id,itemId:MAP,recipient:RECIPIENT,point:presentation.point,holder:null});
    return true;
  }
  function accept(r,budget,mapOpened,receive) {
    const m=map(), p=presentation, xy=ground.get(MAP);
    if (!mapOpened || !p?.change || r.id!==RECIPIENT || interrupted(r) || !m?.alive || m.holder!==null ||
        lastMapChange()?.actionId!==p.change || !same(xy,p.point) || r.area!=='camp' ||
        !visible(r,groundBody(MAP,'camp'))) return;
    if (!near(r,groundBody(MAP,'camp'))) {
      // Move to reach, not through the original presenter or the paper.
      const d = distance(r.xy,xy), feet=Math.max(0,d-5);
      moveBody(r,r.xy.map((v,i)=>v+(xy[i]-v)*feet/d),budget,{area:'camp'});
    }
    if (!near(r,groundBody(MAP,'camp')) || !illuminated(groundBody(MAP,'camp'))) return;
    const receipt = {at:clock(),recipient:r.id,itemId:MAP,from:p.from,point:[...xy],reliable:true,sourceRef:book};
    own(r,'read Frost Rift locator',book,()=>{receive(receipt);return receipt;},'main',[
      {kind:'observed',subject:MAP,field:'locator-target',value:'frost-rift'},
      {kind:'observed',subject:MAP,field:'locator-evidence',value:'reliable-location'},
      {kind:'observed',subject:r.id,field:'accepted-locator-source',value:MAP},
      {kind:'observed',subject:r.id,field:'locator-receipt',value:'accepted-usable-location'},
    ]);
  }
  return {menu, act, pit, recover:escape.recover, pitGaps:escape.gaps, present, accept};
}

export function openSteadingGuide({access='foot',localWatch=false,...options}={}) {
  if (!['foot','hand'].includes(access) || typeof localWatch!=='boolean' || localWatch && options.variant && options.variant!=='default')
    throw Error('unknown D33 access or incompatible forward watch');
  const extension={
    // One finite loan from patrons' mundane gear, at the source mass/value.
    items:access==='foot'?[{id:SPIKE,name:'Iron Spike',holder:'wizard'}]:[],
    localWatch,
    create:ctx=>makeAccess({...ctx,mode:access}),
  };
  return openSteading({...options,extension});
}

// Only observed interceptions trigger the usual plan. A controller may
// choose an earlier infiltration or different watch point explicitly.
export function playSteadingGuide(t,{until=EPOCH+10800}={}) {
  const p=t.player; p.prepare(); p.enter();
  let explore=false;
  while (p.active() && p.now()<until) {
    p.wait(Math.min(until,p.now()+6));
    if (!explore && p.view('wizard').observation.visible.local.knowledge.haltedForces.length===2) {
      p.order('wizard',{goal:'explore'}); explore=true;
    }
  }
  return t.result();
}
