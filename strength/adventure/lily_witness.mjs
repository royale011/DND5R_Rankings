// Conditional alternatives AFTER the existing T7 conversation. The party
// never knows Ilmar's private affiliations from a failed check.
import assert from 'node:assert/strict'

export function options(crew, history) {
  const {heard, introduction, lead, privacy, consent, bargain, independent, daylight}=history
  assert.ok([heard,introduction,lead,privacy,consent,bargain,independent,daylight].every(x=>typeof x==='boolean'))
  assert.ok(crew.length>0)
  return {
    returnVisit:heard && !introduction && lead && privacy && consent && daylight,
    distraction:heard && introduction && bargain && daylight,
    alone:heard && !introduction && independent && daylight
  }
}

function strong(c){
  const actors=c.actors.filter(x=>x.hp>0)
  const score=x=>x.card.skill[8]+(x.card.silver?2.25:0)
  const a=actors.slice().sort((x,y)=>score(y)-score(x))[0]
  if(!a || !c.spend(60))return false
  const tag='speak-Ilmar-new-account'
  // No third die when a companion also offers Help.
  let d=Math.max(c.roll(tag,a,20),c.roll(tag+'-help',a,20))
  if(a.card.silver)d=Math.max(10,d)
  const t=d+a.card.skill[8]
  c.note('speak','Ilmar-new-account',a.id,t,t>=17)
  return t>=17
}

export function fresh(session,out,conditions,ask) {
  const revisit=(conditions.revisit??'initial').replace(/Tools$/,'')
  const {search=false,privacy=false,consent=false,bargain=true,
         independent=false,daylight,distraction,split}=conditions
  assert.ok(['initial','seek','disclose','quiet','advise','private'].includes(revisit))
  out.first=out.ilmar
  out.found=0
  out.retried=0
  out.solo=0
  out.helperOnly=0
  out.clue=0
  const h={heard:!!out.heard,introduction:!!out.ilmar,lead:false,privacy,consent,bargain,independent,daylight}
  if(!h.heard||!daylight || !split)return false
  if(!h.introduction && ['seek','advise','disclose','private'].includes(revisit) && search) {
    // The guest knows about the victims from the overnight conversation.
    // This arm assumes T6 can be investigated, the report can be discussed
    // privately, and Greensong's attempt to isolate the PCs has not succeeded.
    session.spend(60)
    const crew=session.actors
    const guide=crew.slice().sort((a,b)=>b.card.skill[3]-a.card.skill[3])[0]
    const helper=crew.find(p=>p!==guide && p.card.trained.includes('Investigation'))
    session.spend(6)
    const face=session.roll('T6-cupboard',guide,20)
    const total=Math.max(face,helper?session.roll('T6-help',guide,20):0)+guide.card.skill[3]
    session.note('T6-search',guide.id,total)
    out.found=Number(total>=15)
    if(out.found) {
      // The accusation gives a reason to speak again. It is not evidence
      // that Ilmar is trustworthy, guilty or even an ally.
      session.spend(60)
      session.note('T6-accusation')
      h.lead=true
    }
    if(options(crew,h).returnVisit){
      session.spend(60)
      session.note('T7-revisit')
      out.clue=1
      if(revisit==='disclose'){
        session.spend(60)
        out.ilmar=1
        session.note('accepted-account')
      }else{
        out.retried=1
        out.ilmar=Number(['advise','private'].includes(revisit)?strong(session):ask(session,'Ilmar-new-account',17))
      }
      h.introduction=!!out.ilmar
    }
  }
  const state=options(session.actors,h)
  if(state.distraction && distraction) return true
  // The party genuinely offers to investigate Sylvarie's fate. A limited
  // diversion is not disclosure of Ilmar's private identity or a likeness.
  if(revisit==='private' && out.clue && !out.ilmar && bargain && distraction){
    out.helperOnly=1
    session.note('diversion-not-disclosure')
    return true
  }
  if(state.alone && (revisit==='quiet'||conditions.revisit?.endsWith('Tools'))){
    out.solo=1
    return true
  }
  return false
}
