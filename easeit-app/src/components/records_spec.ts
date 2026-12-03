/**
 * Figma「记录页面」精确规格。
 *
 * canonical = node 4046:12394（画板内 node 4021:7806），见 figma-ref/MANIFEST.md。
 * 数值来源：prototype/screens/_struct/file_full.json 里 4021:7806 的 AST
 * （absoluteBoundingBox 已减去画板原点 601, 2903）+ 对渲染稿
 * figma-ref/records_4046-12394.png 的逐像素复核（柱高、行缝斜率、chip 边界）。
 *
 * 画板 393×852，下面所有 y 都是画板绝对坐标。
 */

/* ------------------------------------------------------------------ 色值 */

/**
 * 稿里的渐变都是「135° 斜向」（Figma gradientHandlePositions 0,0 → 1,1）。
 *
 * ⚠️ 方向说明：Figma 的 handle 向量 (0,0)→(1,1) 对应的 CSS 角���是 **315°**
 * （即 stop0 在左下、stop100 在右上）。对渲染稿逐像素复核的结果：
 *   柱身顶部 #F0E487、底部 #FECC4A；柱身顶部 #F0E487、底部 #E6D370。
 * 所以下面的 CSS 一律写成 `to top`（自下而上），而不是 `135deg`。
 */
export const GRAD_ACCENT = 'linear-gradient(to top, #E6D370 0%, #F0E487 50%, #F8F0B5 100%)'
/** 柱身渐变（3 停靠点）：底部 #E6D370 → 顶部 #F8F0B5 */
export const GRAD_BAR = 'linear-gradient(to top, #E6D370 0%, #F0E487 50%, #F8F0B5 100%)'
/** 高分柱渐变（2 停靠点）：底部 #FECC4A → 顶部 #F0E487 */
export const GRAD_BAR_HIGH = 'linear-gradient(to top, #FECC4A 0%, #F0E487 100%)'
/** 白色面板渐变 #F6F3DF → #FFFFFF（自上而下） */
export const GRAD_PANEL = 'linear-gradient(180deg, #F6F3DF 0%, #FFFFFF 100%)'

export const INK = '#333333'
/** 副标题：#333333 @ 60% */
export const INK_60 = 'rgba(51,51,51,0.6)'
/** 图表标签 / Avg / 气泡数字：#857E44 */
export const LABEL_GREY = '#857E44'
/** 行左段奶油底 */
export const CREAM = '#FFF8D3'
/** 行右段黄底 */
export const YELLOW = '#F0E487'
/** 关系徽章三层：外 #FFF8D3 / 中 #F0E487 / 内 #E9D768 */
export const BADGE_OUTER = '#FFF8D3'
export const BADGE_MID = '#F0E487'
export const BADGE_INNER = '#E9D768'

/* ------------------------------------------------------------------ 顶部 */

/** 状态栏高度（Figma: iPhone X/Bars/StatusBar/On Light = 46.1px） */
export const STATUS_BAR_H = 46

/** 顶部照片背景：x=0, y=1, 393×338，圆角 10（AST: 82821d39… 1） */
export const HERO = { x: 0, y: 1, w: 393, h: 338, radius: 10 }

/**
 * 左右两个折角箭头（Frame 420）。
 * 每侧是两条 12×24 的折线，描边 6px 圆头，渐变 #E6D370→#F0E487→#F8F0B5。
 * 左侧第一条 opacity=1，第二条 0.7；右侧镜像。
 */
export const HERO_CHEVRON = {
  y: 116,
  left: 29,
  right: 339,
  w: 26,
  h: 24,
  stroke: 6,
}

/* ------------------------------------------------------------------ 白色面板 */

/** Frame 407：x=0, y=219, 393×633，圆角 [24,24,0,0] */
export const PANEL = {
  y: 219,
  w: 393,
  h: 633,
  radius: 24,
}

/* ------------------------------------------------------------------ 小节标题 */

/**
 * 「评分」标题行：Frame 438（x=17, y=234, 199×34）
 *   · 图标 Vector 22×22 @ (17,241)，渐变 #E6D370→#F0E487→#F8F0B5
 *   · 「评分」24px/500/lh33.6 @ (48,234) #333333
 *   · 「多维度社交评分」16px/500/lh22.4 @ (104,243) #333333 @60%
 */
export const RATING_TITLE = {
  y: 234,
  h: 34,
  icon: { x: 17, y: 241, w: 22, h: 22 },
  text: { x: 48, y: 234, size: 24, weight: 500, lh: 33.6 },
  sub: { x: 104, y: 243, size: 16, weight: 500, lh: 22.4 },
}

/**
 * 「复盘」标题行：Frame 439（x=16, y=457, 248×34）
 *   · 图标 Union 24.08×25.38 @ (16,462.8)，同样渐变
 *   · 「复盘」24px/500 @ (48,457)
 *   · 「社交复盘，同场景训练」16px/500 @ (104,466) #333 @60%
 */
