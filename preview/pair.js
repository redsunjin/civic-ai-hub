// Model-independent rehearsal over immutable subsets of the bundled MCP results.
function preparePair(record, scenario = "normal") {
  const item = record?.items?.[0]
  if (record?.is_synthetic !== true || record.request_status !== "partial" ||
      !item || record.items.length !== 1 || !/^SYNTH-BUSAN-YOUTH-00[12]$/.test(item.policy_id) ||
      record.source_url !== "https://www.data.go.kr/data/15163604/openapi.do" ||
      record.connector_version !== "0.2.0.dev0" || !record.data_as_of || !record.retrieved_at ||
      !item.application_period?.start_date || !item.application_period.end_date ||
      item.official_original_url !== null ||
      item.application_period.deadline_time !== null ||
      !["unknown", "reported_closed"].includes(item.application_status) ||
      !["normal", "unknownCost", "failed", "mismatch"].includes(scenario)) {
    throw new Error("unsupported")
  }
  const period = item.application_period
  const evidence = Object.freeze({
    id: item.policy_id, source: record.source_url, asOf: record.data_as_of,
    retrieved: record.retrieved_at, version: record.connector_version,
    original: item.official_original_url, deadline: period.deadline_time,
  })
  const plan = Object.freeze([
    Object.freeze({role:"period", cost:0, input:Object.freeze({
      id:evidence.id, start:period.start_date, end:period.end_date, status:item.application_status,
    })}),
    Object.freeze({role:"gaps", cost:scenario === "unknownCost" ? null : 0, input:Object.freeze({
      id:evidence.id, original:evidence.original, deadline:evidence.deadline,
    })}),
  ])
  const mocks = {
    period: ({id, start, end, status}) => ({id, start, end, status}),
    gaps: ({id, original, deadline}) => {
      if (scenario === "failed") throw new Error("unavailable")
      return {id:scenario === "mismatch" ? "other" : id,
              missingOriginal:original === null, missingTime:deadline === null}
    },
  }
  let used = false
  async function run(consent, adapters = mocks, timeoutMs = 3000) {
    if (used) throw new Error("closed")
    used = true
    const results = await Promise.all(plan.map(async ({role, cost, input}) => {
      if (cost !== 0) return {role, state:"blocked"}
      if (consent?.[role] !== true) return {role, state:"skipped"}
      let timer
      try {
        const timeout = new Promise((_, reject) => {
          timer = setTimeout(() => reject(new Error("timeout")), timeoutMs)
        })
        const reply = await Promise.race([adapters[role](input), timeout])
        const expected = role === "period" ? input :
          {id:evidence.id, missingOriginal:true, missingTime:true}
        if (!reply || Object.keys(reply).length !== Object.keys(expected).length ||
            !Object.keys(expected).every(k => reply[k] === expected[k])) {
          return {role, state:"mismatch"}
        }
        // Only host-derived fields pass through, never provider text.
        return {role, state:"ok", output:expected}
      } catch {
        return {role, state:"failed"}
      } finally {
        clearTimeout(timer)
      }
    }))
    return {evidence, results}
  }
  return {plan, evidence, run}
}

if (typeof module !== "undefined") module.exports = {preparePair}
