(() => {
  const el = id => document.getElementById(id)
  const panel = el("aiSearch"), input = el("aiQuery"), state = el("aiState")
  const search = el("askAI"), choices = el("aiChoices"), evidence = el("aiEvidence")
  const names = [...courseNames, "창업 교육", "첫 일자리 상담회", "만료된 자료"]
  let worker = null, timer
  function clearResults() {
    state.textContent = ""
    choices.replaceChildren()
    evidence.hidden = true
    evidence.querySelector("details").open = false
  }
  function stop() {
    clearTimeout(timer)
    worker?.terminate()
    worker = null
    el("aiIntro").hidden = false
    el("aiInput").hidden = true
    input.value = ""
    clearResults()
  }
  function fail() {
    stop()
    state.textContent = "AI를 실행하지 못했습니다. 연결과 기기 메모리를 확인하거나 닫고 모의 체험을 이용하세요."
    state.scrollIntoView({block:"nearest"})
  }
  function ready() {
    clearTimeout(timer)
    input.disabled = search.disabled = el("aiExample").disabled = false
    el("aiInput").hidden = false
  }
  function show(id) {
    const data = records[id], item = data.items[0]
    const fields = el("aiFields")
    const fact = item
      ? item.application_status === "reported_closed" ? "자료에 접수 종료로 표시됩니다."
        : item.target_description == null ? "대상 설명이 빠져 있습니다. 자격은 확인할 수 없습니다."
        : "접수 기간이 표시돼 있지만 지금 신청할 수 있는지는 확인이 필요합니다."
      : status[data.request_status]
    el("aiMatch").textContent = names[id] + " · 합성 자료"
    el("aiFact").textContent = fact
    fields.replaceChildren()
    function field(label, value) {
      const row = document.createElement("div")
      const dt = document.createElement("dt"), dd = document.createElement("dd")
      dt.textContent = label
      dd.textContent = value
      row.append(dt, dd)
      fields.append(row)
    }
    if (item) {
      field("기간", item.application_period.start_date + " ~ " + item.application_period.end_date)
      field("수강료", item.fee_won === 0 ? "0원 · 추가 비용 확인 필요" : "확인 필요")
      field("대상", item.target_description ?? "정보 누락")
      field("정책 ID", item.policy_id)
    } else {
      field("상태", data.request_status)
    }
    field("자료", "부산 청년지원 합성 예시 · " + scenes[id])
    field("기준일", data.data_as_of.slice(0,10))
    field("조회 기록", data.retrieved_at)
    field("도구", profile.id + " · " + profile.version)
    evidence.querySelector("details").open = false
    el("continueCase").onclick = () => {
      panel.close()
      pick(id)
      el("proof").open = true
      el("followInput").focus({preventScroll:true})
      el("question").scrollIntoView({block:"start"})
    }
    evidence.hidden = false
    el("aiMatch").focus({preventScroll:true})
    evidence.scrollIntoView({block:"nearest"})
  }
  function receive({data}) {
    if (data.state === "loading") state.textContent = "모델을 불러오고 있습니다. 닫으면 중단됩니다."
    else if (data.state === "starting") state.textContent = "기기에서 다섯 사례를 읽고 있습니다."
    else if (data.state === "ready") {
      ready()
      state.textContent = "MiniLM 준비 완료 · 이 기기에서만 검색합니다."
    } else if (data.state === "invalid") {
      ready()
      state.textContent = "숫자와 특수문자를 빼고 두 글자 이상 입력해 주세요."
    } else if (data.state === "result" && Array.isArray(data.matches)
        && data.matches.length <= 2 && data.matches.every(i => Number.isInteger(i) && i >= 0 && i < 5)) {
      ready()
      state.textContent = data.matches.length
        ? "AI가 찾은 후보입니다. 맞는 사례를 선택해 주세요."
        : "가까운 사례를 찾지 못했습니다. 진로, 주거, 창업, 일자리, 자료 만료 중 하나를 넣어 보세요."
      for (const id of data.matches) {
        const button = document.createElement("button")
        button.className = "btn"
        button.textContent = names[id] + " →"
        button.onclick = () => show(id)
        choices.append(button)
      }
    } else fail()
  }
  el("openSearch").onclick = () => panel.showModal()
  el("leaveAI").onclick = () => panel.close()
  panel.onclose = stop
  window.addEventListener("pagehide", () => { if (panel.open) panel.close(); stop() })
  el("loadAI").onclick = () => {
    if (worker) return
    el("aiIntro").hidden = true
    state.textContent = "실행 환경을 준비합니다. 닫으면 중단됩니다."
    try {
      const instance = new Worker("./ai/inference.mjs", {type:"module"})
      worker = instance
      instance.onmessage = event => { if (worker === instance) receive(event) }
      instance.onerror = () => { if (worker === instance) fail() }
      timer = setTimeout(fail, 180000)
    } catch { fail() }
  }
  input.oninput = clearResults
  input.onkeydown = event => {
    if (event.key === "Enter" && !event.isComposing) search.click()
  }
  el("aiExample").onclick = () => { clearResults(); input.value = input.placeholder; input.focus() }
  search.onclick = () => {
    if (!worker || search.disabled) return
    clearResults()
    input.disabled = search.disabled = el("aiExample").disabled = true
    state.textContent = "질문의 뜻을 비교하고 있습니다."
    timer = setTimeout(fail, 20000)
    worker.postMessage(input.value.trim())
  }
})()
