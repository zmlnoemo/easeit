// OCR a PNG with the vendored tesseract.js WASM build (chi_sim + eng).
// Usage: node tools/ocr_ref.mjs <image.png> [outfile.txt]
globalThis.self = globalThis

const VENDOR = '/Users/zml/aiwork/easeit/prototype/tools/vendor/tesseract.min.js'
const mod = await import(VENDOR)
const T = mod.default ?? mod
const createWorker = T.createWorker ?? mod.createWorker

const [, , imgPath, outPath] = process.argv
if (!imgPath) {
  console.error('usage: node tools/ocr_ref.mjs <image.png> [out.txt]')
  process.exit(1)
}

const worker = await createWorker('chi_sim+eng', 1, {
  langPath: '/Users/zml/aiwork/easeit/prototype/tools/tessdata',
  corePath: '/Users/zml/aiwork/easeit/prototype/tools/vendor',
  workerPath: '/Users/zml/aiwork/easeit/prototype/tools/vendor/worker.min.js',
  gzip: true,
  cacheMethod: 'none',
  logger: () => {},
})

const { data } = await worker.recognize(imgPath)
await worker.terminate()
const text = data.text
if (outPath) {
  const { writeFileSync } = await import('node:fs')
  writeFileSync(outPath, text)
}
console.log(text)
