import 'dotenv/config';
import express from 'express';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';
import {
  checkpoint,
  countAll,
  deleteRecord,
  listRecords,
  putRecord,
  setStarred,
} from './records_store';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);

const app = express();
const PORT = Number(process.env.PORT || 3000);

app.use(express.json({ limit: '2mb' }));

// ---------------------------------------------------------------------------
// Provider config — SiliconFlow (OpenAI-compatible), replaces the old Google
// Gemini (@google/genai) integration.
// ---------------------------------------------------------------------------
const API_BASE = (process.env.EASEIT_API_BASE || 'https://api.siliconflow.cn/v1').replace(
  /\/+$/,
  ''
);
const API_KEY = process.env.EASEIT_API_KEY || '';

// Model roles. Same provider + same proven models the existing FastAPI
// backend (easeit-app/server/app/main.py) uses, so the two apps behave alike.
const MODEL_PRIMARY =
  process.env.EASEIT_MODEL_PRIMARY ||
  process.env.EASEIT_MODEL_ROLEPLAY ||
  'deepseek-ai/DeepSeek-V3.2';
const MODEL_FALLBACK =
  process.env.EASEIT_MODEL_FALLBACK || 'Qwen/Qwen3.8-27B';

// Per-endpoint timeouts. Env vars are expressed in SECONDS (same convention as
// the existing FastAPI backend); internally we work in milliseconds.
const TIMEOUT_SIMULATE = Number(process.env.EASEIT_TIMEOUT_SIMULATE || 45) * 1000;
const TIMEOUT_ASSIST = Number(process.env.EASEIT_TIMEOUT_ASSIST || 20) * 1000;
const TIMEOUT_EVALUATE = Number(process.env.EASEIT_TIMEOUT_EVALUATE || 150) * 1000;

function requireApiKey(): string {
  if (!API_KEY) {
    throw new Error('EASEIT_API_KEY is not configured in environment secrets.');
  }
  return API_KEY;
}

function sleep(ms: number) {
  return new Promise((resolve) => setTimeout(resolve, ms));
}

// ---------------------------------------------------------------------------
// JSON schema plumbing.
//
// The old server used Google `Schema` / `Type` enums from @google/genai.
// SiliconFlow exposes an OpenAI-compatible `response_format`, so we now speak
// plain JSON Schema (OpenAI flavour) instead. `json_schema` mode is the
// primary mechanism; if the provider rejects it we degrade to
// `json_object` + a schema description embedded in the prompt, and finally to
// a tolerant parser that strips ```json fences.
// ---------------------------------------------------------------------------
type JsonSchema = Record<string, unknown>;

interface ResponseSchema {
  name: string;
  schema: JsonSchema;
}

class UpstreamError extends Error {
  status: number;
  retryable: boolean;
  constructor(message: string, status: number, retryable: boolean) {
    super(message);
    this.name = 'UpstreamError';
    this.status = status;
    this.retryable = retryable;
  }
}

const RETRYABLE_STATUS = new Set([408, 409, 425, 429, 500, 502, 503, 504]);

// Length limits for the two free-text fields the UI renders in fixed-height
// chips. The JSON Schemas ask for:
//   whatToSay          15–40 个汉字
//   userTurnFeedback   最多 40 个字，一句话
// These constants are the single source of truth for both the normalizers
// below and the regression checks in prototype/tools/eval_llm.py.
const GUIDANCE_MIN_CHARS = 15;
const GUIDANCE_MAX_CHARS = 40;

/**
 * Guidance that only names an intent rather than a concrete move — the user
 * still does not know what to say. Real guidance names an action
 * ("先肯定对方，再问一个具体细节").
 */
const INTENT_ONLY_PAT = /^(试着|尝试|可以)?(回应|表达|展现|传递|释放|给予|展现|表示|保持)(对方|她|他|她(?:的)?|对方的)?[^，。；]{0,3}(信号|态度|意图|情绪|想法|需求|友好|积极)?[。！]?$/;

/**
 * Guidance that comments on the interaction instead of directing the user.
 *
 * "她开启了对话，这是一个很好的开始。" reads like a coach's aside, but the
 * user still has no idea what to say. These describe the *state* of the
 * conversation rather than the user's next move, so they fall back too.
 */
const META_COMMENT_PAT = /^(这|那|她|他|对方|对方)[^，。；]{0,8}(是|打?开|开?始|说|问|回|表示|显得|很|真)[^，。；]{0,12}(信号|对话|会话|回应|消息|一个|很好|不错|成功|自然|顺利|开头|开场)/;
const FEEDBACK_MAX_CHARS = 40;

/**
 * Maximum length of the partner's spoken line. The chat bubble is sized for
 * 1–3 short sentences; the regression run measured the model producing
 * 88-character paragraphs, so the line gets trimmed here.
 */
const LINE_MAX_CHARS = 60;

/**
 * Generic starters used when the model's own starters are unusable. These are
 * *sayable lines*, not guidance — the UI renders them as one-tap buttons that
 * fill the reply box, so "先肯定对方，再问一个具体细节" (an instruction) would
 * land in the input as something the user never said.
 */
const STARTER_FALLBACK = [
  '听起来挺不错的，具体是怎么样的？',
  '那你当时是什么感觉？',
];

export function isTransientError(err: unknown): boolean {
  const msg = err instanceof Error ? err.message : String(err);
  return (
    /\b(429|500|502|503|504)\b/.test(msg) ||
    msg.includes('UNAVAILABLE') ||
    msg.includes('overloaded') ||
    msg.includes('high demand') ||
    msg.includes('rate limit') ||
    msg.includes('RATE_LIMIT') ||
    msg.includes('RESOURCE_EXHAUSTED') ||
    msg.includes('ETIMEDOUT') ||
    msg.includes('ECONNRESET') ||
    msg.includes('ECONNREFUSED') ||
    msg.includes('EPIPE') ||
    msg.includes('ETIMEDOUT') ||
    msg.includes('timeout') ||
    msg.includes('Timeout') ||
    msg.includes('fetch failed') ||
    msg.includes('socket hang up') ||
    msg.includes('network')
  );
}

/**
 * A 400 that means "this model doesn't exist / isn't usable right now" is not
 * a bad request from the user — it is a bad *routing* decision on our side, and
 * the fix is to try the next model in the chain rather than to fail the
 * request. SiliconFlow signals this as:
 *   {"code":20012,"message":"Model does not exist. Please check it carefully."}
 * Verified on the deployed server: without this, a bad EASEIT_MODEL_PRIMARY
 * produced an immediate 500 instead of falling back to the secondary model.
 */
export function isModelUnavailableError(err: unknown): boolean {
  const msg = err instanceof Error ? err.message : String(err);
  return (
    msg.includes('Model does not exist') ||
    msg.includes('model_not_found') ||
    msg.includes('model not found') ||
    msg.includes('does not support') ||
    msg.includes('not supported') ||
    msg.includes('model_not_available') ||
    msg.includes('20012') ||
    msg.includes('20013')
  );
}

export function formatReadableError(
  err: unknown,
  contextLabel: string
): { status: number; message: string } {
  const raw = err instanceof Error ? err.message : String(err);
  if (
    raw.includes('503') ||
    raw.includes('502') ||
    raw.includes('504') ||
    raw.includes('UNAVAILABLE') ||
    raw.includes('overloaded') ||
    raw.includes('high demand')
  ) {
    return {
      status: 503,
      message: `${contextLabel}：AI 服务当前处于短暂高并发高峰（503），请点击重试或稍等几秒再试。`,
    };
  }
  if (
    raw.includes('403') ||
    raw.includes('401') ||
    raw.includes('PERMISSION_DENIED') ||
    raw.includes('API_KEY_INVALID') ||
    raw.includes('EASEIT_API_KEY') ||
    raw.includes('invalid_api_key')
  ) {
    return {
      status: 403,
      message: `${contextLabel}：API 密钥未配置或无权限，请在服务器环境变量 EASEIT_API_KEY 中检查 SiliconFlow 密钥。`,
    };
  }
  if (raw.includes('429') || raw.includes('RESOURCE_EXHAUSTED') || raw.includes('rate limit')) {
    return {
      status: 429,
      message: `${contextLabel}：当前请求配额已满（429），请稍后再试。`,
    };
  }
  // A transport-level failure (DNS, TLS, connection refused, socket hang-up)
  // never reaches the provider, so the raw message ("fetch failed") tells the
  // user nothing actionable.
  if (
    raw.includes('fetch failed') ||
    raw.includes('ECONNREFUSED') ||
    raw.includes('ENOTFOUND') ||
    raw.includes('EAI_AGAIN') ||
    raw.includes('socket hang up') ||
    raw.includes('network')
  ) {
    return {
      status: 503,
      message: `${contextLabel}：无法连接 AI 服务（网络异常），请稍后重试。`,
    };
  }
  return {
    status: 500,
    message: `${contextLabel}：${raw}`,
  };
}

/**
 * Describe a JSON schema in prose so that `json_object` mode (or a provider
 * that ignores `json_schema`) still has a chance of producing the exact keys.
 */
function describeSchema(schema: JsonSchema): string {
  const props = (schema.properties || {}) as Record<string, JsonSchema>;
  const required = new Set((schema.required as string[]) || []);
  const lines = Object.entries(props).map(([key, def]) => {
    const type = String(def.type || 'any');
    let desc = `${key} (${type})`;
    if (typeof def.description === 'string') desc += ` — ${def.description}`;
    if (Array.isArray(def.enum)) desc += ` — 可选值：${def.enum.join(' / ')}`;
    if (def.type === 'object') {
      const sub = describeSchema(def);
      desc += `\n${sub
        .split('\n')
        .map((l) => `  ${l}`)
        .join('\n')}`;
    }
    if (def.type === 'array' && def.items && typeof def.items === 'object') {
      const item = def.items as JsonSchema;
      if (item.type === 'object') {
        desc += `\n  元素结构：${describeSchema(item)
          .split('\n')
          .map((l) => `  ${l}`)
          .join('\n')}`;
      }
    }
    return required.has(key) ? `- ${desc}（必填）` : `- ${desc}`;
  });
  return lines.join('\n');
}

