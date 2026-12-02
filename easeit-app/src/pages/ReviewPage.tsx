import { useEffect, useMemo, useRef, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { MoodEmoji, StatusBar } from '../components/ui'
import { scenarioLabel } from '../data/model'
import { getClips, subscribe } from '../lib/clips'
import type { Clip } from '../lib/voice'
import { useSpeaker } from '../lib/voice'
import { useApp } from '../state/app'

const MARK = {
  good: { icon: '✓', text: '表现良好', cls: 'mark-good' },
  improvable: { icon: '⚠', text: '有提升空间', cls: 'mark-improvable' },
  neutral: { icon: '○', text: '普通', cls: 'mark-neutral' },
} as const

/** 秒 → mm:ss */
function ts(sec: number) {
  const m = Math.floor(sec / 60)
  const s = Math.floor(sec % 60)
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
}

/** 波形条高度（固定伪随机，保证视觉稳定） */
const WAVE = [
  8, 14, 22, 12, 26, 18, 10, 20, 28, 16, 9, 22, 30, 24, 14, 18, 26, 12, 20, 8, 16, 24, 28, 18, 12,
  22, 26, 14, 9, 20, 24, 16, 10, 18, 26, 20, 12, 22, 28, 16, 8, 14, 24, 26, 18,
]

export default function ReviewPage() {
  const nav = useNavigate()
  const { scenario, dialog, report } = useApp()
  const [active, setActive] = useState<string | null>(null)
  const [speed, setSpeed] = useState(1)
  const [clips, setClips] = useState<Clip[]>([])
  const [playingClip, setPlayingClip] = useState<string | null>(null)
  const [speakingId, setSpeakingId] = useState<string | null>(null)
  const audioRef = useRef<HTMLAudioElement | null>(null)

  /* 语音：朗读任意一条消息 */
  const { say, stop: stopSpeaking, supported: ttsSupported } = useSpeaker()

  const readAloud = (id: string, content: string) => {
    if (speakingId === id) {
      stopSpeaking()
      setSpeakingId(null)
      return
    }
    setSpeakingId(id)
    say(content, {
      onEnd: () => setSpeakingId(null),
      onError: () => setSpeakingId(null),
    })
  }

  /* 录音片段仓库（训练页录下的原声） */
  useEffect(() => {
    setClips(getClips())
    return subscribe(setClips)
  }, [])

  /** 播放一段录音；再次点击则停止 */
  const playClip = (clip: Clip) => {
    if (playingClip === clip.id) {
      audioRef.current?.pause()
      audioRef.current = null
      setPlayingClip(null)
      return
    }
    audioRef.current?.pause()
    const audio = new Audio(clip.url)
    audio.playbackRate = speed
    audio.onended = () => {
      setPlayingClip(null)
    }
    audio.onerror = () => {
      setPlayingClip(null)
    }
    audioRef.current = audio
    audio.play().catch(() => {
      setPlayingClip(null)
    })
    setPlayingClip(clip.id)
  }

  useEffect(() => {
    if (audioRef.current) audioRef.current.playbackRate = speed
  }, [speed])

  useEffect(() => () => audioRef.current?.pause(), [])

  const title = scenarioLabel(scenario)

  /** 复盘日期：取最近一次训练记录的日期，没有就显示今天 */
  const dateText = useMemo(() => {
    const d = new Date()
    const pad = (n: number) => String(n).padStart(2, '0')
    return `${d.getFullYear()}年${d.getMonth() + 1}月${d.getDate()}日 ${pad(d.getHours())}:${pad(d.getMinutes())}`
  }, [])

  /** 建议卡：优先用后端实时生成的 advice */
  const adviceText = report.advice || '增加一些个人化的表达，体现更多的情感和个人联系。'

  return (
    <div className="phone-frame relative flex flex-col">
      <StatusBar />

      {/* 顶部：标题 + 日期（居中） */}
      <header className="shrink-0 px-6 pt-1 text-center">
        <h1 className="text-[17px] font-semibold leading-6 text-[#333]">{title}</h1>
        <p className="mt-0.5 text-[12px] leading-4 text-ink-faint">{dateText}</p>
      </header>

      <div className="min-h-0 flex-1 overflow-y-auto px-6 pb-3 pt-3">
        {/* 建议卡（展开态）：上层浅蓝 + 内嵌浅黄示例卡 */}
        <section className="mt-[88px] ml-[22px] mr-[26px]">
          <div className="rounded-[14px] border border-primary bg-primary-light px-4 py-2.5">
            <p className="text-[14px] leading-6 text-[#333]">建议：{adviceText}</p>
          </div>
          <div className="mr-[19px] rounded-[14px] bg-accent-pale px-4 py-2.5">
            <p className="text-[14px] leading-6 text-[#333]">
              示例：你们看起来真是幸福的一对，真让人羡慕。
            </p>
          </div>
        </section>

        {/* 消息列表 */}
        <div className="mt-[62px] space-y-3">          {dialog.map((u) => {
            const m = MARK[u.feedback?.label ?? 'neutral']
            const on = active === u.id
            const mine = u.speaker === 'me'
            return (
              <div key={u.id}>
                {/* 说话人标签在气泡上方 */}
                <div className={`mb-1 flex items-center gap-1.5 ${mine ? 'justify-end' : ''}`}>
                  <span className="text-[12px] leading-4 text-ink-soft">
                    {mine ? '我' : '张美玲'}
                  </span>
                  {u.mood ? <MoodEmoji mood={u.mood} /> : null}
                  {ttsSupported ? (
                    <button
                      type="button"
                      onClick={() => readAloud(u.id, u.content)}
                      aria-label={speakingId === u.id ? '停止朗读' : '朗读这条消息'}
                      className="flex h-11 w-11 items-center justify-center rounded-full text-ink-faint"
                    >
                      <svg width="16" height="16" viewBox="0 0 24 24" fill="none" aria-hidden="true">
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

                <button
                  type="button"
                  onClick={() => {
                    setActive(on ? null : u.id)
                  }}
                  className="block w-full text-left"
                  aria-expanded={on}
                >
                  <div
                    className={`w-full rounded-[12px] px-3.5 py-2.5 ${
                      mine ? 'bg-accent-pale' : 'border border-primary-pale bg-white'
                    } ${on ? 'ring-2 ring-primary-ink' : ''}`}
                  >
                    <p className="text-[15px] leading-6 text-[#333]">{u.content}</p>
                  </div>
                </button>

                <div className={`mt-1.5 ${mine ? 'text-right' : ''}`}>
                  <span className={m.cls}>
                    <span aria-hidden="true">{m.icon}</span>
                    {m.text}
                  </span>
                </div>

                {/* 修改建议展开（PRD F3.3） */}
                {on && u.feedback?.suggestion ? (
                  <div className="mt-2 rounded-xl bg-surface-subtle px-3.5 py-3 fade-in">
                    <p className="text-[12px] font-medium text-ink-soft">修改建议</p>
                    <p className="mt-1 text-[14px] leading-6 text-ink">
                      {u.feedback.suggestion}
                    </p>
                    {u.feedback.dimension ? (
                      <p className="mt-1.5 text-[12px] text-ink-faint">
                        所属维度：{u.feedback.dimension}
                      </p>
                    ) : null}
                  </div>
                ) : null}
              </div>
            )
          })}
        </div>

        {/* 重听原声卡片 —— 播放训练页录下的真实原声 */}
        <section className="mt-4 rounded-card border border-[#EDEFF3] bg-white p-3 shadow-card">
          <div className="flex items-center justify-between">
            <h2 className="text-[14px] font-medium text-ink">重听原声</h2>
            <span className="text-[11px] tabular-nums text-ink-faint">
              {clips.length ? `${clips.length} 段录音` : '暂无录音'}
            </span>
          </div>

          {clips.length ? (
            <ul className="mt-2 space-y-2">
              {clips.map((clip, i) => {
                const on = playingClip === clip.id
                return (
                  <li key={clip.id} className="flex items-center gap-3">
                    <button
                      type="button"
                      onClick={() => playClip(clip)}
                      aria-label={on ? '停止播放' : `播放第 ${i + 1} 段录音`}
                      className={`flex h-11 w-11 shrink-0 items-center justify-center rounded-full ${
                        on ? 'bg-primary-ink text-white' : 'bg-surface-subtle text-ink-soft'
                      }`}
                    >
                      {on ? (
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                          <rect x="6" y="5" width="4" height="14" rx="1" />
                          <rect x="14" y="5" width="4" height="14" rx="1" />
                        </svg>
                      ) : (
                        <svg width="16" height="16" viewBox="0 0 24 24" fill="currentColor" aria-hidden="true">
                          <path d="M7 4.5v15l13-7.5-13-7.5Z" />
                        </svg>
                      )}
                    </button>

                    {/* 波形（静态装饰，播放时高亮） */}
                    <div className="flex h-8 flex-1 items-center gap-[3px]" aria-hidden="true">
                      {WAVE.map((h, k) => (
                        <span
                          key={k}
                          className={`w-[3px] shrink-0 rounded-pill ${
                            on ? 'bg-primary' : 'bg-[#D8DCE4]'
                          }`}
                          style={{ height: `${h}px` }}
                        />
                      ))}
                    </div>

                    <button
                      type="button"
                      onClick={() => setSpeed((s) => (s === 1 ? 2 : s === 2 ? 0.5 : 1))}
                      aria-label={`播放速度 ${speed}X`}
                      className="flex h-11 min-w-[44px] shrink-0 items-center justify-center rounded-pill bg-surface-subtle px-3 text-[11px] text-ink-soft"
                    >
                      {speed}X
                    </button>
                  </li>
                )
              })}
            </ul>
          ) : (
            <p className="mt-2 text-[12px] leading-5 text-ink-faint">
              在训练页用麦克风语音发言，这里就能回放你的原声。
            </p>
          )}
        </section>
      </div>

      {/* 底部 CTA */}
      <div className="shrink-0 bg-white px-6 pb-4 pt-1">
        <button type="button" onClick={() => nav('/practice')} className="btn-primary w-full">
          举一反三
        </button>
      </div>
    </div>
  )
}
