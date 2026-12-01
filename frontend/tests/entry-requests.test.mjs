import test from 'node:test'
import assert from 'node:assert/strict'
const availability='/api/v1/system/availability',site='/api/v1/system/site'
let sequence=0
async function fixture(token='',reply=()=>({blocked:false})) {
 const previous={fetch:globalThis.fetch,storage:globalThis.localStorage},calls=[]
 globalThis.localStorage={getItem:()=>token}
 globalThis.fetch=async(path,options)=>{calls.push({path,options});const result=reply(path,options);return new Response(JSON.stringify(result),{status:result.httpStatus||200})}
 const module=await import(`../src/utils/entryRequests.js?fixture=${++sequence}`)
 return {...module,calls,restore(){globalThis.fetch=previous.fetch;if(previous.storage===undefined)delete globalThis.localStorage;else globalThis.localStorage=previous.storage}}
}
test('Startup requests are consumed once; later checks always read the server',async()=>{
 const f=await fixture()
 try{
  f.warmEntryRequests();assert.equal(f.calls.length,2)
  await Promise.all([f.entryJson(availability),f.entryJson(site)])
  assert.equal(f.calls.length,2)
  await f.entryJson(availability);assert.equal(f.calls.length,3)
 }finally{f.restore()}
})
test('A different account never consumes the earlier permission decision',async()=>{
 const f=await fixture('old-fixture',(_path,options)=>({blocked:new Headers(options.headers).get('Authorization')==='Bearer new-fixture'}))
 try{
  f.warmEntryRequests()
  const result=await f.entryJson(availability,{headers:{Authorization:'Bearer new-fixture'}})
  assert.equal(result.blocked,true);assert.equal(f.calls.length,3)
  assert.equal(f.calls[0].options.signal.aborted,true)
  await f.entryJson(site)
 }finally{f.restore()}
})
test('Blocked and failed startup checks retain their original outcome',async()=>{
 const f=await fixture('',path=>path===availability?{blocked:true}:{httpStatus:503})
 try{
  f.warmEntryRequests()
  assert.equal((await f.entryJson(availability)).blocked,true)
  await assert.rejects(f.entryJson(site),/unavailable/)
  assert.equal(f.calls.length,2)
 }finally{f.restore()}
})