interface ChatOptions {
  model: string;
  prompt: string;
  system?: string;
  responseSchema?: ResponseSchema;
  maxTokens?: number;
  temperature?: number;
  timeoutMs: number;
}

/**
 * Single call to SiliconFlow /chat/completions.
 *
 * Returns the raw assistant content string.
 */
async function callSiliconFlow(opts: ChatOptions): Promise<string> {
  const apiKey = requireApiKey();
  const messages: Array<{ role: string; content: string }> = [];
  if (opts.system) messages.push({ role: 'system', content: opts.system });
  messages.push({ role: 'user', content: opts.prompt });

  const schema = opts.responseSchema?.schema;
  const schemaText = schema ? `\n\n【输出格式】只输出一个 JSON 对象，字段与类型必须严格如下：\n{\n${describeSchema(
    schema
  )
    .split('\n')
    .map((l) => `  ${l}`)
    .join('\n')}\n}` : '';

  const body: Record<string, unknown> = {
    model: opts.model,
    messages,
    max_tokens: opts.maxTokens ?? 800,
    temperature: opts.temperature ?? 0.7,
    stream: false,
  };

  const modes: Array<'json_schema' | 'json_object'> = [];
  if (opts.responseSchema) {
    modes.push('json_schema');
    modes.push('json_object');
  } else {
    modes.push('json_object');
  }

  let lastError: unknown;

  for (const mode of modes) {
    const payload = { ...body };
    if (mode === 'json_schema' && opts.responseSchema) {
      payload.response_format = {
        type: 'json_schema',
        json_schema: {
          name: opts.responseSchema.name,
          strict: false,
          schema: opts.responseSchema.schema,
        },
      };
    } else {
      payload.response_format = { type: 'json_object' };
    }
    if (mode === 'json_object') {
      messages[messages.length - 1] = {
        role: 'user',
        content: `${opts.prompt}${schemaText}\n\n只输出 JSON，不要输出任何解释文字或 markdown 代码块。`,
      };
    }

    const controller = new AbortController();
    const timer = setTimeout(() => controller.abort(), opts.timeoutMs);
    const callStartedAt = Date.now();
    try {
      const res = await fetch(`${API_BASE}/chat/completions`, {
        method: 'POST',
        headers: {
          Authorization: `Bearer ${apiKey}`,
          'Content-Type': 'application/json',
          'User-Agent': 'easeit-code/1.0',
        },
        body: JSON.stringify(payload),
        signal: controller.signal,
      });

      const raw = await res.text();
      if (!res.ok) {
        throw new UpstreamError(
          `upstream ${res.status}: ${raw.slice(0, 400)}`,
          res.status,
          RETRYABLE_STATUS.has(res.status)
        );
      }
      let data: any;
      try {
        data = JSON.parse(raw);
      } catch {
        throw new UpstreamError(
          `unexpected upstream payload: ${raw.slice(0, 200)}`,
          502,
          true
        );
      }
      const content = data?.choices?.[0]?.message?.content;
      if (typeof content !== 'string' || !content.trim()) {
        throw new UpstreamError('empty upstream content', 502, true);
      }
      if (process.env.EASEIT_TRACE_TIMING === '1') {
        console.log(
          `[timing] mode=${mode} model=${opts.model} ${Date.now() - callStartedAt}ms ` +
            `promptChars=${opts.prompt.length} outChars=${content.length}`
        );
      }
      return content;
    } catch (err) {
      if (process.env.EASEIT_TRACE_TIMING === '1') {
        console.log(
          `[timing] mode=${mode} FAILED after ${Date.now() - callStartedAt}ms: ` +
            String(err).slice(0, 160)
        );
      }
      if (err instanceof UpstreamError && !err.retryable) {
        // A hard 4xx (e.g. unsupported response_format) — try the next mode.
        lastError = err;
        continue;
      }
      if (err instanceof Error && err.name === 'AbortError') {
        lastError = new UpstreamError(
          `model timeout after ${opts.timeoutMs}ms: ${opts.model}`,
          504,
          true
        );
        continue;
      }
      lastError = err;
      continue;
    } finally {
      clearTimeout(timer);
    }
  }

  throw lastError ?? new Error('siliconflow call failed');
}

/**
 * Tolerant JSON parser: strips ```json fences, tolerates surrounding prose,
 * and falls back to extracting the outermost {...} block.
 */
export function parseJsonLoose(text: string): any {
  let s = (text || '').trim();
  if (s.startsWith('```')) {
    s = s.split('```')[1] ?? s;
    if (s.toLowerCase().startsWith('json')) s = s.slice(4);
    s = s.trim();
  }
  try {
    return JSON.parse(s);
  } catch {
    // fall through
  }
  const start = s.indexOf('{');
  const end = s.lastIndexOf('}');
  if (start !== -1 && end > start) {
    const block = s.slice(start, end + 1);
    try {
      return JSON.parse(block);
    } catch {
      // fall through
    }
    // Last resort: repair common model mistakes (trailing commas, single quotes).
    const repaired = block.replace(/,\s*([}\]])/g, '$1').replace(/'/g, '"');
    try {
      return JSON.parse(repaired);
    } catch {
      // fall through
    }
  }
  throw new Error(`not json: ${(text || '').slice(0, 200)}`);
}

/**
 * Retry + fallback chain, mirroring the original Gemini implementation's
 * semantics: primary model → primary model again (short backoff) → fallback
 * model → fallback model again.
 */
async function generateJsonWithRetry<T>(params: {
  prompt: string;
  system?: string;
  responseSchema: ResponseSchema;
  maxTokens?: number;
  temperature?: number;
  timeoutMs: number;
}): Promise<T> {
  const attempts: Array<{ model: string; delayMs: number }> = [
    { model: MODEL_PRIMARY, delayMs: 0 },
    { model: MODEL_PRIMARY, delayMs: 700 },
    { model: MODEL_FALLBACK, delayMs: 1200 },
    { model: MODEL_FALLBACK, delayMs: 1600 },
  ];

  let lastError: unknown;

  for (const step of attempts) {
    if (step.delayMs > 0) {
      await sleep(step.delayMs);
    }
    try {
      const content = await callSiliconFlow({
        model: step.model,
        prompt: params.prompt,
        system: params.system,
        responseSchema: params.responseSchema,
        maxTokens: params.maxTokens,
        temperature: params.temperature,
        timeoutMs: params.timeoutMs,
      });
      const parsed = parseJsonLoose(content);

      // parseJsonLoose can return a non-object: a bare string, a number, null,
      // or an array — all of which parse fine as JSON but carry none of the
      // fields the response contract needs. Returning one of those made every
      // downstream normalizer read `undefined` and the endpoint answered HTTP
      // 200 with an empty object, which the frontend renders as a blank
      // bubble. Treat it as a transient failure and let the retry chain (and
      // then the fallback model) have a go.
      if (!parsed || typeof parsed !== 'object' || Array.isArray(parsed)) {
        throw new UpstreamError(
          `upstream returned a non-object JSON payload: ${String(content).slice(0, 120)}`,
          502,
          true
        );
      }

      return parsed as T;
    } catch (err) {
      lastError = err;
      // A model that doesn't exist (or isn't served) must not abort the
      // request — try the next model in the chain.
      if (isModelUnavailableError(err)) {
        continue;
      }
      if (!isTransientError(err)) {
        throw err;
      }
    }
  }

  throw lastError;
}

// ---------------------------------------------------------------------------
// Normalizers — guarantee the response contract the frontend depends on.
// ---------------------------------------------------------------------------
const EMOTION_KEYS = [
  'proud',
  'happy',
  'expectant',
  'warm',
  'neutral',
  'confused',
  'impatient',
] as const;

const EMOTION_ALIASES: Record<string, string> = {
  proud: 'proud',
  得意: 'proud',
  骄傲: 'proud',
  自豪: 'proud',
  炫耀: 'proud',
  happy: 'happy',
  开心: 'happy',
  高兴: 'happy',
  喜悦: 'happy',
  欣喜: 'happy',
  兴奋: 'happy',
  expectant: 'expectant',
  期待: 'expectant',
  期待认可: 'expectant',
  warm: 'warm',
  温和: 'warm',
  亲切: 'warm',
  温暖: 'warm',
  随和: 'warm',
  neutral: 'neutral',
  平静: 'neutral',
  普通: 'neutral',
  日常: 'neutral',
  confused: 'confused',
  疑惑: 'confused',
  困惑: 'confused',
  不解: 'confused',
  impatient: 'impatient',
  不耐烦: 'impatient',
  催促: 'impatient',
  焦虑: 'impatient',
};

export function normalizeEmotion(raw: unknown): string {
  const s = String(raw ?? '').trim();
  if (!s) return 'neutral';
  const direct = EMOTION_KEYS.find((k) => k === s.toLowerCase());
  if (direct) return direct;
  const alias = EMOTION_ALIASES[s];
  if (alias) return alias;
  const lower = s.toLowerCase();
  for (const [k, v] of Object.entries(EMOTION_ALIASES)) {
    if (lower.includes(k) || s.includes(k)) return v;
  }
  return 'neutral';
}

/**
 * Sanity check for model-produced text.
 *
 * A model can return text that is structurally valid but semantically broken:
 * mojibake (UTF-8 decoded as Latin-1), U+FFFD replacement characters, control
 * characters from a truncated response, or a repeating loop. Every other
 * guard in this file checks *shape* (does the field exist, is the emotion in
 * the enum, does the partner echo the user) — none of them catch this.
 *
 * The text in this app is Chinese, so the strongest signal is "how much of
 * this string is actually CJK". Normal Chinese prose with occasional English
 * and punctuation sits well below 40%; mojibake sits far above it.
 *
 * Returns `true` when the text looks like real content.
 */
