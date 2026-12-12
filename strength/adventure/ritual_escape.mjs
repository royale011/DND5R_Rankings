// 3E child only: actual crossings and custody on the parent's Session.
import {readFileSync} from 'node:fs';
import {pathToFileURL} from 'node:url';
import {openRitual,times} from './ritual.mjs';
import {obs} from './ritual_turns.mjs';
import {playEscape} from './ritual_escape_policy.mjs';

const {refs,parent}=JSON.parse(readFileSync(new URL('./ritual-escape-binding.json',import.meta.url)));
export const sourceRef='project:3E-area17-crosscut-v1';
const rear='winch', mouth='exit-tunnel';

function crosscut({evacuation}){
  let api, leg=null, crossingAt=null;
  const open=()=>api.holder('crosscut-bolt')==='bolt-bracket';
  const underway=()=>api.prisoners.every(id=>api.holder(id)==='harper-guide');
  function depart(at,from,to){
    leg={at:at+api.travel(from,to),from,to};
    api.later('escort-walk',leg.at,{from,to});
  }

  return {
    sourceRef,
    bind(bindings){
      api=bindings;
      const {action,world,at,custody,ok,no,apply,movement,prisoners,force,state}=api;
      action('open-crosscut',o=>o.visible.at===rear&&o.visible.crosscut==='bolted'?[{}]:[],ctx=>{
        if(at(ctx.actorId)!==rear||open())return no('winch not in reach or crosscut already open');
        return ok([custody('crosscut-bolt','bolt-socket','bolt-bracket',rear),obs('crosscut','access','open')]);
      },{sourceRef:refs.utilize.ref});
      world('crosscut-crossing',ctx=>{
        if(ctx.now!==crossingAt)return no('no scheduled crossing');
        if(state().summoned||!underway()||at('harper-guide')!==mouth)return ok();
        if(open())return apply([obs('harper-guide','route','crosscut')],{to:'crosscut'});
        if(force.every(id=>at(id)==='intercept')){
          // The unarmed group surrenders when the column steps into the bend.
          // This is an authored response, not a free grapple or attack on a PC.
          return ok([movement('intercept',mouth,force,ctx.positions),
            obs('harper-guide','route','intercepted'),
            ...prisoners.flatMap(id=>[custody(id,'harper-guide','dragonfang',mouth),obs(id,'custody','recaptured')])]);
        }
        if(force.every(id=>at(id)==='junction')&&at('harper-detachment')==='junction')
          return apply([obs('harper-guide','route','main-exit')],{to:'safe'});
        return no('the reserve column is not in a bound crossing position');
      },(ctx,{payload:{to}})=>{crossingAt=null;depart(ctx.now,mouth,to);},sourceRef);
    },
    columns(ctx){
      return [api.movement('junction','intercept',api.force,ctx.positions),obs('allies','engagement','column-at-exit')];
    },
    depart(at){depart(at,'pens',mouth);},
    escort(ctx){
      const {to,from}=ctx.attempt;
      const {apply,no,ok,at,prisoners,movement,state}=api;
      if(!leg||leg.at!==ctx.now||leg.to!==to||leg.from!==from)return no('no scheduled escort leg');
      if(state().summoned||at('harper-guide')!==from||!underway())return ok();
      return apply([movement(from,to,['harper-guide'],ctx.positions),
        ...(to==='safe'?prisoners.map(id=>obs(id,'custody','admitted-at-safety')):[])],{to});
    },
    next(ctx,{payload:{to}}){
      leg=null;
      if(to===mouth){crossingAt=ctx.now+1;api.later('crosscut-crossing',crossingAt);}
      if(to==='crosscut')depart(ctx.now,to,'safe');
    },
    map(path){
      // Separate approaches: the reserve can reach its station in two rounds,
      // but cannot reach the far-side winch from its waiting position.
      path.find(([a,b])=>a==='pens'&&b===mouth)[2]=420;
      path.push(['junction','intercept',30],['intercept',mouth,5],['pens',rear,30],
        [mouth,'crosscut',30],['crosscut','safe',evacuation==='far'?600:30]);
    },
    entities:[{id:'bolt-socket',zone:rear,kind:'passenger'},{id:'bolt-bracket',zone:rear,kind:'passenger'},
      {id:'crosscut-bolt',holder:'bolt-socket',kind:'item'}],
    fields:['access','route'],
    testRefs:['tests/adventure_ritual_escape.mjs'],
    sense(z){return z===rear?{crosscut:open()?'open':'bolted'}:{};},
    canStart(){return api.ids.some(id=>api.at(id)==='temple')&&api.ids.every(id=>['temple',rear].includes(api.at(id)));},
    briefing:{crosscut:'Party members at the winch can open a side exit while the others are in the temple. The unarmed group needs a clear exit. Moving the bolt takes a main action (6 s).',
      clock:'Temple approach opens at 96 s; the sheltered intake closes at 216 s. First temple entry starts the rite.'},
    limits:[
      'Project: separate approach to exit bend, 420-ft escape leg, sheltered winch and cutoff. The unarmed guide and ten Commoners surrender if caught by the formed column. This response is not a rule or the only lawful approach.',
      'Only the PCs at the winch can work outside temple initiative. No reinforcement into that encounter, concurrent combats, contested capture with PCs, armed commoners, or rescue of other prisoners.',
      'Uses the parent combat and limited action/condition bindings. The tenth focused round ends the interruption opportunity. Subsequent heads, weakening, banishment, mask interactions and the overall sacrifice front are not simulated. Rescue alone does not turn off the ritual.'
    ],
  };
}

export function openEscape(options){
  const t=openRitual(options,crosscut);
  return Object.freeze({...t,result(){
    const r=t.result();
    return {...r,coverage:{...r.coverage,parent,escapeSources:refs,route:'area-17-crosscut-to-black-chapel'}};
  }});
}
export {playEscape,times};

if(process.argv[1]&&pathToFileURL(process.argv[1]).href===import.meta.url){
  const flags=process.argv.slice(2),variant=flags.find(f=>f.startsWith('--variant='))?.slice(10);
  if(flags.some(f=>!['--no-report','--rear','--far','--no-escort'].includes(f)&&!f.startsWith('--variant=')))throw Error('unknown 3E option');
  console.log(JSON.stringify(playEscape(openEscape({variant,evacuation:flags.includes('--far')?'far':'near'}),{
    deliver:!flags.includes('--no-report'),rear:flags.includes('--rear'),escort:!flags.includes('--no-escort')
  }),null,2));
}
