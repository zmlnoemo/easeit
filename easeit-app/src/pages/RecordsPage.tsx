import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { RadarChart, type DimKey } from '../components/figma'
import { TabShell, UserMenu } from '../components/layout'
import { NavBar, StatusBar } from '../components/ui'
import {
  PURPOSES,
  RELATIONS,
  isPresetScenario,
  type Purpose,
  type Relation,
} from '../data/model'
import { useApp } from '../state/app'

/** 存档里的 purpose 可能是任意字符串（旧数据），归一化到模型定义的值 */
function normalizePurpose(p: string | undefined): Purpose {
  return (PURPOSES as readonly string[]).includes(p ?? '')
    ? (p as Purpose)
    : '维系关系'
}

/**
 * 成长记录页 —— 按 Figma「记录页面」(node 4046:12394) 还原。
 *
 * Figma 结构：
 *   背景      黄色渐变 #FFF8D3 → 透明
 *   标题      「成长记录」+ 副标题
 *   白色卡    左侧雷达图 + 右侧编号 1–5 的维度得分列表
 *   记录列表  每行：头像 + 名称 + 右侧黄色分数胶囊
 *
 * 数据来源：/api/records（真实训练记录）+ /api/trend（后端聚合的五维趋势）。
 * 没有任何真实记录时才回退到示例数据。
 */

const DIMS: { key: DimKey; cn: string }[] = [
  { key: 'assertion', cn: '自我主张' },
  { key: 'communication', cn: '沟通表达' },
  { key: 'control', cn: '自我控制' },
  { key: 'cooperation', cn: '合作' },
  { key: 'empathy', cn: '共情' },
]

/** 没有真实记录时的占位雷达（仅首次使用） */
const FALLBACK_TREND: Record<DimKey, number> = {
  assertion: 62,
  communication: 82,
  control: 74,
  cooperation: 80,
  empathy: 76,
}

