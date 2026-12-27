;(() => {
  const panel = $("pair"), mode = $("pairMode"), result = $("pairResult")
  const a = $("allowPeriod"), b = $("allowGaps"), run = $("runPair")
  let session, savedKey
  const saved = new Map()
  function forget() {
    saved.clear()
    savedKey = null
  }

  function update() {
    run.disabled = !session || !(a.checked || (b.checked && !b.disabled))
  }
  function reset() {
    session = null
    a.checked = b.checked = false
    result.replaceChildren()
    update()
    if (!panel.open || panel.hidden) return
    try {
      session = preparePair(records[selected], mode.value)
    } catch {
      result.textContent = "강좌 근거를 확인할 수 없습니다. 다른 강좌를 선택하세요."
      return
    }
    const key = JSON.stringify(session.evidence)
    if (savedKey !== key) forget()
    savedKey = key
    for (const [role, text] of saved) line(role+" · 이전 성공 · "+text)
    const [period, gaps] = session.plan
    $("pairTitle").textContent = courseNames[selected]+" · "+session.evidence.id
    $("periodFields").textContent = "강좌 ID, "+period.input.start+" ~ "+period.input.end+", 접수 상태"
    b.disabled = gaps.cost !== 0
    $("gapCost").textContent = b.disabled ? "비용 미확인 · 차단" : "0원"
  }
  function change() {
    forget()
    panel.open = false
    panel.hidden = selected > 1 || $("scene").selectedIndex < 0
    mode.value = "normal"
    reset()
  }
  function line(text) {
    const p = document.createElement("p")
    p.textContent = text
    result.append(p)
  }
  a.onchange = b.onchange = update
  mode.onchange = reset
  panel.ontoggle = () => {
    if (!panel.open) forget()
    reset()
  }
  document.addEventListener("casepicked", change)
  document.addEventListener("paircontext", change)
  change()

  run.onclick = async () => {
    if (run.disabled || !session || !panel.open || panel.hidden) return
    const current = session
    const consent = {period:a.checked, gaps:b.checked}
    a.checked = b.checked = false
    run.disabled = true
    const {results, evidence} = await current.run(consent)
    if (session !== current || !panel.open) return
    reset()
    result.replaceChildren()
    const reasons = {blocked:"비용 미확인으로 차단", skipped:"미동의로 생략",
      failed:"응답 실패", mismatch:"근거 불일치로 제외"}
    for (const {role, state, output} of results) {
      const label = role === "period" ? "A" : "B"
      if (state === "ok") {
        const text = role === "period"
          ? output.start+" ~ "+output.end+" · "+
            (output.status === "reported_closed" ? "자료상 접수 종료" : "접수 여부 확인 필요")
          : "개별 공고 원문과 마감 시각 누락"
        saved.set(label, text)
        line(label+" · "+text)
      } else {
        if (state !== "skipped" || !saved.has(label)) line(label+" · "+reasons[state])
        if (saved.has(label)) line(label+" · 이전 성공 · "+saved.get(label))
      }
    }
    line("공통 근거 · "+evidence.id+" · 기준 "+evidence.asOf.slice(0,10))
    line("부산 합성 자료 · 개별 공고 없음 · 실제 신청 가능 여부 확인 필요")
    if (results.some(r => ["failed","mismatch"].includes(r.state)))
      line("상황을 바꾼 뒤 다시 맡길 역할만 선택하세요.")
    result.scrollIntoView({block:"nearest"})
  }
})()
