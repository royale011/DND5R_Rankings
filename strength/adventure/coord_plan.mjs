// One pre-agreed request: let the scout act before we risk sounding the alarm.
// No true initiative, other-room state, DC, score, hit points or forecast.
import assert from 'node:assert/strict';
const plans=['direct','clock','posted','link','patient','signal','pressure'];
const available=['none','no-id','ready','done','again','awake'];
export function opening(view) {
  assert.deepEqual(Object.keys(view).sort(),['brief','clue','order','plan','round','safety']);
  const {plan,round,brief,clue,order,safety}=view;
  assert.ok(plans.includes(plan) && available.includes(clue));
  assert.ok(Number.isInteger(round)&&round>=0 && typeof brief==='boolean' && typeof safety==='boolean');
  assert.ok(['private','passed','pending'].includes(order));
  assert.ok(order==='private'||plan==='posted');
  assert.ok(clue==='none'||['link','patient','signal'].includes(plan));
  if (plan==='direct' || !safety || !brief || round>=2) return 'act';
  if (plan==='pressure') return 'cover';
  if (plan==='posted' && order==='passed') return 'act';
  if (plan==='patient' && clue==='again') return 'cover';
  if (clue==='no-id' || clue==='done'||clue==='awake'||clue==='again') return 'act';
  return round===0?'cover':'act';
}

export function report(identified,appearance,acted){
  assert.ok(typeof identified==='boolean'&&typeof acted==='boolean'&&['awake','destroyed','motionless'].includes(appearance));
  if(!identified)return 'no-id';
  if(appearance==='destroyed')return 'done';
  if(appearance==='awake')return 'awake';
  return acted?'again':'ready';
}
