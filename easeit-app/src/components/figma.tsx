/**
 * Figma 视觉组件库。
 *
 * 这些组件按 Figma（ASD低高保真 9z8fa1Ht7mp0IsjbuB2z5I）的**绝对坐标规格**实现，
 * 不是通用设计系统 —— 目的是让线上渲染与设计稿逐像素接近。
 *
 * 取值来源：
 *   figma-ref/ctx_cached_report.txt   —— 报告页五维雷达 + 标签云
 *   figma-ref/ctx_cached_home.txt     —— 首页主页面
 *   figma-ref/ctx_cached_train.txt    —— 训练页
 *   figma-ref/ctx_cached_assist.txt   —— 实战辅助页
 *   figma-ref/variable_defs.json      —— 颜色/字号 token
 */
import type { ReactNode } from 'react'

/* ================================================================== 五维雷达图 */

/** SSIS 五维：顺序即 Figma 雷达图顺时针顺序 */
export const SSIS_DIMS = [
  { key: 'assertion', cn: '主张', en: 'Assertion' },
  { key: 'communication', cn: '沟通', en: 'Communication' },
  { key: 'control', cn: '控制', en: 'Control' },
  { key: 'cooperation', cn: '合作', en: 'Cooperation' },
  { key: 'empathy', cn: '共情', en: 'Empathy' },
] as const

export type DimKey = (typeof SSIS_DIMS)[number]['key']

/**
 * Figma 雷达图几何（来自 ctx_cached_report.txt）：
 *   容器 822×822，中心 (411,411)，五边形外接圆半径 351.6（822/2 × 0.855）
 *   沟通在正上方 (-90°)，其余顺时针每次 +72°
 *   标签框 71×64，位于各轴向外 338px 处
 *
 * 注意「标签框 71×64，轴向外 338px」：
 *   338 < RADIUS(351.6)，所以标签中心**落在网格环内侧一点**，
 *   靠 71px 的标签框宽度向外溢出到 338±35 = 303..373。
 *   Figma 记录页实测：网格环包围盒 x 18–370，正好吻合。
 *   所以标签中心半径取 338，不是 RADIUS+8 —— 之前那个值把标签推到框外被裁掉了。
 */
const RADAR_SIZE = 822
const CENTER = RADAR_SIZE / 2
const RADIUS = 351.6
/** 标签中心距圆心的距离（Figma: 338px） */
const LABEL_RADIUS = 338

function polar(angleDeg: number, r: number) {
  const rad = ((angleDeg - 90) * Math.PI) / 180
  return { x: CENTER + r * Math.cos(rad), y: CENTER + r * Math.sin(rad) }
}

function pentagonPoints(r: number): string {
  return SSIS_DIMS.map((_, i) => {
    const p = polar(i * 72, r)
    return `${p.x.toFixed(1)},${p.y.toFixed(1)}`
  }).join(' ')
}

/**
 * 五维雷达网 + 维度标签环 + 数据多边形。
 *
 * @param scores  五个维度 0–100 的分数
 * @param size    渲染尺寸（正方形边长）
 */
