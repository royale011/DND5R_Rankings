// Same committed primary seat. Only the origin of one companion decision differs.
import assert from 'node:assert/strict'
import {readFileSync,writeFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'
import {choose} from './lily_panel.mjs'
import {select} from './lily_tricks.mjs'
import {empower} from './lily_pacing.mjs'
import {toolsOnBody,repeats} from './lily_dispatch.mjs'
import {completed} from './lily_window.mjs'

export function assignment(trio,route){
  assert.ok(trio.length===3 && new Set(trio).size===3 && ['with','late','early','both'].includes(route))
  // Cleric takes their PHB suggestion. Druid makes the L4 decision with
  // the announced provider; Artificer may respond after an actual Long Rest.
  return trio.map(k=>k==='Cleric'||route==='both'||
    (!trio.includes('Cleric')&&(
      (k==='Druid' && route==='early')||
      (k==='Artificer' && (route==='late'|| (route==='early' && !trio.includes('Druid'))))
    )))
}
export async function report(game,room,root,packet,contract,indices){
  const by=new Map(packet.rows.filter(x=>!x[1]).map(x=>[x[0],x]))
  const plan=new Map(contract.grants.map(([k,v,p,c])=>[JSON.stringify([k,v,p]),c]))
  const schedules=JSON.parse(readFileSync(root+'/engines.json')),loaded=new Map(),out=[]
  for(const i of indices){
    const hero=packet.rows[i], [prog,co]=schedules[i]
    const address=prog+'/'+co
    if(!loaded.has(address))loaded.set(address,await game.native(root+'/'+prog,root+'/'+address))
    const engine=loaded.get(address)
    const isRef=hero[0]==='Ref'
    for(let batch=1;batch<=2;batch++){
      const choices=(isRef?['early','late','both']:['with','both']).map(tag=>({tag,rows:{}}))
      for(let rep=0;rep<repeats;rep++)for(const [t,trio]of packet.teams.entries()){
        const seed=53000000+batch*100000+1000*rep+t
        const group=[hero,...trio.map(a=>by.get(a))].map(([k,v,role,options],z)=>
          [k,v,toolsOnBody(choose([k,v,role,options],seed,z),engine)])
        const enriched=group.map(x=>select(x,plan,'allThree'))
        assert.equal(Object.hasOwn(enriched[0].access,'Guidance'),!isRef)
        const programs=choices.map(z=>{
          const decisions=[true,...assignment(trio,z.tag)]
          return empower(enriched.map((x,j)=>decisions[j]?x:group[j][2]),engine,'cooperate')
        })
        let captured
        const h=game.journey(engine,group.map(x=>x[2]),seed,'paired',game.CONDITIONAL,x=>{captured=x})
        const key=['Cleric','Druid','Artificer'].filter(n=>trio.includes(n)).join('+')||'other'
        for(const [j,cards]of programs.entries()){
          const row=choices[j].rows[key]??={safe:[0,0,0,0,0],open:[0,0,0,0,0],n:0}
          row.n++
          if(!h.started&&(!h.departed||!h.local||h.down||h.dead))continue
          const {hand,site,postAt}=captured
          if(!h.started){
            const y=room.encounter(cards,hand,{...room.BASE,now:postAt+126},seed,'available',true)
            row.open[completed(y.trace,postAt,300).equal/3]++
          }else{
            // Retain the originally priced, safe, unlimited branch exactly.
            const y=gameQuiet(cards,hand,site,seed)
            row.safe[y.day.rescued]++
          }
        }
      }
      out.push({i,id:hero.slice(0,3),batch,choices})
    }
  }
  return out
}
import {encounter} from './lily_panel.mjs'
function gameQuiet(cards,hand,site,seed){return encounter(cards,hand,site,seed,'later')}

if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){
  const [base,people,hook,room,plan,to,ids]=process.argv.slice(2)
  const read=a=>JSON.parse(readFileSync(a))
  writeFileSync(to,JSON.stringify(await report(await import(pathToFileURL(hook)),await import(pathToFileURL(room)),base,read(people),read(plan),JSON.parse(ids))),{flag:'wx'})
}
