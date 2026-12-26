const {chromium}=require("playwright")
const assert=require("node:assert/strict")
const fs=require("node:fs")
const {execFileSync}=require("node:child_process")
const execute=payload=>JSON.parse(execFileSync(process.env.CIVIC_PYTHON||"python3",["-B","-c",`
import asyncio, json, sys
from tests.test_chat import gateway
from experiments.chat.service import route
body = json.load(sys.stdin)
print(json.dumps(asyncio.run(route(body, "test", transport=gateway("주거", [])))))
`],{input:JSON.stringify(payload)}))

;(async()=>{
 const browser=await chromium.launch(process.env.CIVIC_CHROME?{executablePath:process.env.CIVIC_CHROME}:{})
 try {
  for(const width of [390,820]){
   const page=await browser.newPage({viewport:{width,height:844}})
   const errors=[], requests=[]
   page.on("pageerror",e=>errors.push(String(e)))
   await page.addInitScript(()=>{
    Object.defineProperty(window,"LanguageModel",{value:{
     availability:async()=>"available",
     create:async()=>({prompt:async q=>q.includes("직전 주제 주거")?"주거":"무료 교육",destroy(){}})
    }})
   })
   let fail=false
   await page.route("**/*",async r=>{
    const url=r.request().url()
    if(url==="https://preview.invalid/"||url==="https://preview.invalid/chat.js"){
     const js=url.endsWith(".js")
     return r.fulfill({contentType:js?"text/javascript":"text/html",body:fs.readFileSync("experiments/chat/"+(js?"chat.js":"index.inc"))})
    }
    if(url!=="https://preview.invalid/api/chat"){errors.push(url);return r.abort()}
    const body=r.request().postDataJSON()
    requests.push(body)
    return fail?r.fulfill({status:400,json:{error:"context"}}):r.fulfill({json:execute(body)})
   })
   await page.goto("https://preview.invalid/")
   const button=id=>page.locator("#"+id)
   const choose=mode=>button("provider").selectOption(mode)
   const send=async()=>{await button("send").click();await page.waitForFunction(()=>!document.getElementById("send").disabled)}
   await button("agree").click()
   await choose("browser")
   await button("question").fill("무료 교육 비교 비공개초안")
   await send()
   assert.equal(requests.length,1)
   assert(!JSON.stringify(requests).includes("비공개초안"))
   const cards=page.locator(".card")
   assert.equal(await cards.count(),1)
   await cards.first().locator("summary").click()
   const original=await cards.first().textContent()
   await button("follow").click()
   await choose("nemotron")
   await button("cancel").click()
   assert.equal(await button("provider").inputValue(),"browser")
   assert.equal(await button("question").inputValue(),"두 번째 강좌는?")
   await choose("nemotron")
   await button("allow").click()
   assert.equal(requests.length,1)
   await send()
   assert.deepEqual(requests[1].turns,["두 번째 강좌는?"])
   assert.equal(await cards.count(),2)
   assert((await cards.last().textContent()).includes("YOUTH-002"))
   assert.equal(await cards.first().textContent(),original)
   await choose("reference")
   await button("follow").click()
   fail=true
   await send()
   assert.equal(await cards.count(),2)
   assert((await button("status").textContent()).includes("이전 근거"))
   fail=false
   await send()
   assert.equal(requests.at(-1).topic,"주거")
   assert.equal(await cards.count(),3)
   await choose("nemotron")
   await button("allow").click()
   await button("follow").click()
   await send()
   assert.equal(requests.at(-1).turns.length,1)
   assert.equal(await cards.count(),4)
   assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth))
   await button("clear").click()
   await button("agree").click()
   assert.equal(await cards.count(),0)
   assert.equal(await button("provider").inputValue(),"reference")
   assert.equal(await button("question").inputValue(),"")
   for (const [question,topic] of [["진로","진로"],["집을 구하는 법을 배우고 싶어","주거"],
                                   ["그럼 그 강좌는 언제 시작하나요?","주거"]]) {
    await button("question").fill(question)
    await send()
    assert.equal(requests.at(-1).topic,topic)
    assert.equal(await button("status").textContent(),"")
   }
   assert.deepEqual(errors,[])
   console.log(width,"OK")
   await page.close()
  }
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1})
