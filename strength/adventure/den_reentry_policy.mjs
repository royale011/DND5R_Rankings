// Information passed to one side always reflects its own observations.
import assert from 'node:assert/strict';

export function leaveFork({alreadyPaid,accepted,capable,restHere,now,deadline,march}){
  return alreadyPaid && accepted && capable===4 && restHere && march===0 &&
    deadline-now>26400;
}

export function judgment({leader,prisoner,aim,standing,fit,earlierLosses,report,proof,injury=false}){
  assert.ok(['none','noise','visitor','eyewitness'].includes(report));
  if(!leader||!prisoner||!standing)return 'absent';
  if(proof)return 'ransom';
  if(!aim||!fit||standing<2)return 'hold';
  // Having no trophy yet is visible. The mere passage of time, or
  // hearing a clash, discloses neither the route nor the outcome.
  const failed=['visitor','eyewitness'].includes(report);
  if(earlierLosses<2||standing<3||fit<2||failed&&fit<3||report==='eyewitness'&&injury&&fit<standing)return 'hesitant';
  return 'continue';
}

export function feedback({message,arrived,understood,at,from}){
  if(!understood||arrived==null||arrived>at)return 'none';
  if(message==='clash')return 'noise';
  if(message!=='aborted')return 'none';
  return from==='participant'?'visitor':from==='guard'?'eyewitness':'none';
}

export function tryAgain({word,fit,healer,people,seconds,route}){
  assert.ok(['continue','hold','absent','unasked'].includes(word));
  if(people<3||fit<2||(!healer&&fit<3)||seconds<=20400||word==='absent')return 'home';
  if(route==='stairs'&&word==='continue')return 'stairs';
  return 'shaft';
}

export function reviewMidway({people,fit,healer,exitOpen,seconds}){
  if(!exitOpen)return 'check';
  return people<3||fit<2||!healer&&fit<3||seconds<20400?'leave':'press';
}