export function isTextSane(text: unknown): boolean {
  if (typeof text !== 'string') return false;
  const s = text.trim();
  if (!s) return false; // empty is handled by the caller (fallback), not here

  // U+FFFD — the universal "we could not decode this" marker.
  if (s.includes('\uFFFD')) return false;

  // Control characters (excluding tab/newline) — a truncated or binary body.
  // eslint-disable-next-line no-control-regex
  const controlChars = s.match(/[\u0000-\u0008\u000B\u000C\u000E-\u001F\u007F]/g);
  if (controlChars && controlChars.length / s.length > 0.2) return false;

  // Mojibake / latin-1 mis-decode: classic signatures.
  if (/Ã[-¿]|Â[-¿]|â€|ï¿½|ðŸ/.test(s)) return false;

  // A single character repeated many times — the model got stuck.
  if (/(.)\1{4,}/s.test(s)) return false;

  // The same short substring repeated over and over — a degenerate loop.
  const loopMatch = s.match(/(.{2,8}?)\1{4,}/s);
  if (loopMatch) return false;

  // Chinese-dominance check. This app is Chinese-language; a healthy string
  // is mostly CJK with punctuation and the occasional latin word.
  const cjk = (s.match(/[\u4e00-\u9fff\u3400-\u4dbf]/g) || []).length;
  const latin = (s.match(/[A-Za-z]/g) || []).length;
  const digits = (s.match(/[0-9]/g) || []).length;
  const punct = (s.match(/[\s\u3000-\u303f\uff00-\uffef,.;:!?'"()\[\]{}<>/\\|@#$%^&*+=~-]/g) || []).length;

  const meaningful = cjk + latin + digits;
  if (meaningful === 0) return false; // punctuation only

  // Digits alone are not content (a bare "12345" is not a sentence). Latin
  // words are allowed, but a run of digits with no letters or Chinese is not.
  if (digits > 0 && cjk === 0 && latin === 0) return false;

  // Too little Chinese relative to the rest → probably not Chinese at all.
  // Very short strings (a keyword like "好的") are exempt: they have too few
  // characters for the ratio to mean anything.
  if (s.length >= 8 && cjk / meaningful < 0.25) return false;

  // A string that is overwhelmingly punctuation/space is not content.
  if (punct / s.length > 0.6) return false;

  return true;
}

/**
 * `str()` with a sanity gate: returns the fallback whenever the model output
 * is missing, of the wrong type, or textually broken.
 */
function strSane(value: unknown, fallback = ''): string {
  if (typeof value === 'string') {
    const t = value.trim();
    if (!t) return fallback;
    return isTextSane(t) ? t : fallback;
  }
  if (typeof value === 'number' && Number.isFinite(value)) return String(value);
  return fallback;
}

/**
 * Plain string coercion. `strSane` additionally rejects text that looks like a
 * model malfunction (truncated markdown, control characters); `str` is the
 * lenient variant used where a fallback string is always preferable.
 */
function str(value: unknown, fallback = ''): string {
  if (typeof value === 'string') return value.trim() || fallback;
  if (typeof value === 'number' && Number.isFinite(value)) return String(value);
  return fallback;
}

/** Chinese labels the frontend expects for each emotion key. */
const EMOTION_LABEL_ZH: Record<string, string> = {
  proud: '欣喜炫耀',
  happy: '开心愉悦',
  expectant: '期待认可',
  warm: '温和亲切',
  neutral: '平静中性',
  confused: '疑惑不解',
  impatient: '略显催促',
};

/**
 * Derives the opening emotion from the scenario instead of letting the model
 * pick freely.
 *
 * The emotion enum has seven values with overlapping meanings — for a wedding
 * toast the model alternated between `warm` and `happy` across runs of the
 * *same* scenario. Both are defensible, but the user sees the app contradicting
 * itself, and the growth-record chart inherits the noise.
 *
 * Mapping the scenario's traits and topic onto one emotion makes the opening
 * deterministic, and keeps the emotion consistent with the character the user
 * was told about (a "严肃" colleague should not open on `happy`).
 */
export function deriveExpectedEmotion(traits: string, topic: string, purpose: string): string {
  const t = `${traits} ${topic} ${purpose}`.toLowerCase();

  // 「严肃」「冷静」说的是说话方式稳重，不是对方生气 —— 那是 neutral
  // 而不是 impatient。impatient 只留给明确带情绪词的描述。
  if (/生气|不满|抱怨|催促|焦躁/.test(t)) return 'impatient';
  if (/困惑|疑惑|不解|迷茫|意外|惊讶/.test(t)) return 'confused';
  if (/期待|等待|好奇|希望|关注/.test(t)) return 'expectant';
  if (/炫耀|得意|自豪|骄傲|成就/.test(t)) return 'proud';
  // 「温柔」「热情」「亲切」都是 warm；「开心/兴奋」才是 happy。
  // 先判 warm，否则「热情」会被 happy 抢走。
  if (/温柔|热情|开朗|活泼|外向|亲切|温暖|随和|温和/.test(t)) return 'warm';
  if (/开心|高兴|喜悦|兴奋|愉快/.test(t)) return 'happy';
  return 'neutral';
}

/**
 * The frontend renders `emotionLabel` as a Chinese badge. Models sometimes
 * echo the English key or return a long phrase, so we normalise here: map the
 * English key to its Chinese label, keep short Chinese labels as-is, and
 * truncate anything longer.
 */
export function normalizeEmotionLabel(raw: unknown, emotionKey: string): string {
  const s = String(raw ?? '').trim();
  if (!s) return EMOTION_LABEL_ZH[emotionKey] || '温和随和';
  const lower = s.toLowerCase();
  // Exact English key -> Chinese label.
  if (EMOTION_LABEL_ZH[lower]) return EMOTION_LABEL_ZH[lower];
  // Any known emotion key mentioned -> that key's label.
  for (const key of EMOTION_KEYS) {
    if (lower === key) return EMOTION_LABEL_ZH[key];
  }
  // Pure ASCII => the model leaked an English phrase; fall back to the label.
  if (!/[一-鿿]/.test(s)) return EMOTION_LABEL_ZH[emotionKey] || '温和随和';

  // The schema asks for 2–5 Chinese characters. A longer phrase is either a
  // compound description ("友善、放松、略带") or a sentence — neither belongs
  // on a badge. Truncating produces a dangling fragment, so fall back to the
  // canonical label for the emotion key instead.
  if (s.length > 5) return EMOTION_LABEL_ZH[emotionKey] || '温和随和';

  // Also reject descriptions that are really sentences rather than labels, and
  // compound labels like "热情/催促" — the badge shows one word.
  if (/[，。！？；、/／]/.test(s)) return EMOTION_LABEL_ZH[emotionKey] || '温和随和';

  return s;
}

/**
 * The assist prompt asks for 2–3 keywords of 2–4 characters each. The hint
 * card has a fixed height and the whole point of this endpoint is a 1–3 second
 * glance, so an over-long keyword breaks the layout. Truncate rather than
 * drop: a slightly-long keyword is still useful, a missing one is not.
 */
function normalizeHintKeywords(value: unknown): string[] {
  return strArray(value)
    .map((k) => capLine(k, 6))
    .filter((k) => k.length > 0)
    .slice(0, 3);
}

function strArray(value: unknown): string[] {
  if (!Array.isArray(value)) return [];
  return value
    .map((v) => str(v))
    .filter((v) => v.length > 0)
    .slice(0, 8);
}

/**
 * Strips markdown noise (bold/italic markers, brackets, list bullets, headings)
 * and collapses whitespace, so the UI never renders raw model formatting.
 */
export function stripMarkdown(text: string): string {
  return text
    .replace(/```[\s\S]*?```/g, ' ')
    .replace(/^\s*[-*+]\s+/gm, '')
    .replace(/^\s*#{1,6}\s*/gm, '')
    .replace(/\*\*([^*]*)\*\*/g, '$1')
    .replace(/\*([^*]*)\*/g, '$1')
    .replace(/__([^_]*)__/g, '$1')
    .replace(/`([^`]*)`/g, '$1')
    .replace(/[【】\[\]（）()「」]/g, '')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Caps the partner's spoken line to the length the chat bubble is designed for.
 *
 * The schema asks for 1–3 natural sentences, but the model sometimes writes a
 * paragraph (88 characters measured in the regression run). The bubble is
 * sized for short lines, so anything longer has to be trimmed here rather
 * than blowing up the layout.
 */
export function capLine(text: string, max = LINE_MAX_CHARS): string {
  const t = str(text, '');
  if (!t) return '';
  if (t.length <= max) return t;
  return `${t.slice(0, max - 1)}…`;
}

/**
 * Coerces the model's "feedback" field into the one short, plain sentence the
 * UI renders. Models drift into multi-paragraph essays with markdown and
 * bracketed quotes, which blows up the bubble and contradicts the
 * zero-judgement, single-sentence design rule.
 *
 * Keeps the first sentence, strips markdown, and caps the length. When the
 * result is unusable we fall back to a neutral, non-judgemental line.
 */
export function normalizeFeedback(raw: unknown, fallback: string): string {
  let text = str(raw, '');
  if (!text) return fallback;

  // Remove inline worked examples before stripMarkdown() removes the brackets
  // themselves — same ordering constraint as normalizeGuidance().
  text = text.replace(/[（(][^（()）]*[）)]/g, '').trim();

  text = stripMarkdown(text);
  if (!text) return fallback;

  // Take only the first sentence/line.
  let first = text.split(/(?<=[。！？!?])\s*/).filter(Boolean)[0] ?? text;
  first = first.trim();
  if (!first) return fallback;

  // Drop a trailing example clause introduced by a colon — keep the advice only.
  const colonIdx = first.indexOf('：');
  if (colonIdx > 0 && colonIdx < first.length - 1) {
    first = first.slice(colonIdx + 1).trim();
  }

  if (first.length > FEEDBACK_MAX_CHARS) {
    first = `${first.slice(0, FEEDBACK_MAX_CHARS - 1)}…`;
  }
  return first || fallback;
}

/**
 * Coerces `whatToSay` into a single short direction line.
 *
 * The model often writes a multi-sentence analysis ("直接回应其分享热情：先
 * 肯定她的推荐（如"能被你这么说肯定很不错"），再询问1个具体细节…"). The UI
 * renders this as a compact hint chip, so we keep only the guidance and drop
 * the worked examples and any second paragraph.
 */
export function normalizeGuidance(raw: unknown, fallback: string): string {
  let text = str(raw, '');
  if (!text) return fallback;

  // Strip inline worked examples FIRST, while the brackets are still intact.
  //
  // Order matters: stripMarkdown() removes （） as part of its markdown cleanup,
  // so if we called it first the parentheses would already be gone and the
  // example text would survive as plain prose — which is exactly the bug this
  // function is supposed to prevent ("选择一个具体细节（如五金、颜色、款式）
  // 进行称赞" kept its 45-character tail).
  //
  // The content between the brackets may itself contain brackets and quotes,
  // so a flat [^）)]* class is not enough — it stops at the first inner
  // bracket and leaves the remainder of the example attached. We match
  // repeatedly instead, which peels off nested examples one layer at a time.
  text = text.replace(/[（(][^（()）]*[）)]/g, '').trim();
  text = text.replace(/[（(][^（()）]*[）)]/g, '').trim();

  text = stripMarkdown(text);
  if (!text) return fallback;

  let line = text.split(/(?<=[。！？!?])\s*/).filter(Boolean)[0] ?? text;
  line = line.trim();

  // "方向：说明" → keep the explanation.
  const colonIdx = line.indexOf('：');
  if (colonIdx > 0 && colonIdx < line.length - 1) {
    line = line.slice(colonIdx + 1).trim();
  }

  line = line.replace(/\s+/g, ' ').trim();

  // The schema asks for 15–40 Chinese characters. Truncate to the spec rather
  // than letting an over-long line blow up the fixed-height hint chip.
  if (line.length > GUIDANCE_MAX_CHARS) {
    // Cut at a sentence boundary when one is close enough, so the chip does
    // not end mid-word with an ellipsis ("…问一个具体问题，这…").
    const head = line.slice(0, GUIDANCE_MAX_CHARS);
    const stop = Math.max(
      head.lastIndexOf('。'),
      head.lastIndexOf('；'),
      head.lastIndexOf('，')
    );
    if (stop >= GUIDANCE_MIN_CHARS - 4) {
      line = head.slice(0, stop + 1);
    } else {
      line = `${head.slice(0, GUIDANCE_MAX_CHARS - 1)}…`;
    }
  }

  // The lower bound matters as much as the upper one — but a plain length
  // check is too blunt. "先肯定对方，再问一个具体细节" is 14 characters and
  // perfectly usable, while "试着回应她的友好信号" (10) names the *goal* but
  // not the *move*, so the user still does not know what to say.
  //
  // So: below the length floor → fall back. And even above it, a phrase that
  // only names an intent ("回应…信号", "表达…态度", "展现…") is not actionable
  // → fall back too. The default is written to be a concrete, speakable move.
  if (line.length < GUIDANCE_MIN_CHARS) {
    return fallback;
  }
  if (INTENT_ONLY_PAT.test(line)) {
    return fallback;
  }
  if (META_COMMENT_PAT.test(line)) {
    return fallback;
  }

  return line || fallback;
}

/**
 * Models sometimes return *topics* ("关于装修/氛围") instead of the actual
 * sample sentences the UI offers as one-tap replies. Detect that shape and
 * fall back to a generic-but-usable starter, so the button never shows a
 * label where a sentence is expected.
 */
export function normalizeStarters(raw: unknown, fallback: string[]): string[] {
  const list = strArray(raw);
  if (list.length === 0) return fallback;

  // Strip inline worked examples first — the model writes starters like
  // 「简单说明一下自己的练习经历（例如："是的，我平时在家会帮忙做饭。"）」,
  // where the actual sentence is buried inside the parenthetical. These
  // starters are one-tap fills, so the parenthetical is noise. Same ordering
  // constraint as normalizeGuidance(): remove the brackets before
  // stripMarkdown() can delete them.
  // A balanced quoted span anywhere in the raw item is the sentence the user
  // would say. Extract it FIRST, before the cleanup below strips the quotes —
  // for an instruction-style starter the quoted span is the only usable part.
  const quoteOf = (raw: string): string | null => {
    const m = raw.match(/[「『“"‘']([^」』”"’']{2,})[」』”"’']/);
    return m ? m[1].trim() : null;
  };

  const cleaned = list
    .map((item) => {
      let t = item;
      const quotedPayload = quoteOf(item);
      t = t.replace(/[（(][^（()）]*[）)]/g, '').trim();
      t = t.replace(/[（(][^（()）]*[）)]/g, '').trim();
      t = stripMarkdown(t).trim();
      // The model also writes the example *without* brackets:
      // 「回应问候并介绍自己，例如："你好，我叫你的名字…"」. The leading
      // instruction is a description, not the sentence the user would say, so
      // keep only the part after the example marker.
      const exIdx = t.search(/(例如|比如|如：|如:|e\.?g\.?|for example)/);
      if (exIdx > 0) {
        const after = t.slice(exIdx).replace(/^[^：:]*[：:]?\s*/, '');
        const quoted = after.match(/[「“"']([^」”"']{2,})[」”"']/);
        t = (quoted ? quoted[1] : after).trim();
      }
      // Stage directions ("点头说\"好的王总，我会准时参加\"") describe how
      // to say it, not what to say. The one-tap button fills the input box,
      // so the spoken words are what belongs there.
      t = t.replace(
        /^(点头|微笑|皱眉|点头微笑|轻轻点头|停顿|稍作停顿|保持微笑|点头表示|微笑回应|轻声说|笑着说|认真地说|平静地说|自然地)/,
        ''
      );
      t = t.replace(/^(说|回应|表示|回答|开口)[：:]?/, '');
      t = t.trim();
      // Unwrap the quotes once the stage direction is gone.
      const bare = t.match(/^[「“"']([^」”"']{2,})[」”"']$/);
      if (bare) t = bare[1].trim();
      // The model mixes quote styles and often leaves a stray one behind
      // ("…可以说：'对，我第一次来…'”"). Strip any unbalanced leftovers so
      // the button shows a clean sentence.
      //
      // BUT: a *balanced* quoted span is the payload of an instruction-style
      // starter ("如果他提到了具体不同，你可以接着问'具体是哪些地方不一样？'").
      // Pass 2 below needs that quote to recover the sayable line, so it is
      // preserved here and only the *stray* leftovers are removed.
      t = t.replace(/[「」『』“”"'\u201c\u201d]/g, '').trim();
      // The model sometimes leaves a template placeholder in place of the
      // user's name ("我叫你的名字"). It reads as a bug to the user, so
      // replace the whole placeholder with something a person can say.
      t = t.replace(/我叫你的名字/g, '我叫小林');
      t = t.replace(/你的名字/g, '小林');

      // If the item is an instruction ("如果…你可以接着问…") then the quoted
      // span is the payload; without it there is nothing sayable.
      const isInstruction =
        /^(?:如果|当|若)[^，。]{0,24}[，,]/u.test(t) ||
        /你可以(?:说|问|回答|回|接话|回应)/u.test(t) ||
        /^(?:建议|提示|注意|请)[：:]/u.test(t);
      if (isInstruction && quotedPayload) {
        return quotedPayload;
      }
      return t;
    })
    .filter((t) => t.length > 0);

  if (cleaned.length === 0) return fallback;

  const looksLikeLabels = cleaned.every((item) => {
    const t = item.trim();
    // A real starter line is a sentence, so it can be longer than 14 chars.
    // Only treat it as a label if it ALSO shows no sign of speech.
    if (t.length > 20) return false;
    // Labels are short noun phrases. A slash or pipe is a strong signal
    // ("积极肯定/深入追问"). A comma is NOT — natural sentences use commas
    // ("这包真好看，哪家买的呀？"), so it must not count as a label marker.
    if (/[、/／|]/.test(t)) return true;
    if (/^(关于|有关|针对|围绕|主题)/.test(t)) return true;
    // Guidance phrasing — see the per-item filter for the full rationale.
    if (
      /^(?:先|然后|接着|再|顺便|不妨|尝试|试着|询问|追问|回应|表示|回答|分享|表达|确认|提醒)/u.test(
        t
      )
    ) {
      return true;
    }
    // A real starter line almost always contains a spoken-particle or verb.
    if (/[吗呢吧啊呀哦嗯谢请说说想要打算]/.test(t)) return false;
    // Question marks and pauses are just as strong a signal as a particle.
    // Without this, a single short line like "挺特别的，多少钱？" was treated
    // as a label and the whole batch fell back to the generic starters.
    // Note: a trailing "。" is deliberately NOT in this set — see the
    // per-item filter below for why.
    if (/[？?！!，,；;]/.test(t)) return false;
    // No speech marker at all → it's a bare label like "积极肯定".
    return true;
  });

  if (looksLikeLabels) return fallback;

  // ---- Pass 2: extract the sayable sentence out of instruction-style items ----
  //
  // The model sometimes writes a starter as an instruction to the user rather
  // than a line the user could say:
  //   「如果他提到了具体不同，你可以接着问'具体是哪些地方不一样？'，把话题深入下去。」
  //   「他提到新工作氛围不错，你可以问：'那新同事好相处吗？'」
  // The one-tap button fills the input box, so only the quoted part belongs
  // there. When there is no quote, such an item is guidance and has to go.
  const extracted = cleaned.map((item) => {
    const t = item.trim();

    // "你可以问：xxx" / "可以接着问：xxx" — a colon introduces the line.
    const lead = t.match(
      /^(?:如果[^，。]{0,20}[，,])?[^，。]{0,12}?(?:你可以|可以)?(?:说|问|回答|回|接话|回应)[：:]\s*(.+)$/
    );
    if (lead) return lead[1].trim();

    // Instruction verbs with no quoted payload — this is guidance, not a
    //    line the user can say. Flag it for removal.
    if (
      /^(?:如果|当|若)[^，。]{0,24}[，,]/u.test(t) ||
      /你可以(?:说|问|回答|回|接话|回应)/u.test(t) ||
      /^(?:建议|提示|注意|请)[：:]/u.test(t)
    ) {
      return '';
    }

    return t;
  });

  const withText = extracted.filter((t) => t.length > 0);

  // Per-item cleanup: a batch is only discarded wholesale when *every* entry
  // looks like a label. When the model mixes labels and real sentences, the
  // labels survive the `every()` check and end up as one-tap reply buttons
  // reading "询问具体的分次方案。" — which is a topic, not something anyone
  // can say. Drop those individually and keep the usable sentences.
  const usable = withText.filter((item) => {
    const t = item.trim();

    // A strong sayable signal wins outright: "先恭喜你们！" and
    // "具体是哪些地方不一样？" are real lines even though they start with a
    // directive word.
    if (/[？?！!]$/.test(t)) return true;

    // Guidance phrasing: the model describing what the user *could* do
    // instead of a line the user *would* say. These start with an action
    // word ("先…再…", "询问…", "回应…") and never read as spoken words.
    if (
      /^(?:先|然后|接着|再|顺便|不妨|尝试|试着|询问|追问|回应|表示|回答|分享|表达|确认|提醒)/u.test(
        t
      )
    ) {
      return false;
    }

    if (t.length > 20) return true;
    // Enumeration ("积极肯定/深入追问") and topic stems are never speakable.
    if (/[、/／|]/.test(t)) return false;
    if (/^(关于|有关|针对|围绕|主题)/.test(t)) return false;
    // A spoken particle is the strongest signal of a real sentence.
    if (/[吗呢吧啊呀哦嗯谢请说说想要打算]/.test(t)) return true;
    // Short, particle-less text can still be a perfectly usable line —
    // "挺特别的，多少钱？" is 9 characters with no 吗/呢, but it is exactly
    // what a person would say. Dropping it left users with a single starter
    // button, and the fallback repeated across every scenario.
    //
    // The only thing that reliably marks a non-speakable label is that it is
    // a bare noun phrase: no verb, no particle, and no question/pause mark.
    // A comma, question mark or exclamation mark means this is a real
    // sentence. A trailing "。" does NOT: "询问具体的分次方案。" is an
    // imperative topic, not something anyone would say out loud. Treating
    // "。" as a speech marker let those through as one-tap reply buttons.
    if (/[，,；;]/.test(t)) return true;
    // Two or more words without any of the above is still most likely a
    // topic. Keep the conservative behaviour for those.
    return false;
  });

  // The UI renders the starters as one-tap reply buttons; one button is a
  // dead end, and the frontend contract expects at least two. When only a
  // single usable line survived, keep it and pad the list rather than
  // throwing it away — losing the one real sentence the model produced is
  // worse than showing a generic companion.
  if (usable.length === 0) return fallback;
  if (usable.length === 1) return [usable[0], fallback[0]];
  return usable;
}

export function clampScore(value: unknown, min = 0, max = 10): number {
  const n = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(n)) return min;
  return Math.round(Math.min(max, Math.max(min, n)) * 10) / 10;
}

/**
 * Normalises CJK/whitespace so two sentences can be compared for "is this the
 * same line?" — used to detect the model echoing the user's turn back at them.
 */
function normalizeForCompare(text: string): string {
  return text
    .replace(/[\s\p{P}\p{S}]/gu, '')
    .toLowerCase();
}

/**
 * Similarity of two Chinese sentences via character bigram overlap.
 * Cheap, dependency-free, and good enough to catch "the model parroted the
 * user's line back" — the bug we actually need to defend against.
 */
function bigramSimilarity(a: string, b: string): number {
  const na = normalizeForCompare(a);
  const nb = normalizeForCompare(b);
  if (!na || !nb) return 0;
  if (na === nb) return 1;
  if (na.length < 2 || nb.length < 2) return 0;

  const grams = (s: string) => {
    const set = new Set<string>();
    for (let i = 0; i < s.length - 1; i += 1) set.add(s.slice(i, i + 2));
    return set;
  };
  const ga = grams(na);
  const gb = grams(nb);
  if (ga.size === 0 || gb.size === 0) return 0;

  let intersection = 0;
  ga.forEach((g) => {
    if (gb.has(g)) intersection += 1;
  });
  return (2 * intersection) / (ga.size + gb.size);
}

/**
 * Repairs a swapped `partnerMessage` / `whatToSay` pair.
 *
 * The model frequently routes the partner's actual line into `whatToSay` and
 * echoes the user's last turn into `partnerMessage`. The frontend renders
 * `partnerMessage` verbatim in the chat bubble, so an echo makes the app look
 * broken (the partner "repeats" the user).
 *
 * Strategy — only act when the evidence is strong:
 *   1. `partnerMessage` closely resembles the user's last message → it is an
 *      echo. If `whatToSay` does NOT resemble it, then `whatToSay` is the real
 *      partner line (and it should be promoted), and we synthesise a guidance
 *      line for the user instead.
 *   2. `partnerMessage` is empty → fall back to `whatToSay` when it looks like
 *      dialogue rather than advice.
 *
 * Returns the repaired `{ partnerMessage, whatToSay }`.
 */
function repairPartnerMessage(params: {
  partnerMessage: string;
  whatToSay: string;
  userMessage?: string;
  fallbackPartnerLine?: string;
}): { partnerMessage: string; whatToSay: string } {
  const { partnerMessage, whatToSay, userMessage, fallbackPartnerLine } = params;

  // Case 2: nothing to show at all.
  if (!partnerMessage.trim()) {
    if (whatToSay.trim()) {
      return { partnerMessage: whatToSay.trim(), whatToSay: '' };
    }
    return { partnerMessage: fallbackPartnerLine || '嗯，我明白你的意思了。', whatToSay: '' };
  }

  // Case 1: the model parroted the user's own turn back.
  if (userMessage && userMessage.trim()) {
    const echoScore = bigramSimilarity(partnerMessage, userMessage);
    const adviceEchoScore = bigramSimilarity(whatToSay, userMessage);

    if (echoScore >= 0.6 && echoScore > adviceEchoScore + 0.15) {
      // `whatToSay` is the one that does NOT echo the user → it holds the real
      // partner line. Promote it and rebuild the guidance from the echo.
      const promoted = whatToSay.trim();
      if (promoted) {
        return {
          partnerMessage: promoted,
          whatToSay:
            '顺着对方的话补充你自己的感受或细节，再问一个具体的问题。',
        };
      }
      return {
        partnerMessage: fallbackPartnerLine || '嗯，我明白你的意思了。',
        whatToSay: '顺着对方的话补充你自己的感受或细节，再问一个具体的问题。',
      };
    }
  }

  return { partnerMessage, whatToSay };
}

interface ScenarioPayload {
  relationship: string;
  partnerName: string;
  partnerTraits: string;
  topic: string;
  purpose: string;
  mode?: 'practice' | 'mistake_review' | 'live_prep';
  targetImprovementNote?: string;
}

interface TranscriptTurn {
  id: string;
  speaker: 'partner' | 'user';
  text: string;
  emotion?: string;
  emotionLabel?: string;
}

// ---------------------------------------------------------------------------
// API: POST /api/simulate/start
// ---------------------------------------------------------------------------
const START_SCHEMA: ResponseSchema = {
  name: 'simulate_start',
  schema: {
    type: 'object',
    properties: {
      partnerMessage: { type: 'string', description: '对方（角色扮演）说出的第一句话，自然口语。' },
      emotion: {
        type: 'string',
        enum: ['proud', 'happy', 'expectant', 'warm', 'neutral', 'confused', 'impatient'],
        description:
          '情绪 key，只能取以下之一：proud / happy / expectant / warm / neutral / confused / impatient。',
      },
      emotionLabel: {
        type: 'string',
        maxLength: 8,
        description:
          '中文情绪标签，必须是 2-5 个汉字（例如：欣喜炫耀、期待认可、温和随和）。禁止输出英文单词。',
      },
      emotionCue: {
        type: 'string',
        maxLength: 40,
        description:
          '简短的微表情/语气动作描写（10-18字），**描述对方（partner）的表现**，不要描述“我”。',
      },
      whatToSay: {
        type: 'string',
        description:
          '双引导①：此时“我”应该说什么方面的内容。**必须是 15-40 个汉字的一句话方向性建议**（例如“先肯定她的分享，再问一句具体细节”）。严禁复制对方的原话，严禁写成多段分析。',
      },
      suggestedStarters: {
        type: 'array',
        items: { type: 'string' },
        description: '2条可直接参考或微调的自然回复示例句。',
      },
      subtext: {
        type: 'string',
        maxLength: 120,
        description:
          '双引导②：对话人说的这句话有什么引申意义或真实心理诉求。**不超过 60 个汉字**。',
      },
    },
    required: [
      'partnerMessage',
      'emotion',
      'emotionLabel',
      'emotionCue',
      'whatToSay',
      'suggestedStarters',
      'subtext',
    ],
  },
};

app.post('/api/simulate/start', async (req, res) => {
  try {
    const scenario = req.body.scenario as ScenarioPayload | undefined;
    if (!scenario || !scenario.relationship || !scenario.topic) {
      res.status(400).json({ error: '请完整填写身份关系与社交主题后再开始模拟。' });
      return;
    }

    const partnerName = scenario.partnerName?.trim() || `${scenario.relationship}`;
    const isMistakeDrill = scenario.mode === 'mistake_review';
    const expectedEmotion = deriveExpectedEmotion(
      scenario.partnerTraits || '',
      scenario.topic || '',
      scenario.purpose || ''
    );

    const prompt = `
你现在是一个面向轻度自闭谱系障碍（ASD）成人的社交模拟训练引擎（Easeit 易思）。
请严格扮演对话中的另一方角色，并同时作为温和、非评判性的后台社交教练给出“双引导”。

【场景四要素】
- 对话双方身份关系：${scenario.relationship}
- 对话人姓名与特点：${partnerName}（${scenario.partnerTraits || '日常真实交流风格'}）
- 社交主题：${scenario.topic}
- 社交目的：${scenario.purpose || '自然沟通并维系良好关系'}${
      isMistakeDrill && scenario.targetImprovementNote
        ? `- 错题强化重点：用户在之前的练习中需要提升“${scenario.targetImprovementNote}”，请自然抛出一个类似的情境让用户重新练习。`
        : ''
    }

请用自然口语化的简体中文生成开场第一句话（仅1~3句，符合真实日常成人对话），不要出现机器人腔调，并给出对方当前情绪与给用户的“双引导”。

⚠️ **说话人只能是对方（${partnerName}）**。开场是对方先开口，所以这句话要像
对方在向用户打招呼或抛出话题，而不是用户在向对方提问或请求。
- ✗ 错误：「王总，下周团队聚餐，您看是定在周五晚上，还是周六中午？」—— 这是用户在向对方确认
- ✓ 正确：「明晚部门聚餐定在老地方，你记得准时到。」—— 这是对方在通知用户
注意：文案遵循 ABA 正向强化原则，零评判、具体、可执行。

⚠️ **零评判 = 不做任何评价，包括夸奖。** 不要写「很棒」「非常成功」
「表现出色」这类肯定用户表现的句子 —— 那同样是在评判。
只描述对方做了什么、话题往哪走、用户可以接什么。

- \`suggestedStarters\` = 给**用户**的 2 句参考话，是**用户可以直接说出口的完整句子**
  （点击就会填进输入框），不是方向建议、不是话题标签、也不是对方的台词。
  ⚠️ 严禁写成「积极肯定/深入追问」这类抽象词组 —— 用户要的是能照着念出来的话。

【emotion 请直接使用这个值】${expectedEmotion}
（这是根据对方特点「${scenario.partnerTraits || '日常真实交流风格'}」与社交主题「${scenario.topic}」推导出的情绪，请勿换成别的情绪。）
`;

    const parsed = await generateJsonWithRetry<Record<string, unknown>>({
      prompt,
      responseSchema: START_SCHEMA,
      // 700 was not enough: the emotionCue alone can run 40 characters, and
      // with all seven fields the object regularly lands around 900–1100
      // tokens. Hitting the cap truncated the JSON mid-object, and
      // parseJsonLoose() then failed with "not json" — the endpoint answered
      // with an error instead of a conversation.
      maxTokens: 1400,
      // Lower than the turn temperature on purpose. The opening line is
      // determined by the scenario's four elements — there is no genuine
      // ambiguity to sample from. At temperature 0.75 the model returned
      // `neutral` on one run and `warm` on the next for the *same* scenario,
      // which reads to the user as the app being inconsistent.
      temperature: 0.5,
      timeoutMs: TIMEOUT_SIMULATE,
    });

    res.json({
      partnerMessage: capLine(str(parsed.partnerMessage, '我们随便聊聊吧。')),
      // The derived emotion wins: it is derived from the scenario, so it is
      // stable across runs. The model's own pick is only a fallback for the
      // rare case where the derivation lands on `neutral`.
      emotion:
        expectedEmotion !== 'neutral'
          ? expectedEmotion
          : normalizeEmotion(parsed.emotion),
      emotionLabel: normalizeEmotionLabel(
        parsed.emotionLabel,
        expectedEmotion !== 'neutral' ? expectedEmotion : normalizeEmotion(parsed.emotion)
      ),
      emotionCue: str(parsed.emotionCue, '语气平和地看着你'),
      whatToSay: normalizeGuidance(
        parsed.whatToSay,
        '先回应对方抛出的内容，再加入一点自己的感受。'
      ),
      suggestedStarters: normalizeStarters(parsed.suggestedStarters, STARTER_FALLBACK),
      subtext: str(parsed.subtext, '对方希望得到你的回应与认可。'),
    });
  } catch (error) {
    const formatted = formatReadableError(error, '模拟初始化失败');
    res.status(formatted.status).json({ error: formatted.message });
  }
});

// ---------------------------------------------------------------------------
// API: POST /api/simulate/turn
// ---------------------------------------------------------------------------
const TURN_SCHEMA: ResponseSchema = {
  name: 'simulate_turn',
  schema: {
    type: 'object',
    properties: {
      userTurnQuality: {
        type: 'string',
        enum: ['good', 'improvable', 'neutral'],
        description: '只能是 good / improvable / neutral 三者之一。',
      },
      userTurnFeedback: {
        type: 'string',
        description:
          '一句温和、非评判性的即时正向反馈或微调建议。**最多 40 个汉字，一句话**，不要分段、不要 markdown 标记、不要加粗。',
      },
      partnerMessage: {
        type: 'string',
        description:
          '**对方（partner）此刻说的新台词**，1~3句自然口语。这是真正要显示在对话框里的那句话，必须是**新的、对方说的**内容。**严禁**复制或改写用户刚才说的话，严禁输出用户的台词。',
      },
      emotion: {
        type: 'string',
        enum: ['proud', 'happy', 'expectant', 'warm', 'neutral', 'confused', 'impatient'],
        description: '情绪 key，只能取以下之一：proud / happy / expectant / warm / neutral / confused / impatient。',
      },
      emotionLabel: {
        type: 'string',
        maxLength: 8,
        description:
          '中文情绪标签，必须是 2-5 个汉字。禁止输出英文单词。',
      },
      emotionCue: {
        type: 'string',
        maxLength: 40,
        description:
          '对方此刻的语气或微表情描述（10-18字），**描述对方（partner）**，不要描述“我”。',
      },
      whatToSay: {
        type: 'string',
        description:
          '双引导①：此时“我”（用户）应该回应什么方面的内容。**必须是 15-40 个汉字的一句话方向性建议**（例如“先肯定她的分享，再问一句具体细节”）。这是**建议**，不是台词。严禁复制对方的原话，严禁写成多段分析。',
      },
      suggestedStarters: { type: 'array', items: { type: 'string' }, description: '2条自然回复参考句。' },
      subtext: {
        type: 'string',
        maxLength: 120,
        description:
          '双引导②：对方这句话背后的真实想法与引申意义。**不超过 60 个汉字**。',
      },
    },
    required: [
      'userTurnQuality',
      'userTurnFeedback',
      'partnerMessage',
      'emotion',
      'emotionLabel',
      'emotionCue',
      'whatToSay',
      'suggestedStarters',
      'subtext',
    ],
  },
};

app.post('/api/simulate/turn', async (req, res) => {
  try {
    const { scenario, history, userMessage } = req.body as {
      scenario: ScenarioPayload;
      history: TranscriptTurn[];
      userMessage: string;
    };

    if (!scenario || !userMessage?.trim()) {
      res.status(400).json({ error: '请输入您的回应内容。' });
      return;
    }

    const partnerName = scenario.partnerName?.trim() || scenario.relationship;
    const formattedHistory = (history || [])
      .map((t) => `${t.speaker === 'partner' ? partnerName : '我'}: ${t.text}`)
      .join('\n');

    const prompt = `
你正在运行 Easeit（易思）ASD 成人社交模拟对话。

【场景四要素】
- 身份关系：${scenario.relationship}
- 对话人：${partnerName}（${scenario.partnerTraits || '自然日常沟通'}）
- 社交主题：${scenario.topic}
- 社交目的：${scenario.purpose || '自然沟通并维系关系'}

【已有对话记录】
${formattedHistory}
我（用户刚说的话）: ${userMessage}

请完成两件事：
1. 简短点评“我”刚才这句话（ABA 正向强化原则：零评判——只描述对方做了什么，以及可以怎么加一点共情或个人化表达；**不要评价用户表现的好坏，也不要夸奖**）。
   若有提升空间，用"可以试着…"这种可执行的下一步表述，不要说"你这次…"。
   ⚠️ 与开场 / 报告保持同一口径：零评判 = 不做任何评价，包括夸奖。
2. 保持人设不漂移，以 ${partnerName} 的身份自然接话（1~3句），并给出对方新的情绪状态与下一轮“双引导”。

**必须严格区分两个字段，不要弄反：**
- \`partnerMessage\` = 对方（${partnerName}）说的**新台词**，是真正显示在对话气泡里的那句话。它必须是**新的**内容。
  ⚠️ **严禁**把用户刚才说的「${userMessage}」复制、改写或变体填进 partnerMessage。模型很容易犯这个错，请务必检查后再输出。
- \`whatToSay\` = 给**用户**的回应建议（例如“先肯定她，再问一个细节”），是一句**方向性建议**，不是台词。
  ⚠️ **严禁**把对方的台词填进 whatToSay。

- \`suggestedStarters\` = 给**用户**的 2 句参考话，是**用户可以直接说出口的完整句子**
  （点击就会填进输入框），不是方向建议、不是话题标签、也不是对方的台词。
  ⚠️ 严禁写成「积极肯定/深入追问」这类抽象词组 —— 用户要的是能照着念出来的话。

自检：如果 partnerMessage 和用户刚才那句话高度雷同，就是填错了，请重新生成对方真正会说的话。
`;

    const parsed = await generateJsonWithRetry<Record<string, unknown>>({
      prompt,
      responseSchema: TURN_SCHEMA,
      // Same reasoning as the opener: the turn carries a partner line plus
      // two starters plus feedback, which overflowed 900 tokens.
      maxTokens: 1600,
      temperature: 0.8,
      timeoutMs: TIMEOUT_SIMULATE,
    });

    const qualityRaw = str(parsed.userTurnQuality, 'neutral').toLowerCase();
    const userTurnQuality = ['good', 'improvable', 'neutral'].includes(qualityRaw)
      ? qualityRaw
      : 'neutral';

    // Guard against the model swapping the partner's line with the user's own
    // turn — the frontend renders `partnerMessage` verbatim, so an echo makes
    // the partner appear to repeat the user.
    const repaired = repairPartnerMessage({
      partnerMessage: str(parsed.partnerMessage, ''),
      whatToSay: normalizeGuidance(parsed.whatToSay, ''),
      userMessage,
      fallbackPartnerLine: '嗯，我明白你的意思了。',
    });

    res.json({
      userTurnQuality,
      userTurnFeedback: normalizeFeedback(
        parsed.userTurnFeedback,
        '这句回应很自然，可以继续延展一点细节。'
      ),
      partnerMessage: capLine(repaired.partnerMessage),
      emotion: normalizeEmotion(parsed.emotion),
      emotionLabel: normalizeEmotionLabel(
        parsed.emotionLabel,
        normalizeEmotion(parsed.emotion)
      ),
      emotionCue: str(parsed.emotionCue, '点点头，语气放松'),
      whatToSay:
        repaired.whatToSay || '顺着对方的话补充你自己的感受或细节。',
      suggestedStarters: normalizeStarters(parsed.suggestedStarters, STARTER_FALLBACK),
      subtext: str(parsed.subtext, '对方想确认你是否理解他的心情。'),
    });
  } catch (error) {
    const formatted = formatReadableError(error, '对话响应异常');
    res.status(formatted.status).json({ error: formatted.message });
  }
});

// ---------------------------------------------------------------------------
// API: POST /api/assist/hint
// ---------------------------------------------------------------------------
const HINT_SCHEMA: ResponseSchema = {
  name: 'assist_hint',
  schema: {
    type: 'object',
    properties: {
      partnerIntent: { type: 'string', description: '一句话点明对方这句话的真实意图，不超过16字。' },
      keywords: {
        type: 'array',
        items: { type: 'string' },
        description: '2到3个立即可说的核心关键词（每个2~4字）。',
      },
      quickLine: { type: 'string', description: '一句极短开口参考，不超过14字。' },
    },
    required: ['partnerIntent', 'keywords', 'quickLine'],
  },
};

app.post('/api/assist/hint', async (req, res) => {
  try {
    const {
      scenario,
      partnerUtterance,
      semanticHintEnabled,
      contentHintEnabled,
    } = req.body as {
      scenario: ScenarioPayload;
      partnerUtterance: string;
      semanticHintEnabled: boolean;
      contentHintEnabled: boolean;
    };

    if (!partnerUtterance?.trim()) {
      res.status(400).json({ error: '请先输入或采集对方刚说的话。' });
      return;
    }

    if (!semanticHintEnabled && !contentHintEnabled) {
      res.json({
        partnerIntent: '',
        keywords: [],
        quickLine: '',
        note: '当前语义提示与内容提示均已关闭，保持自主真实作答以获取无折扣评估分数。',
      });
      return;
    }

    const prompt = `
你正在为轻度 ASD 成人提供真实场景“耳机实时极简辅助”（1~3秒内可一眼扫完或听清，绝不打断自然对话）。
场景：${scenario.relationship}（${scenario.partnerName || scenario.relationship}），主题：${scenario.topic}，目的：${scenario.purpose}。
对方刚刚说：“${partnerUtterance}”

请极简输出：
${
  semanticHintEnabled
    ? '- partnerIntent: 用一句话（不超过16个字）点明对方这句话的真实意图。'
    : '- partnerIntent: 返回空字符串 ""'
}
${
  contentHintEnabled
    ? '- keywords: 2到3个立即可说的核心关键词（每个2~4字），以及一句极短开口参考 quickLine（不超过14字）。'
    : '- keywords: 返回空数组 [], quickLine: 返回空字符串 ""'
}
`;

    const parsed = await generateJsonWithRetry<Record<string, unknown>>({
      prompt,
      responseSchema: HINT_SCHEMA,
      maxTokens: 300,
      temperature: 0.5,
      timeoutMs: TIMEOUT_ASSIST,
    });

    res.json({
      partnerIntent: capLine(str(parsed.partnerIntent), 20),
      keywords: normalizeHintKeywords(parsed.keywords),
      quickLine: capLine(str(parsed.quickLine), 16),
    });
  } catch (error) {
    const formatted = formatReadableError(error, '实时辅助异常');
    res.status(formatted.status).json({ error: formatted.message });
  }
});

// ---------------------------------------------------------------------------
// API: POST /api/evaluate
// ---------------------------------------------------------------------------
const EVALUATE_SCHEMA: ResponseSchema = {
  name: 'evaluate_report',
  schema: {
    type: 'object',
    properties: {
      overallScore: { type: 'number', description: '0.0 到 10.0 的十分制总分，保留一位小数。' },
      narrativeSummary: { type: 'string', description: '自然语言概括整段对话双方的互动与用户的意图、策略。' },
      actionableAdvice: { type: 'string', description: '以“建议：”开头的可执行改进建议。' },
      dimensions: {
        type: 'array',
        description: 'SSIS 五维度，必须包含且仅包含 Communication / Cooperation / Assertion / Control / Empathy。',
        items: {
          type: 'object',
          properties: {
            key: {
              type: 'string',
              enum: ['Communication', 'Cooperation', 'Assertion', 'Control', 'Empathy'],
              description:
                'Communication | Cooperation | Assertion | Control | Empathy 之一（英文首字母大写）',
            },
            labelZh: { type: 'string', description: '中文维度名（沟通/合作/主张/控制/同理心）。' },
            score: { type: 'number', description: '0.0 到 10.0 的十分制维度分，保留一位小数。' },
            description: { type: 'string', description: '简短自然语言评价。' },
            bullets: {
              type: 'array',
              items: { type: 'string' },
              description: '3条简短具体的行为要点（每条 8-18 字）。',
            },
            checked: { type: 'boolean', description: '是否达标，>=7.0 为 true。' },
          },
          required: ['key', 'labelZh', 'score', 'description', 'bullets', 'checked'],
        },
      },
      sentenceReviews: {
        type: 'array',
        description: '针对用户（我）说出的每一句话逐句复盘。',
        items: {
          type: 'object',
          properties: {
            turnId: { type: 'string', description: '该句在对话实录中的 turn id，原样回填。' },
            originalText: { type: 'string', description: '用户说出的原话。' },
            rating: { type: 'string', enum: ['good', 'improvable'], description: 'good 或 improvable' },
            reason: { type: 'string', description: '温柔的解析。' },
            suggestedRevision: { type: 'string', description: '自然改写示例。' },
          },
          required: ['turnId', 'originalText', 'rating', 'reason', 'suggestedRevision'],
        },
      },
    },
    required: [
      'overallScore',
      'narrativeSummary',
      'actionableAdvice',
      'dimensions',
      'sentenceReviews',
    ],
  },
};

const DIMENSION_ALIASES: Record<string, string> = {
  communication: 'Communication',
  沟通: 'Communication',
  沟通表达: 'Communication',
  表达: 'Communication',
  cooperation: 'Cooperation',
  合作: 'Cooperation',
  协作: 'Cooperation',
  assertion: 'Assertion',
  selfassertion: 'Assertion',
  主张: 'Assertion',
  自我主张: 'Assertion',
  control: 'Control',
  selfcontrol: 'Control',
  控制: 'Control',
  自我控制: 'Control',
  empathy: 'Empathy',
  同理心: 'Empathy',
  共情: 'Empathy',
};

const DIMENSION_LABEL_ZH: Record<string, string> = {
  Communication: '沟通',
  Cooperation: '合作',
  Assertion: '主张',
  Control: '控制',
  Empathy: '同理心',
};

const DIMENSION_ORDER = [
  'Communication',
  'Cooperation',
  'Assertion',
  'Control',
  'Empathy',
];

/**
 * The evaluate prompt asks the model to start actionableAdvice with "建议："
 * (PRD 5.5 / Figma report copy). Models sometimes drop that prefix, and the
 * frontend renders the string verbatim — so a bare sentence would appear in
 * the report without the label the design calls for. Normalise it here
 * instead of trusting the model to comply.
 */
function ensureAdvicePrefix(text: string): string {
  const t = text.trim();
  if (!t) return '建议：下次可以在回应时多加入一句自己的感受，让对话更有温度。';
  if (t.startsWith('建议：') || t.startsWith('建议:')) return t;
  return `建议：${t}`;
}

function normalizeDimensionKey(raw: unknown): string | null {
  const s = String(raw ?? '').trim();
  if (!s) return null;
  const lower = s.toLowerCase();
  if (DIMENSION_ALIASES[lower]) return DIMENSION_ALIASES[lower];
  const flat = lower.replace(/[_\-\s]/g, '');
  if (DIMENSION_ALIASES[flat]) return DIMENSION_ALIASES[flat];
  for (const [alias, target] of Object.entries(DIMENSION_ALIASES)) {
    if (/[^\x00-\x7f]/.test(alias) && s.includes(alias)) return target;
  }
  for (const key of DIMENSION_ORDER) {
    if (lower.includes(key.toLowerCase())) return key;
  }
  return null;
}

app.post('/api/evaluate', async (req, res) => {
  try {
    const {
      scenario,
      transcript,
      usedSemanticHint,
      usedContentHint,
      hintDurationSeconds,
    } = req.body as {
      scenario: ScenarioPayload;
      transcript: TranscriptTurn[];
      usedSemanticHint?: boolean;
      usedContentHint?: boolean;
      hintDurationSeconds?: number;
    };

    if (!scenario || !Array.isArray(transcript) || transcript.length === 0) {
      res.status(400).json({ error: '暂无足够的对话记录可用于生成评估报告。' });
      return;
    }

    const partnerName = scenario.partnerName?.trim() || scenario.relationship;
    const formattedTranscript = transcript
      .map((t, idx) => `[${idx}] (${t.id}) ${t.speaker === 'partner' ? partnerName : '我'}: ${t.text}`)
      .join('\n');

    const hintPenaltyNote =
      usedSemanticHint || usedContentHint
        ? `注意：用户在本次对话中开启了实时辅助（语义提示：${usedSemanticHint ? '开' : '关'}，内容提示：${usedContentHint ? '开' : '关'}，累计提示时长 ${hintDurationSeconds ?? 0} 秒），请在计算 10 分制总评与各维度分数时适度扣除辅助依赖分（约 0.4~1.0 分），并在叙事总结中温和说明。`
        : '用户全程未开启提示，独立完成了对话，请给予真实完整的表现评估。';

    const prompt = `
请作为基于 SSIS（Social Skills Improvement System）量表与 ABA 应用行为分析法（正向强化）的 ASD 成人社交评估专家，为以下对话生成评估报告。

【场景】
身份-主题-目的：${scenario.relationship}-${scenario.topic}-${scenario.purpose || '维系关系'}
对话人：${partnerName}（${scenario.partnerTraits || '常规社交对象'}）
${hintPenaltyNote}

【对话实录】
${formattedTranscript}

【输出规范（严格遵守 Figma 高保真报告与 PRD 5.4/5.5）】
1. 分数统一采用 **0.0 到 10.0 的十分制（保留一位小数，例如 7.8）**。
2. 零评判表述：只描述**行为**与**可执行的下一步**，不做任何评价。
   既不要负面词（“你这次说得不好”“你失败了”），
   也不要正面评价（“非常成功”“很棒”“表现出色”“这是一段成功的对话”）——
   后者同样是评判，一样禁止。写“表达清晰，内容积极”这种**描述性**表述即可。
3. 叙事总结（narrativeSummary）：自然语言概括整段对话双方的互动与用户的意图、策略。
4. SSIS 五维度（dimensions）：必须精确包含以下 5 个维度，key 使用英文且首字母大写：
   - Communication（沟通）
   - Cooperation（合作）
   - Assertion（主张）
   - Control（控制）
   - Empathy（同理心）
   每个维度给出 0.0~10.0 的小数分、简短自然语言评价 description、是否达标（checked: boolean，>=7.0 为 true），以及 3 条简短具体的行为要点 bullets（每条 8-18 字，例如“对话初始和应答频繁且恰当”、“表达清晰，内容积极”、“文字对话中体现了礼貌和尊重”）。
5. 可执行改进建议（actionableAdvice）：给出具体、可立即在下次尝试的下一步动作（以“建议：”开头）。
6. 逐句复盘（sentenceReviews）：针对“我”说出的每一句话，turnId 必须原样使用【对话实录】中该句括号里的 id，标注 rating（"good" 表现较好 或 "improvable" 有提升空间）、温柔的解析 reason、以及自然改写示例 suggestedRevision。
`;

    const parsed = await generateJsonWithRetry<Record<string, unknown>>({
      prompt,
      responseSchema: EVALUATE_SCHEMA,
      maxTokens: 2600,
      temperature: 0.4,
      timeoutMs: TIMEOUT_EVALUATE,
    });

    const rawDims = Array.isArray(parsed.dimensions) ? parsed.dimensions : [];
    const byKey = new Map<string, Record<string, unknown>>();
    for (const item of rawDims) {
      if (!item || typeof item !== 'object') continue;
      const rec = item as Record<string, unknown>;
      const key = normalizeDimensionKey(rec.key);
      if (!key || byKey.has(key)) continue;
      byKey.set(key, rec);
    }

    const overallScore = clampScore(parsed.overallScore);
    const dimensions = DIMENSION_ORDER.map((key) => {
      const rec = byKey.get(key);
      const score = rec ? clampScore(rec.score) : overallScore;
      const bullets = strArray(rec?.bullets);
      return {
        key,
        labelZh: str(rec?.labelZh) || DIMENSION_LABEL_ZH[key],
        score,
        description: str(rec?.description, '本维度表现平稳自然。'),
        bullets: bullets.length > 0 ? bullets : [str(rec?.description, '表达清晰，内容积极')],
        // 达标判定以 score 为准，不信任模型给的 checked。
        // 模型与后端各判一次会不一致（模型可能给 6.8 分却标 checked: true），
        // 而达标阈值 7.0 是产品定义（PRD 5.4），必须由服务端统一裁定。
        checked: score >= 7,
      };
    });

    const rawReviews = Array.isArray(parsed.sentenceReviews) ? parsed.sentenceReviews : [];
    const userTurns = transcript.filter((t) => t.speaker === 'user');
    const usedTurnIds = new Set<string>();
    const sentenceReviews = rawReviews
      .filter((r): r is Record<string, unknown> => !!r && typeof r === 'object')
      .map((r) => {
        let turnId = str(r.turnId);
        const originalText = str(r.originalText);
        if (!turnId || !transcript.some((t) => t.id === turnId)) {
          const matched =
            userTurns.find((t) => originalText && t.text === originalText) ||
            userTurns.find((t) => turnId && t.text === turnId) ||
            userTurns.find((t) => originalText && t.text.includes(originalText)) ||
            userTurns.find((t) => !usedTurnIds.has(t.id));
          if (matched) turnId = matched.id;
        }
        if (turnId) usedTurnIds.add(turnId);
        const ratingRaw = str(r.rating, 'good').toLowerCase();
        const rating = ratingRaw === 'improvable' ? 'improvable' : 'good';
        return {
          turnId,
          originalText:
            originalText ||
            str(transcript.find((t) => t.id === turnId)?.text),
          rating,
          reason: str(r.reason, '这句表达很自然。'),
          suggestedRevision: str(r.suggestedRevision, '可以再补充一点具体的感受。'),
        };
      })
      .filter((r) => r.turnId);

    res.json({
      overallScore,
      narrativeSummary: str(
        parsed.narrativeSummary,
        '这场对话完成了自然的寒暄与回应，整体表达清晰、礼貌得体。'
      ),
      actionableAdvice: ensureAdvicePrefix(
        str(
          parsed.actionableAdvice,
          '下次可以在回应时多加入一句自己的感受，让对话更有温度。'
        )
      ),
      dimensions,
      sentenceReviews,
    });
  } catch (error) {
    const formatted = formatReadableError(error, '生成评估报告失败');
    res.status(formatted.status).json({ error: formatted.message });
  }
});

// ---------------------------------------------------------------------------
// API: records — server-side fallback storage for the growth record.
//
// The browser's localStorage stays the primary store (it is fast, offline
// capable, and matches the PRD's "本地优先存储" requirement). These endpoints
// are the mirror that makes the history survive a device change and gives
// the user a recovery path when a local write fails.
//
// Records are namespaced per device. The client sends an opaque random
// device id in a header; the server hashes it with a salt before it reaches
// the database, so one device cannot read another's rows.
//
// See records_store.ts for the privacy rationale.
// ---------------------------------------------------------------------------

/** Header the client sends its opaque device id in. */
const DEVICE_ID_HEADER = 'x-easeit-device-id';

function deviceIdFrom(req: express.Request): string {
  const raw = req.get(DEVICE_ID_HEADER) || '';
  // The client generates 32 hex chars; anything wildly outside that is a
  // probe or a mistake, and an empty id must not fall back to "all devices".
  if (!/^[A-Za-z0-9_-]{8,64}$/.test(raw)) return '';
  return raw;
}

app.get('/api/records', (req, res) => {
  const deviceId = deviceIdFrom(req);
  if (!deviceId) {
    res.status(400).json({ error: '缺少设备标识，无法读取记录。' });
    return;
  }
  try {
    res.json({ records: listRecords(deviceId) });
  } catch (error) {
    res.status(500).json({ error: '读取记录失败，请稍后重试。' });
  }
});

app.post('/api/records', (req, res) => {
  const deviceId = deviceIdFrom(req);
  if (!deviceId) {
    res.status(400).json({ error: '缺少设备标识，无法保存记录。' });
    return;
  }
  const body = req.body as { record?: unknown };
  if (!body?.record) {
    res.status(400).json({ error: '缺少记录内容。' });
    return;
  }
  try {
    const stored = putRecord(deviceId, body.record);
    if (!stored) {
      res.status(400).json({ error: '记录格式不正确，未能保存。' });
      return;
    }
    res.json({ ok: true, record: stored });
  } catch (error) {
    res.status(500).json({ error: '保存记录失败，请稍后重试。' });
  }
});

/** Star/unstar a record without re-uploading the whole payload. */
app.patch('/api/records/:id', (req, res) => {
  const deviceId = deviceIdFrom(req);
  if (!deviceId) {
    res.status(400).json({ error: '缺少设备标识，无法更新记录。' });
    return;
  }
  const starred = (req.body as { starred?: unknown })?.starred;
  if (typeof starred !== 'boolean') {
    res.status(400).json({ error: '缺少 starred 字段。' });
    return;
  }
  try {
    const ok = setStarred(deviceId, req.params.id, starred);
    if (!ok) {
      res.status(404).json({ error: '未找到该记录。' });
      return;
    }
    res.json({ ok: true });
  } catch (error) {
    res.status(500).json({ error: '更新记录失败，请稍后重试。' });
  }
});

app.delete('/api/records/:id', (req, res) => {
  const deviceId = deviceIdFrom(req);
  if (!deviceId) {
    res.status(400).json({ error: '缺少设备标识，无法删除记录。' });
    return;
  }
  try {
    const ok = deleteRecord(deviceId, req.params.id);
    if (!ok) {
      res.status(404).json({ error: '未找到该记录。' });
      return;
    }
    // Fold the WAL so a deleted conversation's text does not linger on disk.
    checkpoint();
    res.json({ ok: true });
  } catch (error) {
    res.status(500).json({ error: '删除记录失败，请稍后重试。' });
  }
});

// ---------------------------------------------------------------------------
// Health endpoint (used for deployment verification; the old FastAPI app has
// its own /api/health — this one lives under the /v2/ prefix).
// ---------------------------------------------------------------------------
app.get('/api/health', (_req, res) => {
  res.json({
    ok: true,
    provider: API_KEY ? 'siliconflow' : 'offline',
    base: API_BASE,
    models: { primary: MODEL_PRIMARY, fallback: MODEL_FALLBACK },
    records: { stored: countAll() },
  });
});

async function startServer() {
  const isProd = process.env.NODE_ENV === 'production';

  if (!isProd) {
    const { createServer: createViteServer } = await import('vite');
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  } else {
    const distPath = path.resolve(__dirname, 'dist');
    if (fs.existsSync(distPath)) {
      app.use(express.static(distPath));
      app.get('*', (_req, res) => {
        res.sendFile(path.join(distPath, 'index.html'));
      });
    }
  }

  app.listen(PORT, '0.0.0.0', () => {
    console.log(`Easeit server listening on http://0.0.0.0:${PORT}`);
  });
}

// Only auto-start when executed directly. Importing this module (e.g. from the
// contract-check tool) must not bind a port.
const invokedDirectly =
  process.argv[1] &&
  path.resolve(process.argv[1]) === path.resolve(fileURLToPath(import.meta.url));

if (invokedDirectly) {
  startServer();
}
