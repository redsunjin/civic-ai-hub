const {chromium}=require("playwright")
const {pathToFileURL}=require("node:url")
;(async()=>{
  const browser=await chromium.launch(process.env.CHROME_BIN?{executablePath:process.env.CHROME_BIN}:{})
  try{
  for(const width of [320,390,820,1440]){
  const page=await browser.newPage({viewport:{width,height:900},offline:true})
    const failures=[]
    page.on("pageerror",e=>failures.push(e.message))
    page.setDefaultTimeout(5000)
    await page.goto(pathToFileURL(process.argv[2]).href)
    const calls=[];page.on('request',r=>calls.push(r.url()))
    const assert=require('node:assert/strict')
    const ask=async q=>{await page.fill('#followInput',q);await page.click('#followSend')}
    if(width===320)await page.addStyleTag({content:'.chat *{font-size:20px!important}'})
    await page.click('#bothCourses')
    assert.match(await page.innerText('#thread'),/접수 종료/)
    await ask('두 번째 강좌는?')
    assert.match(await page.textContent('#raw'),/YOUTH-002/)
    assert.match(await page.innerText('#thread'),/개별 공고/)
    await page.click('#bBtn')
    await page.fill('#followInput','그 강좌는 신청할 수 있어?')
    await page.click('#inspectTool')
    assert.equal(await page.locator('.toolCard:visible details[open]').count(),1)
    await page.click('#exitDirectory')
    assert.equal(await page.inputValue('#followInput'),'그 강좌는 신청할 수 있어?')
    assert.equal(await page.getAttribute('#bBtn','aria-pressed'),'true')
    assert.equal(await page.locator('#proof').evaluate(e=>e.open),true)
    await page.click('#followSend')
    assert.match(await page.innerText('#thread'),/주거 기초/)
    await ask('신청해 줘')
    assert.match(await page.innerText('#followError'),/다시/)
    assert.match(await page.textContent('#raw'),/YOUTH-002/)
    await page.click('#clearChat')
    await ask('그 강좌는 신청할 수 있어?')
    assert.match(await page.innerText('#followError'),/목록/)
    assert.equal(await page.innerText('#thread'),'')
    assert.equal(await page.isVisible('#proof'),false)
    if(width<=740) await page.selectOption('#scene',{index:0})
    else await page.click('#courses button:first-child')
    assert.equal(await page.isVisible('#proof'),true)
    await page.click('#bothCourses');await page.click('#secondCourse')
    assert.equal(await page.locator('#scene').evaluate(e=>e.selectedIndex),1)
    // Stub only the optional model worker. Its input must not follow the selection.
    await page.evaluate(()=>{
      window.Worker=class {
        constructor(){queueMicrotask(()=>this.onmessage({data:{state:"ready"}}))}
        postMessage(){this.onmessage({data:{state:"result",matches:[1]}})}
        terminate(){}
      }
    })
    await page.click("#openSearch")
    await page.click("#loadAI")
    await page.fill("#aiQuery","주거 합성 테스트")
    await page.click("#askAI")
    await page.click("#aiChoices button")
    await page.click("#continueCase")
    await ask("그 강좌는 신청할 수 있어?")
    assert.match(await page.innerText("#thread"),/주거 기초/)
    assert.equal(await page.inputValue("#aiQuery"),"")
    const w=await page.evaluate(()=>document.body.scrollWidth)
    console.log(width,w,failures,calls)
    assert.ok(w<=width);assert.deepEqual(failures,[]);assert.deepEqual(calls,[])
    await page.close()
  }
}finally{await browser.close()}
})()
