const el = id => document.getElementById(id)
const input = el("question")
let turns = [], request = null, context = null, active = "reference"
const picker = el("provider")
const labels = {reference:"MCP 직접 조회", browser:"브라우저 AI", nemotron:"Nemotron"}
const options = {expectedInputs:[{type:"text",languages:["ko"]}],expectedOutputs:[{type:"text",languages:["ko"]}]}
const localOption = picker.querySelector('[value="browser"]')
async function detect() {
  try {
    if (await globalThis.LanguageModel?.availability(options) === "available") {
      localOption.disabled = false
      localOption.textContent = "브라우저 AI · 기기 내 실행"
      return
    }
  } catch {}
  localOption.textContent = "브라우저 AI · 한국어 모델 미지원"
}
detect()
function refresh() {
  el("context").textContent = context ? "이어갈 주제 · " + context.topic + "  /  근거 " + context.ids.length + "건" : "진로 · 주거 · 창업 · 일자리"
  if (context?.topic === "무료 교육") el("context").textContent = "무료 교육 · ① 진로  ② 주거"
  if (context?.status === "data_expired") el("context").textContent = "만료 자료 · 건수 미확인"
  el("notice").textContent = active === "nemotron" ? "외부 AI 기록 · 개인정보 제외" :
    "서버에 합성 주제와 근거 식별 정보만 전송"
}
function change(next) {
  if (request || !Object.hasOwn(labels,next)) return
  if (active !== next) turns = []
  active = picker.value = next
  el("confirm").hidden = true
  el("follow").disabled = picker.disabled = input.disabled = el("send").disabled = false
  el("status").textContent = ""
  refresh()
}
picker.onchange = () => {
  if (picker.value === "nemotron" && active !== "nemotron") {
    el("follow").disabled = picker.disabled = input.disabled = el("send").disabled = true
    el("confirm").hidden = false
    el("allow").focus()
  } else change(picker.value)
}
el("cancel").onclick = () => change(active)
el("allow").onclick = () => change("nemotron")
const topics = ["무료 교육","진로","주거","창업","일자리","만료"]
function resolveTopic(question) {
  const q = question.replace(/\s/g,"")
  const matches = [/무료교육|두강좌|비교/,/진로/,/주거|집을?구/,/창업|가게/,/일자리|취업|상담/,/만료/]
    .flatMap((re,i)=>re.test(q)?[topics[i]]:[])
  if (matches.length > 1) throw Error("tool")
  if (matches.length) return matches[0]
  if (/두번째|둘째|2번째|첫번째|첫째|1번째/.test(q)) {
    if (context?.topic !== "무료 교육") throw Error("tool")
    return /두번째|둘째|2번째/.test(q) ? "주거" : "진로"
  }
  if (["진로","주거"].includes(context?.topic) && /다른하나|나머지|다른강좌/.test(q))
    return context.topic === "주거" ? "진로" : "주거"
  if (context && /^(그중|그건|그거|그걸|그자료|그수업|그교실|그강좌|아까|방금|앞서|이전|직전)|^(그럼|그러면)?(기간|수강료|언제|신청|접수|대상|비용|날짜)/.test(q)) return context.topic
  return null
}
async function selectTopic(question,signal) {
  const expected = resolveTopic(question)
  if (active === "reference") {
    if (!expected) throw Error("tool")
    return expected
  }
  if (!globalThis.LanguageModel || localOption.disabled) throw Error("device")
  let session
  try {
    session = await LanguageModel.create({...options,signal})
    const choice = (await session.prompt("질문에 맞는 주제 하나만 그대로 출력하세요. 선택지 " +
      topics.join(", ") + ". 무료 교육 순서는 진로, 주거입니다. 직전 주제 " +
      (context?.topic || "없음") + ". 질문 " + question,{signal})).trim()
    if (!topics.includes(choice) || (expected && expected !== choice)) throw Error("tool")
    return choice
  } finally { session?.destroy() }
}
const errors = {
  context:"이전 근거와 맞지 않습니다. 기존 기록을 확인하고 필요하면 대화를 지워 주세요.",
  device:"기기 AI를 사용할 수 없습니다. 조회 방식을 직접 선택해 주세요.",
  price:"무료 호출 조건을 확인하지 못해 멈췄습니다.",
  auth:"모델 인증을 확인하지 못했습니다. 프리뷰 로그인 후 다시 시도하세요.",
  busy:"무료 모델 사용량 한도에 도달했습니다. 잠시 후 다시 시도하세요.",
  input:"개인정보, 긴 숫자와 링크를 빼고 질문을 짧게 적어 주세요.",
  tool:"허용된 조회 요청이 아닙니다. 주제를 하나만 선택해 주세요.",
  mcp:"도구에서 근거를 확인하지 못했습니다.",
  ungrounded:"AI가 자료를 조회하지 않았습니다. 강좌 이름을 넣어 다시 질문해 주세요.",
  unsafe:"답변을 안전하게 확인하지 못했습니다.",
  timeout:"응답이 지연되어 멈췄습니다."
}
function add(parent, tag, text, className = "") {
  const node = document.createElement(tag)
  node.className = className
  node.textContent = text
  parent.append(node)
  return node
}
function evidence({data, topic, tool}) {
  const box = add(el("messages"), "section", "", "card")
  add(box, "strong", "MCP 조회 · " + topic)
  if (data.request_status === "empty") add(box, "p", "합성 자료에서 검색 결과 0건")
  if (data.request_status === "data_expired") add(box, "p", "자료 만료 · 건수 미확인")
  for (const item of [...data.candidates, ...data.items]) {
    add(box, "p", item.title)
    const period = item.application_period
    add(box, "small", period.start_date + " ~ " + period.end_date)
    add(box, "small", item.application_status === "reported_closed" ? "자료에 접수 종료로 표시" : "접수 여부 확인 필요")
    if (item.fee_won === 0) add(box, "small", "수강료 0원 · 재료비 등 별도 확인")
    if (item.target_description === null) add(box, "small", "대상 설명 누락")
  }
  const detail = add(box, "details", "")
  add(detail, "summary", "근거 보기")
  for (const item of [...data.candidates, ...data.items]) add(detail, "small", item.policy_id)
  add(detail, "small", data.provider + " · 합성 자료 · 개별 공고 미확인")
  add(detail, "small", "목록 출처 " + data.source_url)
  add(detail, "small", "자료 기준 " + data.data_as_of)
  add(detail, "small", "조회 시각 " + data.retrieved_at)
  add(detail, "small", tool + " · " + data.connector_version + " · Community")
}
function showChat(on) {
  el("consent").hidden = on
  for (const id of ["chat","clear","compose"]) el(id).hidden = !on
}
function clear() {
  request?.abort()
  request = null
  turns = []
  context = null
  el("follow").hidden = true
  change("reference")
  el("messages").replaceChildren()
  input.value = el("status").textContent = ""
  el("suggest").hidden = false
  input.disabled = el("send").disabled = false
  showChat(false)
}
async function send() {
  const question = input.value.trim()
  if (!question || request || !el("confirm").hidden || el("compose").hidden) return
  if (/[@<>]|https?:\/\/|\d(?:[ .-]*\d){5}|[A-Za-z0-9_-]{22,}|전화번호|주민번호|비밀번호|계좌번호|제 이름|내 이름|연락처는/i.test(question)) {
    el("status").textContent = errors.input
    return
  }
  const controller = new AbortController()
  request = controller
  const timer = setTimeout(() => controller.abort(), 75000)
  el("follow").disabled = picker.disabled = input.disabled = el("send").disabled = true
  el("suggest").hidden = true
  el("status").textContent = "근거를 확인하고 있습니다…"
  const mine = add(el("messages"), "p", question, "mine")
  input.value = ""
  mine.scrollIntoView({block:"center"})
  try {
    const payload = {service:active, context}
    if (active === "nemotron") Object.assign(payload,{consent:true,turns:[...turns,question]})
    else payload.topic = await selectTopic(question,controller.signal)
    if (request !== controller || controller.signal.aborted) throw Error("timeout")
    const res = await fetch("/api/chat", {
      method:"POST", mode:"same-origin", redirect:"error", cache:"no-store",
      headers:{"Content-Type":"application/json", "X-Civic-Chat":"1"},
      body:JSON.stringify(payload),signal:controller.signal
    })
    const data = await res.json()
    if (request !== controller) return
    if (!res.ok || data.error) throw Error(data.error || "unknown")
    if (data.evidence) {
      if (!data.context || data.context.topic !== data.evidence.topic) throw Error("context")
      context = data.context
      refresh()
    }
    add(el("messages"), "small", labels[active])
    if (data.reply) {
      add(el("messages"), "p", data.reply, "reply")
      turns = [...turns, question, data.reply].slice(-4)
    }
    if (data.evidence) {
      evidence(data.evidence)
      el("follow").hidden = false
      el("follow").textContent = context.topic === "무료 교육" ? "두 번째 강좌는?" : "그 자료의 접수 상태는?"
    }
    el("status").textContent = data.reply || active !== "nemotron" ? "" : "AI 설명을 확인하지 못해 조회 근거만 표시합니다."
    if (!data.reply) turns = []
  } catch (error) {
    if (request !== controller) return
    mine.remove()
    input.value = question
    el("status").textContent = controller.signal.aborted ? errors.timeout :
      errors[error.message] || "응답을 받지 못했습니다. 로그인과 연결을 확인한 후 다시 시도하세요."
  } finally {
    clearTimeout(timer)
    if (request === controller) {
      request = null
      el("follow").disabled = picker.disabled = input.disabled = el("send").disabled = false
      el("status").scrollIntoView({block:"center"})
    }
  }
}
el("follow").onclick = () => {
  if (request || !el("confirm").hidden) return
  input.value = el("follow").textContent
  input.focus()
}
el("clear").onclick = clear
el("agree").onclick = () => { refresh(); showChat(true) }
el("send").onclick = send
for (const button of el("suggest").children) button.onclick = () => {
  if (!el("confirm").hidden) return
  input.value = button.textContent
  input.focus()
}
window.addEventListener("pagehide", clear)
