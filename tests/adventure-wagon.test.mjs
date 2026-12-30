import assert from 'node:assert/strict';
import {test} from 'node:test';
import {H,DAY,OPEN,LOAD,shop,camp,itinerary,weigh,shift} from '../strength/adventure/wagon_rules.mjs';

test('Daylight covers unloading, with the last possible start included',()=>{
  assert.equal(shop(4*H),4*H);
  assert.equal(shop(6*H-LOAD),6*H-LOAD);
  assert.equal(shop(6*H-LOAD+1),OPEN);
  assert.equal(shop(OPEN),OPEN);
  assert.equal(shop(DAY+6*H),DAY+OPEN);
  assert.throws(()=>shop(-1));
});

test('The previous long rest and the current time constrain the next camp',()=>{
  assert.equal(camp(4*H,-4*H),12*H);
  assert.equal(camp(13*H,-4*H),13*H);
  assert.equal(camp(31*H,20*H),36*H);
  assert.throws(()=>camp(0,H));
});

test('A real ox team, one actual load and no free second trip',()=>{
  assert.equal(weigh(10400).legal,true);
  assert.equal(weigh(10401).legal,false);
  assert.throws(()=>weigh(0));
  assert.equal(itinerary('deliver','junction','village',false,false),true);
  assert.equal(itinerary('deliver','junction','village',true,true),false);
  assert.equal(itinerary('pursue','junction','village',false,false),false);
  assert.equal(itinerary('pursue','junction','village',false,true),true);
  assert.equal(itinerary('pursue','junction','snare',false,false),false);
});

test('A report may precede an overdue patrol, an absence reveals no exact entry',()=>{
  assert.equal(shift(OPEN-1,true,false),'routine');
  assert.equal(shift(OPEN,true,false),'overdue');
  assert.equal(shift(OPEN+60,false,false),'routine');
  assert.equal(shift(OPEN-100,false,true),'report');
  assert.equal(shift(OPEN+100,true,true),'report');
});
