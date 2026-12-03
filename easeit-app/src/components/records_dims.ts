/**
 * 记录页柱状图的维度映射与分值换算。
 *
 * Figma 原稿（node 4046:12394 / 4021:7806）用的是**七维竖向柱状图**：
 *   沟通 / 合作 / 主张 / 责任 / 同理心 / 参与 / 控制，分值 0–10。
 *
 * 而后端 /api/trend 只产出 SSIS **五维**（0–100）：
 *   assertion / communication / control / cooperation / empathy。
 *
 * ── 5 → 7 映射（有意为之，写在这里以便复核）────────────────────────────
 *   沟通   ← communication                       表达是否清楚、对方能不能听懂
 *   合作   ← cooperation                         能否与对方配合、一起把事推下去
 *   主张   ← assertion                           能否说出并坚持自己的立场
 *   责任   ← (assertion + control) / 2           对自己的表达负责：既不轻易放弃主张，
 *                                                也不冲动乱说（= 自我控制的一半）
 *   同理心 ← empathy                              能否体察对方的情绪与处境
 *   参与   ← (communication + cooperation) / 2   主动参与对话的程度（说得多 + 配合得上）
 *   控制   ← control                              情绪与节奏的自我把控
 *
 * 派生维（责任 / 参与）由 SSIS 已有五维线性合成，不额外调用模型，
 * 因此 /api/trend 的返回结构**不需要改动**（现有 5 个 key 与 series/latest/count 全部保留）。
 *
 * ── 0–100 → 0–10 ──────────────────────────────────────────────────────
 *   score10 = raw / 10
 *
 * ── 0–10 → 柱高 ───────────────────────────────────────────────────────
 *   绘图区高度 = CHART.h - CHART.badge.h = 165 - 25 = 140px
 *   （气泡要占掉 25px，最高那根柱 140px + 气泡 25px 正好顶到画框上沿，
 *     与 Figma 里 8.5 分那根柱 140px、气泡 y=276 的排布一致。）
 *   柱高 h = 140 * score10 / 10 —— 即 0–10 分线性映射到 0–140px。
 *
 * ── Avg 参考线 ─────────────────────────────────────────────────────────
 *   Avg = 七根柱子分值的算术平均；线的高度 = 140 * Avg / 10，
 *   画在 baseline(=441) 往上相应距离处。
 */

import { CHART } from './records_spec'

/** 后端 SSIS 五维 key */
export type SsisKey =
  | 'assertion'
  | 'communication'
  | 'control'
  | 'cooperation'
  | 'empathy'

export const SSIS_KEYS: SsisKey[] = [
  'assertion',
  'communication',
  'control',
  'cooperation',
  'empathy',
]

/** Figma 七根柱子的标签（顺序即原稿从左到右） */
export const CHART_LABELS = [
  '沟通',
  '合作',
  '主张',
  '责任',
  '同理心',
  '参与',
  '控制',
] as const

export type ChartLabel = (typeof CHART_LABELS)[number]

/** 七维各自的取数方式 */
export type DimRecipe =
  | { kind: 'direct'; from: SsisKey }
  | { kind: 'mean'; from: [SsisKey, SsisKey] }

/** 见文件头「5 → 7 映射」注释 */
export const DIM_RECIPES: Record<ChartLabel, DimRecipe> = {
  沟通: { kind: 'direct', from: 'communication' },
  合作: { kind: 'direct', from: 'cooperation' },
  主张: { kind: 'direct', from: 'assertion' },
  责任: { kind: 'mean', from: ['assertion', 'control'] },
  同理心: { kind: 'direct', from: 'empathy' },
  参与: { kind: 'mean', from: ['communication', 'cooperation'] },
  控制: { kind: 'direct', from: 'control' },
}

/** 柱身渐变：高分柱用更饱和的两停靠点渐变（见 records_spec） */
export const BAR_GRAD_HIGH =
  'linear-gradient(135deg, #FECC4A 0%, #F0E487 100%)'
export const BAR_GRAD =
  'linear-gradient(135deg, #E6D370 0%, #F0E487 50%, #F8F0B5 100%)'

/** 绘图区高度（画框高 − 气泡高） */
export const PLOT_H = CHART.h - CHART.badge.h

/** 没有真实数据时的兜底分（0–10） */
export const FALLBACK_SCORES: Record<ChartLabel, number> = {
  沟通: 6.4,
  合作: 7.8,
  主张: 7.6,
  责任: 7.3,
  同理心: 8.5,
  参与: 7.2,
  控制: 6.5,
}

/**
 * 由 SSIS 五维（0–100）算出七维（0–10）。
 * 缺失的维度按 0 计入均值；全部缺失时返回 null（调用方决定是否用兜底）。
 */
export function toChartScores(
  raw: Record<string, number | undefined> | undefined,
): Record<ChartLabel, number> | null {
  if (!raw) return null
  let any = false
  const out = {} as Record<ChartLabel, number>
  for (const label of CHART_LABELS) {
    const recipe = DIM_RECIPES[label]
    let sum = 0
    let n = 0
    const read = (k: SsisKey) => {
      const v = raw[k]
      if (typeof v === 'number' && Number.isFinite(v)) {
        sum += v
        n += 1
        any = true
      }
    }
    if (recipe.kind === 'direct') read(recipe.from)
    else {
      read(recipe.from[0])
      read(recipe.from[1])
    }
    // 0–100 → 0–10
    out[label] = n > 0 ? sum / n / 10 : 0
  }
  return any ? out : null
}

/** 0–10 分 → 柱高（px） */
export function scoreToHeight(score10: number): number {
  const v = Math.max(0, Math.min(10, score10))
  return (PLOT_H * v) / 10
}

/** 七维平均分（0–10） */
export function averageScore(scores: Record<ChartLabel, number>): number {
  const arr = CHART_LABELS.map((l) => scores[l])
  return arr.reduce((a, b) => a + b, 0) / arr.length
}

/**
 * 气泡里的小表情（Figma 用「可怜 / 心动 / 敬礼」三张表情图）。
 * 阈值按原稿反推：< 7.0 可怜，7.0–7.5 敬礼，> 7.5 心动。
 */
export type BadgeMood = 'sad' | 'heart' | 'salute'

export function scoreToMood(score10: number): BadgeMood {
  if (score10 < 7) return 'sad'
  if (score10 <= 7.5) return 'salute'
  return 'heart'
}
