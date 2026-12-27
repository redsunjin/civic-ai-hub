const assert = require("node:assert/strict")
const fs = require("node:fs")
const vm = require("node:vm")
const source = fs.readFileSync("preview/pair.js","utf8")
const prepare = vm.runInNewContext(source+"\npreparePair", {setTimeout, clearTimeout})
const html = fs.readFileSync("demo/civic-ai.html","utf8")
const records = JSON.parse(html.split('id="samples">')[1].split('</script>')[0])

async function test() {
  const record = records[1]
  const consent = {period:true, gaps:true}
  const states = report => Array.from(report.results, r => r.state)
  const session = prepare(record)
  assert.deepEqual(Object.keys(session.plan[0].input), ["id","start","end","status"])
  assert.deepEqual(Object.keys(session.plan[1].input), ["id","original","deadline"])
  const success = await session.run(consent)
  assert.deepEqual(states(success), ["ok","ok"])
  assert.equal(success.results[0].output.status, "reported_closed")
  assert.equal(success.results[1].output.missingOriginal,true)
  await assert.rejects(session.run(consent), /closed/)
  let calls = 0
  const forbidden = () => { calls++; throw Error("unexpected") }
  const off = await prepare(record).run({period:"true",gaps:false},{period:forbidden,gaps:forbidden})
  assert.deepEqual(states(off), ["skipped","skipped"])
  const blocked = await prepare(record,"unknownCost").run(consent,{period:x=>x,gaps:forbidden})
  assert.deepEqual(states(blocked), ["ok","blocked"])
  assert.equal(calls,0)
  for (const scenario of ["failed","mismatch"]) {
    const partial = await prepare(record,scenario).run(consent)
    assert.deepEqual(states(partial), ["ok",scenario])
    assert.equal(partial.evidence.source,record.source_url)
    assert.equal(partial.evidence.asOf,record.data_as_of)
    assert.equal(partial.evidence.original,null)
    assert.equal(partial.results[1].output,undefined)
  }
  const reverse = await prepare(record).run(consent,{
    period:()=>Promise.reject(Error("private")),
    gaps:({id})=>({id,missingOriginal:true,missingTime:true}),
  })
  assert.deepEqual(states(reverse),["failed","ok"])
  assert.ok(!JSON.stringify(reverse).includes("private"))
  const extra = await prepare(record).run({period:true},{period:x=>({...x,message:"apply"})})
  assert.deepEqual(states(extra),["mismatch","skipped"])
  const timed = await prepare(record).run(consent,{
    period:x=>x, gaps:()=>new Promise(()=>{}),
  },15)
  assert.deepEqual(states(timed),["ok","failed"])
  const {gaps} = require("../experiments/pair-local.cjs")
  const originalFetch = global.fetch
  const urls = []
  try {
    global.fetch = async url => {
      urls.push(url)
      return {ok:true,json:async()=>({models:[]})}
    }
    await assert.rejects(gaps(session.plan[1].input),/not installed/)
    assert.deepEqual(urls,["http://127.0.0.1:11434/api/tags"])
    global.fetch = async (url,opts) => {
      assert.equal(opts.redirect,"error")
      if(url.endsWith("/tags")) return {ok:true,json:async()=>({models:[{name:"gemma3:1b"}]})}
      assert.equal(url,"http://127.0.0.1:11434/api/generate")
      assert.ok(!JSON.parse(opts.body).prompt.includes("2026-11-01"))
      return {ok:true,json:async()=>({model:"gemma3:1b",done:true,
        response:JSON.stringify({id:record.items[0].policy_id,missingTime:true,missingOriginal:true})})}
    }
    const mocked = await prepare(record).run(consent,{period:x=>x,gaps})
    assert.deepEqual(states(mocked),["ok","ok"])
  } finally { global.fetch = originalFetch }
  for (const bad of [records[2],records[4],{...record,is_synthetic:false},{...record,source_url:""}])
    assert.throws(()=>prepare(bad))
}
test().catch(error=>{console.error(error);process.exitCode=1})
