// Optional terminal-only adapter. No dynamic endpoints, downloads or fallback.
const {execFile} = require("node:child_process")
const {createInterface} = require("node:readline/promises")
const path = require("node:path")
const {preparePair} = require("../preview/pair.js")
const root = path.resolve(__dirname, "..")
const model = "gemma3:1b"

function localJSON(command, args, input) {
  return new Promise((resolve, reject) => {
    const proc = execFile(command, args, {
      cwd: root, timeout: 45000, maxBuffer: 32768,
      env: {PATH:"/usr/bin:/bin", HOME:process.env.HOME},
    }, (error, stdout) => {
      if (error) return reject(error)
      try { resolve(JSON.parse(stdout)) } catch { reject(new Error("invalid")) }
    })
    proc.stdin.on("error", reject)
    proc.stdin.end(input ? JSON.stringify(input)+"\n" : "")
  })
}

function period(input) {
  return localJSON("/usr/bin/swift", ["experiments/pair.swift"], input)
}

async function gaps(input) {
  const options = {redirect:"error", signal:AbortSignal.timeout(40000)}
  const base = "http://127.0.0.1:11434/api/"
  const list = await fetch(base+"tags", options)
  if (!list.ok || !(await list.json()).models.some(m => m.name === model))
    throw new Error("not installed")
  const response = await fetch(base+"generate", {
    ...options, method:"POST", headers:{"Content-Type":"application/json"},
    body:JSON.stringify({
      model, stream:false, format:"json", options:{temperature:0,num_predict:128},
      prompt:'Copy id. Return only JSON with id, missingOriginal (original is null), and missingTime (deadline is null). Use booleans. '+JSON.stringify(input),
    }),
  })
  if (!response.ok) throw new Error("failed")
  const data = await response.json()
  if (!data.done || data.model !== model) throw new Error("invalid")
  return JSON.parse(data.response)
}

async function main() {
  const id = process.argv[2]
  if (!process.stdin.isTTY || !["001","002"].includes(id) || process.argv.length !== 3)
    throw new Error("usage")
  const target = "SYNTH-BUSAN-YOUTH-"+id
  const read = async () => {
    const data = await localJSON(path.join(root,".venv/bin/python"),
      ["-B","-m","civic.run",target,"--format","json"])
    if (data.items[0]?.policy_id !== target) throw new Error("changed")
    return preparePair(data)
  }
  const session = await read()
  const terminal = createInterface({input:process.stdin,output:process.stdout})
  const consent = {}
  try {
    for (const task of session.plan) {
      const label = task.role === "period" ? "Mac 내장 AI · 기간 정리" : "로컬 Ollama "+model+" · 누락 확인"
      console.log(label, "· 0원 · 합성 자료", JSON.stringify(task.input))
      consent[task.role] = await terminal.question("한 번 허용하려면 확인 > ") === "확인"
    }
  } finally { terminal.close() }
  if (!consent.period && !consent.gaps) return
  const fresh = await read()
  if (JSON.stringify(session.plan)!==JSON.stringify(fresh.plan) ||
      session.evidence.asOf!==fresh.evidence.asOf || session.evidence.version!==fresh.evidence.version)
    throw new Error("changed")
  const report = await fresh.run(consent, {period, gaps}, 50000)
  console.log(JSON.stringify(report,null,2))
  if (report.results.some(r=>!["ok","skipped"].includes(r.state))) process.exitCode = 1
}
if (require.main === module) main().catch(()=>{
  console.error("실행 중단 · 터미널에서 001 또는 002를 지정하고 로컬 도구와 승인 범위를 확인하세요.")
  process.exitCode = 1
})
module.exports = {gaps}
