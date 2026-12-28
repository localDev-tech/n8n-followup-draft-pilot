const fs = require('node:fs');
const path = require('node:path');
const planner = fs.readFileSync(path.join(__dirname,'planner.cjs'),'utf8').replace(/\r\n/g,'\n').split('module.exports')[0];
const sample = {
  now:'2026-12-28T12:00:00Z',
  slots:['2026-12-29T14:00:00Z','2026-12-29T15:00:00Z'],
  events:[
    {id:'call-1',source:'missed_call',contact:'sample@example.com',budget:2000},
    {id:'call-1',source:'missed_call',contact:'sample@example.com',budget:2000},
    {id:'form-1',source:'form',contact:'form@example.com',budget:500},
    {id:'form-2',source:'form',contact:'second@example.com',budget:1500}
  ]
};
const nodes = [
  {id:'trigger',name:'Manual test',type:'n8n-nodes-base.manualTrigger',typeVersion:1,position:[0,0],parameters:{}},
  {id:'sample',name:'Synthetic inputs',type:'n8n-nodes-base.code',typeVersion:2,position:[220,0],
    parameters:{jsCode:'return [{json:'+JSON.stringify(sample)+'}];'}},
  {id:'plan',name:'Plan review drafts',type:'n8n-nodes-base.code',typeVersion:2,position:[440,0],
    parameters:{jsCode:planner+'\nconst input = $input.first().json;\nreturn planBatch(input.events,input.slots,input.now).map(json=>({json}));'}}
];
const connections = {};
for(let i=0;i<nodes.length-1;i++) connections[nodes[i].name]={main:[[{node:nodes[i+1].name,type:'main',index:0}]]};
fs.writeFileSync(path.join(__dirname,'workflow.json'),JSON.stringify({
  name:'Missed-call and form follow-up draft pilot',active:false,nodes,connections,
  settings:{executionOrder:'v1'}
},null,2));
