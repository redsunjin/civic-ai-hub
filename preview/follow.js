// A bounded rehearsal over saved evidence. Never send or echo arbitrary input.
(() => {
  const input = $("followInput"), thread = $("thread"), error = $("followError")
  const chat = $("follow").closest(".chat")
  let hasList = false, focusId = null

  function reset() {
    hasList = false
    focusId = null
    thread.replaceChildren()
    thread.dataset.comparison = "no"
    input.value = error.textContent = ""
    chat.classList.remove("cleared")
  }
  document.addEventListener("casepicked", () => {
    reset()
    if (selected < 2) {
      hasList = true
      focusId = selected
    }
  })

  function message(question, reply) {
    const q = document.createElement("p"), a = document.createElement("p")
    q.textContent = question
    a.textContent = reply
    thread.append(q, a)
    error.textContent = input.value = ""
    a.scrollIntoView({block:"nearest"})
  }

  function summary(i) {
    const item = records[i].items[0]
    const fee = item.fee_won === 0 ? "수강료 0원" : "수강료 확인 필요"
    const state = item.application_status === "reported_closed" ? "자료상 접수 종료" : "접수 여부 확인 필요"
    return courseNames[i] + " · " + fee + " · " + state
  }
  function list() {
    pick(0)
    focusId = null
    thread.dataset.comparison = "yes"
    message("무료 강좌 두 개 비교", [0,1].map(i => (i+1)+". "+summary(i)).join("\n")
      + "\n개별 공고 없음 · 재료비 확인 필요")
  }
  function select(i, again = false) {
    if (!hasList || i === null) {
      error.textContent = hasList ? "먼저 첫 번째나 두 번째 강좌를 골라 주세요." : "‘무료 강좌 두 개 비교’로 목록을 먼저 열어 주세요."
      return
    }
    selected = focusId = i
    comparing = simulate = false
    $("source").open = false
    draw()
    document.dispatchEvent(new Event("paircontext"))
    $("proof").open = true
    const listLines = thread.dataset.comparison === "yes" ? 2 : 0
    thread.replaceChildren(...Array.from(thread.children).slice(0,listLines))
    message(again ? "그 강좌는 신청할 수 있어?" : (i ? "두" : "첫")+" 번째 강좌는?",
      summary(i)+"\n개별 공고가 없어 실제 신청 가능 여부는 확인할 수 없습니다.")
  }
  function ask() {
    const q = input.value.replace(/[ \t]/g,"").replace(/[?.!]+$/,"")
    if (/^무료(?:교육|강좌)(?:두개|2개)?(?:를)?(?:비교|찾아)(?:해)?(?:줘|주세요)?$/.test(q)) list()
    else if (/^(?:두번째|2번)강좌는?$/.test(q)) select(1)
    else if (/^(?:첫번째|1번)강좌는?$/.test(q)) select(0)
    else if (/^그강좌는?(?:지금)?신청할수있어$/.test(q)) select(focusId, true)
    else error.textContent = "예시 질문을 선택하거나 ‘그 강좌는 신청할 수 있어?’로 다시 시도하세요."
  }
  hasList = true
  focusId = selected
  $("bothCourses").onclick = list
  $("secondCourse").onclick = () => select(1)
  $("followSend").onclick = ask
  input.onkeydown = e => { if (e.key === "Enter" && !e.isComposing) ask() }
  input.oninput = () => { error.textContent = "" }
  $("clearChat").onclick = () => {
    model = 0
    pick(0)
    reset()
    $("scene").selectedIndex = -1
    document.dispatchEvent(new Event("paircontext"))
    for (const btn of document.querySelectorAll("#courses button, #topics button"))
      btn.setAttribute("aria-pressed","false")
    chat.classList.add("cleared")
    error.textContent = "대화를 지웠습니다. 새 사례나 비교 질문을 선택하세요."
  }
  $("inspectTool").onclick = () => {
    $("filter").value = profile.id
    $("findTool").click()
    const card = $("toolResults").querySelector(".toolCard:not([hidden])")
    if (card) card.querySelector("details").open = true
    $("directoryTitle").focus({preventScroll:true})
    directory.addEventListener("close", () => $("inspectTool").focus({preventScroll:true}), {once:true})
  }
})()
