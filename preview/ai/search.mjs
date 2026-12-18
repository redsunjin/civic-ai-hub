// Each document is a search cue for one fixed, synthetic MCP record.
// Nothing in the user input chooses a URL, a tool, or an application status.
export const cues = [
  ["무료 교육", "진로 탐색 워크숍 신청 기간", "어떤 직업이 잘 맞을지 알아보는 수업", "나한테 어울리는 직업을 찾고 싶어요"],
  ["무료 교육", "주거 기초 교실 접수와 비용", "집을 구하는 방법을 배우고 싶어요", "주거 교육 강좌를 신청하려면 어떻게 하나요"],
  ["창업 교육 검색", "내 사업을 시작하는 법을 배우고 싶어요"],
  ["첫 일자리 상담회 지원 대상", "취업 상담을 받을 수 있는 사람", "취업 상담은 누구나 가능한가요", "일자리를 알아보고 싶어요"],
  ["자료 만료로 확인할 수 없는 정보", "오래된 자료로 지금 신청할 수 있는지 알 수 있나요?", "유효 기간이 지난 자료의 건수"]
]

export function pool(data, length) {
  if (!length || data.length !== 384 * length) throw Error("shape")
  const vector = new Float64Array(384)
  for (let i = 0; i < data.length; i++) vector[i % 384] += data[i]
  const norm = Math.hypot(...vector)
  if (!Number.isFinite(norm) || norm === 0) throw Error("embedding")
  return vector.map(value => value / norm)
}

const topics = [/진로|적성/, /주거|주택|전세|월세/, /창업|사업|장사/, /취업|일자리/, /만료|오래된/]
export function nearest(vectors, query, text) {
  if (/^(지금)?(신청|접수|제출|결제)(해줘|해주세요|하기)?$/.test(text.replace(/[ ?!.]/g, ""))) return []
  // Return suggestions only. The user must select the record before opening it.
  const scores = vectors.map((group, id) => ({
    id, score: Math.max(...group.map(v => v.reduce((s, x, i) => s + x * query[i], 0)))
  })).sort((a, b) => b.score - a.score)
  const explicit = scores.filter(x => topics[x.id].test(text) && x.score >= 0.38)
  if (explicit.length) return explicit.slice(0, 2).map(x => x.id)
  return scores.filter(x => x.score >= 0.55 && x.score >= scores[0].score - 0.045)
    .slice(0, 2).map(x => x.id)
}

export function valid(text) {
  return typeof text === "string" && text.trim().length >= 2 && text.length <= 80
    && /[가-힣a-zA-Z]/u.test(text) && /^[가-힣ㄱ-ㅎㅏ-ㅣa-zA-Z ?!.,]+$/u.test(text)
}
