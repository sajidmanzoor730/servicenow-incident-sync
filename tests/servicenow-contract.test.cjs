// Mock platform contracts, not a ServiceNow runtime test.
const test = require('node:test');
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const read = name => fs.readFileSync('servicenow/'+name,'utf8');
function resource(event, {role=true,existing=false,revision=0,fail=false}={}) {
  let result={},writes=0;
  class Record {
    get(){this.u_sync_revision=revision;return existing}
    initialize(){}
    insert(){writes++;return fail?null:'demo-sys-id'}
    update(){return this.insert()}
  }
  vm.runInNewContext(read('incident_resource.js'),{
    request:{body:{data:event}},response:{setStatus(x){result.status=x},setBody(x){result.body=x}},
    gs:{hasRole:()=>role},GlideRecord:Record
  });
  return {...result,writes};
}
const event={event_id:'e1',incident_id:'i1',short_description:'Demo',state:'new',revision:1};
test('REST creation, role restriction, input validation',()=>{
  assert.equal(resource(event).status,201);
  assert.equal(resource(event,{role:false}).status,403);
  assert.equal(resource({...event,revision:-1}).status,400);
});
test('REST duplicate revision, update, failed write',()=>{
  assert.equal(resource(event,{existing:true,revision:1}).writes,0);
  assert.equal(resource({...event,state:'closed',revision:2},{existing:true,revision:1}).status,200);
  assert.equal(resource(event,{fail:true}).status,409);
});
test('outbound closure is persisted; integration user suppressed',()=>{
  let rows=[];
  function run(user){
    class Queue {initialize(){} insert(){rows.push(JSON.parse(this.u_payload));return 'id'}}
    vm.runInNewContext(read('enqueue.js'),{
      current:{short_description:{changes:()=>false,toString:()=> 'Demo'},state:{changes:()=>true,toString:()=> '7'},u_external_id:'i1',u_sync_revision:3},
      previous:{},gs:{getUserName:()=>user,getProperty:()=> 'integration-fixture',generateGUID:()=> 'e3',error:()=>assert.fail('enqueue failed')},
      GlideRecord:Queue,GlideDateTime:class {}
    });
  }
  run('integration-fixture');assert.equal(rows.length,0);
  run('operator-fixture');assert.equal(rows.length,1);
  assert.equal(rows[0].state,'closed');assert.equal(rows[0].revision,3);
});
test('dispatcher preserves event identity and handles transient/permanent responses',()=>{
  function run(code,attempts){
    let calls=0,body,headers={},updated=false;
    class Queue{
      constructor(){this.u_attempts=attempts;this.u_payload=JSON.stringify(event);this.u_event_id='e1'}
      addQuery(){} orderBy(){} setLimit(){} query(){} next(){return calls++===0} update(){updated=true;return 'id'}
    }
    class DateTime{getNumericValue(){return 1700000000000} addSeconds(){}}
    class Rest{setRequestHeader(k,v){headers[k]=v}setRequestBody(v){body=v}setHttpTimeout(){}execute(){return {getStatusCode:()=>code}}}
    let row;class Captured extends Queue{constructor(){super();row=this}}
    vm.runInNewContext(read('dispatch.js'),{GlideRecord:Captured,GlideDateTime:DateTime,IncidentSyncSigner:class{sign(){return 'mock-signature'}},sn_ws:{RESTMessageV2:Rest},gs:{info(){}}});
    assert.equal(updated,true);assert.equal(JSON.parse(body).event_id,'e1');assert.equal(headers['X-Timestamp'],'1700000000');
    return row.u_status;
  }
  assert.equal(run(503,0),'pending');assert.equal(run(503,4),'dead');assert.equal(run(401,0),'dead');assert.equal(run(200,1),'delivered');
});