export function RadarChart({
  scores,
  size = 393,
  className = '',
  /** 是否显示维度标签（中文 + 英文）。Figma 报告页有，记录页小图没有。 */
  showLabels = true,
}: {
  scores: Partial<Record<DimKey, number>>
  size?: number
  className?: string
  showLabels?: boolean
}) {
  const scale = size / RADAR_SIZE
  const toPct = (n: number) => `${(n * scale).toFixed(2)}px`

  // 数据多边形
  const dataPoints = SSIS_DIMS.map((d, i) => {
    const v = Math.max(0, Math.min(100, scores[d.key] ?? 0))
    return polar(i * 72, (RADIUS * v) / 100)
  })

  /**
   * 维度标签位置。
   *
   * Figma 稿里标签框 71×64 位于「网格外」，整个画面 822×822 里网格外半径是 351.6，
   * 标签中心落在 338px 处 —— 也就是**标签压在网格环上/略微出框**。
   * 之前按 RADIUS + 8 = 359.6 算，标签被推到 822 的框外，
   * 再被外层 overflow-hidden 裁掉，记录页只剩「主张 / 沟通 / 控制」三行残缺标签。
   *
   * 现在按 Figma 的 338px 放，和原稿一致且仍在 822 框内。
   */
  const labelPositions = SSIS_DIMS.map((_, i) => {
    const p = polar(i * 72, LABEL_RADIUS)
    return { x: p.x * scale, y: p.y * scale }
  })

  return (
    <div
      className={`relative ${className}`}
      style={{ width: size, height: size }}
      role="img"
      aria-label={SSIS_DIMS.map(
        (d) => `${d.cn} ${scores[d.key] ?? 0} 分`,
      ).join('，')}
    >
      <svg
        viewBox={`0 0 ${RADAR_SIZE} ${RADAR_SIZE}`}
        width={size}
        height={size}
        className="absolute inset-0"
        aria-hidden="true"
      >
        {/* 五层网格环（由外向内） */}
        {[1, 0.8, 0.6, 0.4, 0.2].map((f) => (
          <polygon
            key={f}
            points={pentagonPoints(RADIUS * f)}
            fill="none"
            stroke="#F0E487"
            strokeWidth={2}
            opacity={0.55}
          />
        ))}
        {/* 五条辐射轴 */}
        {SSIS_DIMS.map((_, i) => {
          const p = polar(i * 72, RADIUS)
          return (
            <line
              key={i}
              x1={CENTER}
              y1={CENTER}
              x2={p.x}
              y2={p.y}
              stroke="#F0E487"
              strokeWidth={2}
              opacity={0.55}
            />
          )
        })}
        {/* 数据多边形 */}
        <polygon
          points={dataPoints.map((p) => `${p.x.toFixed(1)},${p.y.toFixed(1)}`).join(' ')}
          fill="rgba(48,129,236,0.18)"
          stroke="#3081EC"
          strokeWidth={5}
          strokeLinejoin="round"
        />
        {/* 数据点 */}
        {dataPoints.map((p, i) => (
          <circle
            key={i}
            cx={p.x}
            cy={p.y}
            r={9}
            fill="#fff"
            stroke="#3081EC"
            strokeWidth={5}
          />
        ))}
      </svg>

      {/* 维度标签（中文 + 英文） */}
      {showLabels
        ? labelPositions.map((p, i) => {
            const d = SSIS_DIMS[i]
            return (
              <div
                key={d.key}
                className="absolute -translate-x-1/2 -translate-y-1/2 whitespace-nowrap text-center"
                style={{ left: p.x, top: p.y }}
              >
                <p
                  className="font-medium leading-tight text-[#333]"
                  style={{ fontSize: `${Math.round((16 * size) / 393)}px` }}
                >
                  {d.cn}
                </p>
                <p
                  className="leading-tight text-[#666]"
                  style={{ fontSize: `${Math.round((12 * size) / 393)}px` }}
                >
                  {d.en}
                </p>
              </div>
            )
          })
        : null}
    </div>
  )
}

/* ================================================================== 肯定标签云 */

/**
 * Figma 报告页的肯定标签：bg #F0E487，文字 rgba(51,51,51,0.5)，12px，
 * 圆角 4px，内边距 6px 2px。
 */
export function PraiseTag({ text }: { text: string }) {
  return (
    <span className="inline-flex items-center justify-center rounded-[4px] bg-[#F0E487] px-1.5 py-0.5 text-[12px] leading-[18px] text-[rgba(51,51,51,0.5)]">
      {text}
    </span>
  )
}

/**
 * 肯定标签云：Figma 里是一个 622px 宽的居中 wrap 容器，
 * gap 16px 12px，整体 opacity 0.5。
 */
export function PraiseCloud({ items }: { items: string[] }) {
  if (!items.length) return null
  return (
    <div className="flex flex-wrap items-center justify-center gap-x-3 gap-y-2 opacity-50">
      {items.map((t, i) => (
        <PraiseTag key={`${t}-${i}`} text={t} />
      ))}
    </div>
  )
}

/* ================================================================== 关系 chip */

/**
 * Figma 首页「复盘解析」区的关系 chip：
 * 100×68，圆角胶囊，顶部有 44×44 社群图标，中间是关系名（16px）。
 */