export const REVIEW_TITLE = {
  y: 457,
  h: 34,
  icon: { x: 16, y: 462.8, w: 24.1, h: 25.4 },
  text: { x: 48, y: 457, size: 24, weight: 500, lh: 33.6 },
  sub: { x: 104, y: 466, size: 16, weight: 500, lh: 22.4 },
}

/**
 * 右上角关系徽章（Frame 286）：三层同心矩形 + 社群图标 + 「朋友」
 *   · 外 #FFF8D3 62.93×53.84 @ (311.6, 232.7)
 *   · 中 #F0E487 59.69×49.51 @ (313.3, 235.3)
 *   · 内 #E9D768 56.00×44.80 @ (315.0, 238.0)
 *   · 图标 24.64×24.64 @ (330.7, 232.4)
 *   · 「朋友」8.96px/500 #FFFFFF @ (333, 260.4)
 */
export const RELATION_BADGE = {
  x: 315,
  y: 238,
  w: 56,
  h: 44.8,
  outer: { x: 311.6, y: 232.7, w: 62.93, h: 53.84, color: BADGE_OUTER },
  mid: { x: 313.3, y: 235.3, w: 59.69, h: 49.51, color: BADGE_MID },
  inner: { x: 315, y: 238, w: 56, h: 44.8, color: BADGE_INNER },
  icon: { x: 330.7, y: 232.4, w: 24.6, h: 24.6 },
  label: { x: 333, y: 260.4, size: 9, weight: 500 },
}

/* ------------------------------------------------------------------ 柱状图 */

/**
 * Frame 397：x=38, y=276, 326×165
 *   · 柱底统一 y=441（= 276 + 165）
 *   · 柱宽 32、圆角 6
 *   · 7 根柱，柱距 47（47 / 94 / 141 / 188 / 235 / 282 / 329）
 *     （「同理心」容器是 36 宽，柱本体仍在 x=235）
 *   · Avg 参考线 Line 31：x=18.5, y=348.9, 345.03×4.08，
 *     #857E44，2px，opacity 0.5，虚线 dash [8,12]
 *   · 气泡 38×25，矩形无圆角，渐变 #E6D370→#F0E487→#F8F0B5
 *   · 维度标签 9px/500/lh12.6 #857E44，基线 y=428
 */
export const CHART = {
  x: 38,
  y: 276,
  w: 326,
  h: 165,
  baseline: 441,
  barW: 32,
  barRadius: 6,
  label: { y: 428, size: 9, weight: 500, lh: 12.6, color: LABEL_GREY },
  avg: { x: 18.5, y: 348.9, w: 345.03, h: 4.08, stroke: 2, color: LABEL_GREY },
  badge: { w: 38, h: 25, scoreSize: 10, emojiSize: 12 },
}

export type ChartDimKey =
  | '沟通'
  | '合作'
  | '主张'
  | '责任'
  | '同理心'
  | '参与'
  | '控制'

export interface ChartDim {
  key: ChartDimKey
  /** 柱子左边缘 x（画板坐标） */
  x: number
  /** 柱高（px） */
  h: number
  /** 气泡左边缘 x（画板坐标） */
  badgeX: number
  /** 气泡顶边 y（画板坐标） */
  badgeY: number
  /** 分数 0–10 */
  score: number
  /** 气泡里的小表情图（可怜 / 心动 / 敬礼） */
  emoji: 'sad' | 'heart' | 'salute'
  /** 柱子渐变 */
  grad: string
}

/**
 * Figma 原稿「Frame 397」7 根柱子的几何（画板绝对坐标）。
 * 分数取自原稿气泡上的数字：6.4 / 7.8 / 7.6 / 7.3 / 8.5 / 7.2 / 6.5。
 * 「沟通」「参与」「控制」用的是 2 停靠点高亮渐变 #FECC4A → #F0E487。
 */
export const FIGMA_CHART_DIMS: ChartDim[] = [
  { key: '沟通', x: 47, h: 72, badgeX: 44, badgeY: 344, score: 6.4, emoji: 'sad', grad: GRAD_BAR_HIGH },
  { key: '合作', x: 94, h: 114, badgeX: 91, badgeY: 302, score: 7.8, emoji: 'heart', grad: GRAD_BAR },
  { key: '主张', x: 141, h: 104, badgeX: 138, badgeY: 312, score: 7.6, emoji: 'heart', grad: GRAD_BAR },
  { key: '责任', x: 188, h: 91, badgeX: 185, badgeY: 325, score: 7.3, emoji: 'salute', grad: GRAD_BAR },
  { key: '同理心', x: 235, h: 140, badgeX: 232, badgeY: 276, score: 8.5, emoji: 'heart', grad: GRAD_BAR },
  { key: '参与', x: 282, h: 84, badgeX: 279, badgeY: 332, score: 7.2, emoji: 'salute', grad: GRAD_BAR_HIGH },
  { key: '控制', x: 329, h: 76, badgeX: 326, badgeY: 340, score: 6.5, emoji: 'sad', grad: GRAD_BAR_HIGH },
]

