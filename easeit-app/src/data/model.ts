/**
 * 场景四要素模型（PRD §3）：
 *   场景 = 对话双方身份关系 × 对话人特点 × 社交主题 × 社交目的
 * 场景标识统一为「身份-主题-目的」三段式（PRD F3.7）。
 */

export const RELATIONS = [
  '朋友',
  '同学',
  '同事',
  '亲友',
  '领导',
  '更多',
] as const

export type Relation = (typeof RELATIONS)[number]

/** 社交目的（F1.1 第四要素） */
export const PURPOSES = [
  '维系关系',
  '表达情感',
  '融入社会',
  '寻求帮助',
  '解决冲突',
] as const

export type Purpose = (typeof PURPOSES)[number]

export interface Scenario {
  id: string
  /** 我与对方的关系 */
  relationSelf: Relation
  /** 对方与我的关系 */
  relationOther: Relation
  /** 对话人特点 */
  peerTraits: string
  /** 社交主题 */
  topic: string
  /** 社交目的 */
  purpose: Purpose
}

export const EXAMPLE_TRAITS =
  '张美玲，最近很幸福，话里带着明显的炫耀，喜欢把话题引到她的新包和法餐厅上。'

export const EXAMPLE_TOPIC = '分享浪漫生活，希望得到你的认可。'

export const EXAMPLE_PURPOSE: Purpose = '维系关系'

/**
 * 开场白：对方说的第一句话（PRD F1.2「以对方发起的真实开场」）。
 * 预设场景用**人工策划**的开场白 —— 立刻可见、不依赖网络，也保住设计稿里
 * 「太登对了」那种精心设计过的语感。
 */
export interface ScenarioOpener {
  content: string
  mood: string
  imply: string
}

/**
 * 预设场景 —— 对应 Figma「社交训练功能页面」(node 4021:6836) 顶部的场景分类。
 * 点一下就能直接开始训练，不用自己填四项。
 */
export interface PresetScenario {
  id: string
  label: string
  relationSelf: Relation
  relationOther: Relation
  peerTraits: string
  topic: string
  purpose: Purpose
  /** 策划好的开场白 */
  opener: ScenarioOpener
}

export const PRESET_SCENARIOS: PresetScenario[] = [
  {
    id: 'greet',
    label: '打招呼搭讪',
    relationSelf: '同事',
    relationOther: '同事',
    peerTraits: '张美玲，最近很幸福，话里带着明显的炫耀，喜欢把话题引到她的新包和法餐厅上。',
    topic: '在电梯里第一次遇到新同事，想自然地打个招呼认识一下。',
    purpose: '融入社会',
    opener: {
      content: '欸，你也住这层？我看你就面熟——我们是不是在楼下那家咖啡店见过？',
      mood: '开心',
      imply: '她主动找话说，想跟你熟络起来。',
    },
  },
  {
    id: 'chat',
    label: '闲聊',
    relationSelf: '朋友',
    relationOther: '朋友',
    peerTraits: '性格随和，喜欢聊最近的新闻和周末的安排。',
    topic: '周末聚会刚结束，想接着聊聊今天发生的事。',
    purpose: '维系关系',
    opener: {
      content: '今天那场聚会上你人呢？我找了半天没瞧见你，是不是又提前跑了？',
      mood: '疑惑',
      imply: '她在找你，顺着问一句能把话题接下去。',
    },
  },
  {
    id: 'share',
    label: '分享近况',
    relationSelf: '同事',
    relationOther: '同事',
    peerTraits: '张美玲，最近很幸福，话里带着明显的炫耀，喜欢把话题引到她的新包和法餐厅上。',
    topic: '分享浪漫生活，希望得到你的认可。',
    purpose: '维系关系',
    opener: {
      content: '太登对了',
      mood: '得意',
      imply: '她在等你接话，想分享自己的新发现。',
    },
  },
  {
    id: 'emotion',
    label: '表达情绪',
    relationSelf: '朋友',
    relationOther: '朋友',
    peerTraits: '情绪敏感，说话时容易带一点委屈。',
    topic: '朋友最近工作不顺，想说出自己的感受。',
    purpose: '表达情感',
    opener: {
      content: '你最近是不是在躲着我？给你发消息都隔半天才回。',
      mood: '失落',
      imply: '她有点委屈，想知道你是不是疏远她了。',
    },
  },
  {
    id: 'request',
    label: '合作请求',
    relationSelf: '同事',
    relationOther: '领导',
    peerTraits: '节奏很快，说话直接，重视结果。',
    topic: '想在项目排期上和同事达成共识。',
    purpose: '寻求帮助',
    opener: {
      content: '这个需求你评估得怎么样了？我下午就要给排期表了。',
      mood: '不满',
      imply: '她在催进度，语气很急，得直接说结论。',
    },
  },
]

