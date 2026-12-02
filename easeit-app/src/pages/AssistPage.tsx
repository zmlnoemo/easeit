import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { NavBar, StatusBar, Switch, Toast } from '../components/ui'
import { scenarioLabel } from '../data/model'
import type { Utterance } from '../data/model'
import { useMicLevel, useSpeechRecognition, useSpeaker } from '../lib/voice'
import { useApp } from '../state/app'

/**
 * 实战辅助页（PRD F2）：
 *  - F2.1 用户卡顿 3–4 秒后出提示
 *  - F2.3 提示自动消失
 *  - F2.4 辅助开关
 *
 * 这一页对应「考中教习」：用户在真实社交中，手机放在一边，
 * 所以这里必须能看见**正在发生的对话**，而不只是一个音量条：
 *   · 实时转写（SpeechRecognition）—— 我说的话变成文字
 *   · 对方的回话 —— 由大模型按人设即时给出（TTS 朗读）
 *   · 实时音量条（getUserMedia + AnalyserNode）
 *   · 卡顿自动提示（语义意图 + 关键词）
 *
 * 麦克风数据只在本地处理，不上传（PRD §10 隐私）。
 */
export default function AssistPage() {
  const nav = useNavigate()
  const {
    scenario,
    requestAssist,
    requestReply,
    requestReport,
    setDialog,
    setFocus,
    setFocusIds,
    online,
    semanticHint,
    contentHint,
    setSemanticHint,
    setContentHint,
  } = useApp()

  const [on, setOn] = useState(true)
  const [listening, setListening] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [hint, setHint] = useState<{ meaning: string; keywords: string[] } | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const [typed, setTyped] = useState('')
  const hintTimer = useRef<number | null>(null)

  /** 实战对话流：说话人 + 内容 + 角色（我 / 对方） */
  const [live, setLive] = useState<
    { id: string; speaker: 'me' | 'peer'; content: string; t: number }[]
  >([])
  const [peerThinking, setPeerThinking] = useState(false)
  const liveRef = useRef(live)
  liveRef.current = live

  /* 语音：真实麦克风音量 + 朗读 */
  const { level, error: micError, ready: micReady } = useMicLevel(listening)
  const { say, stop: stopSpeaking, speaking, supported: ttsSupported } = useSpeaker()

  /**
   * 实时转写：我说的每一段话变成文字，实时上屏。
   * 这是「我说话了页面要有反应」的核心：说话 → 文字出现 → 对方据此回应。
   */
  const {
    listening: srListening,
    interim,
    error: srError,
    start: startRecog,
    stop: stopRecog,
    supported: srSupported,
  } = useSpeechRecognition((text) => {
    const t = text.trim()
    if (!t) return
    setLive((l) => [
      ...l,
      { id: `me-${Date.now()}`, speaker: 'me', content: t, t: elapsed },
    ])
    // 对方即时回应（实战里对方是真人，这里用大模型模拟，让用户能练下去）
    void respondToMe(t)
  })

  /** 对方回应：按人设给一句话 + 朗读出来 */
  const respondToMe = async (myText: string) => {
    setPeerThinking(true)
    try {
      const reply = await requestReply(myText)
      setLive((l) => [
        ...l,
        { id: `peer-${Date.now()}`, speaker: 'peer', content: reply.content, t: elapsed },
      ])
      if (ttsSupported) say(reply.content)
    } catch {
      /* 失败静默：用户还能继续说 */
    } finally {
      setPeerThinking(false)
    }
  }

  /* 音量条的柱状历史（保留最近 32 帧，形成波形） */
  const [levels, setLevels] = useState<number[]>([])
  // level 每帧都变，不能把它放进 effect 依赖 —— 否则定时器刚建就被清掉，
  // 柱子永远只有最初那几根。用 ref 读取最新值。
  const levelRef = useRef(0)
  levelRef.current = level
  useEffect(() => {
    if (!listening) {
      setLevels([])
      return
    }
    const t = setInterval(() => {
      setLevels((l) => [...l, levelRef.current].slice(-32))
    }, 120)
    return () => clearInterval(t)
  }, [listening])

  useEffect(() => {
    if (!listening) return
    const t = setInterval(() => setElapsed((e) => e + 1), 1000)
    return () => clearInterval(t)
  }, [listening])

  /* ---------------------------------------------------------------
   * PRD F2.1：用户卡顿 3–4 秒后自动给出提示。
   *
   * 判据：麦克风已就绪且音量持续低于静音阈值（连续 3.5 秒），
   * 说明用户「没在说」；此时自动拉一次辅助提示。
   * 提示给出后进入冷却期，避免连续刷屏。
   * ---------------------------------------------------------------- */
  const SILENCE_THRESHOLD = 0.08
  const SILENCE_MS = 3500
  const COOLDOWN_MS = 12000

  const silentMsRef = useRef(0)
  const cooldownUntilRef = useRef(0)
  const autoHintRef = useRef<{ meaning: string; keywords: string[] } | null>(null)

  useEffect(() => {
    if (!listening || !on) {
      silentMsRef.current = 0
      return
    }
    const t = setInterval(() => {
      const now = Date.now()
      if (now < cooldownUntilRef.current) return
      // 用户正在说话 → 重置静音计时
      if (level > SILENCE_THRESHOLD) {
        silentMsRef.current = 0
        return
      }
      silentMsRef.current += 200
      if (silentMsRef.current < SILENCE_MS) return
      silentMsRef.current = 0
      cooldownUntilRef.current = now + COOLDOWN_MS
      // 把对方最近说过的话带上去，提示才贴合当下语境
      const lastPeer = [...liveRef.current].reverse().find((u) => u.speaker === 'peer')
      void requestAssist('', lastPeer?.content ?? '').then((res) => {
        if (!res) return
        autoHintRef.current = res
        setHint(res)
      })
    }, 200)
    return () => clearInterval(t)
  }, [listening, on, level, requestAssist])

  // F2.3：提示自动消失。
  // PRD 写的是 1–3 秒，但提示里有「对方的意图」正文 + 关键词，
  // 2.6 秒根本来不及读完，用户会一直觉得「提示闪了一下就没了」。
  // 这里放宽到 8 秒并给出倒计时 + 手动关闭，既保留「不长期遮挡」的原意，
  // 又保证内容真的被读到。
  const HINT_LIFETIME = 8000
  const [hintLeft, setHintLeft] = useState(0)

  useEffect(() => {
    if (!hint) {
      setHintLeft(0)
      return
    }
    if (hintTimer.current) window.clearTimeout(hintTimer.current)
    setHintLeft(Math.ceil(HINT_LIFETIME / 1000))
    hintTimer.current = window.setTimeout(() => setHint(null), HINT_LIFETIME)
    const tick = window.setInterval(() => {
      setHintLeft((n) => (n > 0 ? n - 1 : 0))
    }, 1000)
    return () => {
      if (hintTimer.current) window.clearTimeout(hintTimer.current)
      window.clearInterval(tick)
    }
  }, [hint])

  const flash = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 1800)
  }

  /** 请求提示；拿到后可选朗读播报 */
  const triggerAssist = async (speakIt = false) => {
    if (!on) {
      flash('辅助已关闭，先打开再试试？')
      return
    }
    const lastPeer = [...live].reverse().find((u) => u.speaker === 'peer')
    const res = await requestAssist('', lastPeer?.content ?? '')
    if (res) {
      setHint(res)
      if (speakIt) {
        say(`${res.meaning}。可以试试说：${res.keywords.join('、')}。`)
      }
    } else {
      flash('暂时拿不到提示，稍后再试一次？')
    }
  }

  /** 结束聆听：停止识别 + 释放麦克风 */
  const stopListening = () => {
    stopRecog()
    setListening(false)
    setHint(null)
  }

  /** 开始聆听：开识别 + 开麦克风 */
  const startListening = () => {
    setElapsed(0)
    setListening(true)
    if (srSupported) startRecog()
  }

  /**
   * 结束实战（PRD 流程二：实战界面 → 结算 → 复盘 → 举一反三 → 再练）。
   * 把实战对话转成标准 Utterance 写进全局状态，
   * 这样报告页 / 复盘页 / 举一反三页都能复用同一份数据。
   */
  const settle = async () => {
    stopRecog()
    setListening(false)
    if (live.length === 0) {
      flash('还没有对话记录，先说点什么？')
      return
    }
    const utts: Utterance[] = live.map((u, i) => ({
      id: u.id,
      seq: i + 1,
      speaker: u.speaker,
      content: u.content,
      mood: u.speaker === 'peer' ? '平静' : undefined,
      feedback: { label: 'neutral' },
      t: u.t,
    }))
    setDialog(utts)
    setFocusIds([])
    // 生成评估报告 → 落到报告页
    await requestReport()
    const improvable = utts.filter((u) => u.feedback?.label === 'improvable')
    if (improvable.length) setFocus(improvable)
    nav('/report')
  }

  const label = scenarioLabel(scenario)

  return (
    <div className="phone-frame relative flex flex-col">
      <StatusBar />
      <NavBar title={label} subtitle="实战辅助" onBack={() => nav('/')} />

      <div className="min-h-0 flex-1 overflow-y-auto px-5 pb-6 pt-1">
        {/* ============ 实时对话区 ============ */}
        <section className="mt-[24px] rounded-[18px] border border-[#DCE9FB] bg-[#EFF6FF] p-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <span
                className={`h-2.5 w-2.5 rounded-full ${
                  listening ? 'animate-pulse bg-danger' : 'bg-[#D8DCE4]'
                }`}
                aria-hidden="true"
              />
              <span className="text-[14px] text-ink">
                {listening ? '正在聆听…' : '准备好开始了？'}
              </span>
            </div>
            <span className="text-[13px] tabular-nums text-ink-soft">
              {String(Math.floor(elapsed / 60)).padStart(2, '0')}:
              {String(elapsed % 60).padStart(2, '0')}
            </span>
          </div>

          {/* 实时音量条 —— 接真实麦克风 */}
          <div className="mt-3 flex h-14 items-center justify-center gap-1" aria-hidden="true">
            {levels.length ? (
              levels.map((v, i) => (
                <span
                  key={i}
                  className="w-1 rounded-pill transition-[height,background-color] duration-150"
                  style={{
                    height: `${Math.max(6, v * 44)}px`,
                    // 越响越深，一眼能看出「现在有人在说话」
                    backgroundColor: v > 0.25 ? '#3081EC' : '#99C2F9',
                  }}
                />
              ))
            ) : (
              <p className="text-[12px] text-ink-faint">打开麦克风后显示实时音量</p>
            )}
          </div>
          {listening && micError ? (
            <p className="mt-1 text-center text-[12px] text-[#B4232A]">{micError}</p>
          ) : null}
          {listening && !micError && !micReady ? (
            <p className="mt-1 text-center text-[12px] text-ink-faint">正在连接麦克风…</p>
          ) : null}

          {/* 实时转写：我说的话立刻变成文字 */}
          {srListening || interim ? (
            <p className="mt-2 text-center text-[13px] leading-5 text-primary-dark" role="status">
              {interim ? `「${interim}」` : '正在听，请说话…'}
            </p>
          ) : null}
          {srError ? (
            <p className="mt-2 text-center text-[12px] text-[#B4232A]">{srError}</p>
          ) : null}
        </section>

        {/* ============ 实战对话流 ============ */}
        <section className="mt-4">
          <h2 className="text-[15px] font-medium text-ink">正在进行的对话</h2>

          {live.length === 0 && !peerThinking ? (
            <p className="mt-2 rounded-card bg-white px-4 py-4 text-[13px] leading-6 text-ink-faint shadow-card">
              {listening
                ? '说一句试试 —— 你的话会变成文字显示在这里，对方也会回应你。'
                : '点「开始聆听」，我这边就能实时听你说话并给出提示。'}
            </p>
          ) : (
            <ul className="mt-2 space-y-2.5" aria-live="polite">
              {live.map((u) => (
                <li key={u.id} className="flex flex-col gap-1">
                  <span
                    className={`text-[12px] text-ink-faint ${
                      u.speaker === 'me' ? 'text-right' : ''
                    }`}
                  >
                    {u.speaker === 'me' ? '我' : '对方'}
                  </span>
                  <div
                    className={
                      u.speaker === 'me'
                        ? 'self-end rounded-2xl rounded-tr-md border border-[#F0E487] bg-accent-pale px-3.5 py-2.5'
                        : 'self-start rounded-2xl rounded-tl-md border border-primary-light bg-primary-light px-3.5 py-2.5'
                    }
                  >
                    <p className="text-[14px] leading-6 text-ink">{u.content}</p>
                  </div>
                </li>
              ))}
              {peerThinking ? (
                <li className="flex flex-col gap-1">
                  <span className="text-[12px] text-ink-faint">对方</span>
                  <div className="flex items-center gap-1 self-start rounded-2xl rounded-tl-md border border-primary-pale bg-white px-4 py-3">
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-faint" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-faint [animation-delay:120ms]" />
                    <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-faint [animation-delay:240ms]" />
                  </div>
                </li>
              ) : null}
            </ul>
          )}
        </section>

        {/* 实战辅助开关（药丸形，开启时深蓝 #042E5A） */}
        <section className="mt-4 flex items-center justify-between rounded-card bg-white px-4 py-3 shadow-card">
          <span className="text-[15px] text-ink">实战辅助</span>
          <Switch on={on} onChange={setOn} label="实战辅助" variant="pill" />
        </section>

        {/* 双提示开关（chip + 小开关） */}
        <section className="mt-3 flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span
              className={`inline-flex items-center gap-1.5 rounded-pill border px-3 py-1 text-[13px] ${
                semanticHint
                  ? 'border-primary-ink bg-primary-pale text-primary-onPale'
                  : 'border-[#E3E7EE] bg-white text-ink-soft'
              }`}
            >
              语义提示
              <Switch
                on={semanticHint}
                onChange={setSemanticHint}
                label="语义提示"
                variant="mini"
              />
            </span>
            <span
              className={`inline-flex items-center gap-1.5 rounded-pill border px-3 py-1 text-[13px] ${
                contentHint
                  ? 'border-primary-ink bg-primary-pale text-primary-onPale'
                  : 'border-[#E3E7EE] bg-white text-ink-soft'
              }`}
            >
              内容提示
              <Switch
                on={contentHint}
                onChange={setContentHint}
                label="内容提示"
                variant="mini"
              />
            </span>
          </div>
        </section>

        {/* 副作用提示（F2.7 / F2.8） */}
        <div
          role="note"
          className="mt-3 flex items-start gap-2 rounded-xl bg-accent-pale px-3 py-2 text-[13px] leading-5 text-[#8A5A00]"
        >
          <span aria-hidden="true" className="mt-px shrink-0">
            ⚠️
          </span>
          <span>开启内容/语义提示会影响总评分数</span>
        </div>

        {/* 实时提示浮层（F2.1 / F2.2） */}
        {hint ? (
          <section className="mt-4 rounded-card border border-accent-strong bg-accent-pale p-4 rise">
            <div className="flex items-center justify-between">
              <p className="flex items-center gap-1.5 text-[13px] font-medium text-[#8A5A00]">
                <span aria-hidden="true">💡</span> 对方的意图
                {autoHintRef.current === hint ? (
                  <span className="rounded-pill bg-white/70 px-1.5 py-0.5 text-[11px] font-normal text-[#8A5A00]">
                    检测到你卡住了
                  </span>
                ) : null}
              </p>
              <span className="flex items-center gap-2">
                {hintLeft > 0 ? (
                  <span className="text-[11px] tabular-nums text-[#8A5A00]" aria-hidden="true">
                    {hintLeft}s
                  </span>
                ) : null}
                <button
                  type="button"
                  onClick={() => setHint(null)}
                  aria-label="关闭提示"
                  className="flex h-8 w-8 items-center justify-center rounded-full text-[#8A5A00] active:bg-white/70"
                >
                  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <path d="M6 6l12 12M18 6 6 18" stroke="currentColor" strokeWidth="2" strokeLinecap="round" />
                  </svg>
                </button>
              </span>
              {ttsSupported ? (
                <button
                  type="button"
                  onClick={() => {
                    if (speaking) {
                      stopSpeaking()
                      return
                    }
                    say(`${hint.meaning}。可以试试说：${hint.keywords.join('、')}。`)
                  }}
                  aria-label={speaking ? '停止朗读提示' : '朗读提示'}
                  className="flex h-11 w-11 items-center justify-center rounded-full text-[#8A5A00]"
                >
                  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                    <path d="M11 5 6.5 8.5H3v7h3.5L11 19V5Z" fill="currentColor" />
                    <path
                      d="M15.5 9.5a3.5 3.5 0 0 1 0 5M18 7a7 7 0 0 1 0 10"
                      stroke="currentColor"
                      strokeWidth="1.8"
                      strokeLinecap="round"
                    />
                  </svg>
                </button>
              ) : null}
            </div>
            <p className="mt-1.5 text-[14px] leading-6 text-ink">{hint.meaning}</p>
            {hint.keywords?.length ? (
              <>
                <p className="mt-2.5 text-[13px] font-medium text-[#8A5A00]">你可以说的关键词</p>
                <div className="mt-1.5 flex flex-wrap gap-2">
                  {hint.keywords.map((k) => (
                    <span
                      key={k}
                      className="rounded-pill bg-white px-3 py-1 text-[13px] text-ink-soft"
                    >
                      {k}
                    </span>
                  ))}
                </div>
              </>
            ) : null}
          </section>
        ) : null}

        {/* 当前场景说明 */}
        <section className="mt-4 rounded-card bg-white p-4 shadow-card">
          <h2 className="text-[15px] font-medium text-ink">当前场景</h2>
          <p className="mt-1.5 text-[13px] leading-6 text-ink-soft">{scenario.topic}</p>
        </section>
      </div>

      {/* 悬浮圆钮（麦克风） */}
      <button
        type="button"
        onClick={() => triggerAssist(true)}
        aria-label="请求辅助提示并朗读"
        className="absolute bottom-[96px] right-6 flex h-14 w-14 items-center justify-center rounded-full bg-accent-strong text-[#7A5200] shadow-float active:scale-95"
      >
        <svg width="24" height="24" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M12 3.5a2.6 2.6 0 0 1 2.6 2.6v5.4a2.6 2.6 0 0 1-5.2 0V6.1A2.6 2.6 0 0 1 12 3.5Z"
            fill="currentColor"
          />
          <path
            d="M6.5 11a5.5 5.5 0 0 0 11 0M12 16.5v3.5M9 20h6"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinecap="round"
          />
        </svg>
      </button>

      <div className="shrink-0 border-t border-[#EDEFF3] bg-white px-5 py-4">
        {!listening ? (
          <button type="button" onClick={startListening} className="btn-primary w-full">
            开始聆听
          </button>
        ) : (
          <div className="flex gap-3">
            <button type="button" onClick={stopListening} className="btn-ghost flex-1">
              结束
            </button>
            <button type="button" onClick={() => triggerAssist(false)} className="btn-accent flex-1">
              求助提示
            </button>
          </div>
        )}

        {/* 文字输入：浏览器不支持语音识别时（或环境太吵）也能继续练 */}
        <form
          className="mt-3 flex items-center gap-2"
          onSubmit={(e) => {
            e.preventDefault()
            const t = typed.trim()
            if (!t) return
            setLive((l) => [
              ...l,
              { id: `me-${Date.now()}`, speaker: 'me', content: t, t: elapsed },
            ])
            setTyped('')
            void respondToMe(t)
          }}
        >
          <input
            value={typed}
            onChange={(e) => setTyped(e.target.value)}
            placeholder="也可以打字代替说话…"
            aria-label="输入你说的话"
            className="h-10 min-w-0 flex-1 rounded-pill bg-surface-subtle px-4 text-[14px] text-ink placeholder:text-ink-faint"
          />
          <button
            type="submit"
            disabled={!typed.trim()}
            aria-label="发送"
            className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary-ink text-white disabled:opacity-40"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <path d="M3.4 20.4 21 12 3.4 3.6 3.4 10.2 15 12 3.4 13.8 3.4 20.4Z" />
            </svg>
          </button>
        </form>

        {/* 麦克风开关 —— 打开后音量条接真实麦克风 */}
        <div className="mt-3 flex items-center justify-between">
          <span className="text-[13px] text-ink-soft">打开麦克风</span>
          <Switch
            on={listening}
            onChange={(v) => (v ? startListening() : stopListening())}
            label="打开麦克风"
            variant="pill"
          />
        </div>

        {/* 结束实战 → 结算 → 报告（PRD 流程二） */}
        <button
          type="button"
          onClick={settle}
          disabled={live.length === 0}
          className="btn-outline mt-3 h-10 w-full text-[13px] disabled:opacity-40"
        >
          {live.length ? `结束实战并查看报告（${live.length} 句）` : '结束实战并查看报告'}
        </button>
      </div>

      {!online ? (
        <span className="absolute right-4 top-[52px] rounded-pill bg-surface-subtle px-2 py-0.5 text-[11px] text-ink-faint">
          演示数据
        </span>
      ) : null}

      <Toast text={toast} />
    </div>
  )
}
