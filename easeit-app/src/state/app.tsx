/**
 * 全局状态：6 段流程状态机（对应 交互逻辑说明.md 的 P1/P1a/P2/P3/P5/P6）。
 * 数据源优先走真实 API，失败自动回退到本地演示数据（保证离线可完整演示）。
 */

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
  type ReactNode,
} from 'react'
import {
  DEMO_DIALOG,
  DEMO_RECORDS,
  DEMO_REPORT,
  DEMO_SCENARIO,
  type RecordItem,
  type Scenario,
  type Utterance,
} from '../data/model'

export type Stage = 'setup' | 'train' | 'report' | 'review' | 'practice'

export interface Report {
  total: number
  /** 评分可信度标记（F2.7：开启提示会拉低评估真实性） */
  hintsOn: boolean
  hintCount: number
  summary: string
  dimensions: { key: string; score: number; text: string }[]
  advice: string
  /** 逐句复盘标注（后端按 seq 返回，前端回填到对应消息） */
  utterances?: {
    seq: number
    label: 'good' | 'improvable' | 'neutral'
    suggestion?: string
    dimension?: string
  }[]
  /** 肯定标签云（Figma 报告页 14–20 条） */
  praise?: string[]
  /** 每个维度一句肯定 */
  dimension_praise?: Record<string, string>
}

interface AppState {
  scenario: Scenario
  dialog: Utterance[]
  records: RecordItem[]
  /** 双提示开关（PRD F2.7：两个独立开关） */
  semanticHint: boolean
  contentHint: boolean
  /** 提示累计计时（秒，PRD F2.8） */
  hintSeconds: number
  /** 是否使用真实后端 */
  online: boolean
  loading: boolean
  report: Report
}

interface AppApi extends AppState {
  setScenario: (s: Scenario) => void
  /** 开始新场景：重置对话并放入对方开场白 */
  startScenario: (s: Scenario) => void
  setSemanticHint: (v: boolean) => void
  setContentHint: (v: boolean) => void
  /** 支持直接赋值或函数式更新（避免闭包旧值覆盖新追加的消息） */
  setDialog: (d: Utterance[] | ((prev: Utterance[]) => Utterance[])) => void
  setRecords: (r: RecordItem[]) => void
  /** 请求对方回复，失败回退 mock */
  requestReply: (input: string) => Promise<Utterance>
  /** 请求评估报告 */
  requestReport: () => Promise<void>
  /** 实战辅助：3-4 秒延迟后给提示 */
  requestAssist: (input: string) => Promise<{ meaning: string; keywords: string[] } | null>
}

const Ctx = createContext<AppApi | null>(null)

export function useApp() {
  const v = useContext(Ctx)
  if (!v) throw new Error('useApp must be used inside <AppProvider>')
  return v
}

/* ------------------------------------------------------------------ API */

const API_BASE = '/api'

/** 各链路的超时预算（毫秒）：
 *  - reply/assist 要求 3–4s 内出结果，给 20s 余量；
 *  - report 是 SSIS 五维长结构化推理，实测 14s，波动可到 30s+，
 *    必须给足预算，否则 AbortController 触发后前端会静默退回 demo 分数。 */
const TIMEOUT = {
  chat: 20000,
  assist: 20000,
  report: 90000,
} as const

async function post<T>(
  path: string,
  body: unknown,
  timeoutMs: number = 20000,
): Promise<T> {
  const ctrl = new AbortController()
  const timer = setTimeout(() => ctrl.abort(), timeoutMs)
  try {
    const res = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
      signal: ctrl.signal,
    })
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    return (await res.json()) as T
  } finally {
    clearTimeout(timer)
  }
}

/* ------------------------------------------------------- 本地 mock 回退 */

