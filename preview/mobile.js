(() => {
  const el = id => document.getElementById(id)
  el("wikiShortcut").onclick = () => {
    el("findTool").click()
    el("openWiki").click()
    el("history").open = true
    el("history").querySelector("summary").focus({preventScroll:true})
    if (matchMedia("(max-width:740px)").matches) el("article").querySelector("summary").scrollIntoView()
  }
  el("correct").onclick = () => {
    el("commentOnTool").click()
    el("invite").dataset.topic = "도구 전체 또는 이전 결정 · 시민 위키"
    el("invite").textContent = "시민 위키 · 검토 문서"
    el("kind").value = "suggest"
    el("reason").focus()
  }

  const connection = el("connection")
  const cacheState = el("cacheState")
  const saved = connection.dataset.saved === "yes"
  function updateStatus() {
    connection.hidden = !saved && navigator.onLine
    connection.textContent = saved
      ? "저장된 체험판입니다. 연결 후 새로고침해 최신 글을 확인하세요."
      : "오프라인 · GitHub에서 글을 공개하려면 연결이 필요합니다."
    if (navigator.onLine && !saved) connection.textContent = ""
    el("reviewLink").hidden = !navigator.onLine
    el("guide").hidden = !navigator.onLine
    el("offlineGuide").hidden = navigator.onLine
  }
  const offline = document.createElement("p")
  offline.id = "offlineGuide"
  offline.textContent = "오프라인입니다. 의견을 복사해 두세요. 닫으면 초안이 삭제됩니다."
  el("guide").after(offline)
  window.addEventListener("online", updateStatus)
  window.addEventListener("offline", updateStatus)
  updateStatus()

  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("./worker.js", {updateViaCache:"none"})
      .then(() => navigator.serviceWorker.ready)
      .then(() => {cacheState.textContent = "합성 체험과 위키를 오프라인에서도 열 수 있습니다."})
      .catch(() => {cacheState.textContent = "이 환경에서는 오프라인 저장을 확인하지 못했습니다."})
  }
})()
