// Check the exact shipped worker and real model offline before publishing.
import assert from "node:assert/strict"
import {readFile} from "node:fs/promises"
import {resolve} from "node:path"
import {pathToFileURL} from "node:url"

const url = pathToFileURL(resolve(process.argv[2], "ai/inference.mjs"))
globalThis.self = globalThis
const assets = new Set(["model_int8.onnx","tokenizer_config.json","tokenizer.json"])
globalThis.fetch = async file => {
  assert.equal(file.protocol,"file:")
  assert(assets.delete(file.pathname.split("/").at(-1)))
  return new Response(await readFile(file))
}
let result
const loaded = new Promise((done, fail) => {
  globalThis.postMessage = data => {
    result = data
    if (data.state === "ready") done()
    if (data.state === "failed") fail(Error("Model load failed"))
  }
})
await import(url)
await loaded
assert.equal(assets.size,0)
for (const [query, matches] of [
  ["나한테 맞는 직업을 찾고 싶어요", [0]],
  ["집 구하는 법도 배울 수 있나요?", [1]],
  ["집 구하는 법도 배울 수 있나요", [1]],
  ["내 가게를 열고 싶어요", [2]],
  ["취업 상담 누가 받아요", [3]],
  ["오래된 공고도 믿어도 되나요", [4]],
  ["무료 교육", [0,1]],
  ["오늘 날씨 알려줘", []],
  ["신청해줘", []],
]) {
  await self.onmessage({data:query})
  assert.deepEqual(result,{state:"result",matches},query)
}
for (const invalid of ["", "!!", "123", "test@example.com", "가".repeat(81)]) {
  await self.onmessage({data:invalid})
  assert.equal(result.state,"invalid")
}
console.log("Mobile AI · 9 ranking cases and 5 input checks passed")