/** 预设场景 id 集合 —— 用来区分「预设」和「自定义」 */
export const PRESET_IDS = new Set(PRESET_SCENARIOS.map((p) => p.id))

/** 这个场景是不是预设场景（预设走策划开场白，自定义走后端生成） */
export function isPresetScenario(id: string | undefined): boolean {
  return !!id && PRESET_IDS.has(id)
}

/** 取预设场景的策划开场白；不是预设就返回 null */
export function presetOpener(id: string | undefined): ScenarioOpener | null {
  if (!id) return null
  return PRESET_SCENARIOS.find((p) => p.id === id)?.opener ?? null
}

/** 三段式场景标识：身份-主题-目的 */
export function scenarioLabel(s: Pick<Scenario, 'relationSelf' | 'topic' | 'purpose'>): string {
  const topicHead = s.topic.replace(/[。！？.!?]/g, '').slice(0, 6) || '练习'
  return `${s.relationSelf}-${topicHead}-${s.purpose}`
}

/** 训练页用的两段式：身份-主题 */
export function scenarioLabelShort(
  s: Pick<Scenario, 'relationSelf' | 'topic'>,
): string {
  const topicHead = s.topic.replace(/[。！？.!?]/g, '').slice(0, 4) || '练习'
  return `${s.relationSelf}-${topicHead}`
}

/* ---------------------------------------------------------------- 演示数据 */

export const DEMO_SCENARIO: Scenario = {
  id: 'sc-1',
  relationSelf: '同事',
  relationOther: '领导',
  peerTraits: EXAMPLE_TRAITS,
  topic: EXAMPLE_TOPIC,
  purpose: '维系关系',
}

export interface Utterance {
  id: string
  seq: number
  speaker: 'me' | 'peer'
  content: string
  /** 情绪（PRD F5.1） */
  mood?: string
  /** 训练态双引导 */
  coach?: {
    /** 我该说什么 */
    say?: { head: string; keywords: string[] }
    /** 对方引申意义 */
    imply?: string
  }
  /** 复盘标注 */
  feedback?: {
    label: 'good' | 'improvable' | 'neutral'
    suggestion?: string
    dimension?: string
  }
  /** 音频起点（秒） */
  t?: number
}

export const DEMO_DIALOG: Utterance[] = [
  {
    id: 'u1',
    seq: 1,
    speaker: 'peer',
    content: '太登对了',
    mood: '得意',
    coach: {
      imply: '她在等你接话，想分享自己的新发现。',
      say: { head: '顺着她的发现问细节', keywords: ['好奇', '细节', '新'] },
    },
    feedback: { label: 'neutral', dimension: 'Communication' },
    t: 0,
  },
  {
    id: 'u2',
    seq: 2,
    speaker: 'peer',
    content:
      '你要是赶飞机不着急的话，要不要跟我们一块去吃饭啊？我先生订了一个新开的法餐厅…',
    mood: '期待',
    coach: {
      imply: '她在邀请你加入，也想借这个场合分享她的浪漫。',
      say: { head: '表现出兴趣，同时给出你的情况', keywords: ['羡慕', '时间', '法餐厅'] },
    },
    feedback: {
      label: 'improvable',
      suggestion: '增加一些个人化的表达，体现更多情感和个人联系。',
      dimension: 'Assertion',
    },
    t: 8,
  },
  {
    id: 'u3',
    seq: 3,
    speaker: 'me',
    content:
      '美玲姐，你真是，工作这么好，老公还这么浪漫，真是让人羡慕呀，我就没这个福气了',
    mood: '平静',
    coach: {
      imply: '你的回应在赞美，但把自己放得很低，可能被读作不真诚。',
    },
    feedback: {
      label: 'improvable',
      suggestion: '试着分享自己的类似经历，而不是只表达羡慕。',
      dimension: 'Empathy',
    },
    t: 26,
  },
  {
    id: 'u4',
    seq: 4,
    speaker: 'peer',
    content: '行，那你先赶飞机吧',
    mood: '失落',
    coach: {
      imply: '她有些失望，语气收住了，话题要结束。',
    },
    feedback: { label: 'neutral', dimension: 'Cooperation' },
    t: 45,
  },
]

