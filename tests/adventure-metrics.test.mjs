import {test} from 'node:test';
import assert from 'node:assert/strict';
import {appendDay,episodeValue,metricLayout} from '../strength/adventure/metrics.mjs';

test('extension metrics cannot become another day score or favor the first day', () => {
  const values=[];
  for(const [day, score, width] of [[7,.2,13],[9,.6,17],[15,1,15]]) {
    appendDay(values,[score,...Array(width-1).fill(42)],day);
  }
  assert.ok(Math.abs(episodeValue(values,'day',[7,9,15])-.6)<1e-12);
  assert.deepEqual(metricLayout(values,'day').map(x=>x.offset),[0,13,30]);
  assert.throws(()=>episodeValue([...values],'day',[7,9,15]),/boundaries/);
  assert.throws(()=>episodeValue(values,'day',[7,15,9]),/layout/);
});

test('field observations retain their original unit and no hidden denominator', () => {
  assert.equal(episodeValue([.75],'field'),.75);
  assert.throws(()=>episodeValue([.75,.2],'field'),/field/);
});
