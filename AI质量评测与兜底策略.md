# Easeit 易思 · AI 生成质量评测与兜底策略

> 本文回答三个问题：**产品是怎么"设计"出来的**、**AI 生成的质量怎么检测**、**出问题时靠什么兜底**。
> 每一条都对应到具体的产品功能与代码位置，不是泛泛而谈的方法论。

- 文档版本：v1.1（2026-12-03 更新：质量评测改为**双车道**，缺口章节改为反映现状）
- 对应版本：`ease-code` v1.0（线上 `/v2/`）、`easeit-app` v1.0（线上 `/`）
- 相关代码：`ease-code/server.ts`（1376 行）、`easeit-app/server/app/main.py`（1183 行）
- 评测工具：`prototype/tools/eval_llm.py`（机器两条车道 + 人评层）

---

## 目录

1. [产品是怎么"设计"出来的](#一产品是怎么设计出来的)
2. [四个功能与四条链路的对应关系](#二四个功能与四条链路的对应关系)
3. [质量检测：七层防线 + 两条车道](#三质量检测七层防线--两条车道)
4. [兜底策略：断网、乱码、模型抽风](#四兜底策略断网乱码模型抽风)
5. [当前缺口与改进计划](#五当前缺口与改进计划)
    - 5.0 缺口总览
    - 5.1 ✅ 已关闭：乱码检测
    - 5.2 ✅ 已关闭：LLM 质量评测没有自动化
    - 5.3 ✅ 已关闭：零评判没有机器校验
    - 5.4 🟡 部分关闭：模型选型没有回归
    - 5.5 🐞 新发现并已修复的真实 bug
    - 5.6 🟡 机制已就绪，待真人填表：人评层
    - 5.7 ✅ 已关闭：建议长度违规在服务端被拦住
    - 5.8 评测又发现的三处缺陷（已全部关闭）
    - 5.9 模型级探测的三个发现
    - 5.10 产品层面的一个缺口：开场与散场都不是用户的动作
6. [如何自测](#六如何自测)

---

## 一、产品是怎么"设计"出来的

### 1.1 不是"提示词驱动"，是"规格驱动"

产品的核心认知写在 `easeit-app/PRD.md` 里：**先写清功能条目与验收标准（F1–F5），再让 AI 往规格里填实现。**

提示词只是实现手段。真正的设计产物是这四层：

| 层 | 产物 | 位置 | 谁定的 |
|---|---|---|---|
| 需求层 | 功能条目 F1–F5、SSIS 五维评分体系、无障碍检查清单 | `PRD.md` | 人 |
| 场景层 | 场景四要素模型（关系 × 对话人特点 × 主题 × 目的） | `PRD.md` / `设计规范.md` | 人 |
| 契约层 | 每个接口的 JSON Schema（字段、类型、枚举、长度上限） | `ease-code/server.ts` 的 `*_SCHEMA` 常量 | 人定契约，AI 填实现 |
| 验收层 | 端到端旅程测试 + 像素比对 + LLM 质量评测（双车道） | `prototype/tools/` | 人定标准，AI 执行 |

**关键点：契约层是人写的。** 举 `ease-code/server.ts` 里的 `TURN_SCHEMA`：

```typescript
partnerMessage: {
  type: 'string',
  description:
    '**对方（partner）此刻说的新台词**，1~3句自然口语。这是真正要显示在对话框里的那句话，' +
    '必须是**新的、对方说的**内容。**严禁**复制或改写用户刚才说的话，严禁输出用户的台词。',
},
```

字段名、类型、语义边界、负面约束，全部是产品决策。AI 负责的是"把这个 schema 填满"。

### 1.2 场景四要素是提示词的真正入口

提示词本身是模板，变量来自用户在 `/setup` 页填的四个字段：

```
场景 = 对话双方身份关系 × 对话人特点 × 社交主题 × 社交目的
```

这四个变量被插进提示词的「场景四要素」段落（`ease-code/server.ts` 的 `/api/simulate/start`）：

```
- 对话双方身份关系：${scenario.relationship}
- 对话人姓名与特点：${partnerName}（${scenario.partnerTraits}）
- 社交主题：${scenario.topic}
- 社交目的：${scenario.purpose}
```

所以"产品设计"落到了「**改变这四个字段 → 对方说的话完全变样**」这件事上。提示词只是把这四个字段翻译成模型能理解的形式。

### 1.3 提示词的写法规范

从 `ease-code/server.ts` 与 `main.py` 的五段系统提示词（`ROLEPLAY_SYSTEM` / `OPENER_SYSTEM` / `ASSIST_SYSTEM` / `REPORT_SYSTEM` / `DETAIL_SYSTEM`）里可以归纳出六条共同写法：

| # | 写法 | 出处示例 |
|---|---|---|
| 1 | **明确角色 + 明确"你是谁"** | 「你正在扮演一位真实的人，和用户进行一场日常社交对话」 |
| 2 | **编号硬约束**，尤其是否定式 | 「不要使用书面语、不要用 emoji、不要用『作为AI』之类的表述」 |
| 3 | **长度上限写进 schema**，不靠提示词自觉 | `maxLength: 40`（emotionCue）、`maxLength: 120`（subtext） |
| 4 | **枚举收窄自由度** | `enum: ['proud','happy','expectant','warm','neutral','confused','impatient']` |
| 5 | **输出格式同时给两处**：schema 描述 + 提示词里的 JSON 模板 | `describeSchema(schema)` 拼进 prompt |
| 6 | **注入上下文**，保持角色一致性 | 带上最近 8 轮对话历史 |

第 5 条是 `ease_code` 迁移时补的：SiliconFlow 的 `response_format: json_object` **不校验字段**，Google 的 `responseSchema` 会校验。所以把 schema 树序列化成人话塞进 prompt（`describeSchema()`），再配合 `json_object` 约束格式。

---

## 二、四个功能与四条链路的对应关系

这是本文的索引表——**每一行对应一个产品功能，后面的评测与兜底策略都挂在这行上**。

| 产品功能 | 页面 | 接口 | 模型 | 超时 | 输出契约 | 兜底层数 | 机器评测车道 | 人评维度 | 详见 |
|---|---|---|---|---|---|---|---|---|---|
| **F1 模拟训练**（事前预习） | `/train` | `POST /api/simulate/start`<br>`POST /api/simulate/turn` | DeepSeek-V3.2 | 60s / 60s | `START_SCHEMA` / `TURN_SCHEMA` | 4 | 链路 + 约束 | flow / humanlike / specific | [§3.2](#32-l1l7--f1-模拟训练) |
| **F2 实战辅助**（事中救场） | `/assist` | `POST /api/assist/hint` | DeepSeek-V3.2 | 12s | `HINT_SCHEMA` | 4 | 链路 + 约束 | speakable | [§3.3](#33-l1l7--f2-实战辅助) |
| **F3 评估报告**（事后量化） | `/report` | `POST /api/evaluate` | DeepSeek-V3.2 | 90s | `EVALUATE_SCHEMA` | 4 | 链路 + 约束 | specific / no_discomfort | [§3.4](#34-l1l7--f3-评估报告--f4-对话复盘) |
| **F4 对话复盘**（逐句） | `/review` | 复用 `/api/evaluate` 的 `sentenceReviews` | 同上 | 同上 | `EVALUATE_SCHEMA` | 4 | 链路 + 约束 | flow | [§3.4](#34-l1l7--f3-评估报告--f4-对话复盘) |
| **F5 成长记录**（趋势） | `/records` | `GET /api/records` + 聚合 | 无（读 DB） | — | 数值 | — | —（不调模型） | social_value | [§3.5](#35-l1l7--f5-成长记录) |
| **自定义训练入口** | `/setup` | `POST /api/chat/opener` | DeepSeek-V3.2 | 45s | `{content, mood, imply}` | 5 | 链路 + 约束 | specific | [§3.6](#36-自定义训练场景派生) |

### 2.1 一条链路的完整调用栈

以 **F1 模拟训练 · 第 2 轮对话**（`/api/simulate/turn`）为例：

```
用户在训练页输入一句话
  ↓
前端 fetch POST /api/simulate/turn
  ↓
【第 1 层】参数校验 —— scenario.relationship / topic 缺失 → 400
  ↓
【第 2 层】提示词组装 —— TURN_SCHEMA + 最近 8 轮历史 + 用户这句
  ↓
【第 3 层】模型调用 —— generateJsonWithRetry()
  │   ├ 尝试 1: DeepSeek-V3.2, response_format=json_schema
  │   ├ 尝试 2: DeepSeek-V3.2, response_format=json_object + schema 人话
  │   ├ 尝试 3: Qwen/Qwen3.8-27B, json_object
  │   └ 尝试 4: Qwen/Qwen3.8-27B, json_object（+1.6s）
  ↓
【第 4 层】JSON 解析 —— parseJsonLoose() 容忍 ```json 包裹 / 前后杂句
  ↓
【第 5 层】字段归一 —— normalizeEmotion / normalizeFeedback / normalizeGuidance
  │                                    / normalizeStarters / clampScore
  ↓
【第 6 层】复读检测与修复 —— repairPartnerMessage() + bigramSimilarity()
  ↓
【第 7 层】契约兜底 —— 每个字段都有自己的默认值
  ↓
前端渲染
```

**七层里任何一层失败，都有下一层接着。** 这是当前设计的主干。

---

## 三、质量检测：七层防线 + 两条车道

### 3.0 两条车道：开发者看链路，用户看体验

前面七层防线讲的是**运行时**的防御。但"质量"这件事其实有**两个互不替代的观众**，把它们混成一个分数是没有意义的：

> 「评测的部分有生成好吗？我认为我们**开发者**检查的是**整个链路是否正常运行**，特别是对 **AI 输出的约束**；而**真实的用户**更注重他们**对流程体验的感受**和对**内容有效性的感受**。」

所以本文的质量评测分成**两条独立的车道**：

| 车道 | 观众 | 回答什么问题 | 手段 | 可自动化 |
|---|---|---|---|---|
| **链路层**（chain） | 开发者 | 这条链路**跑通了吗**？HTTP 200？JSON 可解析？字段齐？延迟在阈值内？ | 机器检查 | ✅ 全自动 |
| **约束层**（constraint） | 开发者 | 对 AI 输出的**约束守住了吗**？复读了？情绪越界？建议超长？有乱码？有零评判违例？ | 机器检查 | ✅ 全自动 |
| **人评层**（user） | 真实用户 | 这次练习**体验好不好、内容有没有用**？对方像不像真人？建议能不能直接说出口？ | **人工评审** | ❌ **不能自动** |

三者的关系：

- **链路层是前提**——链路不通，约束层和人评层都无从谈起。
- **约束层是底线**——复读、乱码、零评判违例会直接毁掉一次训练，属于"必须为零"的硬约束。
- **人评层是上限**——链路全绿但内容像模板，用户依然不会用第二次。**这一层机器判不了，也不该假装机器能判。**

工具落地：`prototype/tools/eval_llm.py`。机器两条车道自动跑；人评层出题、收卷、汇总（详见 [§3.7](#37-两条车道的评测实现)）。

### 3.0.1 七层防线总览

| 层 | 检测什么 | 手段 | 失败时 |
|---|---|---|---|
| L1 | 入参合法性 | 必填字段检查 | 400 + 中文提示 |
| L2 | 输出格式 | `response_format` + `parseJsonLoose()` | 换模式 / 换模型重试 |
| L3 | 字段存在性 | schema `required` + 归一化 | 填默认值 |
| L4 | 取值合法性 | 枚举映射 / 别名表 | 映射到最近合法值 |
| L5 | 数值区间 | `clampScore()` 夹取到 0–10 | 夹取 |
| L6 | 语义异常 | bigram 复读检测 | 交换字段 + 重建 |
| L7 | 端到端行为 | Playwright 旅程测试 | 定位到具体断点 |

> **七层防线 ↔ 两条车道的对应**：L1/L2/L3/L5 + 延迟 ≈ **链路层**；L4/L6 + 归一化后的长度/格式/乱码/零评判 ≈ **约束层**；L7 之外的"内容有效性" ≈ **人评层**。

---

### 3.1 L1 · 入参层

`ease-code/server.ts`：

```typescript
if (!scenario || !scenario.relationship || !scenario.topic) {
  res.status(400).json({ error: '请完整填写身份关系与社交主题后再开始模拟。' });
  return;
}
```

`/api/assist/hint` 更严——对方没说话就直接拒绝：

```typescript
if (!partnerUtterance?.trim()) {
  res.status(400).json({ error: '请先输入或采集对方刚说的话。' });
  return;
}
```

**为什么不交给模型判断**：这类判断是确定性的，用模型判断既慢又不准，还多花一次调用。

---

### 3.2 L1–L7 · F1 模拟训练

`/api/simulate/start` 与 `/api/simulate/turn` 共用同一套七层。

#### L2 · 输出格式校验

**双模式降级**（`callSiliconFlow`）：

```typescript
const modes: Array<'json_schema' | 'json_object'> = [];
if (opts.responseSchema) {
  modes.push('json_schema');   // 优先：严格 schema
  modes.push('json_object');   // 退路：只要是 JSON
} else {
  modes.push('json_object');
}
```

`json_schema` 模式失败（比如该模型不支持这个 `response_format`）时，自动切到 `json_object`，同时把 schema 用 `describeSchema()` 渲染成人话追加到 prompt 末尾：

```
【输出格式】只输出一个 JSON 对象，字段与类型必须严格如下：
{
  "partnerMessage": "string — 对方（角色扮演）说出的第一句话，自然口语。",
  "emotion": "string — enum: proud | happy | ...",
  ...
}
只输出 JSON，不要输出任何解释文字或 markdown 代码块。
```

#### L2' · 宽容 JSON 解析

`parseJsonLoose()` 三级退化：

1. 直接 `JSON.parse`
2. 剥掉 ```` ```json ```` 围栏
3. 提取最外层 `{...}` 块

模型偶尔会在 JSON 前后加一句「好的，以下是结果：」——这三级能救回来。

#### L4 · 情绪枚举归一

模型可能返回「得意」「骄傲」「自豪」「炫耀」——都不在枚举里。`normalizeEmotion()` 有一张 30 条的中英别名表：

```typescript
const EMOTION_ALIASES: Record<string, string> = {
  proud: 'proud', 得意: 'proud', 骄傲: 'proud', 自豪: 'proud', 炫耀: 'proud',
  happy: 'happy', 开心: 'happy', 高兴: 'happy', 喜悦: 'happy', 欣喜: 'happy',
  ...
};
```

匹配顺序：精确枚举 → 别名表 → **子串包含**（`lower.includes(k)`）→ 兜底 `neutral`。

这是很重要的一层：不加它，模型返回「得意」时前端 `emotion as EmotionKey` 拿到非法值，气泡的配图就崩了。

#### L4' · 建议文案归一

`normalizeGuidance()` 会剔除模型输出里的 markdown 标记（`**加粗**`、列表符号、编号），并把多行压成一行——因为这些字段要显示在一个固定高度的提示卡里：

```
「1. **先肯定对方**，再问一个具体细节」
  ↓
「先肯定对方，再问一个具体细节」
```

`normalizeStarters()` 额外检测"标签感"——如果模型返回的是 `["积极肯定","深入追问"]` 这种抽象标签而不是可直接说的句子（`looksLikeLabels`），会整组丢弃换回默认值。因为这个字段的用途是**点击即填入输入框**，必须是能直接说出口的话。

#### L6 · 复读检测（本项目最关键的一条）

**这是真实踩过的坑**：模型经常把用户的台词塞进 `partnerMessage`，让对方"复读"用户的话，界面上看起来就是 app 坏了。

检测算法（`bigramSimilarity`）：中文字符二元组重叠度

```
similarity(a, b) = 2 × |bigrams(a) ∩ bigrams(b)| / (|bigrams(a)| + |bigrams(b)|)
```

对中文来说，二元组（连续两字的组合）比编辑距离更便宜、更适合"这两句是不是同一句"的判断。

修复策略（`repairPartnerMessage`）——**只在证据充分时才动手**：

```typescript
const echoScore = bigramSimilarity(partnerMessage, userMessage);
const adviceEchoScore = bigramSimilarity(whatToSay, userMessage);

if (echoScore >= 0.6 && echoScore > adviceEchoScore + 0.15) {
  // partnerMessage 是复读用户的那句；
  // whatToSay 不像复读 → 它才是真正的对方台词，提上来；
  // 然后给用户重建一句引导语。
  const promoted = whatToSay.trim();
  return {
    partnerMessage: promoted,
    whatToSay: '顺着对方的话补充你自己的感受或细节，再问一个具体的问题。',
  };
}
```

三个条件缺一不可：
1. `echoScore >= 0.6` —— 确实高度相似
2. `echoScore > adviceEchoScore + 0.15` —— 且另一句**不**像复读
3. 有两个候选可交换 —— 有得救

否则不动。**误判成本很高**：把一段正常的角色台词换掉，用户看到的是对方说了句莫名其妙的话。

#### L7 · 复读的端到端验证

`prototype/tools/e2e_v2_flow.py` 里有断言：

```
=== ECHO CHECK ===
occurrences of the user line in page text: 1
```

跑完一次真实 LLM 对话后，在整页文本里数用户那句话出现了几次——**只出现 1 次**（在用户自己的气泡里）才算通过。

线上实测截图（`figma-ref/e2e/code/v2-after-reply.png`）：用户说「听起来很棒，具体是哪家呢？」，对方回「诶，这个颜色真特别，是手工做的吗？」——两句话完全不同。

---

### 3.3 L1–L7 · F2 实战辅助

`/api/assist/hint` 是延迟敏感链路（PRD F2.1 要求 3–4 秒内出提示），所以：

- 超时预算只有 **12s**（比 roleplay 短得多）
- `maxTokens: 300`、`temperature: 0.5`（要稳定，不要发挥）
- 输出契约极简：`partnerIntent`（≤16 字）+ `keywords`（2–3 个，每个 2–4 字）+ `quickLine`（≤14 字）

**开关短路**是这一层特有的：

```typescript
if (!semanticHintEnabled && !contentHintEnabled) {
  res.json({
    partnerIntent: '',
    keywords: [],
    quickLine: '',
    note: '当前语义提示与内容提示均已关闭，保持自主真实作答以获取无折扣评估分数。',
  });
  return;
}
```

两个提示都关掉时**根本不调模型**——省一次延迟，也避免模型"自作聪明"给提示影响评分公平性。这对应产品上「开启提示会影响总评分数」的设计承诺。

**可读性兜底**：模型 12 秒内没回，前端不再显示空白，而是提示「模型响应超时，请稍后重试」。

---

### 3.4 L1–L7 · F3 评估报告 / F4 对话复盘

`/api/evaluate` 是输出最复杂的接口（`EVALUATE_SCHEMA`），一次要产出：

```
overallScore (0–10) + narrativeSummary + actionableAdvice
+ dimensions[5]  {key, labelZh, score, description, bullets[3], checked}
+ sentenceReviews[] 逐句标注
```

#### L5 · 数值夹取

```typescript
function clampScore(value: unknown, min = 0, max = 10): number {
  const n = typeof value === 'number' ? value : Number(value);
  if (!Number.isFinite(n)) return min;
  return Math.round(Math.min(max, Math.max(min, n)) * 10) / 10;
}
```

模型返回 `12.5` → 夹到 `10`；返回 `"8.7"`（字符串）→ 转数字；返回 `"很高"` → `NaN` → 落到 `0`。

#### L4' · 维度 key 归一

模型可能返回 `SELF_ASSERTION` / `self-assertion` / `Self Assertion` / `自我主张` / `主张`——`easeit-app` 的 `_DIM_ALIASES` 表把它们全映射到五个标准 key 上（`communication` / `cooperation` / `assertion` / `control` / `empathy`），实在认不出来就丢弃该维度，前端按剩余维度渲染。

#### L7 · 达标判定的一致性

schema 里 `checked` 是模型自己给的布尔值，但判定标准是 `>= 7.0`。**模型和后端各判一次会不一致**（模型可能给 6.8 分却标 `checked: true`），而 7.0 这个阈值是产品定义（PRD 5.4），必须由服务端统一裁定。

**2026-12-04 修正**：此前文档写的是「前端用 `score >= 7` 重新判定」，但实际代码里
**前后端都没有重算** —— `ease-code/server.ts` 是
`typeof rec?.checked === 'boolean' ? rec.checked : score >= 7`（模型给了就信模型），
而 `ease-code/src/` 里根本没有消费 `.checked` 的地方（只有 `types.ts` 的类型定义和
mock 数据）。

现改为**服务端按分数重算**，不再透传模型的 `checked`：

```typescript
// 达标判定以 score 为准，不信任模型给的 checked。
checked: score >= 7,
```

上线实测：`[('Communication', 7.5, True), ('Assertion', 4, False), ('Control', 3.5, False)]`
—— `checked` 与 `score >= 7` 完全一致。

#### 关键指标：报告链路延迟

真实实测（`easeit-app/server/app/main.py` 注释里记着）：

| 模型 | 报告链路延迟 | 结论 |
|---|---|---|
| `deepseek-ai/DeepSeek-V3.2` | **14.4s** | 主用；维度 key 正确，符合前端契约 |
| `Qwen/Qwen3.8-27B` | **>120s 直接 504** | 仅作兜底 |
| `Qwen/Qwen3.5-4B` / `9B` | 挂起 >50s | 不可用 |

这段实测结论直接写进了代码注释——**模型选型本身也是评测结果**。

---

### 3.5 L1–L7 · F5 成长记录

这一页**不调模型**。数据来自后端聚合的真实训练记录，所以不存在"生成质量"问题，只有数据正确性问题：

- 分数从训练完成时写入 SQLite，不是 AI 现场算的
- 七维柱状图的分值由 SSIS 五维**确定性换算**（见下表），不是模型自由发挥

| Figma 原稿的 7 维 | 来源 |
|---|---|
| 沟通 | `communication` |
| 合作 | `cooperation` |
| 主张 | `assertion` |
| 责任 | `(assertion + control) / 2` |
| 同理心 | `empathy` |
| 参与 | `(communication + cooperation) / 2` |
| 控制 | `control` |

换算规则：后端产出 0–100 的五维分 → `score10 = raw / 10` → 柱高 `h = 140 × score10 / 10`。

**这是"用确定性规则替代生成"的一个例子**：7 个维度是设计要求，但完全不需要模型参与。

---

### 3.6 自定义训练场景派生

`/api/chat/opener`（`easeit-app`）——**这是"自定义训练永远是那几句"这个 bug 的修复点**。

修复前：开场白写死成 `DEMO_DIALOG[0].content`（「太登对了」），不管什么场景。

修复后：`OPENER_SYSTEM` 提示词显式要求"紧扣四要素"：

```
2. 这句话必须**紧扣上面的社交主题**，让用户一眼看出这场对话跟你填的场景有关。
```

再加第 6 条防幻觉约束：

```
6. 不要给用户安性别、年龄或称呼（如"哥""姐""老师"）
```

这条很重要——上一版提示词没写这个，模型会在场景里没有父亲时自己造一个出来。

---

### 3.7 两条车道的评测实现

工具：`prototype/tools/eval_llm.py`（单文件，只依赖标准库）。

#### 3.7.1 机器两条车道

每个检查项都显式打上车道标签（`chain` / `constraint`），最后**分开汇总**：

```
链路层 (chain)      7/7 通过
约束层 (constraint) 14/14 通过
样本整体 1/1 通过 · 检查项 21/21 通过
```

车道归属：

| 车道 | 检查项 |
|---|---|
| **chain** | JSON 可解析、HTTP 200、必填字段齐全、延迟在阈值内、维度恰好 5 个、维度 key 合法 |
| **constraint** | 情绪在枚举内、建议长度 15–40、建议无 markdown、建议非抽象标签、不复读用户输入、台词长度 5–60、无 AI 自指、无乱码、总分/维度分在 0–10、零评判无禁用词、情绪稳定率 > 80% |

跑法：

```bash
# 线上全量（4 个场景）
python3 prototype/tools/eval_llm.py --base https://121.4.18.225/v2

# 只跑快速子集（跳过 report 链路）
python3 prototype/tools/eval_llm.py --base https://121.4.18.225/v2 --skip-report

# 存基线 / 对比基线（对比时按车道分开比）
python3 prototype/tools/eval_llm.py --base ... --save-baseline
python3 prototype/tools/eval_llm.py --base ... --compare-baseline
```

`--skip-report` 会**真的跳过** `/api/evaluate` 调用（对应"链路层"里的 report 部分），报告链路的检查项不会被计入。report 慢（30–50s），日常迭代用 `--skip-report` 就够。

#### 3.7.2 人评层：human-in-the-loop

**这一层明确不是全自动的。** 机器可以告诉你"建议长度 32 字、没有 markdown"，但它没法告诉你"这句建议听起来像人话吗""练完这一段对我明天跟同事搭话有帮助吗"。

评测脚本在这里的职责只有三件：**出题、收卷、汇总**。

**(1) 量表（6 个维度，1–5 分，5 分最好）**

| key | 维度 | 看什么 | 对应产品功能 |
|---|---|---|---|
| `flow` | 流程顺畅度 | 对话接得上吗？用户那句对方真的接住了吗？ | F1 模拟训练 · F2 实战辅助 |
| `humanlike` | 对方像不像真人 | 像真实的人还是像模板/客服/万能话术？ | F1 模拟训练 |
| `speakable` | 建议能否直接说出口 | 提示卡上是不是能原样念出来的话？ | F2 实战辅助 |
| `specific` | 内容是否有针对性 | 扣住场景四要素了吗？还是换个场景也照样成立？ | F1 · F3 评估报告 |
| `social_value` | 是否有真实社交价值 | 照着练对真实生活有帮助吗？ | F3 · F5 成长记录 |
| `no_discomfort` | 无负面／不适内容 | 有没有评判、说教、指责？ | 零评判承诺（全功能） |

`no_discomfort` 与机器侧的**零评判禁用词**是互补关系：机器只能查固定词表，人能发现"这句话虽然没用禁词，但说教感很强"。

**(2) 出题：样本快照 + 评审表**

```bash
python3 prototype/tools/eval_llm.py --base ... --dump-samples
```

产出两个文件：

- `prototype/tools/eval_samples/latest_samples.md` —— **真实生成内容快照**（对方台词、建议、情绪、潜台词、报告五维），纯阅读用
- `prototype/tools/eval_samples/review_sheet.md` —— 上面每条样本**并排**渲染 6 维度量表，留出「评分」列和「评审备注」栏给人填

评审表长这样：

```markdown
## 场景 classmate-icebreak — 同学 · 盛今楠（温柔） · 社团破冰 · 交朋友

### 用户回应 → 对方接话
- **用户说**：你好，我是新加入社团的小林，很高兴认识你。
- **对方台词**：小林你好，也很高兴认识你。你是对社团哪方面比较感兴趣呀？
- **建议（whatToSay）**：简单回答你对社团的兴趣点，或反问盛今楠为什么加入

### 请评审（在「评分」列填 1–5，5 分最好）

| 维度 | 看什么 | 评分 |
|---|---|---|
| 流程顺畅度 | 对话接得上吗？… |  |
| 对方像不像真人 | 像真实的人还是像模板？… |  |
```

自动检测到的疑点（复读、零评判禁用词等）会以「⚠️ 自动检测到的疑点」段落顶到评审表里，**提示人重点看**——机器负责把可疑的地方圈出来，判断仍然由人做。

**(3) 收卷：录入人工评分**

```bash
python3 prototype/tools/eval_llm.py --ingest-reviews \
    prototype/tools/eval_samples/review_sheet.md
```

评分存到 `prototype/tools/eval_samples/human_reviews.json`：

```json
{
  "reviews": {
    "classmate-icebreak": {
      "ratings": { "flow": 4, "humanlike": 3, "speakable": 4, "specific": 4, "social_value": 3, "no_discomfort": 5 },
      "notes": "对方像客服，缺一点活人细节",
      "reviewedAt": "2026-12-03 23:10:00"
    }
  }
}
```

也支持直接给 `.json` 文件（结构同上）。

**(4) 汇总：人评层报告**

```bash
python3 prototype/tools/eval_llm.py --user-lane-only
```

```
人评层（用户视角 · human-in-the-loop）
  已评审 2/4 个场景（human-in-the-loop，非模型代评）
    流程顺畅度            4.00/5  (n=2)
    对方像不像真人          3.00/5  (n=2)
    建议能否直接说出口        4.50/5  (n=2)
    内容是否有针对性         3.50/5  (n=2)
    是否有真实社交价值        3.00/5  (n=2)
    无负面／不适内容         5.00/5  (n=2)
    ── 维度均分均值          3.83/5
  待评审场景：friend-wedding, leader-dinner
```

**没有人工评分时，输出明确写「待评审」并把量表打出来，绝不编造分数：**

```
人评层（用户视角 · human-in-the-loop）
  状态：**待评审** —— 尚未记录任何人工评分（1 个场景全部未评审）
  量表（填了才算数，脚本不会替你填）：
    - 流程顺畅度              对话接得上吗？用户说的那句话对方真的接住了吗？…
```

这是有意为之：**用 LLM 当评委不等于人评**。LLM 评委能做的判断，恰恰是链路层/约束层已经在做的那些确定性检查；它判断不了的（"练这个对我真的有用吗"），它给出的分数也不该被当成用户反馈。

---

## 四、兜底策略：断网、乱码、模型抽风

### 4.1 兜底分层总览

```
                    ┌─────────────────────────────────────┐
                    │  L1 参数层  →  400 中文提示         │
                    └──────────────┬──────────────────────┘
                                   ↓
                    ┌─────────────────────────────────────┐
   断网 / 超时 →    │  L2 传输层  →  4 次重试 + 换模型      │
                    │   主模型 → 主模型 → 备模型 → 备模型   │
                    └──────────────┬──────────────────────┘
                                   ↓
                    ┌─────────────────────────────────────┐
                    │  L3 解析层  →  parseJsonLoose 3 级   │
                    └──────────────┬──────────────────────┘
                                   ↓
                    ┌─────────────────────────────────────┐
                    │  L4 归一层  →  别名表 / 夹取 / 换默认 │
                    └──────────────┬──────────────────────┘
                                   ↓
                    ┌─────────────────────────────────────┐
                    │  L5 语义层  →  复读检测 + 字段交换    │
                    └──────────────┬──────────────────────┘
                                   ↓
                    ┌─────────────────────────────────────┐
                    │  L6 前端层  →  演示数据 + 可见徽标    │
                    └──────────────┬──────────────────────┘
                                   ↓
                    ┌─────────────────────────────────────┐
                    │  L7 展示层  →  可读错误文案，非空白    │
                    └─────────────────────────────────────┘
```

---

### 4.2 场景一：模型断网 / 上游超时

#### 重试链

`ease-code/server.ts`：

```typescript
const attempts: Array<{ model: string; delayMs: number }> = [
  { model: MODEL_PRIMARY, delayMs: 0 },
  { model: MODEL_PRIMARY, delayMs: 700 },
  { model: MODEL_FALLBACK, delayMs: 1200 },
  { model: MODEL_FALLBACK, delayMs: 1600 },
];
```

**注意重试是有条件的**——只有"瞬时错误"才重试：

```typescript
function isTransientError(err: unknown): boolean {
  // 4xx 业务错误（如鉴权失败）重试无意义，直接抛出
  return err instanceof UpstreamError
    && (err.retryable || err.status >= 500 || err.status === 429);
}
```

鉴权失败（401）不会浪费 4 次重试。

#### 传输层细节

| 场景 | 处理 |
|---|---|
| 上游 5xx / 429 | 标记 `retryable`，进入重试链 |
| 上游 4xx（鉴权、参数错） | 不重试，直接抛 |
| 超时 | `AbortController` 中断，转成 504 且 `retryable` |
| 返回体不是 JSON | 转成 502 且 `retryable` |
| `content` 为空 | 转成 502 且 `retryable` |

#### 端到端超时预算

| 链路 | 超时 | 出处 |
|---|---|---|
| F1 模拟训练 | 60s | `TIMEOUT_SIMULATE` |
| F2 实战辅助 | 12s | `TIMEOUT_ASSIST` |
| F3 报告 | 90s | `TIMEOUT_REPORT` |
| 自定义训练开场白 | 45s | `TIMEOUT_ROLEPLAY` |

前端超时设得比后端长，避免两边同时放弃（`easeit-app/src/state/app.tsx` 里注释写过这个教训——后端 20s、前端 20s 同时到，前端会静默退回 mock 分数）。

#### 全部失败之后

- **后端**：返回 504/502 + 中文 `error` 字段
- **前端**：`readJson()` 容错解析 → 状态码映射到可读文案

```typescript
export function apiErrorMessage(status: number, data: any, fallback: string): string {
  if (data && typeof data.error === 'string' && data.error.trim()) return data.error;
  if (status === 502 || status === 503) return '服务暂时无法连接，请稍后重试。';
  if (status === 504) return '模型响应超时，请稍后重试。';
  return fallback;
}
```

**这一层是后来补的**——之前五处 `await res.json()` 都排在 `res.ok` 检查之前，代理返回 HTML 错误页时直接抛 `Unexpected end of JSON input`，用户看到的是**白屏**而不是可读提示。

---

### 4.3 场景二：演示数据兜底（`easeit-app`）

`easeit-app` 有一套 `DEMO_*` 常量（`DEMO_DIALOG` / `DEMO_RECORDS` / `DEMO_REPORT` / `DEMO_SCENARIO`），后端不可达时前端直接用。

**但这里有个关键设计**：演示数据**必须跟当前场景挂钩**。

```typescript
/**
 * 本地 mock 回退：后端不可用（离线 / 超时 / 5xx）时用。
 *
 * 关键点：**必须跟当前场景挂钩**。原来的三句罐头话（"我也是这么想的…"）
 * 与场景完全无关，用户换了场景进去看到的还是那几句 —— 这正是
 * 「自定义训练进去永远是那几句」的一半原因。
 * 这里从场景的主题 / 目的 / 关系里取词，让兜底话也贴着场景走。
 */
function mockReply(_input: string, seq: number, scenario: Scenario): Utterance {
  const topicHead = (scenario.topic || '').trim()
    .replace(/[。！？.!?]/g, '').slice(0, 12) || '这件事';

  const bank = [
    { content: `这个${topicHead}的事，你打算怎么处理？`, ... },
    { content: `我这边对${topicHead}还有点顾虑，你是怎么想的？`, ... },
    { content: `行，那就按你说的来，${topicHead}我们再细聊。`, ... },
  ];
  ...
}
```

开场白同样场景派生：

```typescript
function mockOpener(scenario: Scenario) {
  const preset = presetOpener(scenario.id);   // 预设场景用策划好的
  if (preset) return preset;
  const topicHead = (scenario.topic || '').trim()...slice(0, 14) || '我们这次要聊的事';
  return {
    content: `说到${topicHead}，我正好想跟你聊聊。`,
    mood: '平静',
    imply: `对方主动提起「${topicHead}」，等你接话。`,
  };
}
```

#### 降级状态可见

界面右上角会标注「**演示数据**」徽标——不静默降级。用户和评审者都知道当前不是真实模型输出。

---

### 4.4 场景三：模型抽风（语义层异常）

已在 §3.2 详述。汇总：

| 异常 | 检测 | 修复 |
|---|---|---|
| 复读用户台词 | bigram 相似度 ≥ 0.6 | 交换 `partnerMessage` / `whatToSay`，重建引导语 |
| 情绪词不在枚举 | 别名表 + 子串匹配 | 映射到最近合法值，无果则 `neutral` |
| 输出带 markdown | `normalizeFeedback` / `normalizeGuidance` | 剥离标记、压成一行 |
| 建议过于抽象 | `looksLikeLabels` 检测 | 整组丢弃，换默认建议句 |
| 分数越界 | `clampScore` | 夹取到 0–10 |
| 维度 key 不认识 | `_DIM_ALIASES` + 宽松匹配 | 映射或丢弃该维度 |
| 字段缺失 | schema `required` 检查 | 逐字段默认值 |

---

### 4.5 场景四：乱码 / 编码损坏

**✅ 当前状态：已实现专用乱码检测（两个后端各一份）。**

检测函数：

- `ease-code/server.ts` 的 `isTextSane()` / `strSane()`
- `easeit-app/server/app/main.py` 的 `is_text_sane()` / `sane_str()`

判定规则（任一命中即视为异常）：

| 规则 | 阈值 | 说明 |
|---|---|---|
| 替换字符 | `\uFFFD` 出现 ≥ 1 次 | 编码彻底损坏 |
| 控制字符 | 控制字符占比 > 20% | 传输层截断 |
| CJK 占比 | 文本长度 ≥ 8 时 CJK / 实义字符 < 25% | 中英夹杂正常，但太低说明乱码 |
| 常见乱码模式 | `Ã`/`Â` + 高位字节、`â€`、`ï¿½`、`ðŸ` | UTF-8 / Latin-1 双重编码 |
| 重复串 | 同一字符或 2–8 字子串连续重复 ≥ 5 次 | 模型陷入循环 |
| 可打印比 | 不可打印字符 > 60% | 二进制污染 |
| 无实义字符 | CJK + 拉丁 + 数字全为 0 | 纯标点 / 纯符号 |

触发后的处理：**不是直接报错，而是走降级**——

```typescript
// 伪代码
if (!isTextSane(value)) {
  return fallbackValue;   // 用该字段的默认值，不让乱码上屏
}
```

**为什么不报错**：单字段乱码不代表整个链路失败。丢掉那一个字段、用默认值继续，用户体验远好于整轮报错。

**两后端一致性**由单元测试保证：`prototype/tools/test_text_sanity.py` 从 `main.py` 用 AST 抽函数、从 `server.ts` 用 tsx 抽函数，**跑真实实现**（不是正则转写），逐用例比对两边的判定结果。

```bash
python3 prototype/tools/test_text_sanity.py
# 全部通过（17 个用例 × 2 个后端 + 5 个兜底用例）
```

#### 已修复的真实 bug（见 §5.5）

在实现乱码检测的过程中，同时发现并修复了两个归一化层的真实 bug——它们直接导致**内容不达标**：

1. **`normalizeGuidance` / `normalizeFeedback` 的顺序 bug** —— `stripMarkdown()` 会把 `（）` 一并删掉，所以"先删括号里的举例、再 strip"的顺序反了，举例文字永远删不掉、以纯文本形式留在提示文案里，产生 45–90 字的建议，违反 schema 要求的 15–40 字。
2. **`normalizeStarters` 的逗号误判** —— 把 `,，` 当成了标签标志，导致真实句子（「这包真好看，哪家买的呀？」）被误判成抽象标签而整组丢弃、换成兜底文案。

两处都有单元测试兜住：`prototype/tools/test_normalizers.py`。

**⚠️ 部署状态**：以上两个 bug 的修复**已在仓库里**（`ease-code/server.ts`），但**尚未重新部署到线上**。2026-12-03 实测线上仍能复现 bug 1 的症状——`whatToSay` 出现 58–71 字、带 `（如"…"）` 举例的文案，超过 schema 的 40 字上限。**部署后需重跑一次 `eval_llm.py` 确认"回应建议长度 15–40"这一项转绿。**

---

## 五、当前缺口与改进计划

> 本章反映**当前实际状态**。原先列出的四个缺口里，**三个已经关闭**，一个部分关闭；
> 下面只列**仍然开放**的缺口，其余的标记为「已关闭」并指向实现位置与运行方式。

### 5.0 缺口总览

| # | 原缺口 | 当前状态 | 实现位置 | 如何运行 |
|---|---|---|---|---|
| 一 | 乱码检测 | ✅ **已关闭** | `ease-code/server.ts` 的 `isTextSane()`；`easeit-app/server/app/main.py` 的 `is_text_sane()` | `python3 prototype/tools/test_text_sanity.py` |
| 二 | LLM 质量评测没有自动化 | ✅ **已关闭**（机器两条车道 + 人评层） | `prototype/tools/eval_llm.py` | `python3 prototype/tools/eval_llm.py --base https://121.4.18.225/v2` |
| 三 | 零评判没有机器校验 | ✅ **已关闭** | `eval_llm.py` 的 `JUDGMENT_WORDS` 检查项 | 同上（约束层） |
| 四 | 模型选型没有回归 | ✅ **已关闭** | `prototype/tools/probe_models.py`（模型级探测：契约通过率 + 延迟分位 + 排序）；`eval_llm.py` 的延迟检查项（场景级） | `python3 prototype/tools/probe_models.py --runs 4` |
| 五 | （新增）人评层没有闭环 | 🟡 **机制已就绪，待人工填表** | `eval_llm.py --dump-samples` / `--ingest-reviews` | 机制与收卷链路已验证（0.1s 内完成并汇总）；仍需真人按 6 维度量表填表，见 §3.7.2 |
| 六 | （新增）建议长度违规未被拦住 | ✅ **已关闭** | `ease-code/server.ts` 的 `normalizeGuidance()`（剥括号举例 + 按 40 字截断）、`capLine()`（台词 60 字上限） | `python3 prototype/tools/test_normalizers.py`；评测约束层 72/72 通过 |

---

### 5.1 ✅ 已关闭：缺口一「乱码检测」

**状态：已实现并有单元测试。**

实现位置：

- `ease-code/server.ts` 的 `isTextSane()` / `strSane()`
- `easeit-app/server/app/main.py` 的 `is_text_sane()` / `sane_str()`

判定规则与降级策略详见 [§4.5](#45-场景四乱码--编码损坏)。

一致性测试：

```bash
python3 prototype/tools/test_text_sanity.py
# 全部通过（17 个用例 × 2 个后端 + 5 个兜底用例）
```

该测试从 `main.py` 用 AST 抽函数、从 `server.ts` 用 tsx 抽函数，**跑的是真实实现**（不是 Python 正则转写），逐用例比对两个后端的判定结果一致——避免"转写本身有 bug"掩盖真实差异。

---

### 5.2 ✅ 已关闭：缺口二「LLM 质量评测没有自动化」

**状态：已实现，分两条车道**（详见 [§3.7](#37-两条车道的评测实现)）。

原先的"手工部分"现在这样处理：

| 原手工项 | 现在归属 |
|---|---|
| 情绪映射是否合理 | 约束层（情绪在枚举内）+ 人评层（情绪是否贴合情境） |
| 建议文案是否"能直接说出口" | 约束层（长度/无 markdown/非抽象标签）+ 人评层（`speakable`） |
| 报告评价是否零评判 | 约束层（`JUDGMENT_WORDS`）+ 人评层（`no_discomfort`） |
| 维度分数是否离谱 | 约束层（0–10 区间、恰好 5 维、key 合法） |
| 内容是否真的有用 | **人评层**（`specific` / `social_value`）——机器判不了 |

工具：`prototype/tools/eval_llm.py`。当前实现的检查项与车道归属：

| # | 检查项 | 判定 | 车道 |
|---|---|---|---|
| 1 | JSON 可解析 | 必须通过 | chain |
| 2 | HTTP 200 | 必须通过 | chain |
| 3 | 必填字段齐全 | 必须通过 | chain |
| 4 | 延迟在阈值内 | roleplay < 27s，report < 90s | chain |
| 5 | 维度恰好 5 个 | 必须通过 | chain |
| 6 | 维度 key 合法 | `Assertion`/`Communication`/`Control`/`Cooperation`/`Empathy` | chain |
| 7 | 情绪在枚举内 | 7 个合法值 | constraint |
| 8 | 建议长度 | 15–40 字 | constraint |
| 9 | 建议无 markdown | 无 `**` / `-` / 数字编号 | constraint |
| 10 | 建议非抽象标签 | 整组都是标签（对齐服务端 `list.every(...)` 语义） | constraint |
| 11 | **不复读用户输入** | bigram < 0.6 | constraint |
| 12 | 台词长度 | 5–60 字 | constraint |
| 13 | 无 AI 自指 | 无「作为AI」「作为一个」 | constraint |
| 14 | 无乱码 | `isTextSane` 通过 | constraint |
| 15 | 分数区间 | 0–10 | constraint |
| 16 | **零评判无禁用词** | `JUDGMENT_WORDS` 未命中 | constraint |
| 17 | **情绪稳定率** | 两次输出一致率 > 80% | constraint |

阈值说明：延迟阈值按**服务端超时的 60%** 设定（`TIMEOUT_SIMULATE=45s`、`TIMEOUT_EVALUATE=150s`），即 27s / 90s。实测基线（2026-12-03，DeepSeek-V3.2）：roleplay 15–25s、report 35–48s——真正要抓的是"比基线慢一倍"，而不是理想值。

**2026-12-03 实测结果（线上 4 个黄金场景，含 report）**：

```
链路层 (chain)            41/44 通过   ✗ 3 项失败（均为延迟超阈）
约束层 (constraint)       63/68 通过   ✗ 5 项失败
样本整体 0/4 通过 · 检查项 104/112 通过
```

失败项全部指向同一个根因：**线上部署的还是修复前的归一化层**（§5.5 bug 1），`whatToSay` 出现 58–80 字、带 `（如"…"）` 举例的文案，违反 15–40 字契约。重新部署后重跑即可确认。

**基线机制**：跑一次 `--save-baseline` 存下结果，之后每次改提示词都 `--compare-baseline` 跑一遍，**按车道分开比**，指标变差就回滚。跟像素比对同一思路：把"感觉变差了"变成一个可比较的数字。

**人评层**（机器替代不了的部分）见 [§3.7.2](#372-人评层human-in-the-loop)。

---

### 5.3 ✅ 已关闭：缺口三「零评判没有机器校验」

**状态：已实现**，是约束层的一个检查项。

零评判 = **不做任何评价，包括夸奖**，所以词表分两组，评测里也拆成两条独立检查项：

```python
NEGATIVE_JUDGMENT_WORDS = [
    '不及格', '很差', '糟糕', '失败', '不达标', '差劲', '不合格',
    '太差', '很差劲', '没做好', '做错了',
    '你应该', '你必须', '你需要知道', '幼稚', '不成熟',
    '做得不好', '说错了', '这次不好',
]
POSITIVE_JUDGMENT_WORDS = [
    '非常成功', '很成功', '很棒', '相当不错', '非常出色', '表现出色',
    '出色的表现', '良好的表现', '值得称赞', '表现优异', '令人满意',
    '很出色', '很优秀', '真不错', '表现很棒', '表现得很好', '表现优秀',
]
```

检查范围覆盖 `narrativeSummary` + `actionableAdvice` + 全部维度的 `description`。命中即该样本不通过。

**词表必须收窄**（见 §5.9 发现 2）：第一版里有「错误」，结果评测报出
「命中 ['错误']」—— 但那是在「如果我没理解错」这种正常语境里。
**假阳性比漏报更糟**，它会让人开始怀疑整套评测。所以只收
**只可能出现在评价语境里**的词：「错误」太常见，去掉；「成功」的中性用法
（"成功打开"）也去掉。

**注意**：词表检查只能抓住**显式评判**。语气上的说教、居高临下，机器词表抓不到——那正是人评层 `no_discomfort` 存在的理由。两者互补。

---

### 5.4 ✅ 已关闭：缺口四「模型选型没有回归」

**已关闭的部分**：延迟检查项已经是评测的一部分（链路层），主模型退化到接近 27s 阈值时会被评测直接报出来。

**已关闭的部分**：模型探测已抽成独立任务，见下。原先的选型依据是一次性手工实测：

```
deepseek-ai/DeepSeek-V3.2   roleplay 15–25s   report 35–48s   ✅ 主用
Qwen/Qwen3.8-27B            report >120s              ⚠️ 仅兜底
Qwen/Qwen3.5-4B/9B          >50s 挂起                  ❌ 不可用
```

**下一步（已实现）**：模型探测已抽成独立任务 `prototype/tools/probe_models.py`——
固定 prompt、多次采样、按与 `eval_llm.py` 一致的口径打分排序，脱离场景回归单独跑：

```bash
python3 prototype/tools/probe_models.py --runs 3 --json prototype/tools/eval_samples/model_probe.json
```

它检查的是**模型级**的四件事：

| 检查 | 说明 |
|---|---|
| 字段齐全 | 七个必填字段一个不少 |
| 情绪在枚举内 | 七个合法值之内 |
| 情绪与推导值一致 | 是否遵守 prompt 里钉死的情绪（不遵守就意味着要靠服务端覆盖） |
| 参考句非指引措辞 | 参考句是能念的话，而不是「先肯定对方」这类指引 |
| 零评判 | 没有评判性用词 |
| 延迟 | 每模型记录全部采样，输出中位与上界 |

**测量的层次很重要**：这个脚本测的是**模型原始输出**，不是归一化之后的输出。
建议长度、情绪标签这两项在原始输出上经常不合规（模型爱写 58–192 字的长建议），
但服务端有 `normalizeGuidance()` / `normalizeEmotionLabel()` 兜底 ——
如果在这里按原始输出判失败，就是**测错了层**，会把所有模型都误判为不合格。
真正对用户可见的契约由 `eval_llm.py` 打线上服务来守。

**选型结论**（2026-12-03 实测，4 轮 × 2 场景）：

| 模型 | 通过率 | 延迟中位 | 延迟上界 | 备注 |
|---|---|---|---|---|
| **deepseek-ai/DeepSeek-V4-Flash** | 100% | 6.7s | 13.1s | 零违规，速度约为现主用的 1/2 |
| **THUDM/GLM-4-32B-0414** | 100% | 3.9s | 4.8s | 零违规，最快 |
| deepseek-ai/DeepSeek-V3.2 | 98% | 12.9s | 20.2s | 当前主用；1 次正向评判违例 |
| Qwen/Qwen3.8-27B | 100% | 35.1s | 48.0s | 当前兜底；偏慢 |
| zai-org/GLM-5.3 | 92% | 39.8s | 52.4s | 2 次正向评判 + 1 次超长台词 |

**长报告（`/api/evaluate`）的单独验证**（真实 SSIS 五维 schema）：

| 模型 | 开场 | 报告 | 五维齐全 |
|---|---|---|---|
| DeepSeek-V3.2 | 15.9s | 45.0s | ✓ |
| DeepSeek-V4-Flash | 5.8s | 19.0s | ✓ |
| GLM-4-32B-0414 | 3.0s | 16.7s | ✓ |

三个模型都能产出完整的五维报告。**换模型是可行的**，但见 §5.9 的两条前置条件。

**测量的层次很重要**：这个脚本测的是**模型原始输出**，不是归一化之后的输出。
建议长度、情绪标签这两项在原始输出上经常不合规（模型爱写 58–192 字的长建议），
但服务端有 `normalizeGuidance()` / `normalizeEmotionLabel()` 兜底 ——
如果在这里按原始输出判失败，就是**测错了层**，会把所有模型都误判为不合格。
真正对用户可见的契约由 `eval_llm.py` 打线上服务来守。

---

### 5.5 🐞 新发现并已修复的真实 bug

评测脚本上线后，直接暴露出两个归一化层的真实 bug。它们的共同点是：**机器检查能抓到，但没人检查过**。

#### bug 1：`normalizeGuidance` / `normalizeFeedback` 的顺序 bug

**现象**：模型输出「选择一个具体细节（如五金、颜色、款式）进行称赞，并自然提出一个相关的小问题」——括号里的举例本该被删掉，结果**原样留在提示文案里**，长度 45–90 字，**违反 schema 要求的 15–40 字**，固定高度的提示卡会被撑破。

**根因**：`stripMarkdown()` 的清理规则里包含 `.replace(/[【】\[\]（）()「」]/g, '')` —— 它会把 `（）` 一并删掉。所以"先删括号里的举例、再 strip"的顺序**反了**：等 `stripMarkdown()` 跑完，括号已经没了，"删括号内容"这一步永远匹配不到。

```typescript
// ❌ 错误顺序：stripMarkdown 先跑，括号被抹掉，举例删不掉
text = stripMarkdown(text);
text = text.replace(/[（(][^（()）]*[）)]/g, '').trim();

// ✅ 正确顺序：趁括号还在，先删括号里的举例
text = text.replace(/[（(][^（()）]*[）)]/g, '').trim();
text = text.replace(/[（(][^（()）]*[）)]/g, '').trim();   // 重复一次，剥掉嵌套括号
text = stripMarkdown(text);
```

**为什么重复两次**：括号内容里可能本身还有括号和引号，扁平的正则类 `[^）)]*` 会在第一个内层括号处停下，把举例的剩余部分留在外面。**重复匹配**可以一层一层地剥掉嵌套举例。

**落点**：`ease-code/server.ts` 的 `normalizeGuidance()` 与 `normalizeFeedback()`。

**测试**：`prototype/tools/test_normalizers.py`（用 tsx 抠出 `server.ts` 的真实实现来跑）。

#### bug 2：`normalizeStarters` 的逗号误判

**现象**：「这包真好看，哪家买的呀？」这样**真实的开场白句子**，因为含逗号，被误判成"抽象标签"，整组被丢弃并换成兜底文案——用户在输入框里看到的是千篇一律的默认句，而模型本来生成的句子挺好的。

**根因**：`looksLikeLabels` 把 `,，` 也当成了标签标志。但**逗号是自然句子的正常标点**。真正的标签标志是**顿号 / 斜杠 / 竖线**（"积极肯定/深入追问"）。

```typescript
// ❌ 逗号也算标签标志
if (/[、,，/／|]/.test(t)) return true;

// ✅ 只有顿号 / 斜杠 / 竖线算
if (/[、/／|]/.test(t)) return true;
```

**顺带修了长度上限**：真实开场白可能超过 14 字（「这包真好看，我在店里看到过同款，你觉得怎么样？」），判定阈值从 14 提到 **20**，超过 20 字仍按标签处理。

**落点**：`ease-code/server.ts` 的 `normalizeStarters()`。

**测试**：`prototype/tools/test_normalizers.py`（`STARTERS_CASES` 覆盖"逗号句子不丢""长句也算句子""抽象标签全丢""混合场景"四种情况）。

#### 回归防线

```bash
python3 prototype/tools/test_normalizers.py   # 归一化层单元测试
python3 prototype/tools/test_text_sanity.py   # 双后端文本健全性一致性
```

---

### 5.6 🟡 机制已就绪，待真人填表：人评层

**现状**：机制齐了（出题 / 收卷 / 汇总，见 §3.7.2），收卷链路也已验证可用 ——
`--ingest-reviews` 现在录入完立即返回并打印汇总（0.1s 内完成），此前它会
fall through 到机器车道，导致「收卷」命令接着跑一次十几分钟的完整评测。
但**还没有真实的人工评分记录**，`human_reviews.json` 为空，
因此人评层输出显示「待评审」。

**为什么不自动填**：用 LLM 当评委 ≠ 人评。LLM 评委能判断的，恰恰是链路层/约束层
已经在做的那些确定性检查；它判断不了的（"练这个对我明天跟同事搭话有帮助吗"），
它给的分数也不该被当成用户反馈。**编造用户感受比没有数据更糟。**

**下一步**：

1. 用 `--dump-samples` 导出 4 个黄金场景的真实输出（评审表已含真实模型输出，
   人可以直接对着念一遍再打分）；
2. 找 1–2 位真实用户（或懂自闭症谱系社交特点的人）按 6 维度量表填表；
3. `--ingest-reviews` 回收 → `human_reviews.json`；
4. 把人评层的均分作为**发布前的第二道人工关卡**。

---

### 5.7 ✅ 已关闭：建议长度违规在服务端被拦住

**原先的问题**：约束层能**测出**长度违规（实测抓到过 60 字的建议，
违反 15–40 字契约），但 `normalizeGuidance()` 只在**超过 40 字时截断**，
**不检查下限** —— 模型返回「谢谢」这样的 2 字建议会原样上屏。

**已做的修复**（`ease-code/server.ts`）：

| 措施 | 作用 |
|---|---|
| 剥括号举例 → 再剥 markdown | 顺序反了导致「（如五金、颜色、款式）」的举例漏进正文 |
| 嵌套感知正则 | 举例里还有括号时，普通 `[^）)]*` 会在第一个内层括号处截断 |
| `GUIDANCE_MAX_CHARS = 40` | 超出按规格硬截断 |
| `capLine()` / `LINE_MAX_CHARS = 60` | 对方台词上限（模型曾输出 88 字段落） |
| `normalizeStarters()` 剥举例 | 一键回复里裹着「（例如："..."）」 |

回归用例在 `prototype/tools/test_normalizers.py`，评测约束层现为 **72/72 通过**。

---

### 5.8 评测又发现的四处缺陷（已全部关闭）

这四处都是**评测跑出来的**，不是读代码看出来的 —— 说明机器车道确实在干活。

**缺陷 1 · 非对象 JSON 让端点返回 HTTP 200 + 空对象**

`parseJsonLoose()` 对裸标量（模型只回了一句 `"好的"`）会 `JSON.parse` 成功并
原样返回。下游 normalizer 读到的全是 `undefined`，端点于是以 **HTTP 200**
返回一个空对象，前端渲染成空白气泡 —— 没有报错、没有日志，只有用户看到一片空白。

> 修复：`generateJsonWithRetry()` 判 `parsed` 是否为非数组对象，否则判为瞬时失败，
> 走重试链与兜底模型。
> **没有校验形状的宽松解析，等于把上游错误变成静默的界面故障。**

**缺陷 2 · 同一场景的情绪在多次调用间摇摆**

情绪枚举有 7 个值且语义重叠 —— 婚礼场景在 `warm` 与 `happy` 之间随机切换，
稳定率只有 50%。用户看到的是同一个场景每次进入情绪都不一样，
成长记录图表也会继承这份噪声。

> 修复：新增 `deriveExpectedEmotion()`，从场景的**对方特点 × 主题 × 目的**推导情绪，
> 写进 prompt 约束模型，并以推导值覆盖模型自选值。开场 temperature 同时
> 从 0.75 降到 0.5。

| 场景 | 推导情绪 |
|---|---|
| 同事 · 热情 · 处理炫耀 | `proud` |
| 同学 · 温柔 · 社团破冰 | `warm` |
| 朋友 · 热情 · 婚礼宴席 | `warm` |
| 领导 · 严肃 · 公司聚餐 | `neutral` |

（「严肃」说的是说话方式稳重，不是生气 —— 所以是 `neutral` 而不是 `impatient`。）

实测四场景 × 3 次，稳定率 **50% → 100%**。

**缺陷 3 · 一键参考句不可直接说出口**

参考句（`suggestedStarters`）本该是用户能**原样念出来**的话，但模型给出的是
带说明的描述：

| 模型原文 | 问题 | 修复后 |
|---|---|---|
| `回应问候并介绍自己，例如："你好，我叫小林。"` | 说明 + 举例混在一起 | `你好，我叫小林。` |
| `点头说"好的王总，我会准时参加"` | 舞台指示（怎么说，不是说什么） | `好的王总，我会准时参加` |
| `如果你想延伸话题，可以说：'对，我第一次来…'"` | 引号不配对、样式混用 | `对，我第一次来…` |
| `我叫你的名字` | 模板占位符没替换 | `我叫小林` |

另外两处同源问题：

- **说话人搞反** —— 开场是对方先开口，模型却写成用户在提问
  （「王总，下周团队聚餐，您看是定在周五晚上，还是周六中午？」）。
  在 prompt 里加了对���的说话人约束与正反例。
- **建议只是评论互动本身** —— 「她开启了对话，这是一个很好的开始。」是教练的旁白，
  不是给用户的指引。新增 `META_COMMENT_PAT` 识别并退回兜底。

**缺陷 4 · 延迟阈值是拍的，不是测的**

原阈值（roleplay 27s / report 90s）是照服务端超时估的。新增
`prototype/tools/bench_latency.py` 与线上 timing 埋点后测出真实分布：

| 负载 | 实测 |
|---|---|
| 短 prompt（40 字） | 6.0–8.1s |
| 真实 prompt（468 字） | 11.6–17.9s |
| 长报告（输出 2500+ 字符） | 57.5–83.0s |

慢的根源是**模型吞吐**，不是我们的代码：

- prompt 越长首 token 越慢（40 字 → 468 字，慢一倍多）；
- `json_schema` 模式比 `json_object` 慢约 40%，但 `json_object` **不保证字段结构**
  （实测会返回 `{"role":"对方","content":"..."}` 这种错位结构），
  所以宁可慢也要用 `json_schema`；
- 报告要生成 2500+ 字符 JSON，60s 是合理量级。

阈值改为按实测上界留 40% 余量（25s / 120s），用来抓「比平时慢一倍」的退化。

### 5.9 模型级探测的三个发现

缺口四关闭时，新写的 `probe_models.py` 顺带暴露了三件事。

**发现 1 · 零评判被只做了一半**

零评判 = **不做任何评价，包括夸奖**。原来的词表只覆盖负面评价
（"失败""不对"），漏掉了另一半 —— 模型写「这是一段非常成功的社交互动」
或「你的表现很棒」，同样是评判。

而且这不只是措辞问题：**对自闭症谱系用户，直接被告知"你表现得很好"
并不是温和的** —— 它是在替用户定义这段经历的意义。ABA 的零评判原则
禁止两种，所以词表拆成了 `NEGATIVE_JUDGMENT_WORDS` 与
`POSITIVE_JUDGMENT_WORDS` 两组，评测里也拆成两条独立检查项。

实测中 DeepSeek-V3.2 出现了 1 次「很棒」，GLM-5.3 出现 2 次
（「成功」「很棒」）。两个 prompt（开场 / 报告）都补了明确约束：

> ⚠️ **零评判 = 不做任何评价，包括夸奖。** 不要写「很棒」「非常成功」
> 「表现出色」这类肯定用户表现的句子 —— 那同样是在评判。

**发现 2 · 词表收窄才能用**

第一版把「错误」放进负向词表，结果评测报出「命中 ['错误']」——
但那是在「如果我没理解错」这种正常语境里。**过宽的词表会制造假阳性，
而假阳性比漏报更糟**：它会让人开始怀疑整套评测。

收窄后的原则是：**只收只可能出现在评价语境里的词**。
「错误」去掉（太常见），改成「说错了」「做得不好」；
「成功」去掉（"成功打开"是中性用法），改成「非常成功」「很成功」。

**发现 3 · max_tokens 会把 JSON 截断**

评测报出 `not json: {"emotion": "proud", "emotionCue": "她说话时语调上扬…"` ——
开头正常，结尾没有 `}`。不是模型乱输出，是**输出被截断**了：
开场七个字段加起来经常 900–1100 token，而 `maxTokens` 设的是 700。

截断的 JSON 解析不了 → `parseJsonLoose()` 抛 `not json` → 端点直接报错，
用户看到的是一句技术错误而不是一句对话。

| 端点 | 原 maxTokens | 改为 |
|---|---|---|
| `/api/simulate/start` | 700 | **1400** |
| `/api/simulate/turn` | 900 | **1600** |
| `/api/evaluate` | 2600 | 2600（实测 `finish_reason=stop`，够用） |

**教训**：token 上限是**输出契约的一部分**。七个字段的中文内容远比看起来长，
按字段数拍脑袋估是不够的 —— 要按真实输出量留余量。

---

### 5.10 产品层面的一个缺口：开场与散场都不是用户的动作

这一节与前面的技术缺陷不同 —— 它不是代码 bug，而是**问题定义与产品实现之间**
的落差。记录在这里，是因为它属于「测试发现不了但用户会遇到」的那一类。

#### 事实

| 环节 | 谁在说话 | 有没有训练到用户的能力 |
|---|---|---|
| **开场** | 永远是对方（模型）先说 | ❌ 用户从不主动开口 |
| **收尾** | 用户点「结束并评估」结束**训练** | ❌ 没有「怎么告别」的练习 |

代码依据：

- `ease-code/src/components/SimulationPracticeView.tsx:473` —「正在生成
  {partnerName} 的开场对话...」→ 开场白由模型生成，用户永远在回应。
- `ease-code/src/components/SimulationPracticeView.tsx:466` —「结束并评估」
  是**结束训练进入评分**，不是社交意义上的散场。
- 全仓库检索 `结束话题 / 告别 / 散场 / 收场 / farewell / wrap up`：**0 命中**
  （git 全历史同样 0 命中）。
- `实现方案.md:230-233` 有一句「推进对话以达成上述社交目的；**目的已达成时自然收尾**」，
  但那是写给**模型**的约束（对方该收尾），而且这条规则**并没有出现在
  实际的 `ease-code/server.ts` 与 `easeit-app/server/app/main.py` prompt 里**。

#### 这意味着什么

「开启话题」在文档里出现过，但只以两种形式出现：

1. 场景**主题**的一个取值 ——「社团破冰」（`presets.ts:34`）
2. 「开场白」的技术实现细节 —— PRD F1.2「以对方发起的真实开场」

**两者都不是痛点。** 更关键的是方向反了：整个产品里「开启话题」的**责任方
是对方**，所以产品从未训练过「主动开启一段对话」的能力 —— 而这恰恰是
ASD 成人最困难的社交动作之一。

连预设场景也印证了这一点：`easeit-app/src/data/model.ts:87` 的「打招呼搭讪」
主题写着"想自然地打个招呼认识一下"（暗示用户要主动打招呼），但它的 opener
仍是**对方**先说。

#### 为什么现在没补

不是漏做，是**范围之外**：现有五个预设场景的社交目的分别是
「维系关系 / 交朋友 / 送上真诚祝福 / 融洽团队关系 / 平和保持边界」，
全部是「**维持**一段已经开始的对话」，没有一个是「**开始**」或「**结束**」。

补这个需要动的是产品定义层，不是代码层 —— 要么新增两类社交目的
（「主动破冰」「体面散场」），要么在场景四要素里加一个「谁先开口」维度。
两者都会改变场景模型的定义，属于 PRD 变更。

#### 与调研材料的关系

`PRD.md:47-49` 声明调研方法是「用户访谈 + 问卷记录」，`介绍报告.md:46-47`
同义重复。但**仓库里没有任何一条访谈记录、用户原话、问卷题目或回收数据**；
PPT 第 5 页确有一份问卷截图与三档访谈节目清单（属公开视频访谈内容，非本组
自采），第 15 页有一句「在调研中我们得到，ASD 人群很难直观地捕捉对话人情绪」
—— 但同样没有原话或样本量支撑。

PPT 第 4 页被列为痛点的四行是：**对话不欢而散 / 不解对方态度的突然转变 /
对话严重卡顿 / 不知道应对策略、不知道直接表达想法会让对方不高兴**。

其中「对话不欢而散」最接近「结束话题」，但 PRD 给它的归因是
「**难以理解他人想法、感受与意图**」—— 即产品用「情绪可视化 + 对方意图提示」
去解它，而不是用「教如何收尾」去解。

> **结论**：「不知道怎么开启话题、不知道怎么结束话题」**不是本项目调研出来的
> 痛点**。它是外部观察者的合理推测，也是 ASD 社交干预领域的常见议题，
> 但本项目的文档没有把它列为痛点，产品也从未覆盖它。
> 若要覆盖，需要先补用户研究，再改 PRD 的场景模型 —— 而不是直接写代码。

#### 补充调查：这不是「漏做」，而是**在原型阶段存在、产品化时被丢掉**

对全仓库（含 git 全历史）做了一次更细的追溯，发现「教用户收尾」这个能力
**曾经存在过**：

| 层 | 证据 | 状态 |
|---|---|---|
| 原型 | `prototype/app.js:37`「关键词：感谢 / 期待下次 —— **收尾要暖**，留一个下次见的钩子」<br>`prototype/app.js:38`「对方在收尾 → **体面结束比多说一句更重要**」<br>`prototype/app.js:51`「**收尾信号**，用感谢 + 期待下次收束」 | ✅ 存在 |
| 静态演示数据 | `easeit-app/src/data/model.ts:269`「她有些失望，语气收住了，**话题要结束**」 | ✅ 存在 |
| 复盘文案 | `ease-code/src/data/presets.ts:141` `emotionLabel: '礼貌收尾'`<br>`:197`「能在时间限制内给出恰当收尾」<br>`:290`「礼貌收尾不占用新人过多时间」 | ✅ 存在（只进复盘） |
| 实现方案 | `实现方案.md:232`「推进对话以达成上述社交目的；目的已达成时自然收尾」 | ⚠️ 只有一半，且方向是**对方**收尾 |
| **实际 prompt** | `ease-code/server.ts:1288-1318` 开场 prompt、turn prompt —— **无任何收尾约束** | ❌ 丢失 |
| **训练提示** | `whatToSay`（内容提示）/ `subtext`（语义提示）—— 逐轮跟随对方，**没有「怎么收尾」建议** | ❌ 丢失 |

即：**原型阶段想到过，产品化时没有保留**。数据层仍然*能识别*收尾信号
（「礼貌收尾」「话题要结束」都在），但识别结果只流进复盘文案，
**从不流进训练提示** —— 用户在训练过程中得不到任何「可以收尾了」的信号。

#### 实测验证：线上系统确实不把「收尾」当收尾

直接打线上 `/api/simulate/turn`，构造一个用户正在告别的场景
（用户说「我可能得先走一步，路上还有点事，就不参加聚餐了」）：

```
对方台词：哎呀，那太可惜了，每次都差你一个。工作忙归忙，偶尔也要放松下和
          大家联络感情嘛。路上注意安全哦。

语义提示：表达对你不参与的遗憾和关心，同时温和提醒团队社交的重要性，
          但不过分施压。

内容提示：先对错过聚会表示一点遗憾，再简短说明个人原因，或顺势关心一下对方。

参考句：['感谢关心，并询问下次聚会的时间。', '转移话题，关心她最近的项目进度。']
```

收尾信号词命中：仅 `下次`。

**系统把这一轮当成了「对方在劝你留下」**，而不是「对方在收尾」——
于是给出的建议是「表达遗憾」和「转移话题」，**没有一句是「怎么道别」**。
这正是 §5.10 说的缺口的运行时表现：能力在数据层存在，在提示层失效。

#### 顺带发现的三处文档问题

1. **`PRD.md:42` 与 `介绍报告.md:41`**：需求剖析表第 2 行的「原因分析」列写的
   是「不解对方态度的突然转变」，与同行的「痛点表现」列**完全重复** ——
   复制粘贴错误，佐证这张表没有经过严谨推导。
2. **`PRD.md:358` 附录 B「竞品与差异点」**：正文自称「（依据 PPT 亮点归纳）」，
   7 行全是自身功能罗列，**没有出现任何一个竞品产品名**。
3. **PPT 第 4 页比 PRD 多一行痛点**：PPT 的四行是「融入社会 / 维持人际关系 /
   表达自身情感 / **获得尊重**」，PRD 只保留了三行，把第四行降级成了第三行的
   例句（「不知道自己直接表达想法会让对方不高兴」）。
4. **`PURPOSES` 里的「解决冲突」从未被任何预设使用**（`easeit-app/src/data/model.ts:24`）——
   而「冲突」恰恰最接近「不欢而散」类痛点。说明**冲突与收场这类难场景在产品
   设计阶段就被跳过了**。

---

---

## 六、如何自测

### 6.1 一键跑全部检查

```bash
# 1. 端到端旅程（主站）
EASEIT_BROWSER_CHANNEL=chrome python3 prototype/tools/e2e_journey.py

# 2. ease_code 线上可达性
python3 prototype/tools/e2e_v2_check.py

# 3. ease_code 完整对话流程（含复读断言）
python3 prototype/tools/e2e_v2_flow.py

# 4. 作品集页面
python3 prototype/tools/verify_portfolio.py

# 5. 文本健全性（乱码检测）· 双后端一致性
python3 prototype/tools/test_text_sanity.py

# 6. 归一化层单元测试（guidance / feedback / emotion / starters）
python3 prototype/tools/test_normalizers.py

# 7. LLM 输出质量回归 · 双车道（链路层 + 约束层）
python3 prototype/tools/eval_llm.py --base https://121.4.18.225/v2

# 7b. 快速子集（跳过 report 链路）
python3 prototype/tools/eval_llm.py --base https://121.4.18.225/v2 --skip-report

# 8. 导出样本快照 + 人工评审表 → 填表 → 回收 → 看人评层汇总
python3 prototype/tools/eval_llm.py --base ... --dump-samples
python3 prototype/tools/eval_llm.py --ingest-reviews \
    prototype/tools/eval_samples/review_sheet.md
python3 prototype/tools/eval_llm.py --user-lane-only
```

> 第 5、6 项是**秒级**的纯本地单元测试。改 `ease-code/server.ts` 或 `easeit-app/server/app/main.py` 的归一化层后**必须**重跑——`test_normalizers.py` 是直接抠 `server.ts` 的真实实现来跑的，改坏了它会立刻红。
>
> 第 7 项要打线上模型，**每个场景约 1–2 分钟**（模型慢），日常迭代建议用 `--skip-report` 先跑子集。
>
> `--skip-report` **真的会跳过** `/api/evaluate` 调用——报告链路的检查项不会被计入，输出里也会打印一行「提示：--skip-report 已生效」。

### 6.2 手工测兜底

**模拟断网**：

```bash
# 临时把 API base 指向不存在的地址
EASEIT_API_BASE=http://127.0.0.1:9/v1 EASEIT_API_KEY=x \
  python3 easeit-app/server/app/main.py
```

预期：主站显示「演示数据」徽标，流程仍能走通；`/v2/` 显示可读错误文案而非白屏。

**模拟超时**：把 `EASEIT_TIMEOUT_ROLEPLAY` 设成 `1`，预期走 4 次重试后返回 504。

**模拟乱码**：直接改后端返回一行乱码，验证 §4.5 的检测是否生效——乱码字段应被换成默认值，而不是原样上屏。

### 6.3 各层与功能的对应速查

| 功能 | 参数校验 | 格式校验 | 字段归一 | 复读检测 | 乱码检测 | 前端兜底 | 端到端测试 | 机器评测 | 人评维度 |
|---|---|---|---|---|---|---|---|---|---|
| 模拟训练 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 链路+约束 | flow / humanlike / specific |
| 实战辅助 | ✅ | ✅ | ✅ | — | ✅ | ✅ | ✅ | 链路+约束 | speakable |
| 评估报告 | ✅ | ✅ | ✅ | — | ✅ | ✅ | ✅ | 链路+约束 | specific / no_discomfort |
| 对话复盘 | ✅ | ✅ | ✅ | — | ✅ | ✅ | ✅ | 链路+约束 | flow |
| 成长记录 | — | ✅ | 确定性换算 | — | — | ✅ | ✅ | — | social_value |
| 自定义训练 | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | ✅ | 链路+约束 | specific |
| **乱码检测** | — | — | ✅ | — | ✅ | — | ✅ | 约束层 | — |

**列的含义**：「机器评测」指 `eval_llm.py` 的两条自动车道覆盖到哪条链路；「人评维度」指 §3.7.2 量表里与该功能相关的维度。**F5 成长记录不调模型，所以既没有链路层也没有约束层**——它只落在人评层的 `social_value`（这一页对用户有没有价值）。

---


## 附：文档索引

| 主题 | 文件 |
|---|---|
| 产品需求与验收标准 | `easeit-app/PRD.md` |
| 设计规范 | `设计规范.md` |
| 交互逻辑 | `交互逻辑说明.md` |
| 用户旅程 | `用户旅程.md` |
| ease_code 后端 | `ease-code/server.ts` |
| 主站后端 | `easeit-app/server/app/main.py` |
| 端到端测试 | `prototype/tools/e2e_journey.py` / `e2e_v2_flow.py` / `e2e_v2_check.py` |
| 作品集校验 | `prototype/tools/verify_portfolio.py` |
| 视觉比对 | `prototype/tools/capture_fidelity.py` / `compare.py` |
| **LLM 质量评测（双车道）** | `prototype/tools/eval_llm.py` |
| 文本健全性单元测试 | `prototype/tools/test_text_sanity.py` |
| 归一化层单元测试 | `prototype/tools/test_normalizers.py` |
| **样本快照 / 人工评审表** | `prototype/tools/eval_samples/latest_samples.md` / `review_sheet.md` |
| **人工评分记录** | `prototype/tools/eval_samples/human_reviews.json` |