/* ------------------------------------------------------------------ 记录行 */

/**
 * Frame 293（记录行）：x=32, 329×48, 圆角 8，1px 渐变描边
 *   · 左段 Rectangle 198：#FFF8D3，136 宽 @ x=32
 *   · 右段 Rectangle 199：#F0E487，230 宽 @ x=131，rotation=180°
 *     → 渲染出来左边界从行顶 x=132 斜到行底 x=167（像素实测），
 *       因此用 clip-path 复刻这条斜缝。
 *   · 首行 y=499，行距 60（499 / 559 / 619 / 679）
 */
export const ROW = {
  x: 32,
  w: 329,
  h: 48,
  radius: 8,
  firstY: 499,
  pitch: 60,
  /** 奶油底 */
  cream: { x: 32, w: 136, color: CREAM },
  /** 黄底（行内相对坐标：左边界 99px → 135px 斜切） */
  yellow: { x: 99, w: 230, color: YELLOW },
  /** 1px 渐变描边 */
  stroke: GRAD_ACCENT,
  avatar: { x: 40, y: 507, w: 32, h: 32 },
  name: { x: 80, y: 513, size: 14, weight: 500, lh: 19.6 },
  score: { x: 165, y: 513, size: 28, lh: 33.6, color: CREAM },
  /** 主题 chip：x=221, 56×17, 圆角 4, 白底 + 1px #FFF8D3 描边 */
  topicChip: { x: 221, w: 56, h: 17, y: 515, radius: 4 },
  /** 日期 chip：x=285, 54×17 */
  dateChip: { x: 285, w: 54, h: 17, y: 515, radius: 4 },
  chipText: { size: 12, weight: 400, lh: 16.8, color: LABEL_GREY },
  /** 星星徽章：x=342, 19×18, 右上圆角 8，白底 + 1px #F0E487 描边 */
  star: { x: 342, y: 499, w: 19, h: 18, radius: 8 },
}

/* ------------------------------------------------------------------ 底部 Tab */

/**
 * 底部 Tab（Frame 390）：y=758, 393×116（可见 94px）
 *   · 底板 Rectangle 490：#FFFFFF，1px #FFFFFF 描边，
 *     DROP_SHADOW offset(0,-4) radius 15.5 color #FFF5AA @50%
 *   · 主页选中底板 Rectangle 492：86×85.5 @ (49,759)，
 *     渐变 #D7E8FA → rgba(215,232,250,0)
 *   · 主页顶部高亮条 Rectangle 493：86×6.43 @ (49.1,758.9)，
 *     渐变 #D7E8FA → rgba(215,232,250,0) @63%，1px 描边
 *   · 记录选中底板 Rectangle 494：86×86.58 @ (258.4,759.4)，
 *     渐变 #FFF8D3 → rgba(255,248,211,0)
 *   · 记录顶部高亮条 Rectangle 495：86×6.43 @ (258.4,758.9)，#FFFFFF + 1px 描边
 *   · 主页图标 Frame 384 @ (77,782) 30×30，图标主体 #B9B9B9 / #979797
 *   · 记录图标 Frame 385 @ (286,782) 30×30，#E9D978 / #F0E487 / #F8EEBC
 *   · 文字：「主页」9px/400 #666666 @ (83.8,813)；
 *          「记录」9px/500 #E9D978 @ (292,813)
 *   · 中间四色 metaball 按钮 Group 25 @ (166.5,735) 60.94×59.43
 */
export const TAB = {
  y: 758,
  h: 94,
  iconY: 782,
  iconSize: 30,
  labelY: 813,
  labelSize: 9,
  labelLh: 12.6,
  homeX: 77,
  recordsX: 286,
  activeLabel: '#E9D978',
  inactiveLabel: '#666666',
  fab: { x: 166.5, y: 735, w: 60.94, h: 59.43 },
  homePlate: {
    x: 49,
    y: 759,
    w: 86,
    h: 85.5,
    grad: 'linear-gradient(180deg, #D7E8FA 0%, rgba(215,232,250,0) 100%)',
  },
  recPlate: {
    x: 258.4,
    y: 759.4,
    w: 86,
    h: 86.58,
    grad: 'linear-gradient(180deg, #FFF8D3 0%, rgba(255,248,211,0) 100%)',
  },
  barH: 6.43,
}

/** Home Indicator：134×5 @ (129.8, 836.9)，圆角 100 */
export const HOME_INDICATOR = { x: 129.8, y: 836.9, w: 134, h: 5 }
