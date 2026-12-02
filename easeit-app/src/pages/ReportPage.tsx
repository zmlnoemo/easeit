import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { PraiseCloud, RadarChart, type DimKey } from '../components/figma'
import { StatusBar } from '../components/ui'
import { useApp } from '../state/app'

/**
 * 评估报告页 —— 按 Figma「评估报告」(node 1273:1703) 还原。
 *
 * Figma 结构：
 *   背景      黄色渐变 #FFF8D3 → 透明
 *   雷达图    822×822 容器，五维标签环绕
 *   标签云    居中 wrap，gap 16/12，opacity 0.5
 *   徽章      黄色椭圆，沟通维度分换算成 x.x/10
 *   维度行    五个维度 + 进度条
 *   建议卡    浅黄 #FFF8D3
 */
const DIMS: { key: DimKey; cn: string; en: string }[] = [
  { key: 'assertion', cn: '自我主张', en: 'Assertion' },
  { key: 'communication', cn: '沟通表达', en: 'Communication' },
  { key: 'control', cn: '自我控制', en: 'Control' },
  { key: 'cooperation', cn: '合作', en: 'Cooperation' },
  { key: 'empathy', cn: '共情', en: 'Empathy' },
]

export default function ReportPage() {
  const nav = useNavigate()
  const { report, hintSeconds, semanticHint, contentHint } = useApp()
  const [credOpen, setCredOpen] = useState(false)

  const hintCount = (semanticHint ? 1 : 0) + (contentHint ? 1 : 0)
  const hintsOn = hintCount > 0

  /** 徽章分数 = 沟通维度得分换算到 0–10；缺该维度时回落到总分 */
  const commScore = (() => {
    const comm = report.dimensions.find((d) => d.key === 'communication')
    const raw = comm ? comm.score : report.total
    return Math.max(0, Math.min(10, raw / 10))
  })()

  /** 雷达图数据 */
  const scores = Object.fromEntries(
    DIMS.map((d) => {
      const hit = report.dimensions.find((x) => x.key === d.key)
      return [d.key, hit ? hit.score : 0]
    }),
  ) as Record<DimKey, number>

  /** 标签云：后端实时生成的肯定标签；没有就退回维度描述 */
  const praise = report.praise?.length
    ? report.praise
    : report.dimensions.map((d) => d.text).filter(Boolean)

  return (
    <div className="phone-frame relative flex flex-col overflow-hidden">
      {/* 整页黄色渐变场（1273:1704）：#FFF8D3 → 透明 */}
      <div
        className="absolute inset-x-0 top-0 h-[560px] bg-gradient-to-b from-[#FFF8D3] to-transparent"
        aria-hidden="true"
      />

      <div className="relative flex min-h-0 flex-1 flex-col overflow-y-auto">
        <StatusBar />

        {/* 顶部标题 + 星标 + 关闭 */}
        <header className="flex items-center justify-center px-4 pt-2">
          <h1 className="flex-1 text-center text-[22px] font-medium leading-8 text-[#333]">
            评估报告
          </h1>
          <div className="flex shrink-0 items-center">
            <button
              type="button"
              aria-label="收藏报告"
              className="flex h-11 w-11 items-center justify-center rounded-full active:bg-white/60"
            >
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="m12 3.6 2.6 5.3 5.9.86-4.25 4.14 1 5.86L12 17l-5.25 2.76 1-5.86L3.5 9.76l5.9-.86L12 3.6Z"
                  stroke="#333"
                  strokeWidth="1.6"
                  strokeLinejoin="round"
                />
              </svg>
            </button>
            <button
              type="button"
              onClick={() => nav('/train')}
              aria-label="关闭"
              className="flex h-11 w-11 items-center justify-center rounded-full active:bg-white/60"
            >
              <svg width="19" height="19" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                <path
                  d="M6 6l12 12M18 6 6 18"
                  stroke="#333"
                  strokeWidth="2"
                  strokeLinecap="round"
                />
              </svg>
            </button>
          </div>
        </header>

        {/* 总结摘要 —— 后端实时生成 */}
        <p className="mx-8 mt-1 text-center text-[12px] leading-5 text-[#666]">
          {report.summary}
        </p>

        {/* 五维雷达图 + 徽章（徽章叠在雷达右侧，Figma 布局） */}
        <div className="relative mt-1">
          <div className="flex justify-center">
            <RadarChart scores={scores} size={393} />
          </div>

          {/* 分数徽章（黄色椭圆），叠在雷达右侧 */}
          <div
            className="pointer-events-none absolute right-1 top-[62px] flex h-[150px] w-[180px] flex-col items-center justify-center rounded-[50%] bg-accent"
            aria-hidden="true"
          />
          <div className="pointer-events-none absolute right-1 top-[62px] flex h-[150px] w-[180px] flex-col items-center justify-center">
            <div className="flex items-baseline gap-1">
              <span className="font-serif text-[40px] font-bold leading-none text-[#7A7339]">
                {commScore.toFixed(1)}
              </span>
              <span className="font-serif text-[16px] text-[#7A7339]">/10</span>
            </div>
            <p className="mt-2 text-[16px] leading-5 text-[#333]">沟通</p>
            <p className="text-[12px] leading-4 text-[#666]">Communication</p>
          </div>
        </div>

        {/* 肯定标签云（Figma：居中 wrap，opacity 0.5） */}
        <div className="mt-2 px-4">
          <PraiseCloud items={praise} />
        </div>

        {/* 维度行 */}
        <ul className="mt-6 space-y-3.5 bg-white px-6 pb-1 pt-4">
          {report.dimensions.map((d) => {
            const meta = DIMS.find((x) => x.key === d.key)
            const praiseText = report.dimension_praise?.[d.key]
            return (
              <li key={d.key}>
                <div className="flex items-baseline justify-between">
                  <span className="text-[14px] leading-5 text-[#333]">
                    {meta ? meta.cn : d.key}
                  </span>
                  <span className="text-[14px] tabular-nums text-[#333]">{d.score}</span>
                </div>
                <div className="mt-1.5 h-1.5 w-full overflow-hidden rounded-pill bg-[#EDF1F6]">
                  <div
                    className="block h-full rounded-pill bg-primary"
                    style={{ width: `${Math.max(4, Math.min(100, d.score))}%` }}
                  />
                </div>
                {praiseText || d.text ? (
                  <p className="mt-1.5 text-[12px] leading-5 text-ink-soft">
                    {praiseText || d.text}
                  </p>
                ) : null}
              </li>
            )
          })}
        </ul>

        {/* 情绪轨迹 */}
        <div className="mt-4 flex items-center justify-center gap-4 bg-white px-5 py-3">
          {['😊', '😌', '🙂', '😐', '😔'].map((e, i) => (
            <span key={i} className="text-[22px]" role="img" aria-label={`情绪 ${i + 1}`}>
              {e}
            </span>
          ))}
        </div>

        {/* 提示可信度标记（F2.7） */}
        <div className="mt-1 bg-white px-5">
          {hintsOn ? (
            <button
              type="button"
              onClick={() => setCredOpen((v) => !v)}
              className="mx-auto flex items-center gap-1.5 rounded-pill bg-accent-pale px-3 py-1.5 text-[12px] text-[#7A7339]"
              aria-expanded={credOpen}
            >
              <span aria-hidden="true">⚠️</span> 本次开启了 {hintCount} 项提示
            </button>
          ) : (
            <p className="text-center text-[12px] text-ink-faint">
              未开启提示，评分更贴近真实表现
            </p>
          )}
          {credOpen && hintsOn ? (
            <p className="mt-2 text-center text-[12px] leading-5 text-ink-soft">
              你本次开启了 {hintCount} 项提示，累计 {hintSeconds} 秒，评分可能偏高。
            </p>
          ) : null}
        </div>

        {/* 建议 */}
        <section className="mt-4 bg-white px-5 pb-6">
          <div className="rounded-card bg-accent-pale p-4">
            <h2 className="flex items-center gap-1.5 text-[15px] font-medium text-[#8A5A00]">
              <span aria-hidden="true">💡</span> 建议
            </h2>
            <p className="mt-2 text-[14px] leading-6 text-[#333]">{report.advice}</p>
          </div>
        </section>
      </div>

      <div className="relative shrink-0 border-t border-[#EDEFF3] bg-white px-5 py-4">
        <div className="flex gap-3">
          <button
            type="button"
            onClick={() => nav('/review')}
            className="btn-primary flex-1"
          >
            查看对话复盘
          </button>
          <button
            type="button"
            onClick={() => nav('/practice')}
            className="btn-outline flex-1"
          >
            举一反三
          </button>
        </div>
      </div>
    </div>
  )
}
