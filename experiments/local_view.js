// Inserted only by the loopback viewer. The downloaded demo has no fetch path.
{
 const chat=document.querySelector(".chat")
 const evidence=chat.querySelector(".evidence")
 const runButton=$("compare")
 const referenceButton=$("aBtn"), deviceButton=$("bBtn")
 let device=true
 let running=false
 const messages={
  busy:"다른 조회가 진행 중입니다. 잠시 후 다시 시도하세요.",
  unavailable:"실행기를 사용할 수 없습니다. 기기 설정이나 실행 환경을 확인하세요.",
  blocked:"도구 요청이나 근거가 일치하지 않아 답변을 차단했습니다.",
  timeout:"응답이 늦어 조회를 중단했습니다. 결과 수는 알 수 없습니다.",
  source:"근거를 확인하지 못했습니다. 조회 결과가 0건이라는 뜻은 아닙니다.",
  offline:"로컬 실행기 연결이 끊겼습니다. 실행기를 다시 열어 주세요."
 }
 document.title="시민의 AI · 로컬 조회"
 document.querySelector(".intro h1").textContent="청년지원 조회"
 document.querySelector(".intro span").textContent="합성 자료 · 읽기 전용"
 chat.setAttribute("aria-label","로컬 조회")
 chat.querySelector(".switch").setAttribute("aria-label","조회 방식")
 referenceButton.textContent="기준 조회"
 deviceButton.textContent="내장 AI"
 $("source").querySelector("small").textContent="이번 기준 조회의 MCP 응답입니다. 목록 주소는 개별 공고가 아닙니다."
 $("note").textContent="실제 신청은 할 수 없습니다."
 runButton.removeAttribute("aria-expanded")
 runButton.setAttribute("aria-controls","answers")
 $("fault").hidden=true
 $("check").classList.remove("warn")
 const style=document.createElement("style")
 style.textContent=`
  .finder{margin:15px 0 0}
  .finder input{font:inherit;font-size:16px;width:100%;padding:11px 12px;border:1px solid #92aca5;border-radius:10px;background:#fff;color:inherit}
  .finder button{display:block;text-align:left;padding:10px 6px;width:100%;min-height:44px;color:var(--accent);border-bottom:1px solid var(--line)}
  .finder p{font-size:14px;padding:8px 0;color:var(--muted)}
  .chat button:disabled,aside button:disabled{cursor:wait;opacity:.72}
  #answers .message{max-width:100%;padding:12px 14px;margin-bottom:12px}
  #answers .message.error{background:#fff5e6;color:#663600}
  #answers .message small{display:block;margin-top:5px;color:var(--muted);font-size:14px}
  #answers .message b{font-size:16px;color:var(--ink)}
  #answers .message.error b{color:inherit}
  #verifyHint{color:var(--muted);font-size:14px;text-align:center;margin-top:12px}
  #compare:disabled{filter:none}
  #compare{margin-top:14px}
  #fields dd{min-width:0}
 `
 document.head.append(style)
 const finder=document.createElement("div")
 finder.className="finder"
 finder.innerHTML='<input id="searchQuestion" type="search" autocomplete="off" spellcheck="false" maxlength="60" aria-label="예시 질문 찾기" placeholder="예시 질문 찾기 · 주거, 창업, 일자리"><div id="suggestions" aria-live="polite"></div>'
 $("question").parentElement.before(finder)
 const hint=document.createElement("p")
 hint.id="verifyHint"
 runButton.before(hint)
 const search=$("searchQuestion")
 const suggestions=$("suggestions")
 const keywords=["진로 탐색 워크숍 무료 교육 강좌","주거 기초 교실 무료 교육 강좌","창업 교육","일자리 상담 대상","이전 만료 오래된 자료"]
 function clearSearch(){
  search.value=""
  suggestions.replaceChildren()
 }
 search.oninput=()=>{
  const tokens=search.value.trim().toLowerCase().split(/\s+/).filter(Boolean)
  suggestions.replaceChildren()
  runButton.disabled=running||tokens.length>0
  if(!tokens.length)return
  questions.forEach(([label],i)=>{
   const source=(keywords[i]+label).toLowerCase().replaceAll(" ","")
   if(!tokens.every(token=>source.includes(token)))return
   const choice=document.createElement("button")
   choice.textContent=label
   choice.onclick=()=>{pick(i);runButton.focus()}
   suggestions.append(choice)
  })
  if(!suggestions.childElementCount){
   const msg=document.createElement("p")
   msg.textContent="맞는 예시가 없습니다. 짧은 단어로 찾거나 사례 메뉴에서 고르세요."
   suggestions.append(msg)
  }
 }
 search.onkeydown=e=>{
  if(e.key==="Enter"&&!e.isComposing&&suggestions.childElementCount===1){
   e.preventDefault()
   suggestions.querySelector("button")?.click()
  }
 }
 function setBusy(on){
  running=on
  for(const el of document.querySelectorAll("aside button,#scene,#reset,#aBtn,#bBtn,#searchQuestion,#compare"))el.disabled=on
  $("answers").setAttribute("aria-busy",String(on))
 }
 function message(text,note="",error=false){
  const box=document.createElement("div"), heading=document.createElement("b")
  box.className=error?"message error":"message"
  heading.textContent=text
  box.append(heading)
  if(note){
   const extra=document.createElement("small")
   extra.textContent=note
   box.append(extra)
  }
  $("answers").replaceChildren(box)
 }
 localView=()=>{
  clearSearch()
  setBusy(false)
  evidence.hidden=true
  $("fields").replaceChildren()
  $("raw").textContent=""
  $("proof").open=$("source").open=false
  referenceButton.setAttribute("aria-pressed",String(!device))
  deviceButton.setAttribute("aria-pressed",String(device))
  hint.hidden=false
  hint.textContent=device?"사례 번호로 내장 AI와 기준 결과를 비교합니다.":"AI 없이 로컬 도구만 호출합니다."
  runButton.textContent=device?"내장 AI로 확인":"기준 자료 조회"
 }
 referenceButton.onclick=()=>{device=false;draw()}
 deviceButton.onclick=()=>{device=true;draw()}
 $("reset").onclick=()=>{device=true;pick(0)}
 runButton.onclick=async()=>{
  if(running||search.value.trim())return
  const number=String(selected+1).padStart(3,"0")
  localView()
  setBusy(true)
  hint.hidden=true
  runButton.textContent="확인 중…"
  message(device?"기준 자료와 내장 AI 응답을 대조하고 있습니다.":"기준 자료를 조회하고 있습니다.")
  try{
   const response=await fetch(device?"/device":"/reference",{
    method:"POST",credentials:"omit",cache:"no-store",redirect:"error",
    headers:{"X-Civic-Preview":"1","Content-Type":"text/plain"},
    body:number,signal:AbortSignal.timeout(65000)
   })
   const result=await response.json()
   if(!response.ok){
    const reason=Object.hasOwn(messages,result.error)?messages[result.error]:messages.blocked
    message(reason,device?"위에서 기준 조회를 선택해 따로 확인할 수 있습니다.":"",true)
    return
   }
   const data=result.evidence
   if(result.case!==number||!data?.is_synthetic||!data.requires_human_review||
      data.items.some(item=>item.policy_id!=="SYNTH-BUSAN-YOUTH-"+number)||
      Boolean(result.protocol)!==device){
    message(messages.blocked,"",true)
    return
   }
   renderEvidence(data)
   row("조회 시각",data.retrieved_at)
   row("조회 경로",device?"기준 조회 → 내장 AI 도구 요청 → 근거 대조":"기준 조회 · AI 미사용")
   if(device)row("대조 범위","MCP "+result.protocol+" · 조회 시각 제외 · 개별 원문 확인 불가")
   message(result.label,device?"기준 조회와 내장 AI의 상태가 같습니다.":"기준 조회 결과 · AI 미사용")
   evidence.hidden=false
  }catch(error){
   message(error.name==="TimeoutError"?messages.timeout:messages.offline,"",true)
  }finally{
   setBusy(false)
   runButton.textContent="다시 확인"
  }
 }
}
