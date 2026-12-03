#!/usr/bin/env node
/**
 * Contract checks for the ease-code server.
 *
 * Exercises the pure helpers that the Gemini→SiliconFlow port introduced
 * (`parseJsonLoose`, the emotion/label/starter normalisers, error mapping)
 * against the shapes a real model produces, so a regression in the tolerant
 * JSON path is caught without burning upstream API calls.
 *
 * The helpers are imported straight out of server.ts (single source of truth).
 * Importing server.ts must not bind a port — server.ts guards its auto-start.
 *
 * Run:  npx tsx tools/contract_check.ts
 */
import {
  parseJsonLoose,
  normalizeEmotion,
  normalizeEmotionLabel,
  normalizeStarters,
  normalizeGuidance,
  normalizeFeedback,
  isTransientError,
  isModelUnavailableError,
  formatReadableError,
  clampScore,
} from '../server.ts';

let failures = 0;
function check(name: string, cond: boolean, detail = ''): void {
  if (cond) {
    console.log(`  ok   ${name}`);
  } else {
    failures += 1;
    console.log(`  FAIL ${name}${detail ? ` — ${detail}` : ''}`);
  }
}

console.log('parseJsonLoose');
check('plain JSON', parseJsonLoose('{"a":1}').a === 1);
check('```json fenced', parseJsonLoose('```json\n{"a":2}\n```').a === 2);
check('``` bare fence', parseJsonLoose('```\n{"a":3}\n```').a === 3);
check('prose wrapper', parseJsonLoose('好的，结果如下：{"a":4} 以上。').a === 4);
check('trailing comma repaired', parseJsonLoose('{"a":5,}').a === 5);
check('nested object', parseJsonLoose('{"d":{"x":[1,2,3]}}').d.x.length === 3);
let threw = false;
try {
  parseJsonLoose('this is not json at all');
} catch {
  threw = true;
}
check('non-JSON throws', threw);

console.log('normalizeEmotion');
check('exact key', normalizeEmotion('proud') === 'proud');
check('chinese alias', normalizeEmotion('得意') === 'proud');
check('unknown -> neutral', normalizeEmotion('wat') === 'neutral');
check('empty -> neutral', normalizeEmotion('') === 'neutral');
check('mixed phrase', normalizeEmotion('略带焦虑和谨慎') === 'impatient');

console.log('normalizeEmotionLabel');
check('english key -> chinese', normalizeEmotionLabel('neutral', 'neutral') === '平静中性');
check('english key maps to own label', normalizeEmotionLabel('proud', 'proud') === '欣喜炫耀');
check('compound label rejected', normalizeEmotionLabel('热情/催促', 'happy') === '开心愉悦');
check(
  'sentence rejected',
  normalizeEmotionLabel('他语气上扬，带着教练特有的爽朗。', 'happy') === '开心愉悦'
);
check('short chinese kept', normalizeEmotionLabel('欣喜', 'proud') === '欣喜');
check('empty -> label', normalizeEmotionLabel('', 'warm') === '温和亲切');

console.log('normalizeStarters');
check(
  'real sentences kept',
  normalizeStarters(['好的铁森，我正想找你聊这个。', '嗯，我记得。'], ['fb']).length === 2
);
check(
  'all labels -> fallback',
  normalizeStarters(['询问具体的分次方案。', '先感谢他的理解。'], ['fb1', 'fb2']).length === 2
);
check(
  'all labels -> generic fallback used',
  normalizeStarters(['询问具体的分次方案。', '先感谢他的理解。'], ['fb1', 'fb2'])[0] === 'fb1'
);
check(
  'mixed -> label dropped, sentence kept',
  normalizeStarters(
    ['询问具体的分次方案。', '嗯，我记得，关于价格我想再了解一下。'],
    ['fb1', 'fb2']
  )[0] === '嗯，我记得，关于价格我想再了解一下。'
);
check('empty -> fallback', normalizeStarters([], ['fb'])[0] === 'fb');
check('non-array -> fallback', normalizeStarters('x', ['fb'])[0] === 'fb');
check(
  'instruction-style starter: quoted payload extracted',
  normalizeStarters(
    ["如果他提到了具体不同，你可以接着问'具体是哪些地方不一样？'，把话题深入下去。"],
    ['fb1', 'fb2']
  )[0] === '具体是哪些地方不一样？'
);
check(
  'instruction-style starter: colon form extracted',
  normalizeStarters(["他提到新工作氛围不错，你可以问：'那新同事好相处吗？'"], ['fb1', 'fb2'])[0] ===
    '那新同事好相处吗？'
);
check(
  'single surviving starter is padded to 2 (UI needs >=2)',
  normalizeStarters(
    ["如果他提到了具体不同，你可以接着问'具体是哪些地方不一样？'，把话题深入下去。"],
    ['fb1', 'fb2']
  ).length === 2
);
check(
  'no usable starters -> generic fallback',
  normalizeStarters(['回应他的分享并追问一个具体细节', '先认可他的近况，再问一个新公司的问题'], ['fb1', 'fb2'])[0] ===
    'fb1'
);

console.log('normalizeGuidance / normalizeFeedback');
check(
  'guidance keeps one line',
  normalizeGuidance('先肯定她，再问一个细节。然后补充自己的看法。', 'fb').length <= 41
);
check(
  'guidance drops parenthetical',
  !normalizeGuidance('先肯定（如：赞美她）再问细节', 'fb').includes('赞美她')
);
check(
  'feedback keeps first sentence',
  normalizeFeedback('很好的一句话。你还可以补充细节。', 'fb') === '很好的一句话。'
);

console.log('isTransientError');
for (const m of [
  '503 Service Unavailable',
  '429 Too Many Requests',
  '502 Bad Gateway',
  '504 Gateway Timeout',
  'ECONNRESET',
  'ETIMEDOUT',
  'fetch failed',
]) {
  check(`transient: ${m}`, isTransientError(new Error(m)));
}
check('non-transient: 400', !isTransientError(new Error('400 Bad Request: invalid key')));

console.log('isModelUnavailableError');
check(
  'siliconflow 20012 model does not exist',
  isModelUnavailableError(
    new Error(
      'upstream 400: {"code":20012,"message":"Model does not exist. Please check it carefully."}'
    )
  )
);
check('model_not_found', isModelUnavailableError(new Error('model_not_found')));
check('not a model error: invalid key', !isModelUnavailableError(new Error('invalid_api_key')));

console.log('formatReadableError');
check('503 -> 503', formatReadableError(new Error('upstream 503'), '模拟初始化失败').status === 503);
check(
  'key error mentions EASEIT_API_KEY',
  formatReadableError(new Error('EASEIT_API_KEY is not configured'), 'x').message.includes(
    'EASEIT_API_KEY'
  )
);
check('429 -> 429', formatReadableError(new Error('upstream 429'), 'x').status === 429);
check('generic -> 500', formatReadableError(new Error('boom'), 'x').status === 500);

console.log('clampScore');
check('clamps high', clampScore(15) === 10);
check('clamps low', clampScore(-3) === 0);
check('one decimal', clampScore(7.83) === 7.8);
check('non-numeric -> 0', clampScore('x') === 0);

console.log('');
if (failures) {
  console.log(`FAILED: ${failures} check(s)`);
  process.exit(1);
}
console.log('ALL CONTRACT CHECKS PASSED');
