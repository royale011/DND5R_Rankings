// Local, authored cells; no image pixels. Two mirrored five-file tracks with
// separate, adjacent guide files at their centre. One sortie per track. No
// passing, merging, stacking or re-use of an occupied landing. Five-foot bays.
export const SITE=Object.freeze({feet:5,tracks:2,passengerFiles:4,depth:200,
  approachFeet:20,flights:40,feetPerFlight:25,descentPerFlight:5,crossFeet:5,
  walkToLineFeet:30,campStepFeet:5,bodyFeet:5,passengerSpeed:30});
export const BANK='bridge-abutment',PEN='offering-ranks',EATEN='consumed',CAMP='reception';
export const cell=(i,station)=>`track-${i+1}:${station}`;
export const edge=(from,to)=>from+'>'+to;
const tracks=[0,1];
export const zones=[BANK,PEN,EATEN,CAMP,...tracks.flatMap(i=>['descending','rest-landing','sill','over','landing','line'].map(s=>cell(i,s)))];
export const links=[[PEN,EATEN],...tracks.flatMap(i=>{
  const [d,r,s,x,l,q]=['descending','rest-landing','sill','over','landing','line'].map(k=>cell(i,k));
  return [[BANK,d],[d,r],[d,s],[s,x],[x,l],[l,q],[q,CAMP],[CAMP,q]];})];
export function transfer(from,to,ids,capacity){return ids.length?[{kind:'transfer',mode:'movement',edgeId:edge(from,to),from,to,ids,capacity,loads:ids.map(id=>({id,units:1}))}]:[];}
export function travel(speed,feet){if(!(Number.isInteger(speed)&&speed>=5))throw Error('gap: ambulatory speed');return 6*Math.ceil(feet/(5*Math.floor(Math.min(speed,SITE.passengerSpeed)/5)));}
export const descentLength=SITE.approachFeet+SITE.flights*SITE.feetPerFlight;
export const halfway=SITE.approachFeet+(SITE.flights/2)*SITE.feetPerFlight;
export function fileFor(track,id,squad,guide){const file=id===guide?4:squad.indexOf(id);if(file<0)throw Error('no assigned file for '+id);
  // Local transverse cell coordinate, not an absolute map coordinate. PC
  // files 4 and 5 are adjacent; payload files 0..3 and 6..9 never coincide.
  return {id,file,track,across:track===0?file:9-file};}
export function stepsWalked(speed,seconds,end){return Math.min(end,5*Math.floor(Math.min(speed,SITE.passengerSpeed)*seconds/30));}
