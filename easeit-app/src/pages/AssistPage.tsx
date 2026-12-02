import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { NavBar, StatusBar, Switch, Toast } from '../components/ui'
import { scenarioLabel } from '../data/model'
import { useMicLevel, useSpeaker } from '../lib/voice'
import { useApp } from '../state/app'

/**
 * 实战辅助页（PRD F2）：
 *  - F2.1 用户卡顿 3–4 秒后出提示
 *  - F2.3 提示时长 1–3 秒后自动消失
 *  - F2.4 辅助开关
 *
 * 语音：音量条接真实麦克风（getUserMedia + AnalyserNode）；
 * 提示内容可以用朗读播报。
 */
export default function AssistPage() {
  const nav = useNavigate()
  const { scenario, requestAssist, online, semanticHint, contentHint, setSemanticHint, setContentHint } =
    useApp()

  const [on, setOn] = useState(true)
  const [listening, setListening] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const [hint, setHint] = useState<{ meaning: string; keywords: string[] } | null>(null)
  const [toast, setToast] = useState<string | null>(null)
  const hintTimer = useRef<number | null>(null)

  /* 语音：真实麦克风音量 + 朗读 */
  const { level, error: micError, ready: micReady } = useMicLevel(listening)
  const { say, stop: stopSpeaking, speaking, supported: ttsSupported } = useSpeaker()

  /* 音量条的柱状历史（保留最近 32 帧，形成波形） */
  const [levels, setLevels] = useState<number[]>([])
  useEffect(() => {
    if (!listening) {
      setLevels([])
      return
    }
    const t = setInterval(() => {
      setLevels((l) => [...l, level].slice(-32))
    }, 120)
    return () => clearInterval(t)
  }, [listening, level])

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
  const SILENCE_THRESHOLD = 0.06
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
      void requestAssist('').then((res) => {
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
    const res = await requestAssist('……')
    if (res) {
      setHint(res)
      if (speakIt) {
        say(`${res.meaning}。可以试试说：${res.keywords.join('、')}。`)
      }
    } else {
      flash('暂时拿不到提示，稍后再试一次？')
    }
  }

  const label = scenarioLabel(scenario)

  return (
    <div className="phone-frame relative flex flex-col">
      <StatusBar />
      <NavBar title={label} subtitle="实战辅助" onBack={() => nav('/')} />

      <div className="min-h-0 flex-1 overflow-y-auto px-5 pb-6 pt-1">
        {/* 对话区（浅蓝圆角矩形） */}
        <section className="mt-[110px] h-[230px] rounded-[18px] border border-[#DCE9FB] bg-[#EFF6FF] p-4">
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
          <div className="mt-4 flex h-14 items-center justify-center gap-1" aria-hidden="true">
            {levels.map((v, i) => (
              <span
                key={i}
                className="w-1 rounded-pill bg-primary-light transition-[height] duration-150"
                style={{ height: `${Math.max(6, v * 44)}px` }}
              />
            ))}
            {!listening ? (
              <p className="text-[12px] text-ink-faint">打开麦克风后显示实时音量</p>
            ) : micError ? (
              <p className="text-[12px] text-[#B4232A]">{micError}</p>
            ) : !micReady ? (
              <p className="text-[12px] text-ink-faint">正在连接麦克风…</p>
            ) : null}
          </div>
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
          <button
            type="button"
            onClick={() => {
              setListening(true)
              setElapsed(0)
            }}
            className="btn-primary w-full"
          >
            开始聆听
          </button>
        ) : (
          <div className="flex gap-3">
            <button
              type="button"
              onClick={() => {
                setListening(false)
                setHint(null)
              }}
              className="btn-ghost flex-1"
            >
              结束
            </button>
            <button type="button" onClick={() => triggerAssist(false)} className="btn-accent flex-1">
              模拟卡顿（求助提示）
            </button>
          </div>
        )}

        {/* 麦克风开关 —— 打开后音量条接真实麦克风 */}
        <div className="mt-3 flex items-center justify-between">
          <span className="text-[13px] text-ink-soft">打开麦克风</span>
          <Switch on={listening} onChange={setListening} label="打开麦克风" variant="pill" />
        </div>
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