function mockReply(input: string, seq: number): Utterance {
  const bank: { content: string; mood: string; imply: string }[] = [
    {
      content: '我也是这么想的，不过我这周排期有点满。',
      mood: '平静',
      imply: '她在认同你的观点，同时在解释自己的难处，可以顺势问问能不能换时间。',
    },
    {
      content: '嗯嗯，那你先忙，回头我们再聊。',
      mood: '期待',
      imply: '她想先结束这一轮，但留了话头，之后可以再约。',
    },
    {
      content: '这样啊，那我把具体方案发你邮箱吧。',
      mood: '平静',
      imply: '她接受了这个安排，接下来需要你给出可执行的交付物。',
    },
  ]
  const b = bank[(seq - 1) % bank.length]
  return {
    id: `u-local-${Date.now()}`,
    seq,
    speaker: 'peer',
    content: b.content,
    mood: b.mood,
    coach: {
      imply: b.imply,
      say: { head: '把你的想法落到具体行动上', keywords: ['时间', '方案', '确认'] },
    },
    feedback: { label: 'neutral' },
    t: 0,
  }
}

/* ------------------------------------------------------------- Provider */

export function AppProvider({ children }: { children: ReactNode }) {
  const [state, setState] = useState<AppState>({
    scenario: DEMO_SCENARIO,
    dialog: DEMO_DIALOG,
    records: DEMO_RECORDS,
    semanticHint: false,
    contentHint: false,
    hintSeconds: 0,
    online: false,
    loading: false,
    report: DEMO_REPORT,
  })

  const seqRef = useRef(DEMO_DIALOG.length)

  /* 启动时探测后端是否可用，并拉取历史记录 */
  useEffect(() => {
    let cancelled = false
    ;(async () => {
      try {
        const res = await fetch(`${API_BASE}/health`, { method: 'GET' })
        if (!cancelled && res.ok) {
          const d = await res.json().catch(() => ({}))
          setState((s) => ({ ...s, online: d?.provider === 'live' }))
        }
      } catch {
        /* 离线：保持 demo 模式 */
      }
      /* 历史记录（Figma 首页「复盘解析」区块） */
      try {
        const res = await fetch(`${API_BASE}/records`, { method: 'GET' })
        if (!cancelled && res.ok) {
          const d = await res.json().catch(() => ({}))
          if (Array.isArray(d?.records) && d.records.length) {
            setState((s) => ({ ...s, records: d.records as RecordItem[] }))
          }
        }
      } catch {
        /* 忽略：保留 demo 记录 */
      }
    })()
    return () => {
      cancelled = true
    }
  }, [])

  /* 提示计时器：仅在任一开关打开时累加（F2.8） */
  useEffect(() => {
    if (!state.semanticHint && !state.contentHint) return
    const t = setInterval(() => {
      setState((s) => ({ ...s, hintSeconds: s.hintSeconds + 1 }))
    }, 1000)
    return () => clearInterval(t)
  }, [state.semanticHint, state.contentHint])

  const setScenario = useCallback((scenario: Scenario) => {
    setState((s) => ({ ...s, scenario, dialog: [] }))
  }, [])

  /**
   * 开始新场景时：保留开场白（对方的第一句），清掉后续对话。
   * PRD F1.2 要求模拟以对方发起的真实开场，用户才有可回应的内容。
   */
  const startScenario = useCallback((scenario: Scenario) => {
    const opener: Utterance[] = [
      {
        id: `u-open-${Date.now()}`,
        seq: 1,
        speaker: 'peer',
        content: DEMO_DIALOG[0].content,
        mood: DEMO_DIALOG[0].mood,
        coach: DEMO_DIALOG[0].coach,
        feedback: { label: 'neutral' },
        t: 0,
      },
    ]
    setState((s) => ({ ...s, scenario, dialog: opener }))
  }, [])

  const setSemanticHint = useCallback((semanticHint: boolean) => {
    setState((s) => ({ ...s, semanticHint }))
  }, [])

  const setContentHint = useCallback((contentHint: boolean) => {
    setState((s) => ({ ...s, contentHint }))
  }, [])

  const setDialog = useCallback(
    (d: Utterance[] | ((prev: Utterance[]) => Utterance[])) => {
      setState((s) => ({
        ...s,
        dialog: typeof d === 'function' ? d(s.dialog) : d,
      }))
    },
    [],
  )

  const setRecords = useCallback((records: RecordItem[]) => {
    setState((s) => ({ ...s, records }))
  }, [])

  const requestReply = useCallback(
    async (input: string): Promise<Utterance> => {
      seqRef.current += 1
      const seq = seqRef.current
      try {
        const d = await post<{ content: string; mood?: string; imply?: string; keywords?: string[] }>(
          '/chat/reply',
          { scenario: state.scenario, input, seq },
          TIMEOUT.chat,
        )
        setState((s) => ({ ...s, online: true }))
        return {
          id: `u-${Date.now()}`,
          seq,
          speaker: 'peer',
          content: d.content,
          mood: d.mood ?? '平静',
          coach: {
            imply: d.imply,
            say: d.keywords?.length
              ? { head: '把你的想法落到具体行动上', keywords: d.keywords }
              : undefined,
          },
          feedback: { label: 'neutral' },
          t: 0,
        }
      } catch {
        setState((s) => ({ ...s, online: false }))
        return mockReply(input, seq)
      }
    },
    [state.scenario],
  )

  const requestReport = useCallback(async () => {
    setState((s) => ({ ...s, loading: true }))
    try {
      const d = await post<{
        total: number
        summary: string
        dimensions: { key: string; score: number; text: string }[]
        advice: string
        utterances?: {
          seq: number
          label: 'good' | 'improvable' | 'neutral'
          suggestion?: string
          dimension?: string
        }[]
        praise?: string[]
        dimension_praise?: Record<string, string>
      }>('/report', { scenario: state.scenario, dialog: state.dialog }, TIMEOUT.report)

      // 把后端的逐句标注回填到对应消息。
      // 后端按对话数组顺序（1-based）标注，前端这里按数组下标匹配，
      // 不能用 u.seq —— 前端 seq 字段来自不同来源（开白 1 / 用户 dialog.length+1 /
      // 对方 seqRef），与数组下标并不一致。
      const byIndex = new Map((d.utterances ?? []).map((u) => [u.seq - 1, u]))

      setState((s) => ({
        ...s,
        loading: false,
        online: true,
        report: { ...DEMO_REPORT, ...d },
        dialog: s.dialog.map((u, i) => {
          const f = byIndex.get(i)
          if (!f) return u
          return {
            ...u,
            feedback: {
              label: f.label,
              suggestion: f.suggestion || undefined,
              dimension: f.dimension || undefined,
            },
          }
        }),
      }))
    } catch (err) {
      // 报告链路失败时保留 demo 兜底，但标记 offline，界面会提示用户
      console.warn('[easeit] report request failed:', err)
      setState((s) => ({ ...s, loading: false, online: false }))
    }
  }, [state.scenario, state.dialog])

  const requestAssist = useCallback(
    async (input: string) => {
      try {
        const d = await post<{ meaning: string; keywords: string[] }>('/assist', {
          scenario: state.scenario,
          input,
        }, TIMEOUT.assist)
        setState((s) => ({ ...s, online: true }))
        return d
      } catch {
        setState((s) => ({ ...s, online: false }))
        return null
      }
    },
    [state.scenario],
  )

  const value = useMemo<AppApi>(
    () => ({
      ...state,
      setScenario,
      startScenario,
      setSemanticHint,
      setContentHint,
      setDialog,
      setRecords,
      requestReply,
      requestReport,
      requestAssist,
    }),
    [
      state,
      setScenario,
      startScenario,
      setSemanticHint,
      setContentHint,
      setDialog,
      setRecords,
      requestReply,
      requestReport,
      requestAssist,
    ],
  )

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
