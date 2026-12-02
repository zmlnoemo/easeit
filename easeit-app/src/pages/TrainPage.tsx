import { useEffect, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { MoodEmoji, StatusBar, Switch, Toast } from '../components/ui'
import { scenarioLabel } from '../data/model'
import { addClip } from '../lib/clips'
import { useSpeechRecognition, useRecorder, useSpeaker } from '../lib/voice'
import { useApp } from '../state/app'

/** 提示计时格式化 mm:ss */
function fmt(sec: number) {
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

export default function TrainPage() {
  const nav = useNavigate()
  const {
    scenario,
    dialog,
    setDialog,
    semanticHint,
    contentHint,
    setSemanticHint,
    setContentHint,
    hintSeconds,
    requestReply,
    requestReport,
    saveRecord,
    focusIds,
    setFocus,
    online,
    awaitOpener,
    openerLoading,
  } = useApp()

  const [input, setInput] = useState('')
  const [typing, setTyping] = useState(false)
  const [toast, setToast] = useState<string | null>(null)
  const [detail, setDetail] = useState(false)
  const [speakingId, setSpeakingId] = useState<string | null>(null)
  const [finishing, setFinishing] = useState(false)
  const scrollRef = useRef<HTMLDivElement>(null)

  const label = scenarioLabel(scenario)

  /* 语音：朗读对方的话 */
  const { say, stop: stopSpeaking, speaking, supported: ttsSupported } = useSpeaker()

  /* 语音：录音（供复盘页回放） */
  const {
    recording,
    error: recError,
    start: startRecording,
    stop: stopRecording,
  } = useRecorder((clip) => {
    // 录音结束即入仓；复盘页可直接回放
    addClip(clip)
  })

  /** 语音发言完成：把录音存进仓库（复盘页可回放），并填入输入框 */
  const onVoiceFinal = (text: string) => {
    setInput((v) => (v ? `${v} ${text}` : text))
    flash('已转成文字，确认后发送')
  }

  /* 语音：把说的话转成文字 */
  const {
    listening,
    interim,
    error: srError,
    start: startRecog,
    stop: stopRecog,
    supported: srSupported,
  } = useSpeechRecognition(onVoiceFinal)

  useEffect(() => {
    scrollRef.current?.scrollTo({ top: scrollRef.current.scrollHeight, behavior: 'smooth' })
  }, [dialog.length, typing])

  /** 朗读某条消息 */
  const readAloud = (id: string, content: string) => {
    if (speakingId === id) {
      stopSpeaking()
      setSpeakingId(null)
      return
    }
    setSpeakingId(id)
    say(content, {
      onEnd: () => setSpeakingId(null),
      onError: () => {
        setSpeakingId(null)
        flash('这个浏览器不支持朗读')
      },
    })
  }

  /** 麦克风按钮：开始/停止语音输入（同时录音） */
  const toggleMic = async () => {
    if (!srSupported) {
      flash('这个浏览器不支持语音输入')
      return
    }
    if (listening) {
      stopRecog()
      stopRecording()
      return
    }
    // 录音与识别并行；录音结束后自动入仓
    await startRecording()
    startRecog()
  }

  const send = async () => {
    const text = input.trim()
    if (!text || typing) return

    // 自定义场景的开场白是后端生成的，可能还在路上。
    // 先等它落地再发 —— 这样对话顺序永远是「对方开场 → 我的发言」，
    // 用户不会看到自己的话出现在开场白前面。
    setTyping(true)
    await awaitOpener()

    const myUtter = {
      id: `u-me-${Date.now()}`,
      seq: dialog.length + 1,
      speaker: 'me' as const,
      content: text,
      mood: '平静',
      feedback: { label: 'neutral' as const },
      t: 0,
    }
    // 用函数式更新，避免闭包里的旧 dialog 覆盖掉刚加入的 myUtter
    setDialog((d) => [...d, myUtter])
    setInput('')

    const reply = await requestReply(text)
    setTyping(false)
    setDialog((d) => [...d, reply])
  }

  const finish = async () => {
    setFinishing(true)
    // requestReport 返回标注后的对话 + 最新报告
    const res = await requestReport()
    // 报告拿到后把本次训练存进历史记录（首页/记录页随即可见）
    if (res) await saveRecord(res.report)
    // 抓下「待改进」的句子，供举一反三页聚焦练习
    const improvable = (res?.dialog ?? dialog).filter(
      (u) => u.feedback?.label === 'improvable',
    )
    if (improvable.length) setFocus(improvable)
    setFinishing(false)
    nav('/report')
  }

  const flash = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 1800)
  }

  return (
    <div className="phone-frame relative flex flex-col">
      {/* 顶部蓝色标题栏 —— #2A6FCC：白字对比度 4.95:1（#3081EC 仅 3.83:1 不达标），
          视觉上与设计稿的 #3081EC 几乎无差 */}
      <header className="shrink-0 bg-[#2A6FCC] text-white">
        <StatusBar dark />
        <div className="flex items-center gap-2 px-3 pb-2 pt-1">
          <button
            type="button"
            onClick={() => nav('/')}
            aria-label="返回"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full active:bg-white/20"
          >
            <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M15 5l-7 7 7 7"
                stroke="currentColor"
                strokeWidth="2"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
          </button>
          <h1 className="min-w-0 flex-1 truncate text-[16px] font-medium leading-6 text-white">
            {label}
          </h1>
          <button
            type="button"
            onClick={finish}
            disabled={finishing}
            aria-label="结束对话"
            className="h-9 shrink-0 rounded-pill bg-white px-4 text-[14px] font-medium leading-9 text-primary-ink disabled:opacity-60"
          >
            {finishing ? '评估中…' : '结束'}
          </button>
        </div>
      </header>

      {/* 场景详情浮层 */}
      {detail ? (
        <div className="mx-4 mt-2 rounded-xl bg-surface-subtle px-4 py-3 fade-in">
          <div className="flex items-center justify-between">
            <p className="text-[12px] text-ink-faint">场景详情</p>
            <button
              type="button"
              onClick={() => setDetail(false)}
              aria-label="收起场景详情"
              className="flex h-8 w-8 items-center justify-center rounded-full"
            >
              <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path d="M6 6l12 12M18 6 6 18" stroke="#345684" strokeWidth="2" strokeLinecap="round" />
              </svg>
            </button>
          </div>
          <p className="mt-1 text-[12px] text-ink-faint">对话人特点</p>
          <p className="mt-1 text-[13px] leading-5 text-ink">{scenario.peerTraits}</p>
          <p className="mt-2 text-[12px] text-ink-faint">社交主题</p>
          <p className="mt-1 text-[13px] leading-5 text-ink">{scenario.topic}</p>
          <p className="mt-2 text-[12px] text-ink-faint">社交目的</p>
          <p className="mt-1 text-[13px] leading-5 text-ink">{scenario.purpose}</p>
        </div>
      ) : null}

      {/* 举一反三聚焦模式（PRD F4） */}
      {focusIds.length > 0 ? (
        <div
          role="status"
          className="mx-4 mt-2 flex items-center gap-2 rounded-xl bg-accent-pale px-3 py-2 fade-in"
        >
          <span aria-hidden="true">🎯</span>
          <p className="text-[12px] leading-4 text-[#8A5A00]">
            本轮只练 {focusIds.length} 句待改进的表达，练到「表现良好」就会从清单里消失。
          </p>
        </div>
      ) : null}

      {/* 对话区 */}
      <div ref={scrollRef} className="min-h-0 flex-1 space-y-3 overflow-y-auto px-4 py-3">
        {dialog.map((u) => (
          <div key={u.id} className="flex flex-col gap-1.5">
            <div className={u.speaker === 'me' ? 'flex justify-end' : 'flex justify-start'}>
              <div
                className={
                  u.speaker === 'me'
                    ? 'max-w-[85%] rounded-2xl rounded-tr-md border border-[#F0E487] bg-accent-pale px-4 py-3'
                    : 'max-w-[85%] rounded-2xl rounded-tl-md border border-primary-light bg-primary-light px-4 py-3'
                }
              >
                <p className="text-[15px] leading-6 text-ink">{u.content}</p>
              </div>
            </div>

            {/* 情绪可视化 + 朗读按钮（F5.2：训练页也呈现对话人情绪） */}
            {u.speaker === 'peer' && u.mood ? (
              <div className="flex items-center gap-1.5 pl-1">
                <MoodEmoji mood={u.mood} />
                <span className="text-[12px] text-ink-faint">{u.mood}</span>
                {ttsSupported ? (
                  <button
                    type="button"
                    onClick={() => readAloud(u.id, u.content)}
                    aria-label={speakingId === u.id ? '停止朗读' : '朗读这条消息'}
                    className="flex h-11 w-11 items-center justify-center rounded-full active:bg-white/70"
                  >
                    <svg
                      width="18"
                      height="18"
                      viewBox="0 0 24 24"
                      fill="none"
                      aria-hidden="true"
                      className={speakingId === u.id ? 'text-primary-ink' : 'text-ink-faint'}
                    >
                      <path
                        d="M11 5 6.5 8.5H3v7h3.5L11 19V5Z"
                        fill="currentColor"
                      />
                      {speakingId === u.id ? (
                        <path
                          d="M15.5 9.5a3.5 3.5 0 0 1 0 5M18 7a7 7 0 0 1 0 10"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                      ) : (
                        <path
                          d="M15.5 9.5a3.5 3.5 0 0 1 0 5M18 7a7 7 0 0 1 0 10"
                          stroke="currentColor"
                          strokeWidth="1.8"
                          strokeLinecap="round"
                        />
                      )}
                    </svg>
                  </button>
                ) : null}
              </div>
            ) : null}

            {/* 双引导：语义提示 ↔ 对方引申意义；内容提示 ↔ 我该说什么 */}
            {u.speaker === 'peer' &&
            ((semanticHint && u.coach?.imply) || (contentHint && u.coach?.say)) ? (
              <div className="flex flex-col gap-1.5 rounded-xl bg-accent-pale/70 px-3 py-2 fade-in">
                {semanticHint && u.coach?.imply ? (
                  <div>
                    <p className="text-[12px] font-medium text-[#8A5A00]">对方引申意义</p>
                    <p className="mt-0.5 text-[13px] leading-5 text-ink">{u.coach.imply}</p>
                  </div>
                ) : null}
                {contentHint && u.coach?.say ? (
                  <div>
                    <p className="text-[12px] font-medium text-[#8A5A00]">我该说什么</p>
                    <p className="mt-0.5 text-[13px] leading-5 text-ink">{u.coach.say.head}</p>
                    <div className="mt-1.5 flex flex-wrap gap-1.5">
                      {u.coach.say.keywords.map((k) => (
                        <button
                          key={k}
                          type="button"
                          onClick={() => {
                            setInput((v) => (v ? `${v} ${k}` : k))
                            flash('关键词已放进输入框')
                          }}
                          className="rounded-pill bg-white px-2.5 py-1 text-[12px] text-ink-soft"
                        >
                          {k}
                        </button>
                      ))}
                    </div>
                  </div>
                ) : null}
              </div>
            ) : null}
          </div>
        ))}

        {typing ? (
          <div className="flex justify-start">
            <div className="flex items-center gap-1 rounded-2xl rounded-tl-md border border-primary-pale bg-white py-4">
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-faint" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-faint [animation-delay:120ms]" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-ink-faint [animation-delay:240ms]" />
            </div>
          </div>
        ) : null}

        {/* 自定义场景的开场白是后端按场景生成的，等待期间给出明确反馈，
            免得用户以为对话区是空的 */}
        {openerLoading ? (
          <div className="flex justify-start">
            <div className="flex items-center gap-2 rounded-2xl rounded-tl-md border border-primary-pale bg-white px-4 py-3">
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary-light" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary-light [animation-delay:120ms]" />
              <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-primary-light [animation-delay:240ms]" />
              <span className="ml-1 text-[13px] text-ink-faint">对方正在开口…</span>
            </div>
          </div>
        ) : null}
      </div>

      {/* 双开关 + 计时器 + 副作用提示（F2.7 / F2.8）*/}
      <div className="shrink-0 bg-[#EFF6FF] px-4 pb-3 pt-2.5">
        <div className="flex items-center gap-3">
          <span className="flex flex-1 items-center justify-between gap-2">
            <span className="text-[14px] text-ink">语义提示</span>
            <Switch
              on={semanticHint}
              onChange={setSemanticHint}
              label="语义提示"
              variant="pill"
            />
          </span>
          <span className="flex flex-1 items-center justify-between gap-2">
            <span className="text-[14px] text-ink">内容提示</span>
            <Switch
              on={contentHint}
              onChange={setContentHint}
              label="内容提示"
              variant="pill"
            />
          </span>
          <span
            className="w-[46px] text-right text-[13px] tabular-nums text-ink-soft"
            aria-label={`提示已用时 ${fmt(hintSeconds)}`}
          >
            {fmt(hintSeconds)}
          </span>
        </div>

        <div
          role="note"
          className="mt-2 flex items-start gap-2 rounded-xl bg-accent-pale px-3 py-2 text-[13px] leading-5 text-[#8A5A00]"
        >
          <span aria-hidden="true" className="mt-px shrink-0">
            ⚠️
          </span>
          <span>开启内容/语义提示会影响总评分数</span>
        </div>

        {/* 输入区 */}
        <div className="mt-2.5 flex items-center gap-2">
          <div className="relative min-w-0 flex-1">
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === 'Enter') send()
              }}
              placeholder={listening ? '正在听…' : '输入你的回复…'}
              aria-label="输入你的回复"
              className="h-11 w-full rounded-pill bg-white px-4 pr-12 text-[15px] text-ink placeholder:text-ink-faint"
            />
            {/* 语音输入按钮 */}
            <button
              type="button"
              onClick={toggleMic}
              aria-label={listening ? '停止语音输入' : '语音输入'}
              aria-pressed={listening}
              className={`absolute right-1 top-1/2 flex h-9 w-9 -translate-y-1/2 items-center justify-center rounded-full transition-colors ${
                listening || recording ? 'bg-primary-ink text-white' : 'text-ink-faint'
              }`}
            >
              <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <rect x="9" y="3" width="6" height="11" rx="3" fill="currentColor" />
                <path
                  d="M5.5 11.5a6.5 6.5 0 0 0 13 0M12 18v3"
                  stroke="currentColor"
                  strokeWidth="1.8"
                  strokeLinecap="round"
                />
              </svg>
            </button>
          </div>
          <button
            type="button"
            onClick={send}
            disabled={!input.trim() || typing}
            aria-label="发送"
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-primary-ink text-white disabled:opacity-40"
          >
            <svg width="20" height="20" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
              <path d="M3.4 20.4 21 12 3.4 3.6 3.4 10.2 15 12 3.4 13.8 3.4 20.4Z" />
            </svg>
          </button>
        </div>

        {/* 语音识别状态 */}
        {listening || interim || srError || recError ? (
          <p
            className="mt-1.5 text-[12px] leading-4"
            role="status"
            aria-live="polite"
          >
            {recError ? (
              <span className="text-[#B4232A]">{recError}</span>
            ) : srError ? (
              <span className="text-[#B4232A]">{srError}</span>
            ) : listening ? (
              <span className="text-primary-ink">
                正在听…{interim ? `「${interim}」` : '请说话'}
              </span>
            ) : (
              <span className="text-ink-soft">识别到：{interim}</span>
            )}
          </p>
        ) : null}
      </div>

      {/* 底部蓝色渐变条：结束对话
          渐变各挡位均需满足白字 4.5:1 → #2A6FCC(4.95) → #1F63B8(5.94) → #042E5A(13.60) */}
      <div className="shrink-0 bg-[linear-gradient(to_bottom,#2A6FCC_0%,#1F63B8_45%,#042E5A_100%)] px-4 pb-3 pt-3">
        <div className="flex items-center justify-between">
          <button
            type="button"
            onClick={() => setDetail((v) => !v)}
            className="text-[13px] text-white underline underline-offset-2"
            aria-expanded={detail}
          >
            场景详情
          </button>
          <button
            type="button"
            onClick={finish}
            disabled={finishing}
            className="h-11 rounded-pill bg-white px-6 text-[15px] font-medium text-primary-ink disabled:opacity-60"
          >
            {finishing ? '正在评估…' : '结束对话并查看报告'}
          </button>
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
