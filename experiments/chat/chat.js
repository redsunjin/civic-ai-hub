const el = id => document.getElementById(id)
const input = el("question")
let turns = [], request = null
const errors = {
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
  add(detail, "small", "부산 청년지원 합성 자료 · 개별 공고 미확인")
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
  el("messages").replaceChildren()
  input.value = el("status").textContent = ""
  el("suggest").hidden = false
  input.disabled = el("send").disabled = false
  showChat(false)
}
async function send() {
  const question = input.value.trim()
  if (!question || request || el("compose").hidden) return
  if (/[@<>]|https?:\/\/|\d(?:[ .-]*\d){5}|[A-Za-z0-9_-]{22,}|전화번호|주민번호|비밀번호|계좌번호|제 이름|내 이름|연락처는/i.test(question)) {
    el("status").textContent = errors.input
    return
  }
  const controller = new AbortController()
  request = controller
  const timer = setTimeout(() => controller.abort(), 75000)
  input.disabled = el("send").disabled = true
  el("suggest").hidden = true
  el("status").textContent = "AI가 질문을 확인하고 있습니다…"
  const mine = add(el("messages"), "p", question, "mine")
  input.value = ""
  mine.scrollIntoView({block:"center"})
  try {
    const res = await fetch("/api/chat", {
      method:"POST", mode:"same-origin", redirect:"error", cache:"no-store",
      headers:{"Content-Type":"application/json", "X-Civic-Chat":"1"},
      body:JSON.stringify({consent:true,turns:[...turns,question]}),signal:controller.signal
    })
    const data = await res.json()
    if (request !== controller) return
    if (!res.ok || data.error) throw Error(data.error || "unknown")
    if (data.reply) {
      add(el("messages"), "small", "Nemotron · AI 설명")
      add(el("messages"), "p", data.reply, "reply")
      turns = [...turns, question, data.reply].slice(-4)
    }
    if (data.evidence) evidence(data.evidence)
    el("status").textContent = data.reply ? "" : "AI 설명을 확인하지 못해 조회 근거만 표시합니다."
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
      input.disabled = el("send").disabled = false
      el("status").scrollIntoView({block:"center"})
    }
  }
}
el("clear").onclick = clear
el("agree").onclick = () => showChat(true)
el("send").onclick = send
for (const button of el("suggest").children) button.onclick = () => {
  input.value = button.textContent
  input.focus()
}
window.addEventListener("pagehide", clear)
