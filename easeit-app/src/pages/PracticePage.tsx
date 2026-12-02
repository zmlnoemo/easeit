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
 * 闭环：本页 →「开始这一轮练习」→ 训练页（带 focusIds）→ 再次评估 →
 * 达标句自动消失 → 全部达标后回到记录页。
 *
 * 语音：每句可以点喇叭听示范，跟读练习。
 */
export default function PracticePage() {
  const nav = useNavigate()
  const { scenario, dialog, focusIds, focusUtts, setFocus } = useApp()
  const [done, setDone] = useState<Set<string>>(new Set())
  const [speakingId, setSpeakingId] = useState<string | null>(null)
  const { say, stop, speaking, supported: ttsSupported } = useSpeaker()

  /**
   * 聚焦句来源：
   *   1. focusUtts —— 上一轮训练结束时抓下来的「待改进」句快照（跨轮次保留）
   *   2. dialog    —— 当前对话里仍标记为 improvable 的句子
   * 两者合并去重；focusUtts 优先，因为它带原文和建议。
   */
  const focus = useMemo(() => {
    const byId = new Map<string, (typeof dialog)[number]>()
    for (const u of dialog) {
      if (u.feedback?.label === 'improvable') byId.set(u.id, u)
    }
    for (const u of focusUtts) {
      if (u.feedback?.label === 'improvable' || !u.feedback) byId.set(u.id, u)
    }
    const list = [...byId.values()]
    // 有 focusIds 时按它排序（练习页设定过顺序）
    if (focusIds.length) {
      list.sort((a, b) => {
        const ia = focusIds.indexOf(a.id)
        const ib = focusIds.indexOf(b.id)
        return (ia < 0 ? 999 : ia) - (ib < 0 ? 999 : ib)
      })
    }
    return list
  }, [dialog, focusIds, focusUtts])

  /**
   * 自动达标：重新评估后被判为「表现良好」的句子自动从清单消失（PRD F4）。
   * 这样「报告 → 复盘 → 举一反三 → 再练一轮」是闭环，不需要用户手动点。
   */
  const autoDone = useMemo(() => {
    const s = new Set<string>()
    for (const u of focus) {
      if (u.feedback?.label === 'good') s.add(u.id)
    }
    return s
  }, [focus])

  const remaining = focus.filter((u) => !done.has(u.id) && !autoDone.has(u.id))
  const allDone = focus.length > 0 && remaining.length === 0

  /** 手动标记达标（离线也能推进） */
  const markDone = (id: string) => {
    setDone((s) => {
      const n = new Set(s)
      n.add(id)
      return n
    })
  }

  /** 开始这一轮：把聚焦句 id 与原文交给训练页 */
  const startRound = () => {
    setFocus(remaining)
    nav('/train')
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
        subtitle={`共 ${focus.length} 句待改进 · 已达标 ${focus.length - remaining.length} 句`}
        onBack={() => nav('/review')}
      />

      <div className="min-h-0 flex-1 overflow-y-auto px-5 py-5">
        {focus.length === 0 ? (
          <div className="flex flex-col items-center justify-center py-16 text-center fade-in">
            <span className="text-[52px]" aria-hidden="true">
              🌱
            </span>
            <p className="mt-4 text-[18px] font-semibold text-primary-dark">
              暂时没有需要重点练的句子
            </p>
            <p className="mt-2 text-[14px] leading-6 text-ink-soft">
              完成一次训练并查看复盘后，被标记为「有提升空间」的句子会出现在这里。
            </p>
            <button type="button" onClick={() => nav('/setup')} className="btn-primary mt-6">
              开始一次新训练
            </button>
          </div>
        ) : allDone ? (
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
            <div className="mt-6 flex gap-3">
              <button type="button" onClick={() => nav('/records')} className="btn-outline">
                回到社交记录
              </button>
              <button
                type="button"
                onClick={() => {
                  setDone(new Set())
                  nav('/train')
                }}
                className="btn-primary"
              >
                再练一遍全部
              </button>
            </div>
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