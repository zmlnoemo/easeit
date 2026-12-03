/**
 * Figma「记录页面」七维竖向柱状图（node 4046:12394 / 4021:7806）。
 *
 * 原稿用的是**竖向柱状图 + 数值气泡 + 虚线 Avg 参考线**，
 * 不是雷达图 —— 之前实现最大的偏差就在这里。
 *
 * 全部几何取自 ./records_spec.ts（坐标相对 393×852 画板），
 * 分值换算与 5→7 维映射取自 ./records_dims.ts。
 */
import {
  BAR_GRAD,
  BAR_GRAD_HIGH,
  CHART_LABELS,
  PLOT_H,
  averageScore,
  scoreToHeight,
  scoreToMood,
  type ChartLabel,
} from './records_dims'
import { CHART, FIGMA_CHART_DIMS, GRAD_BAR, GRAD_BAR_HIGH, LABEL_GREY } from './records_spec'

/** 气泡里的小表情图（Figma 导出） */
const MOOD_IMG: Record<'sad' | 'heart' | 'salute', string> = {
  sad: '/records/emo-sad.png',
  heart: '/records/emo-heart.png',
  salute: '/records/emo-salute.png',
}

/**
 * 原稿里「沟通 / 参与 / 控制」三根柱子用的是饱和度更高的两停靠点渐变
 * （#FECC4A → #F0E487），其余四根是三停靠点渐变。
 * 这里按原稿逐列还原，保持配色分布一致。
 */
const COLUMN_GRAD: Record<ChartLabel, string> = {
  沟通: GRAD_BAR_HIGH,
  合作: GRAD_BAR,
  主张: GRAD_BAR,
  责任: GRAD_BAR,
  同理心: GRAD_BAR,
  参与: GRAD_BAR_HIGH,
  控制: GRAD_BAR_HIGH,
}

export interface RecordsBarChartProps {
  /** 七维分值（0–10） */
  scores: Record<ChartLabel, number>
  className?: string
}

/**
 * 柱状图。
 *
 * 画框：x=38, y=276, 326×165（CHART）。
 * 柱底统一在画框底边（y=441）；柱顶放 38×25 的数值气泡。
 * 维度标签 9px #857E44 贴在柱底（y=428）。
 * Avg 虚线画在页面层（要溢出画框左右两侧），见 RecordsPage。
 */
export function RecordsBarChart({ scores, className = '' }: RecordsBarChartProps) {
  const avg = averageScore(scores)

  return (
    <div
      className={`relative ${className}`}
      style={{ width: CHART.w, height: CHART.h }}
      role="img"
      aria-label={CHART_LABELS.map((l) => `${l} ${scores[l].toFixed(1)} 分`).join('，')}
    >
      {/* 柱子 */}
      {FIGMA_CHART_DIMS.map((d, i) => {
        const label = CHART_LABELS[i]
        const h = scoreToHeight(scores[label])
        return (
          <div
            key={d.key}
            className="absolute"
            style={{
              left: d.x - CHART.x,
              top: CHART.h - h,
              width: CHART.barW,
              height: h,
              borderRadius: CHART.barRadius,
              background: COLUMN_GRAD[label],
            }}
          />
        )
      })}

      {/* 数值气泡 */}
      {FIGMA_CHART_DIMS.map((d, i) => {
        const label = CHART_LABELS[i]
        const score = scores[label]
        const h = scoreToHeight(score)
        const mood = scoreToMood(score)
        return (
          <div
            key={`b-${d.key}`}
            className="absolute flex items-center"
            style={{
              left: d.badgeX - CHART.x,
              top: CHART.h - h - CHART.badge.h,
              width: CHART.badge.w,
              height: CHART.badge.h,
              background: BAR_GRAD,
            }}
          >
            <span
              className="ml-[6px] text-[10px] leading-[12px] text-[#857E44]"
              style={{ fontFamily: "'PoetsenOne', Georgia, serif" }}
            >
              {score.toFixed(1)}
            </span>
            <img
              src={MOOD_IMG[mood]}
              alt=""
              width={CHART.badge.emojiSize}
              height={CHART.badge.emojiSize}
              className="ml-[3px]"
              aria-hidden="true"
            />
          </div>
        )
      })}

      {/* 维度标签 */}
      {FIGMA_CHART_DIMS.map((d, i) => {
        const label = CHART_LABELS[i]
        return (
          <div
            key={`l-${d.key}`}
            className="absolute text-center text-[9px] font-medium text-[#857E44]"
            style={{
              left: d.x - CHART.x,
              top: CHART.label.y - CHART.y,
              width: CHART.barW,
              height: CHART.label.lh,
              lineHeight: `${CHART.label.lh}px`,
            }}
          >
            {label}
          </div>
        )
      })}
    </div>
  )
}

export { PLOT_H, BAR_GRAD_HIGH, LABEL_GREY }