export function RelationBadge({
  label,
  icon,
  active = false,
  onClick,
}: {
  label: string
  icon?: ReactNode
  active?: boolean
  onClick?: () => void
}) {
  const inner = (
    <>
      {icon ? (
        <span className="absolute left-1/2 top-[-10px] size-[44px] -translate-x-1/2">
          {icon}
        </span>
      ) : null}
      <span
        className={`absolute left-1/2 top-1/2 -translate-x-1/2 -translate-y-1/2 whitespace-nowrap text-[16px] ${
          active ? 'font-medium text-primary-ink' : 'text-[#333]'
        }`}
      >
        {label}
      </span>
    </>
  )

  if (!onClick) {
    return (
      <div className="relative h-[68px] w-[100px] shrink-0" aria-label={`对话对象：${label}`}>
        {inner}
      </div>
    )
  }
  return (
    <button
      type="button"
      onClick={onClick}
      className="relative h-[68px] w-[100px] shrink-0 rounded-pill transition-transform active:scale-95"
      aria-label={`选择对话对象：${label}`}
    >
      {inner}
    </button>
  )
}

/* ================================================================== 历史记录行 */

/**
 * Figma 首页「复盘解析」区的记录行：
 * 329×48，border #99C2F9，圆角 8px，左侧 32px 头像，
 * 中间姓名（14px），右侧两个 chip（日期 + 主题）。
 */
export function RecordRow({
  name,
  date,
  topic,
  avatar,
  onClick,
}: {
  name: string
  date: string
  topic: string
  avatar?: ReactNode
  onClick?: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="flex h-12 w-[329px] items-center overflow-hidden rounded-[8px] border border-[#99C2F9] bg-white text-left transition-transform active:scale-[0.99]"
    >
      {avatar ? (
        <span className="ml-[7px] size-8 shrink-0 overflow-hidden rounded-full">
          {avatar}
        </span>
      ) : null}
      <span className="ml-3 flex-1 truncate text-[14px] text-[#333]">{name}</span>
      <span className="mr-[15px] flex shrink-0 items-center gap-2">
        <span className="rounded-[4px] border border-[#CBE1FF] bg-white px-1 text-[12px] leading-4 text-[#99C2F9]">
          {date}
        </span>
        <span className="rounded-[4px] border border-[#CBE1FF] bg-white px-1 text-[12px] leading-4 text-[#99C2F9]">
          {topic}
        </span>
      </span>
    </button>
  )
}

/* ================================================================== 相关介绍卡 */

/**
 * Figma 首页「相关介绍」区的 180×180 浅蓝卡片：
 * 圆角 24px，背景 #CBE1FF，标题 12px #3081EC，说明 8px #333。
 */
export function IntroCard({
  title,
  lines,
  artwork,
}: {
  title: string
  lines: string[]
  artwork?: ReactNode
}) {
  return (
    <div className="relative size-[180px] shrink-0 overflow-hidden rounded-[24px] bg-[#CBE1FF]">
      <p className="absolute left-4 top-[18px] text-[12px] font-medium text-[#3081EC]">
        {title}
      </p>
      <div className="absolute left-4 top-[37px] w-[148px] text-[8px] leading-[11px] text-[#333]">
        {lines.map((l) => (
          <p key={l} className="mb-[2px]">
            {l}
          </p>
        ))}
      </div>
      {artwork ? (
        <div className="absolute bottom-0 right-0 left-[32%]">{artwork}</div>
      ) : null}
    </div>
  )
}

/* ================================================================== 双入口卡 */

/**
 * Figma 首页两个入口卡（151×151）：
 *   实战辅助 —— 录音图标 + 白字标题
 *   模拟训练 —— 奖杯图标 + 白字标题
 * 用深蓝渐变底 + 圆形高光模拟 Figma 的 metaball 造型。
 */
export function FigmaEntryCard({
  label,
  icon,
  onClick,
  variant,
}: {
  label: string
  icon: ReactNode
  onClick: () => void
  variant: 'assist' | 'train'
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className="group relative flex h-[151px] w-[152px] shrink-0 flex-col items-center justify-center transition-transform active:scale-[0.97]"
      aria-label={label}
    >
      <span
        className="absolute inset-0 rounded-[76px] transition-transform duration-200 group-hover:scale-[1.03]"
        style={{
          background:
            variant === 'assist'
              ? 'radial-gradient(120% 90% at 30% 15%, #6BA9F5 0%, #3081EC 45%, #1F63B8 100%)'
              : 'radial-gradient(120% 90% at 70% 15%, #6BA9F5 0%, #3081EC 45%, #1F63B8 100%)',
        }}
        aria-hidden="true"
      />
      <span className="relative flex flex-col items-center gap-2">
        <span className="flex size-[52px] items-center justify-center text-white">
          {icon}
        </span>
        <span className="text-[20px] font-medium text-white">{label}</span>
      </span>
    </button>
  )
}
