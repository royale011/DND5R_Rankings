// A bounded L6 -> H1 -> L6 trip. Only the explicitly listed resources
// are projected. Shopping, preparing different spells and combat are separate.
import {RestAuthority} from './rest.mjs'
import {readFileSync} from 'node:fs'
import {pathToFileURL} from 'node:url'

const check = (v, reason) => { if(!v) throw new Error(reason) }
const hour = 3600
const party = ['Wizard', 'Warlock/Celestial Patron/XPHB','Paladin','Monk/Warrior of Mercy/XPHB']
const count = n => Number.isSafeInteger(n) && n >= 0
const flag = v => typeof v === 'boolean'

function validate(s){
  check(s && count(s.now) && Array.isArray(s.team) && s.team.length===4,'unknown journey')
  for(const [i,p] of s.team.entries()){
    check(p.id===party[i] && count(p.hp) && count(p.max) && p.max>=p.hp && p.max>0 &&
      flag(p.dead) && (!p.dead || p.hp===0) && count(p.last) && p.last<=s.now &&
      flag(p.h1) && flag(p.l6) && flag(p.act),'unverified courier')
  }
  for(const [k,max] of Object.entries({fourth:3,eighth:1,pact:3,light:17,hands:80,focus:16})){
    check(count(s.pool[k]) && s.pool[k]<=max,'illegal pool')
  }
  check(flag(s.pool.book) && flag(s.pool.arcaneRecovery) && flag(s.pool.cunning) &&
    count(s.goldCP) && count(s.healing) && count(s.wardUntil),'missing resources')
}

export function restTrip(input, request){
  const s=structuredClone(input)
  validate(s)
  const {kind,deathwhisper,clearPath,wait,deadline,recoverFours}=request
  check(['direct','short','long'].includes(kind) && flag(deathwhisper) &&
    flag(clearPath) && flag(wait) && (deadline===null || count(deadline)) &&
    count(recoverFours) && recoverFours<=2 && (kind==='short'||!recoverFours),'invalid plan')
  const {team,pool}=s, events=[]
  const output = status=>({status,state:s,events,elapsed:s.now-input.now,
                           wardActive:s.now<s.wardUntil})
  const stamp = (op,id,duration) => {
    s.now+=duration
    events.push([s.now,op,id])
  }
  if(kind==='direct')return output('continued')
  // This branch uses only the confirmed safe haven and personal pads.
  if(!deathwhisper || !clearPath)return output('unproven')
  if(team.some(p=>!p.act||p.dead||!p.hp||!p.h1))return output('other-access-needed')
  const home=team.reduce((a,p)=>a+(p.l6?6:12),s.now)
  const eligible=Math.max(home,...team.map(p=>p.last+16*hour))
  if(kind==='long' && home<eligible && !wait)return output('too-early')
  const begin=kind==='short'?home:eligible
  const arrival=begin+(kind==='short'?hour:8*hour)+team.length*6
  if(deadline!==null && arrival>deadline)return output('insufficient-time')
  if(recoverFours)check(pool.book && pool.arcaneRecovery && pool.fourth+recoverFours<=3,'cannot recover')
  for(const p of team){
    if(!p.l6){stamp('activate-L6',p.id,6);p.l6=true}
    stamp('to-H1',p.id,6)
  }
  if(begin>s.now)stamp('wait','party',begin-s.now)
  // Deliberate waiting is a time cost. It is not itself a rest.
  let revision=Object.fromEntries(team.map(p=>[p.id,0]))
  const member=id=>team.find(p=>p.id===id)
  const rests=new RestAuthority({
    clock:()=>s.now,actors:team.map(p=>({id:p.id,lastLongRestFinished:p.last})),
    revision:id=>revision[id],health:id=>member(id),
    recover:({actorId:id,kind,at})=>{
      const p=member(id), previous=structuredClone(pool)
      const long=kind==='long'
      if(long){p.last=at;p.hp=p.max}
      switch(party.indexOf(id)){
        case 0:
          if(long){pool.eighth=1;pool.fourth=3;pool.arcaneRecovery=true}
          else if(recoverFours){pool.fourth+=recoverFours;pool.arcaneRecovery=false}
          break
        case 1:
          pool.pact=3
          if(long){pool.light=17;pool.cunning=true}
          break
        case 2:if(long)pool.hands=80
          break
        case 3:pool.focus=16
          break
      }
      revision[id]++
      return {ok:true,evidence:{previous,after:structuredClone(pool)}}
    }
  })
  for(const p of team)rests.begin(p.id,kind)
  stamp(kind,'party',kind==='short'?hour:8*hour)
  for(const p of team){
    const end=rests.finish(p.id)
    check(end.status==='finished','incomplete rest')
    const applied=rests.apply(end.recovery)
    check(applied.status==='applied','benefit unconfirmed')
    const ev=rests.consume(applied.event,'recovery-observers')
    events.push([s.now,ev.kind,p.id,ev.recoveryEvidence])
  }
  for(const p of team)stamp('to-L6',p.id,6)
  check(s.now===arrival && s.healing===input.healing && s.goldCP===input.goldCP,'reset inventory')
  validate(s)
  return output('returned')
}
if(process.argv[1] && pathToFileURL(process.argv[1]).href===import.meta.url){
  const queries=JSON.parse(readFileSync(0,'utf8'))
  process.stdout.write(JSON.stringify(queries.map(([s,q])=>restTrip(s,q))))
}
