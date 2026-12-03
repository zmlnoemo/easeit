import { useEffect, useMemo, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { RecordsBarChart } from '../components/RecordsChart'
import { RecordsTabs } from '../components/RecordsTabs'
import {
  CHART,
  CREAM,
  GRAD_ACCENT,
  GRAD_PANEL,
  HERO,
  HERO_CHEVRON,
  HOME_INDICATOR,
  INK,
  INK_60,
  LABEL_GREY,
  PANEL,
  RATING_TITLE,
  RELATION_BADGE,
  REVIEW_TITLE,
  ROW,
  TAB,
  YELLOW,
} from '../components/records_spec'
import {
  CHART_LABELS,
  FALLBACK_SCORES,
  averageScore,
  scoreToHeight,
  toChartScores,
  type ChartLabel,
} from '../components/records_dims'
import { PURPOSES, isPresetScenario, type Purpose } from '../data/model'
import { useApp } from '../state/app'
import { StatusBar } from '../components/ui'

/**
 * 成长记录页 —— 按 Figma「记录页面」(node 4046:12394 / 4021:7806) 逐像素还原。
 *
 * 关键结论（此前实现最大的偏差）：
 *   原稿是**七维竖向柱状图 + 数值气泡 + 虚线 Avg 参考线**，
 *   **不是雷达图**。雷达图属于报告页（另一个 Figma 节点），已保留在 figma.tsx。
 *
 * 页面结构（画板 393×852，全部为绝对坐标）：
 *   0–46     iOS 状态栏（压在照片上）
 *   1–339    顶部照片 393×338 圆角 10（可见部分 1–218，其余被白色面板盖住）
 *   116      左右两枚渐变折角箭头
 *   219–852  白色圆角面板（#F6F3DF → #FFFFFF）
 *   234      「评分 / 多维度社交评分」标题行 + 右上角关系徽章
 *   276–441  七维柱状图（含 Avg 虚线）
 *   457      「复盘 / 社交复盘，同场景训练」标题行
 *   499+     记录行（奶油底 + 黄底斜缝 + 头像 + 分数 + chips + 星标）
 *   758–852  底部 Tab（图标来自 Figma 导出位图）
 *
 * 数据来源：/api/trend 的 SSIS 五维（0–100）→ 七维 0–10 分，
 * 映射与换算见 components/records_dims.ts。
 */

/** 存档里的 purpose 可能是任意字符串（旧数据），归一化到模型定义的值 */
function normalizePurpose(p: string | undefined): Purpose {
  return (PURPOSES as readonly string[]).includes(p ?? '')
    ? (p as Purpose)
    : '维系关系'
}

/** 画板坐标 → 面板内相对坐标（面板顶边在 y=PANEL.y） */
const py = (boardY: number) => boardY - PANEL.y

export default function RecordsPage() {
  const nav = useNavigate()
  const { records, trend, startScenario, refreshTrend, scenario } = useApp()
  const [open, setOpen] = useState<string | null>(null)

  /** 进入页面时刷新一次趋势，保证是最新一次训练的结果 */
  useEffect(() => {
    void refreshTrend()
  }, [refreshTrend])

  /** 七维分值（0–10）：优先用后端真实聚合，没有数据时回退到 Figma 占位值 */
  const scores = useMemo<Record<ChartLabel, number>>(
    () => toChartScores(trend?.latest) ?? FALLBACK_SCORES,
    [trend],
  )

  const avg = useMemo(() => averageScore(scores), [scores])

  /** 记录行数据（最新的在前） */
  const rows = useMemo(() => records.slice(0, 12), [records])

  /** 关系徽章上的关系名 */
  const relation = rows[0]?.relation || scenario.relationSelf || '朋友'

  /** 面板内容高度：随行数增长，底部留出 Tab 的安全区 */
  const contentH = Math.max(
    PANEL.h,
    py(ROW.firstY) + rows.length * ROW.pitch + 120,
  )

  return (
    <div className="phone-frame relative flex flex-col overflow-hidden bg-white">
      {/* ================= 顶部照片 ================= */}
      <div
        className="absolute left-0 z-0"
        style={{
          top: HERO.y,
          width: HERO.w,
          height: HERO.h,
          borderRadius: HERO.radius,
          backgroundImage: 'url(/records/hero-records.jpg)',
          backgroundSize: '100% 218px',
          backgroundPosition: 'top center',
          backgroundRepeat: 'no-repeat',
        }}
        aria-hidden="true"
      />

      {/* 状态栏（压在照片上） */}
      <div className="absolute inset-x-0 top-0 z-20" style={{ height: 46 }}>
        <StatusBar h={46} />
      </div>

      {/* 左右折角箭头 */}
      <HeroChevron side="left" />
      <HeroChevron side="right" />

      {/* ================= 白色面板 ================= */}
      <div
        className="absolute inset-x-0 z-10"
        style={{
          top: PANEL.y,
          height: PANEL.h,
          borderRadius: `${PANEL.radius}px ${PANEL.radius}px 0 0`,
          background: GRAD_PANEL,
        }}
      >
        <div
          className="absolute inset-0 overflow-y-auto"
          style={{ WebkitOverflowScrolling: 'touch' }}
        >
          <div className="relative" style={{ height: contentH }}>
            {/* 「评分」标题行 */}
            <SectionTitle
              spec={RATING_TITLE}
              title="评分"
              subtitle="多维度社交评分"
              icon="/records/icon-score.png"
              iconW={RATING_TITLE.icon.w}
              iconH={RATING_TITLE.icon.h}
            />

            {/* 右上角关系徽章 */}
            <RelationBadge label={relation} />

            {/* 七维柱状图 */}
            <div
              className="absolute"
              style={{ left: CHART.x, top: py(CHART.y) }}
            >
              <RecordsBarChart scores={scores} />
            </div>

            {/* Avg 虚线参考线（画在页面层：要溢出画框左右两侧） */}
            <div
              className="absolute"
              style={{
                left: CHART.avg.x,
                top: py(CHART.avg.y),
                width: CHART.avg.w,
                height: CHART.avg.h,
                borderTop: `${CHART.avg.stroke}px dashed ${CHART.avg.color}`,
                opacity: 0.5,
              }}
              aria-hidden="true"
            />
            <span
              className="absolute text-[10px] leading-[12px]"
              style={{
                left: 19,
                top: py(336),
                color: LABEL_GREY,
                fontFamily: "'PoetsenOne', Georgia, serif",
              }}
              aria-hidden="true"
            >
              Avg
            </span>

            {/* 屏读可读的图表数据说明（视觉上不出现，避免偏离原稿） */}
            <span className="sr-only">
              基于最近 {trend?.count ?? 0} 次真实训练记录，七维平均 {avg.toFixed(1)} 分
            </span>

            {/* 「复盘」标题行 */}
            <SectionTitle
              spec={REVIEW_TITLE}
              title="复盘"
              subtitle="社交复盘，同场景训练"
              icon="/records/icon-review.png"
              iconW={REVIEW_TITLE.icon.w}
              iconH={REVIEW_TITLE.icon.h}
            />

            {/* 记录行 */}
            <section
              className="absolute inset-x-0"
              style={{ top: py(ROW.firstY) }}
              aria-label="训练记录"
            >
              {rows.map((r, i) => (
                <RecordRow
                  key={r.id}
                  top={i * ROW.pitch}
                  name={r.label}
                  score={r.score}
                  topic={r.shortTopic ?? r.topic}
                  date={r.date.slice(5, 10).replace('-', '/')}
                  open={open === r.id}
                  onToggle={() => setOpen(open === r.id ? null : r.id)}
                  onReplay={() => {
                    const saved = r.scenario
                    if (saved && saved.topic && saved.peerTraits) {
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
                  dimensions={r.dimensions}
                  summary={r.summary}
                  advice={r.advice}
                  moods={r.moods}
                />
              ))}
            </section>
          </div>
        </div>
      </div>

      {/* ================= 底部 Tab ================= */}
      <FigmaTabsWrapper />
    </div>
  )
}

/* ------------------------------------------------------------------ 折角箭头 */

/** 照片左右两侧的渐变折角箭头（两条 12×24 的折线，6px 圆头描边） */
function HeroChevron({ side }: { side: 'left' | 'right' }) {
  const x = side === 'left' ? HERO_CHEVRON.left : HERO_CHEVRON.right
  const flip = side === 'right'
  return (
    <div
      className="absolute z-[15]"
      style={{ left: x, top: HERO_CHEVRON.y, width: HERO_CHEVRON.w, height: HERO_CHEVRON.h }}
      aria-hidden="true"
    >
      <svg
        width={HERO_CHEVRON.w}
        height={HERO_CHEVRON.h}
        viewBox="0 0 26 24"
        fill="none"
        style={flip ? { transform: 'scaleX(-1)' } : undefined}
      >
        <defs>
          <linearGradient id={`chev-${side}`} x1="0" y1="0" x2="1" y2="1">
            <stop offset="0%" stopColor="#E6D370" />
            <stop offset="50%" stopColor="#F0E487" />
            <stop offset="100%" stopColor="#F8F0B5" />
          </linearGradient>
        </defs>
        <path
          d="M1 2 L7 12 L1 22"
          stroke={`url(#chev-${side})`}
          strokeWidth={HERO_CHEVRON.stroke}
          strokeLinecap="round"
          strokeLinejoin="round"
        />
        <path
          d="M14 2 L20 12 L14 22"
          stroke={`url(#chev-${side})`}
          strokeWidth={HERO_CHEVRON.stroke}
          strokeLinecap="round"
          strokeLinejoin="round"
          opacity={0.7}
        />
      </svg>
    </div>
  )
}

/* ------------------------------------------------------------------ 小节标题 */

function SectionTitle({
  spec,
  title,
  subtitle,
  icon,
  iconW,
  iconH,
}: {
  spec: typeof RATING_TITLE
  title: string
  subtitle: string
  icon: string
  iconW: number
  iconH: number
}) {
  return (
    <div className="absolute inset-x-0" style={{ top: py(spec.y) }}>
      <img
        src={icon}
        alt=""
        width={iconW}
        height={iconH}
        className="absolute"
        style={{ left: spec.icon.x, top: spec.icon.y - spec.y }}
        aria-hidden="true"
      />
      <span
        className="absolute font-medium"
        style={{
          left: spec.text.x,
          top: spec.text.y - spec.y,
          fontSize: spec.text.size,
          lineHeight: `${spec.text.lh}px`,
          color: INK,
        }}
      >
        {title}
      </span>
      <span
        className="absolute font-medium"
        style={{
          left: spec.sub.x,
          top: spec.sub.y - spec.y,
          fontSize: spec.sub.size,
          lineHeight: `${spec.sub.lh}px`,
          color: INK_60,
        }}
      >
        {subtitle}
      </span>
    </div>
  )
}

/* ------------------------------------------------------------------ 关系徽章 */

function RelationBadge({ label }: { label: string }) {
  const b = RELATION_BADGE
  return (
    <div
      className="absolute"
      style={{ left: b.outer.x, top: py(b.outer.y), width: b.outer.w, height: b.outer.h }}
      aria-label={`当前关系：${label}`}
    >
      <div
        className="absolute"
        style={{
          left: b.mid.x - b.outer.x,
          top: b.mid.y - b.outer.y,
          width: b.mid.w,
          height: b.mid.h,
          background: b.mid.color,
        }}
      />
      <div
        className="absolute"
        style={{
          left: b.inner.x - b.outer.x,
          top: b.inner.y - b.outer.y,
          width: b.inner.w,
          height: b.inner.h,
          background: b.inner.color,
        }}
      />
      <img
        src="/records/icon-relation.png"
        alt=""
        width={b.icon.w}
        height={b.icon.h}
        className="absolute"
        style={{ left: b.icon.x - b.outer.x, top: b.icon.y - b.outer.y }}
        aria-hidden="true"
      />
      <span
        className="absolute text-center font-medium"
        style={{
          left: b.label.x - b.outer.x,
          top: b.label.y - b.outer.y,
          width: 18,
          fontSize: b.label.size,
          lineHeight: '13px',
          color: '#FFFFFF',
        }}
      >
        {label}
      </span>
    </div>
  )
}

/* ------------------------------------------------------------------ 记录行 */

interface RowProps {
  top: number
  name: string
  score: number
  topic: string
  date: string
  open: boolean
  onToggle: () => void
  onReplay: () => void
  dimensions?: Record<string, number>
  summary?: string
  advice?: string
  moods?: string[]
}

function RecordRow(p: RowProps) {
  const score = (p.score / 10).toFixed(1)
  return (
    <div
      className="relative"
      style={{
        height: ROW.h,
        marginBottom: ROW.pitch - ROW.h,
        marginLeft: ROW.x,
        width: ROW.w,
      }}
    >
      {/* 行本体（1px 渐变描边） */}
      <button
        type="button"
        onClick={p.onToggle}
        aria-expanded={p.open}
        className="absolute left-0 block text-left"
        style={{
          top: 0,
          width: ROW.w,
          height: ROW.h,
          padding: 1,
          borderRadius: ROW.radius,
          background: ROW.stroke,
        }}
      >
        <span
          className="relative block size-full overflow-hidden"
          style={{ borderRadius: ROW.radius - 1, background: CREAM }}
        >
          {/* 黄底：左边界从行顶 100px 斜到行底 135px（Figma 的斜缝） */}
          <span
            className="pointer-events-none absolute inset-0"
            style={{
              background: YELLOW,
              clipPath: 'polygon(100px 0, 100% 0, 100% 100%, 135px 100%)',
            }}
          />

          {/* 头像 */}
          <span
            className="absolute flex items-center justify-center rounded-full text-[13px] font-semibold text-white"
            style={{
              left: ROW.avatar.x - ROW.x,
              top: ROW.avatar.y - ROW.firstY,
              width: ROW.avatar.w,
              height: ROW.avatar.h,
              background: 'linear-gradient(135deg,#C9C9C9,#9E9E9E)',
            }}
            aria-hidden="true"
          >
            {p.name.slice(0, 1)}
          </span>

          {/* 姓名 */}
          <span
            className="absolute font-medium"
            style={{
              left: ROW.name.x - ROW.x,
              top: ROW.name.y - ROW.firstY,
              fontSize: ROW.name.size,
              lineHeight: `${ROW.name.lh}px`,
              color: INK,
            }}
          >
            {p.name}
          </span>

          {/* 分数（PoetsenOne） */}
          <span
            className="absolute text-center"
            style={{
              left: ROW.score.x - ROW.x,
              top: ROW.score.y - ROW.firstY,
              width: 37,
              fontSize: ROW.score.size,
              lineHeight: `${ROW.score.lh}px`,
              color: ROW.score.color,
              fontFamily: "'PoetsenOne', Georgia, serif",
            }}
          >
            {score}
          </span>

          {/* 主题 chip */}
          <span
            className="absolute flex items-center justify-center rounded-[4px] bg-white text-[12px] leading-[17px]"
            style={{
              left: ROW.topicChip.x - ROW.x,
              top: ROW.topicChip.y - ROW.firstY,
              width: ROW.topicChip.w,
              height: ROW.topicChip.h,
              border: '1px solid #FFF8D3',
              color: LABEL_GREY,
            }}
          >
            {p.topic}
          </span>

          {/* 日期 chip */}
          <span
            className="absolute flex items-center justify-center rounded-[4px] bg-white text-[12px] leading-[17px]"
            style={{
              left: ROW.dateChip.x - ROW.x,
              top: ROW.dateChip.y - ROW.firstY,
              width: ROW.dateChip.w,
              height: ROW.dateChip.h,
              border: '1px solid #FFF8D3',
              color: LABEL_GREY,
            }}
          >
            {p.date}
          </span>
        </span>
      </button>

      {/* 星标徽章 */}
      <span
        className="pointer-events-none absolute flex items-center justify-center bg-white"
        style={{
          left: ROW.star.x - ROW.x,
          top: p.top + (ROW.star.y - ROW.firstY),
          width: ROW.star.w,
          height: ROW.star.h,
          borderRadius: '0 8px 0 8px',
          border: '1px solid #F0E487',
        }}
        aria-hidden="true"
      >
        <img src="/records/icon-star.png" alt="" width={11} height={11} />
      </span>

      {/* 展开详情 */}
      {p.open ? (
        <div
          className="absolute left-0 rounded-[8px] bg-white p-3"
          style={{
            top: p.top + ROW.h + 6,
            width: ROW.w,
            boxShadow: '0 2px 12px rgba(4,46,90,0.08)',
          }}
        >
          {p.summary ? (
            <>
              <p className="text-[12px] font-medium text-ink-soft">这次的表现</p>
              <p className="mt-1 text-[13px] leading-5 text-ink">{p.summary}</p>
            </>
          ) : null}
          {p.advice ? (
            <>
              <p className="mt-2 text-[12px] font-medium text-ink-soft">改进建议</p>
              <p className="mt-1 text-[13px] leading-5 text-ink">{p.advice}</p>
            </>
          ) : null}
          {p.moods && p.moods.length ? (
            <>
              <p className="mt-2 text-[12px] font-medium text-ink-soft">情绪轨迹</p>
              <p className="mt-1 text-[12px] text-ink-faint">{p.moods.join(' → ')}</p>
            </>
          ) : null}
          {p.dimensions && Object.keys(p.dimensions).length ? (
            <>
              <p className="mt-2 text-[12px] font-medium text-ink-soft">五维得分</p>
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {CHART_LABELS.map((l) => (
                  <span
                    key={l}
                    className="rounded-pill bg-surface-subtle px-2 py-0.5 text-[11px] text-ink-soft"
                  >
                    {l} {scoresLabel(p.dimensions, l)}
                  </span>
                ))}
              </div>
            </>
          ) : null}
          <button
            type="button"
            onClick={p.onReplay}
            className="btn-outline mt-3 h-10 w-full text-[13px]"
          >
            再练一次这个场景
          </button>
        </div>
      ) : null}
    </div>
  )
}

/** 五维明细（用于展开详情里的「五维得分」） */
function scoresLabel(
  dims: Record<string, number> | undefined,
  label: ChartLabel,
): string {
  if (!dims) return '—'
  const map: Record<ChartLabel, string[]> = {
    沟通: ['communication'],
    合作: ['cooperation'],
    主张: ['assertion'],
    责任: ['assertion', 'control'],
    同理心: ['empathy'],
    参与: ['communication', 'cooperation'],
    控制: ['control'],
  }
  const keys = map[label]
  const vals = keys.map((k) => dims[k]).filter((v) => typeof v === 'number') as number[]
  if (!vals.length) return '—'
  return String(Math.round(vals.reduce((a, b) => a + b, 0) / vals.length))
}

/* ------------------------------------------------------------------ 底部 Tab */

/** 记录页专用 Tab（图标用 Figma 导出的位图） */
function FigmaTabsWrapper() {
  const nav = useNavigate()
  return (
    <RecordsTabs
      active="records"
      onHome={() => nav('/')}
      onRecords={() => nav('/records')}
      onFab={() => nav('/setup')}
    />
  )
}

/* 供外部复用：柱高换算（供调试与测试引用） */
export { scoreToHeight, GRAD_ACCENT, TAB, HOME_INDICATOR }