export default function RecordsPage() {
  const nav = useNavigate()
  const { records, trend, startScenario, refreshTrend } = useApp()
  const [filter, setFilter] = useState<Relation | '全部'>('全部')
  const [open, setOpen] = useState<string | null>(null)

  /** 进入页面时刷新一次趋势，保证是最新一次训练的结果 */
  useEffect(() => {
    void refreshTrend()
  }, [refreshTrend])

  const filtered = useMemo(
    () => (filter === '全部' ? records : records.filter((r) => r.relation === filter)),
    [records, filter],
  )

  const relations = useMemo(() => {
    const set = new Set(records.map((r) => r.relation))
    return RELATIONS.filter((r) => set.has(r))
  }, [records])

  /** 雷达图数据：优先用后端聚合的真实最新得分 */
  const trendScores = useMemo(() => {
    const latest = trend?.latest ?? {}
    const out = {} as Record<DimKey, number>
    let has = false
    for (const d of DIMS) {
      const v = latest[d.key]
      if (typeof v === 'number' && v > 0) {
        out[d.key] = v
        has = true
      } else {
        out[d.key] = FALLBACK_TREND[d.key]
      }
    }
    return has ? out : FALLBACK_TREND
  }, [trend])

  return (
    <TabShell>
      {/* 整页黄色渐变场 */}
      <div
        className="absolute inset-x-0 top-0 h-[720px] bg-gradient-to-b from-[#FFF8D3] to-transparent"
        aria-hidden="true"
      />

      <div className="relative flex min-h-0 flex-1 flex-col overflow-y-auto">
        <StatusBar />
        <NavBar title="成长记录" subtitle="查看你的社交能力成长轨迹" right={<UserMenu />} />

        {/* 按关系筛选 */}
        <section className="h-scroll mt-1 px-5">
          <button
            type="button"
            onClick={() => setFilter('全部')}
            className="chip shrink-0"
            data-active={filter === '全部'}
          >
            全部
          </button>
          {relations.map((r) => (
            <button
              key={r}
              type="button"
              onClick={() => setFilter(r)}
              className="chip shrink-0"
              data-active={filter === r}
            >
              {r}
            </button>
          ))}
        </section>

        {/* 雷达图 + 维度得分 */}
        <section className="mt-4 overflow-hidden rounded-card bg-[#F7F4E1] p-4 shadow-card">
          {/* Figma 记录页：雷达图占满卡片宽度，五维标签环绕网格环 */}
          <div className="flex justify-center">
            <RadarChart scores={trendScores} size={393} className="w-full max-w-[345px]" />
          </div>

          {/* 维度得分：编号 1–5 + 分数（Figma 记录页右侧列式排布） */}
          <ul className="mt-3 space-y-1.5">
            {DIMS.map((d, i) => (
              <li key={d.key} className="flex items-center gap-2">
                <span
                  className="flex size-[18px] shrink-0 items-center justify-center rounded-full bg-accent text-[11px] font-medium text-[#7A7339]"
                  aria-hidden="true"
                >
                  {i + 1}
                </span>
                <span className="min-w-0 flex-1 truncate text-[13px] text-[#333]">{d.cn}</span>
                <span className="shrink-0 text-[13px] font-medium tabular-nums text-[#3081EC]">
                  {trendScores[d.key]}
                </span>
              </li>
            ))}
          </ul>

          {trend?.count ? (
            <p className="mt-2.5 text-center text-[11px] text-ink-faint">
              基于最近 {trend.count} 次真实训练记录
            </p>
          ) : null}
        </section>

        {/* 训练记录列表 */}
        <section className="mt-4 pb-6">
          <h2 className="px-5 text-[16px] font-medium text-[#333]">训练记录</h2>

          {filtered.length === 0 ? (
            <p className="mt-6 text-center text-[14px] text-ink-faint">
              还没有这位关系的记录。
            </p>
          ) : null}

          <ul className="mt-3 space-y-2.5 px-5">
            {filtered.map((r) => (
              <li
                key={r.id}
                className="overflow-hidden rounded-card bg-white shadow-card"
              >
                <button
                  type="button"
                  onClick={() => setOpen(open === r.id ? null : r.id)}
                  aria-expanded={open === r.id}
                  className="flex w-full items-center gap-3 px-4 py-3 text-left"
                >
                  {/* 头像 */}
                  <span
                    className="flex size-9 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-primary-light to-primary-ink text-[14px] font-semibold text-white"
                    aria-hidden="true"
                  >
                    {r.label.slice(0, 1)}
                  </span>

                  <span className="min-w-0 flex-1">
                    <span className="block truncate text-[15px] text-[#333]">{r.label}</span>
                    <span className="mt-0.5 block truncate text-[12px] text-ink-faint">
                      {r.date} · {r.shortTopic ?? r.topic}
                    </span>
                  </span>

                  {/* 分数胶囊 */}
                  <span className="shrink-0 rounded-pill bg-accent px-3 py-1 text-[15px] font-medium tabular-nums text-[#7A7339]">
                    {r.score}
                  </span>
                </button>

                {open === r.id ? (
                  <div className="border-t border-[#F1F3F7] px-4 py-3 fade-in">
                    {r.summary ? (
                      <>
                        <p className="text-[12px] font-medium text-ink-soft">这次的表现</p>
                        <p className="mt-1 text-[13px] leading-5 text-ink">{r.summary}</p>
                      </>
                    ) : null}
                    {r.advice ? (
                      <>
                        <p className="mt-2 text-[12px] font-medium text-ink-soft">改进建议</p>
                        <p className="mt-1 text-[13px] leading-5 text-ink">{r.advice}</p>
                      </>
                    ) : null}
                    <p className="mt-2 text-[12px] font-medium text-ink-soft">情绪轨迹</p>
                    <div className="mt-1.5 flex items-center gap-1.5">
                      {r.moods.map((m, i) => (
                        <span key={i} className="text-[15px]" aria-label={`情绪 ${m}`} role="img">
                          {(
                            {
                              开心: '😊',
                              得意: '😌',
                              期待: '🙂',
                              平静: '😐',
                              失落: '😔',
                              不满: '😕',
                              疑惑: '🤔',
                              惊喜: '😲',
                            } as Record<string, string>
                          )[m] ?? '😐'}
                        </span>
                      ))}
                      {r.moods.length ? (
                        <span className="ml-1 text-[12px] text-ink-faint">{r.moods.join(' → ')}</span>
                      ) : (
                        <span className="ml-1 text-[12px] text-ink-faint">—</span>
                      )}
                    </div>
                    {r.dimensions && Object.keys(r.dimensions).length ? (
                      <>
                        <p className="mt-2 text-[12px] font-medium text-ink-soft">五维得分</p>
                        <div className="mt-1.5 flex flex-wrap gap-1.5">
                          {DIMS.map((d) => (
                            <span
                              key={d.key}
                              className="rounded-pill bg-surface-subtle px-2 py-0.5 text-[11px] text-ink-soft"
                            >
                              {d.cn} {r.dimensions?.[d.key] ?? 0}
                            </span>
                          ))}
                        </div>
                      </>
                    ) : null}
                    <p className="mt-2 text-[13px] leading-5 text-ink-soft">{r.topic}</p>
                    <button
                      type="button"
                      onClick={() => {
                        // 重练要用**当初那一轮的真实场景**（后端把 scenario JSON 存进了库）。
                        // 以前这里写死 peerTraits: '示例对话人'，重练出来的对话跟
                        // 当时的训练完全不是一回事。现在优先还原存档的场景。
                        const saved = r.scenario
                        if (saved && saved.topic && saved.peerTraits) {
                          // 预设场景要沿用原来的 id —— 这样重练时仍然拿到那条
                          // 策划好的开场白，而不是重新生成一句。
                          const presetId = isPresetScenario(saved.id) ? saved.id : undefined
                          startScenario({
                            id: presetId ?? `replay-${r.id}-${Date.now()}`,
                            relationSelf: saved.relationSelf ?? r.relation,
                            relationOther: saved.relationOther ?? saved.relationSelf ?? r.relation,
                            peerTraits: saved.peerTraits,
                            topic: saved.topic,
                            purpose: normalizePurpose(saved.purpose),
                          })
                        } else {
                          // 老记录没有存场景字段：退回到记录里的关系/主题
                          startScenario({
                            id: `replay-${r.id}-${Date.now()}`,
                            relationSelf: r.relation,
                            relationOther: r.relation,
                            peerTraits: '示例对话人',
                            topic: r.topic,
                            purpose: '维系关系',
                          })
                        }
                        nav('/train')
                      }}
                      className="btn-outline mt-3 h-10 w-full text-[13px]"
                    >
                      再练一次这个场景
                    </button>
                  </div>
                ) : null}
              </li>
            ))}
          </ul>

          <button
            type="button"
            onClick={() => nav('/setup')}
            className="btn-primary mx-5 mt-5 w-[calc(100%-40px)]"
          >
            练一练
          </button>
        </section>
      </div>
    </TabShell>
  )
}
