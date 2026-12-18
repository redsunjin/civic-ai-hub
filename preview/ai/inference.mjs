import * as ort from "./ort.wasm.min.mjs"
import {Tokenizer} from "./tokenizers.min.mjs"
import {cues, nearest, pool, valid} from "./search.mjs"

ort.env.wasm.numThreads = 1
ort.env.wasm.wasmPaths = new URL("./", import.meta.url).href
ort.env.logLevel = "error"

async function read(file) {
  const res = await fetch(new URL(file, import.meta.url), {
    mode:"same-origin", credentials:"omit", redirect:"error", cache:"force-cache"
  })
  if (!res.ok) throw Error("asset")
  return res
}

async function initialize() {
  postMessage({state:"loading"})
  const tokenizer = new Tokenizer(await (await read("tokenizer.json")).json(),
    await (await read("tokenizer_config.json")).json())
  const bytes = await (await read("model_int8.onnx")).arrayBuffer()
  postMessage({state:"starting"})
  const session = await ort.InferenceSession.create(new Uint8Array(bytes), {
    executionProviders:["wasm"], enableCpuMemArena:false
  })
  const tensor = values => new ort.Tensor("int64", BigInt64Array.from(values, BigInt), [1,values.length])
  async function embed(text) {
    const {ids, attention_mask} = tokenizer.encode(text.trim().replace(/[?!.]+$/, "") + "?")
    if (ids.length > 128) throw Error("length")
    const output = await session.run({
      input_ids:tensor(ids), attention_mask:tensor(attention_mask), token_type_ids:tensor(ids.map(() => 0))
    })
    return pool(output.last_hidden_state.data, ids.length)
  }
  const vectors = []
  for (const group of cues) {
    const documents = []
    for (const cue of group) documents.push(await embed(cue))
    vectors.push(documents)
  }
  self.onmessage = async ({data}) => {
    if (!valid(data)) return postMessage({state:"invalid"})
    try {
      const matches = nearest(vectors, await embed(data), data)
      postMessage({state:"result", matches})
    } catch {
      postMessage({state:"failed"})
    }
  }
  postMessage({state:"ready"})
}
initialize().catch(() => postMessage({state:"failed"}))
