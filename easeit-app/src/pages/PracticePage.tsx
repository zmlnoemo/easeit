import { useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { NavBar, StatusBar } from '../components/ui'
import { scenarioLabel } from '../data/model'
import { useSpeaker } from '../lib/voice'
import { useApp } from '../state/app'

/**
 * 针对练习（错题考，PRD F4）：
 * 聚焦被标记为「有提升空间」的句子；该句达到「表现良好」即从清单移除；
 * 全部达标 → 庆祝并回到历史记录。
 *
 * 语音：每句可以点喇叭听示范，跟读练习。
 */
export default function PracticePage() {
  const nav = useNavigate()
  const { scenario, dialog } = useApp()
  const [done, setDone] = useState<Set<string>>(new Set())
  const [speakingId, setSpeakingId] = useState<string | null>(null)
  const { say, stop, speaking, supported: ttsSupported } = useSpeaker()

  const focus = useMemo(
    () => dialog.filter((u) => u.feedback?.label === 'improvable'),
    [dialog],
  )

  const remaining = focus.filter((u) => !done.has(u.id))
  const allDone = focus.length > 0 && remaining.length === 0

  const markDone = (id: string) => {
    setDone((s) => {
      const n = new Set(s)
      n.add(id)
      return n
    })
  }

  /** 朗读示范句 */
  const readAloud = (id: string, content: string) => {
    if (speakingId === id) {
      stop()
      setSpeakingId(null)
      return
    }
    setSpeakingId(id)
    say(content, {
      onEnd: () => setSpeakingId(null),
      onError: () => setSpeakingId(null),
    })
  }

  return (
    <div className="phone-frame relative flex flex-col">
      <StatusBar />
      <NavBar
        title="针对练习"
        subtitle={`第 ${done.size + 1} 轮`}
        onBack={() => nav('/review')}
      />

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
        {allDone ? (
          <div className="flex flex-col items-center justify-center py-16 text-center fade-in">
            <span className="text-[52px]" aria-hidden="true">
              🎉
            </span>
            <p className="mt-4 text-[18px] font-semibold text-primary-dark">
              这一轮都达标了
            </p>
            <p className="mt-2 text-[14px] leading-6 text-ink-soft">
              你把刚才标记的句子都练到了，想再练一遍吗？
            </p>
            <button
              type="button"
              onClick={() => nav('/records')}
              className="btn-primary mt-6"
            >
              回到社交记录
            </button>
          </div>
        ) : (
          <>
            <div className="rounded-card bg-white p-4 shadow-card">
              <h1 className="text-[15px] font-medium text-ink">
                本轮聚焦 {remaining.length} 句
              </h1>
              <p className="mt-1 text-[13px] leading-5 text-ink-faint">
                场景：{scenarioLabel(scenario)}
              </p>
              <ol className="mt-3 space-y-2.5">
                {remaining.map((u, i) => (
                  <li key={u.id} className="flex gap-2.5">
                    <span className="mt-0.5 flex h-5 w-5 shrink-0 items-center justify-center rounded-full bg-primary-pale text-[12px] font-medium text-primary-onPale">
                      {i + 1}
                    </span>
                    <div className="min-w-0">
                      <p className="text-[14px] leading-6 text-ink">「{u.content}」</p>
                      {u.feedback?.suggestion ? (
                        <p className="mt-0.5 text-[12px] leading-5 text-ink-faint">
                          建议：{u.feedback.suggestion}
                        </p>
                      ) : null}
                    </div>
                  </li>
                ))}
              </ol>
            </div>

            <div className="mt-4 rounded-card bg-accent-pale p-4">
              <p className="text-[13px] leading-6 text-ink">
                再试一次的时候，练习会只聚焦上面这些句子。练到「表现良好」后，它就会从清单里消失。
              </p>
            </div>

            <ul className="mt-4 space-y-2">
              {remaining.map((u) => (
                <li key={u.id} className="flex items-center justify-between gap-3 rounded-xl bg-white px-4 py-3 shadow-card">
                  <span className="min-w-0 flex-1 truncate text-[14px] text-ink">
                    {u.content}
                  </span>
                  {ttsSupported ? (
                    <button
                      type="button"
                      onClick={() => readAloud(u.id, u.content)}
                      aria-label={speakingId === u.id ? '停止朗读' : '听示范'}
                      className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full text-ink-faint"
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
                  <button
                    type="button"
                    onClick={() => markDone(u.id)}
                    className="btn-ghost h-10 shrink-0 px-4 text-[13px]"
                  >
                    这次说好了
                  </button>
                </li>
              ))}
            </ul>
          </>
        )}
      </div>

      {!allDone ? (
        <div className="shrink-0 border-t border-[#EDEFF3] bg-white px-5 py-4">
          <button
            type="button"
            onClick={() => nav('/train')}
            className="btn-primary w-full"
          >
            开始这一轮练习
          </button>
        </div>
      ) : null}
    </div>
  )
}