/* ------------------------------------------------------------ 评分（SSIS）*/

export const SSIS_DIMENSIONS = [
  { key: 'assertion', name: 'Assertion', cn: '自我主张' },
  { key: 'communication', name: 'Communication', cn: '沟通表达' },
  { key: 'control', name: 'Control', cn: '自我控制' },
  { key: 'cooperation', name: 'Cooperation', cn: '合作' },
  { key: 'empathy', name: 'Empathy', cn: '共情' },
] as const

export interface DimensionScore {
  key: string
  score: number
  text: string
}

export const DEMO_REPORT = {
  total: 72,
  /** 评分可信度标记（F2.7：开启提示会拉低评估真实性） */
  hintsOn: true,
  hintCount: 2,
  summary:
    '对话中，美玲炫耀展示了她的家庭幸福和丈夫的浪漫。而你则通过一系列的称赞和自我贬低，表现出对美玲生活的羡慕和对她的尊重，希望借此讨好她并保持良好的关系。',
  dimensions: [
    { key: 'assertion', score: 48, text: '自我主张偏弱，更多在顺应对方' },
    { key: 'communication', score: 82, text: '表达清晰，内容积极' },
    { key: 'control', score: 74, text: '情绪稳定，未出现急躁' },
    { key: 'cooperation', score: 80, text: '有倾听和共享的态度，表现出合作精神' },
    { key: 'empathy', score: 76, text: '表现出对他人的意见和需求的理解' },
  ] as DimensionScore[],
  advice: '增加一些个人化的表达，体现更多情感和个人联系。',
}

/* -------------------------------------------------------- 历史记录（示例）*/
export interface RecordItem {
  id: string
  label: string
  relation: Relation
  topic: string
  date: string
  score: number
  /** 情绪轨迹 */
  moods: string[]
  /** 简短主题名，用于首页记录行的 chip（如「处理炫耀」） */
  shortTopic?: string
  /** 五维明细（后端落库时写入，首页/记录页用来读真实趋势） */
  dimensions?: Record<string, number>
  /** 本次对话小结 */
  summary?: string
  /** 改进建议 */
  advice?: string
  /** 存档时的完整场景（四要素）—— 「再练一次这个场景」靠它还原真实配置 */
  scenario?: Partial<Scenario>
}

/** Figma 首页记录行 chip 用的短日期（4月29日） */
export function shortDate(date: string): string {
  const m = date.match(/(\d{1,2})月(\d{1,2})日/)
  if (m) return `${m[1]}月${m[2]}日`
  const d = date.match(/(\d{1,2})-(\d{1,2})/)
  if (d) return `${d[2]}月${d[1]}日`
  return date
}

export const DEMO_RECORDS: RecordItem[] = [
  {
    id: 'r1',
    label: '张美玲',
    relation: '同事',
    topic: '处理炫耀',
    shortTopic: '处理炫耀',
    date: '4月29日',
    score: 72,
    moods: ['得意', '期待', '平静', '失落'],
  },
  {
    id: 'r2',
    label: '张小丽',
    relation: '同学',
    topic: '婚礼宴席',
    shortTopic: '婚礼宴席',
    date: '4月30日',
    score: 81,
    moods: ['平静', '疑惑', '期待'],
  },
  {
    id: 'r3',
    label: '王大志',
    relation: '朋友',
    topic: '社团破冰',
    shortTopic: '社团破冰',
    date: '5月1日',
    score: 65,
    moods: ['期待', '平静', '开心'],
  },
  {
    id: 'r4',
    label: '领导-汇报进度-维系关系',
    relation: '领导',
    topic: '汇报项目进展，希望得到继续支持。',
    shortTopic: '汇报进度',
    date: '11-18 09:30',
    score: 88,
    moods: ['平静', '期待'],
  },
]

/* -------------------------------------------------------- 成长趋势（示例）*/

export const DEMO_TREND = {
  'communication': [58, 64, 70, 82],
  'empathy': [60, 62, 68, 76],
  'assertion': [42, 45, 44, 48],
  'cooperation': [66, 70, 74, 80],
  'control': [71, 72, 75, 74],
} as Record<string, number[]>
