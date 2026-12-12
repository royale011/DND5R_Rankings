// Runnable witnesses. Decisions use personal menus and the public clock only.
import {parseArgs} from 'node:util';
import {pathToFileURL} from 'node:url';
import {resolve} from 'node:path';
import {openMuseum} from './museum.mjs';
import {shelter,take} from './museum_script.mjs';

const walk=(p,id,to)=>take(p,id,'walk',d=>d.to===to);
const at=(p,id)=>p.view(id).observation.visible.at;
export function receive(p,id){
  for(const point of ['alley','quill-entry','quill-room']){
    if(at(p,id)!==point&&!walk(p,id,point))continue;
    take(p,id,'observe');
    if(take(p,id,'receipt')&&!p.view(id).observation.visible.holding)return;
  }
}
export function play(p,route='quiet'){
  if(!['quiet','window','missed-escort'].includes(route))throw Error('unknown watch witness route');
  const [lead,...escort]=p.ids,{close,end}=p.view(lead).observation.briefing;
  shelter(p);
  for(const id of escort)walk(p,id,'street');
  if(walk(p,lead,'gallery')){
    if(route==='window'){
      if(take(p,lead,'snatch')&&take(p,lead,'break-window')&&take(p,lead,'jump-window'))take(p,lead,'stand');
    }else{
      while(p.view(lead).observation.visible.caseOpen===false&&take(p,lead,'unlatch')){}
      if(take(p,lead,'lift')){walk(p,lead,'bay');walk(p,lead,'street');}
    }
  }
  if(at(p,lead)==='street'&&p.view(lead).observation.visible.holding){
    // The delay is a deliberate witness choice, not a read of Dannell's schedule.
    if(route==='missed-escort')p.wait(Math.max(p.now(),close+240));
    for(const id of escort)walk(p,id,'alley');
    receive(p,lead);
    if(route==='missed-escort'&&at(p,lead)==='quill-room'&&take(p,lead,'set-down-egg')){
      walk(p,lead,'quill-entry');walk(p,lead,'alley');
    }
  }
  p.wait(end);
}

if(process.argv[1]&&pathToFileURL(resolve(process.argv[1])).href===import.meta.url){
  const {values}=parseArgs({options:{seed:{type:'string',default:'2'},condition:{type:'string',default:'gala'},route:{type:'string',default:'quiet'}}});
  const trial=openMuseum({seed:Number(values.seed),condition:values.condition});
  play(trial.player,values.route);
  console.log(JSON.stringify(trial.result()));
}
