const test = require('node:test');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const {planBatch} = require('./planner.cjs');
const now = '2026-12-28T12:00:00Z';
const event = {id:'1',source:'missed_call',contact:'sample@example.com',budget:2000};

test('deduplicates and detects conflicting IDs',()=>{
  const r=planBatch([event,event,{...event,budget:10}],[],now);
  assert.deepEqual(r.map(x=>x.status),['draft','duplicate','conflict']);
  assert.ok(r.every(x=>x.review_required));
});
test('reserves distinct future slots in a batch and leaves low budget for review',()=>{
  const r=planBatch([event,{...event,id:'2'},{...event,id:'3',budget:10}],
    ['2026-12-29T14:00:00Z','2026-12-29T15:00:00+01:00','2026-12-29T15:00:00Z','2020-01-01'],now);
  assert.notEqual(r[0].proposed_slot,r[1].proposed_slot);
  assert.equal(r[2].proposed_slot,null);
  assert.equal(r[2].priority,'needs_review');
});
test('invalid input and no available slot',()=>{
  assert.equal(planBatch([{},event],[],now)[0].status,'invalid');
  assert.equal(planBatch([event],[],now)[0].proposed_slot,null);
  assert.throws(()=>planBatch([],[],'invalid'));
});
test('generated n8n code runs against the synthetic input',()=>{
  const workflow=JSON.parse(fs.readFileSync(path.join(__dirname,'workflow.json'),'utf8'));
  assert.equal(workflow.active,false);
  const sample=new Function(workflow.nodes[1].parameters.jsCode)()[0].json;
  const result=new Function('$input',workflow.nodes[2].parameters.jsCode)({first:()=>({json:sample})});
  assert.deepEqual(result.map(x=>x.json.status),['draft','duplicate','draft','draft']);
  assert.ok(workflow.connections['Manual test'].main[0].length);
});
