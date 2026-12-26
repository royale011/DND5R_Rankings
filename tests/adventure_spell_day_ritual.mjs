import assert from 'node:assert/strict';
import {planRelay} from '../strength/adventure/spell_day_policy.mjs';
import {receivedLead, SCHEDULE} from '../strength/adventure/spell_day_ritual.mjs';

const heard=(predicate,value)=>({subject:'waybill',predicate,value,provenance:{via:'speech'}});
const needSurvey=heard('arcaneSurveyRequested',true);
const appointment=heard(SCHEDULE,606);
assert.equal(receivedLead([needSurvey,appointment]),606);
assert.equal(receivedLead([needSurvey,heard(SCHEDULE,0)]),0);
for(const facts of [[needSurvey],[appointment],[needSurvey,{...appointment,provenance:{via:'investigate'}}],
                   [needSurvey,heard(SCHEDULE,'606')],[needSurvey,heard(SCHEDULE,-1)]]){
  assert.equal(receivedLead(facts),null);
}

const choices={ordinary:Object.freeze(['Shield','Wish']),fixed:[],pool:['Detect Magic'],changes:1,facts:[needSurvey]};
assert.deepEqual(planRelay(choices),['Shield','Detect Magic']);
assert.deepEqual(planRelay({...choices,protectedSpells:['Wish','Fireball']}),['Detect Magic','Wish']);
assert.deepEqual(planRelay({...choices,protectedSpells:['Wish','Shield']}),['Shield','Wish']);
assert.deepEqual(planRelay({...choices,timelyRitual:true}),['Shield','Wish']);
assert.deepEqual(planRelay({...choices,pool:[],protectedSpells:['Detect Magic']}),['Shield','Wish']);
assert.deepEqual(planRelay({...choices,changes:0,protectedSpells:['Wish']}),['Shield','Wish']);
