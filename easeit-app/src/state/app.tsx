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
  presetOpener,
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

/** 五维时间序列（记录页雷达图 + 趋势） */
export interface Trend {
  series: Record<string, number[]>
  latest: Record<string, number>
  count: number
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
  /** 五维成长趋势（来自 /api/trend） */
  trend: Trend
  /** 举一反三：本轮要聚焦的句子 id（PRD F4） */
  focusIds: string[]
  /** 举一反三：聚焦句原文快照（跨轮次保留，避免对话被替换后丢失） */
  focusUtts: Utterance[]
  /** 本次训练是否已存档（避免重复写库） */
  saved: boolean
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
  /** 等待开场白生成完成（发送前调用，保证对话顺序） */
  awaitOpener: () => Promise<void>
  /** 开场白是否还在生成中（训练页显示「对方正在开口…」气泡） */
  openerLoading: boolean
  /** 请求评估报告；返回标注后的对话（失败返回 null） */
  requestReport: () => Promise<{ dialog: Utterance[]; report: Report } | null>
  /** 把本次训练存进历史记录（结束对话后调用） */
  saveRecord: (reportOverride?: Report) => Promise<RecordItem | null>
  /** 刷新五维趋势 */
  refreshTrend: () => Promise<void>
  /** 设置举一反三的聚焦句 */
  setFocusIds: (ids: string[]) => void
  /** 设置举一反三的聚焦句（带原文快照） */
  setFocus: (utts: Utterance[]) => void
  /**
   * 实战辅助：请求提示。
   * @param input 我想说的内容（训练页为空）
   * @param utterance 对方刚说的话 —— 实战页从实时转写里取
   */
  requestAssist: (
    input: string,
    utterance?: string,
  ) => Promise<{ meaning: string; keywords: string[] } | null>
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
 *    必须给足预算，否则 AbortController 触发后前端会静默退回 demo 分数。
 *  - chat 走一次 JSON 调用（content/mood/imply/keywords 一起出），
 *    实测 SiliconFlow 上 DeepSeek-V3.2 要 7–18s，波动偶尔到 30s，
 *    原来的 20s 会超时回退到本地 mock —— 用户就永远看到「那几句」罐头话。
 *    给到 45s：e2e 断言单次回复 < 50s，仍留有余量。 */
const TIMEOUT = {
  chat: 45000,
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

/**
 * 本地 mock 回退：后端不可用（离线 / 超时 / 5xx）时用。
 *
 * 关键点：**必须跟当前场景挂钩**。原来的三句罐头话（"我也是这么想的…"）
 * 与场景完全无关，用户换了场景进去看到的还是那几句 —— 这正是
 * 「自定义训练进去永远是那几句」的一半原因。
 * 这里从场景的主题 / 目的 / 关系里取词，让兜底话也贴着场景走。
 */
function mockReply(_input: string, seq: number, scenario: Scenario): Utterance {
  const topic = (scenario.topic || '').trim()
  const topicHead = topic.replace(/[。！？.!?]/g, '').slice(0, 12) || '这件事'
  const purpose = scenario.purpose || '维系关系'

  const bank: { content: string; mood: string; imply: string }[] = [
    {
      content: `这个${topicHead}的事，你打算怎么处理？`,
      mood: '平静',
      imply: `对方在问你对「${topicHead}」的打算，可以顺着说出你的具体想法。`,
    },
    {
      content: `我这边对${topicHead}还有点顾虑，你是怎么想的？`,
      mood: '疑惑',
      imply: '对方想先听你的态度，再决定怎么回应。',
    },
    {
      content: `行，那就按你说的来，${topicHead}我们再细聊。`,
      mood: '平静',
      imply: '对方先接受了，接下来要给出可执行的细节。',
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
      say: { head: `把你的想法落到${purpose}上`, keywords: ['时间', '方案', '确认'] },
    },
    feedback: { label: 'neutral' },
    t: 0,
  }
}

/**
 * 本地开场白兜底（后端不可用时用）。
 * 同样必须贴着场景：预设场景有策划好的开场白；自定义场景没有，
 * 就用主题拼一句，保证用户看到的不是「太登对了」。
 */
function mockOpener(scenario: Scenario): { content: string; mood: string; imply: string } {
  const preset = presetOpener(scenario.id)
  if (preset) return preset
  const topic = (scenario.topic || '').trim().replace(/[。！？.!?]/g, '')
  const topicHead = topic.slice(0, 14) || '我们这次要聊的事'
  return {
    content: `说到${topicHead}，我正好想跟你聊聊。`,
    mood: '平静',
    imply: `对方主动提起「${topicHead}」，等你接话。`,
  }
}

/* ------------------------------------------------------------- Provider */

/** 会话持久化：刷新页面不丢对话/场景/报告（PRD §10 本地优先） */
const SESSION_KEY = 'easeit.session.v1'

interface PersistedSession {
  scenario: Scenario
  dialog: Utterance[]
  report: Report
  semanticHint: boolean
  contentHint: boolean
  hintSeconds: number
  focusIds: string[]
  focusUtts: Utterance[]
  saved: boolean
}

function loadSession(): Partial<PersistedSession> | null {
  try {
    const raw = localStorage.getItem(SESSION_KEY)
    if (!raw) return null
    const d = JSON.parse(raw)
    return d && typeof d === 'object' ? d : null
  } catch {
    return null
  }
}

function persistSession(s: AppState) {
  try {
    const payload: PersistedSession = {
      scenario: s.scenario,
      dialog: s.dialog,
      report: s.report,
      semanticHint: s.semanticHint,
      contentHint: s.contentHint,
      hintSeconds: s.hintSeconds,
      focusIds: s.focusIds,
      focusUtts: s.focusUtts,
      saved: s.saved,
    }
    localStorage.setItem(SESSION_KEY, JSON.stringify(payload))
  } catch {
    /* 隐私模式/配额不足：忽略，不影响主流程 */
  }
}

export function AppProvider({ children }: { children: ReactNode }) {
  const restored = useMemo(() => loadSession(), [])
  const [state, setState] = useState<AppState>(() => ({
    scenario: restored?.scenario ?? DEMO_SCENARIO,
    dialog: restored?.dialog ?? DEMO_DIALOG,
    records: DEMO_RECORDS,
    semanticHint: restored?.semanticHint ?? false,
    contentHint: restored?.contentHint ?? false,
    hintSeconds: restored?.hintSeconds ?? 0,
    online: false,
    loading: false,
    report: restored?.report ?? DEMO_REPORT,
    trend: { series: {}, latest: {}, count: 0 },
    focusIds: restored?.focusIds ?? [],
    focusUtts: restored?.focusUtts ?? [],
    saved: restored?.saved ?? false,
  }))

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
          if (Array.isArray(d?.records)) {
            setState((s) => ({
              ...s,
              // 后端有真实记录就用真实的；没有才用演示记录占位
              records: d.records.length ? (d.records as RecordItem[]) : DEMO_RECORDS,
            }))
          }
        }
      } catch {
        /* 忽略：保留 demo 记录 */
      }
      /* 五维趋势 */
      try {
        const res = await fetch(`${API_BASE}/trend`, { method: 'GET' })
        if (!cancelled && res.ok) {
          const d = await res.json().catch(() => ({}))
          if (d && typeof d === 'object' && 'series' in d) {
            setState((s) => ({ ...s, trend: d as Trend }))
          }
        }
      } catch {
        /* 忽略 */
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

  /* 会话持久化：状态变化后写入 localStorage */
  useEffect(() => {
    persistSession(state)
  }, [
    state.scenario,
    state.dialog,
    state.report,
    state.semanticHint,
    state.contentHint,
    state.hintSeconds,
    state.focusIds,
    state.focusUtts,
    state.saved,
  ])

  const setScenario = useCallback((scenario: Scenario) => {
    setState((s) => ({ ...s, scenario, dialog: [], saved: false }))
  }, [])

  /** 开场白是否还在加载中（训练页据此显示「对方正在开口…」气泡） */
  const [openerLoading, setOpenerLoading] = useState(false)
  /** 开场白是否仍在等待（自定义场景才为 true） */
  const openerPendingRef = useRef(false)
  /** 开场白加载完成的信号 —— TrainPage 发送前 await 它，保证顺序不乱 */
  const openerPromiseRef = useRef<Promise<void> | null>(null)
  /** 当前场景的镜像 —— 用来判断异步返回的开场白是不是已经过期 */
  const scenarioRef = useRef(state.scenario)
  scenarioRef.current = state.scenario

  /**
   * 拉取/生成自定义场景的开场白。
   * 成功后替换掉对话里那条占位开场白（seq 1），失败则用本地按主题拼的兜底句。
   */
  const fetchOpener = useCallback(async (scenario: Scenario) => {
    setOpenerLoading(true)
    // 竞态守卫：生成期间用户可能已经切到别的场景了，
    // 这时旧场景的开场白回来就不能再写进对话了。
    const isStale = () => scenarioRef.current.id !== scenario.id
    try {
      const d = await post<{ content: string; mood?: string; imply?: string }>(
        '/chat/opener',
        { scenario },
        TIMEOUT.chat,
      )
      const content = (d.content || '').trim()
      if (content) {
        if (isStale()) return
        setState((s) => ({
          ...s,
          online: true,
          dialog: s.dialog.map((u, i) =>
            i === 0 && u.speaker === 'peer'
              ? {
                  ...u,
                  content,
                  mood: d.mood ?? '平静',
                  coach: d.imply
                    ? {
                        imply: d.imply,
                        say: { head: '顺着对方的话接下去', keywords: ['好奇', '细节'] },
                      }
                    : u.coach,
                }
              : u,
          ),
        }))
        return
      }
      throw new Error('empty opener')
    } catch {
      // 后端不可用：用本地按场景拼的兜底开场白（仍然不是「太登对了」）
      if (isStale()) return
      const fb = mockOpener(scenario)
      setState((s) => ({
        ...s,
        dialog: s.dialog.map((u, i) =>
          i === 0 && u.speaker === 'peer'
            ? {
                ...u,
                content: fb.content,
                mood: fb.mood,
                coach: { imply: fb.imply, say: { head: '顺着对方的话接下去', keywords: ['好奇', '细节'] } },
              }
            : u,
        ),
      }))
    } finally {
      if (!isStale()) {
        setOpenerLoading(false)
        openerPendingRef.current = false
      }
    }
  }, [])

  /**
   * 等待开场白加载完成 —— 训练页发消息前先 await 它。
   * 这样「用户先说话、开场白后到」也不会把顺序弄乱或把用户那句话丢掉。
   */
  const awaitOpener = useCallback(async (): Promise<void> => {
    const p = openerPromiseRef.current
    if (p) {
      await p
      return
    }
    if (!openerPendingRef.current) return
    // 没有登记 promise（老路径）：等 loading 结束即可
    while (openerPendingRef.current) {
      await new Promise((r) => setTimeout(r, 120))
    }
  }, [])

  /**
   * 刷新恢复守卫：会话持久化到 localStorage，如果在「开场白还在生成」的窗口里
   * 刷新了页面，恢复出来的对话会是一条**空内容**的开场白（甚至空数组）。
   * 这里检测到这种情况就重新拉一次开场白，避免用户对着空白训练页。
   */
  useEffect(() => {
    if (restored?.scenario === undefined) return
    const d = restored.dialog
    const needOpener =
      !d || d.length === 0 || (d[0]?.speaker === 'peer' && !d[0]?.content?.trim())
    if (!needOpener) return
    const scenario = restored.scenario
    const preset = presetOpener(scenario.id)
    if (preset) {
      // 预设场景：直接补上策划开场白，不用网络
      setState((s) => ({
        ...s,
        dialog: [
          {
            id: `u-open-${Date.now()}`,
            seq: 1,
            speaker: 'peer',
            content: preset.content,
            mood: preset.mood,
            coach: {
              imply: preset.imply,
              say: { head: '顺着对方的话接下去', keywords: ['好奇', '细节'] },
            },
            feedback: { label: 'neutral' },
            t: 0,
          },
        ],
      }))
      return
    }
    // 自定义场景：重新生成开场白
    openerPendingRef.current = true
    const p = fetchOpener(scenario)
    openerPromiseRef.current = p
    void p.finally(() => {
      if (openerPromiseRef.current === p) openerPromiseRef.current = null
    })
    // 只在挂载时跑一次
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  /**
   * 开始新场景时：放一个**开场白**（对方的第一句），清掉后续对话。
   * PRD F1.2 要求模拟以对方发起的真实开场，用户才有可回应的内容。
   *
   * 以前这里硬编码 DEMO_DIALOG[0].content（「太登对了」），不管什么场景
   * 进去都是这一句 —— 用户报的就是「自定义训练进去永远是太登对了这几句」。
   * 现在分两条路：
   *   · 预设场景 → 用 model.ts 里策划好的开场白（立即可见，不依赖网络）；
   *   · 自定义场景 → 走后端 /api/chat/opener 生成一句紧扣主题的开场白，
   *     网络不通时退回本地按主题拼的兜底句。
   */
  const startScenario = useCallback((scenario: Scenario) => {
    const preset = presetOpener(scenario.id)
    // 预设：立刻把策划开场白放进对话
    // 自定义：先放一个占位开场白，等后端生成好再替换（内容由 fetchOpener 负责）
    const opener: Utterance[] = [
      {
        id: `u-open-${Date.now()}`,
        seq: 1,
        speaker: 'peer',
        content: preset?.content ?? '',
        mood: preset?.mood ?? '平静',
        coach: preset
          ? { imply: preset.imply, say: { head: '顺着对方的话接下去', keywords: ['好奇', '细节'] } }
          : undefined,
        feedback: { label: 'neutral' },
        t: 0,
      },
    ]
    // 新场景 = 新的一次训练：重置存档标记与聚焦句，允许再次落库
    setState((s) => ({
      ...s,
      scenario,
      dialog: opener,
      saved: false,
      focusIds: [],
      focusUtts: [],
      report: DEMO_REPORT,
    }))
    seqRef.current = 1
    openerPendingRef.current = !preset
    if (!preset) {
      // 登记 promise，训练页发送前 await 它 —— 保证「开场白在前、用户发言在后」
      const p = fetchOpener(scenario)
      openerPromiseRef.current = p
      void p.finally(() => {
        if (openerPromiseRef.current === p) openerPromiseRef.current = null
      })
    } else {
      openerPromiseRef.current = null
    }
  }, [fetchOpener])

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

  const setFocusIds = useCallback((focusIds: string[]) => {
    setState((s) => ({ ...s, focusIds }))
  }, [])

  const setFocus = useCallback((utts: Utterance[]) => {
    setState((s) => ({ ...s, focusIds: utts.map((u) => u.id), focusUtts: utts }))
  }, [])

  const requestReply = useCallback(
    async (input: string): Promise<Utterance> => {
      seqRef.current += 1
      const seq = seqRef.current
      try {
        const d = await post<{ content: string; mood?: string; imply?: string; keywords?: string[] }>(
          '/chat/reply',
          {
            scenario: state.scenario,
            input,
            seq,
            // 把最近几轮带上，后端才能保持角色一致性与上下文连贯
            history: state.dialog.slice(-8).map((u) => ({
              speaker: u.speaker,
              content: u.content,
              mood: u.mood ?? null,
            })),
          },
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
        return mockReply(input, seq, state.scenario)
      }
    },
    [state.scenario],
  )

  const requestReport = useCallback(async (): Promise<{ dialog: Utterance[]; report: Report } | null> => {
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

      // 先算出标注后的对话，再一次性写回 state —— 这样调用方拿到的返回值
      // 与页面显示的是同一份数据（举一反三要靠它抓「待改进」的句子）。
      const annotated = state.dialog.map((u, i) => {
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
      })

      const merged: Report = { ...DEMO_REPORT, ...d }
      setState((s) => ({
        ...s,
        loading: false,
        online: true,
        report: merged,
        dialog: annotated,
      }))
      return { dialog: annotated, report: merged }
    } catch (err) {
      // 报告链路失败时保留 demo 兜底，但标记 offline，界面会提示用户
      console.warn('[easeit] report request failed:', err)
      setState((s) => ({ ...s, loading: false, online: false }))
      return null
    }
  }, [state.scenario, state.dialog])

  const requestAssist = useCallback(
    async (input: string, utterance?: string) => {
      try {
        const d = await post<{ meaning: string; keywords: string[] }>('/assist', {
          scenario: state.scenario,
          input,
          // 实战页传入对方刚说的话；训练页回退到对话里的最后一句
          utterance:
            utterance ??
            state.dialog.filter((u) => u.speaker === 'peer').slice(-1)[0]?.content ??
            '',
        }, TIMEOUT.assist)
        setState((s) => ({ ...s, online: true }))
        return d
      } catch {
        setState((s) => ({ ...s, online: false }))
        return null
      }
    },
    [state.scenario, state.dialog],
  )

  /** 把本次训练存进历史记录（结束对话 → 报告之后调用） */
  const saveRecord = useCallback(
    async (reportOverride?: Report): Promise<RecordItem | null> => {
      if (state.saved) return null
      const rep = reportOverride ?? state.report
      const moods = state.dialog
        .filter((u) => u.speaker === 'peer' && u.mood)
        .map((u) => u.mood as string)
      try {
        const d = await post<{ record: RecordItem; records: RecordItem[] }>(
          '/records',
          {
            scenario: state.scenario,
            score: rep.total,
            summary: rep.summary,
            advice: rep.advice,
            moods,
            dimensions: rep.dimensions.map((x) => ({
              key: x.key,
              score: x.score,
            })),
            dialog: state.dialog.map((u) => ({
              speaker: u.speaker,
              content: u.content,
              mood: u.mood ?? null,
            })),
          },
          15000,
        )
        setState((s) => ({
          ...s,
          saved: true,
          records: d.records?.length ? d.records : s.records,
        }))
        // 立刻刷新趋势，让记录页雷达图反映最新一次训练
        try {
          const tr = await fetch(`${API_BASE}/trend`, { method: 'GET' })
          if (tr.ok) {
            const td = await tr.json().catch(() => null)
            if (td && typeof td === 'object' && 'series' in td) {
              setState((s) => ({ ...s, trend: td as Trend }))
            }
          }
        } catch {
          /* 忽略 */
        }
        return d.record ?? null
      } catch (err) {
        console.warn('[easeit] save record failed:', err)
        return null
      }
    },
    [state.scenario, state.dialog, state.report, state.saved],
  )

  const refreshTrend = useCallback(async () => {
    try {
      const res = await fetch(`${API_BASE}/trend`, { method: 'GET' })
      if (!res.ok) return
      const d = await res.json().catch(() => ({}))
      if (d && typeof d === 'object' && 'series' in d) {
        setState((s) => ({ ...s, trend: d as Trend }))
      }
    } catch {
      /* 忽略 */
    }
  }, [])

  const value = useMemo<AppApi>(
    () => ({
      ...state,
      openerLoading,
      setScenario,
      startScenario,
      setSemanticHint,
      setContentHint,
      setDialog,
      setRecords,
      requestReply,
      awaitOpener,
      requestReport,
      requestAssist,
      saveRecord,
      refreshTrend,
      setFocusIds,
      setFocus,
    }),
    [
      state,
      openerLoading,
      setScenario,
      startScenario,
      setSemanticHint,
      setContentHint,
      setDialog,
      setRecords,
      requestReply,
      awaitOpener,
      requestReport,
      requestAssist,
      saveRecord,
      refreshTrend,
      setFocusIds,
      setFocus,
    ],
  )

  return <Ctx.Provider value={value}>{children}</Ctx.Provider>
}
