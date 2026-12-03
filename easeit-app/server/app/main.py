"""
Easeit 易思 —— 后端服务

设计要点（依据 PRD §8 技术方案）：
  · 统一 RPC 层调用大模型，接口层与模型层解耦
  · 人设（Persona）= 对话人身份关系 + 特点
  · 回复逻辑 = 社交主题 + 社交目的
  · 三条链路：
      /api/chat/reply  角色模拟对话（强角色一致性）  → deepseek-ai/DeepSeek-V3.2
      /api/assist      实时辅助提示（3–4s 延迟敏感）  → deepseek-ai/DeepSeek-V3.2
      /api/report      评估报告（结构化长文本多维推理）→ deepseek-ai/DeepSeek-V3.2

隐私（PRD §10）：对话内容本地优先存储，接口不落盘训练日志。
"""

from __future__ import annotations

import json
import os
import re
import time
from typing import Any, Optional

import httpx
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

# --------------------------------------------------------------------------- 配置

API_KEY = os.environ.get("EASEIT_API_KEY", "")
API_BASE = os.environ.get("EASEIT_API_BASE", "https://api.siliconflow.cn/v1").rstrip("/")

MODEL_ROLEPLAY = os.environ.get("EASEIT_MODEL_ROLEPLAY", "deepseek-ai/DeepSeek-V3.2")
# 实测（2026-12-02，SiliconFlow）：
#   Qwen/Qwen3.5-4B / 9B 挂起 >50s，不可用；
#   deepseek-ai/DeepSeek-V3.2 延迟约 2.3s —— 满足 PRD F2.1 的 3–4s 窗口。
# 因此 assist 与 roleplay 同用 DeepSeek-V3.2，roleplay 失败再降级到 Qwen3.8-27B。
MODEL_ASSIST = os.environ.get("EASEIT_MODEL_ASSIST", "deepseek-ai/DeepSeek-V3.2")
# 报告链路实测（2026-12-02，真实 REPORT_SYSTEM 提示）：
#   Qwen/Qwen3.8-27B  >120s 直接 504 超时（长 JSON + max_tokens=1400 太慢）；
#   deepseek-ai/DeepSeek-V3.2  14.4s，且维度 key 正确（assertion/communication/
#   control/cooperation/empathy），符合前端 DIMS 契约。
# 因此 report 主用 DeepSeek-V3.2，失败再降级到 Qwen3.8-27B。
MODEL_REPORT = os.environ.get("EASEIT_MODEL_REPORT", "deepseek-ai/DeepSeek-V3.2")
MODEL_FALLBACK = os.environ.get("EASEIT_MODEL_FALLBACK", "Qwen/Qwen3.8-27B")

TIMEOUT_ROLEPLAY = float(os.environ.get("EASEIT_TIMEOUT_ROLEPLAY", "45"))
# PRD F2.1 要求 3–4 秒内出提示；实测 SiliconFlow 上 4B 模型 P95 约 3.5–6s，
# 这里给足余量，由前端在 3.5s 时先展示占位、拿到结果后替换。
TIMEOUT_ASSIST = float(os.environ.get("EASEIT_TIMEOUT_ASSIST", "12"))
TIMEOUT_REPORT = float(os.environ.get("EASEIT_TIMEOUT_REPORT", "90"))

DATA_DIR = os.environ.get("EASEIT_DATA_DIR", "/opt/easeit/data")

app = FastAPI(title="Easeit API", version="1.0.0", docs_url="/api/docs")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)


# --------------------------------------------------------------------------- 模型

_client: Optional[httpx.AsyncClient] = None


def client() -> httpx.AsyncClient:
    global _client
    if _client is None:
        _client = httpx.AsyncClient(
            base_url=API_BASE,
            timeout=httpx.Timeout(60.0),
            headers={
                "Authorization": f"Bearer {API_KEY}",
                "Content-Type": "application/json",
            },
        )
    return _client


async def chat(
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int = 512,
    temperature: float = 0.7,
    timeout: float | None = None,
    json_mode: bool = False,
    fallback: str | None = None,
) -> tuple[str, dict[str, Any]]:
    """调用大模型。返回 (content, usage)。

    失败或超时时自动切到 fallback 模型（若提供），保证链路不中断。
    """
    try:
        return await _chat_once(
            model,
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
            json_mode=json_mode,
        )
    except HTTPException:
        if not fallback or fallback == model:
            raise
        return await _chat_once(
            fallback,
            messages,
            max_tokens=max_tokens,
            temperature=temperature,
            timeout=timeout,
            json_mode=json_mode,
        )


async def _chat_once(
    model: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int,
    temperature: float,
    timeout: float | None,
    json_mode: bool,
) -> tuple[str, dict[str, Any]]:
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "stream": False,
    }
    if json_mode:
        payload["response_format"] = {"type": "json_object"}

    try:
        resp = await client().post(
            "/chat/completions",
            json=payload,
            timeout=httpx.Timeout(timeout or 60.0),
        )
    except httpx.TimeoutException:
        raise HTTPException(status_code=504, detail=f"model timeout: {model}")
    except httpx.HTTPError as e:
        raise HTTPException(status_code=502, detail=f"upstream error: {e}")

    if resp.status_code != 200:
        raise HTTPException(
            status_code=502,
            detail=f"upstream {resp.status_code}: {resp.text[:300]}",
        )

    data = resp.json()
    try:
        content = data["choices"][0]["message"]["content"]
    except (KeyError, IndexError):
        raise HTTPException(status_code=502, detail="unexpected upstream payload")
    return content or "", data.get("usage", {})


# ---------------------------------------------------------------------------
# 文本健全性检查（乱码 / 截断 / 复读）
#
# 与 ease-code/server.ts 的 isTextSane() 同源。模型可能返回**结构合法但语义
# 损坏**的文本：UTF-8 被当成 Latin-1 解码的乱码、U+FFFD 替换符、被截断的
# 响应带来的控制字符、或者陷入复读循环。其它守卫检查的是「形状」（字段在不在、
# 情绪在不在枚举里），都抓不到这一类。
#
# 本产品的文案是中文，最强的信号是「这个串里到底有多少汉字」。正常中文散文
# 夹杂少量英文和标点，CJK 占比远低于 40%；乱码则远高于它。
# ---------------------------------------------------------------------------

_MOJIBAKE_RE = re.compile(r"[ÃÂ][\x80-\xbf]|â€|ï¿½|ðŸ")
_CONTROL_RE = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")
_CJK_RE = re.compile(r"[\u4e00-\u9fff\u3400-\u4dbf]")
_LATIN_RE = re.compile(r"[A-Za-z]")
_DIGIT_RE = re.compile(r"[0-9]")
_PUNCT_RE = re.compile(r"[\s\u3000-\u303f\uff00-\uffef,.;:!?'\"()\[\]{}<>/\\|@#$%^&*+=~\-]")


def is_text_sane(text: Any) -> bool:
    """判断模型产出的文本是否像一段真实内容。

    返回 True 表示文本可用；False 表示乱码 / 截断 / 复读，应走降级。
    """
    if not isinstance(text, str):
        return False
    s = text.strip()
    if not s:
        return False  # 空串由调用方用默认值处理，不在这里判

    # U+FFFD —— "我们没能解码出这个字符"的通用标记。
    if "\ufffd" in s:
        return False

    # 控制字符占比过高 —— 响应被截断或混入二进制。
    ctrl = _CONTROL_RE.findall(s)
    if ctrl and len(ctrl) / len(s) > 0.2:
        return False

    # 经典乱码签名（UTF-8 被按 Latin-1 解码）。
    if _MOJIBAKE_RE.search(s):
        return False

    # 单个字符重复很多次 —— 模型卡住了。
    if re.search(r"(.)\1{4,}", s, re.DOTALL):
        return False

    # 短子串反复重复 —— 退化循环。
    if re.search(r"(.{2,8}?)\1{4,}", s, re.DOTALL):
        return False

    # 中文占比检查。正常中文文本的汉字应占多数。
    cjk = len(_CJK_RE.findall(s))
    latin = len(_LATIN_RE.findall(s))
    digits = len(_DIGIT_RE.findall(s))
    punct = len(_PUNCT_RE.findall(s))
    meaningful = cjk + latin + digits
    if meaningful == 0:
        return False  # 只有标点

    # 纯数字不是内容（光秃秃的 "12345" 不是句子）。允许含英文字母，
    # 但数字不带任何字母或汉字时不算内容。
    if digits > 0 and cjk == 0 and latin == 0:
        return False

    # 中文太少 —— 大概率不是中文。短词（如「好的」）字符数不够让比例有意义，豁免。
    if len(s) >= 8 and cjk / meaningful < 0.25:
        return False

    # 标点/空格占比过高 —— 不是内容。
    if punct / len(s) > 0.6:
        return False

    return True


def sane_str(value: Any, fallback: str = "") -> str:
    """str() + 健全性闸门：缺失、类型错误、文本损坏时一律返回 fallback。"""
    if isinstance(value, str):
        t = value.strip()
        if not t:
            return fallback
        return t if is_text_sane(t) else fallback
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return str(value)
    return fallback


def parse_json(text: str) -> Any:
    """宽容解析 LLM 返回的 JSON（容忍 ```json 包裹与前后杂句）。"""
    s = text.strip()
    if s.startswith("```"):
        s = s.split("```")[1]
        if s.lower().startswith("json"):
            s = s[4:]
    s = s.strip()
    try:
        return json.loads(s)
    except json.JSONDecodeError:
        pass
    # 退化：截取最外层 {...}
    start = s.find("{")
    end = s.rfind("}")
    if start != -1 and end > start:
        try:
            return json.loads(s[start : end + 1])
        except json.JSONDecodeError:
            pass
    raise ValueError(f"not json: {text[:200]}")


# --------------------------------------------------------------------------- 请求体


class Scenario(BaseModel):
    id: Optional[str] = None
    relationSelf: str = "同事"
    relationOther: str = "领导"
    peerTraits: str = ""
    topic: str = ""
    purpose: str = "维系关系"

    model_config = {"extra": "allow"}


class Utterance(BaseModel):
    id: Optional[str] = None
    seq: int = 0
    speaker: str = "peer"
    content: str = ""
    mood: Optional[str] = None
    # 前端会连同 coach / feedback 一起回传，用 extra 保留，避免被丢弃。
    model_config = {"extra": "allow"}


class ReplyRequest(BaseModel):
    scenario: Scenario
    input: str = ""
    seq: int = 0
    history: list[Utterance] = Field(default_factory=list)


class OpenerRequest(BaseModel):
    """自定义场景的开场白请求（只需要场景本身）。"""

    scenario: Scenario


class ReportRequest(BaseModel):
    scenario: Scenario
    dialog: list[Utterance] = Field(default_factory=list)


class AssistRequest(BaseModel):
    scenario: Scenario
    input: str = ""
    utterance: str = ""


class RecordCreateRequest(BaseModel):
    """保存一条已完成的训练记录。"""

    scenario: Scenario
    score: int = 0
    label: str = ""
    topic: str = ""
    summary: str = ""
    advice: str = ""
    moods: list[str] = Field(default_factory=list)
    dimensions: list[dict[str, Any]] = Field(default_factory=list)
    dialog: list[Utterance] = Field(default_factory=list)


# --------------------------------------------------------------------------- 提示词

ROLEPLAY_SYSTEM = """你正在扮演一位真实的人，和用户进行一场日常社交对话。

## 你的身份（人设）
- 你扮演的人是「{peer_name}」。他/她正和你（用户）面对面说话。
- 你和用户的关系是：{relation}。
- 性格与说话风格：{traits}

## 这场对话的目的（回复逻辑）
- 社交主题：{topic}
- 社交目的：{purpose}

## 严格规则
1. 只输出「{peer_name}」说的话，不要加引号、不要解释、不要描述动作或情绪。
2. 始终保持人设，不要因为用户说了什么就改变自己的身份或性格。
3. 话题要始终围绕「{topic}」，服务于「{purpose}」。
4. 用自然口语，1-3 句话，长度和真实聊天一致。
5. 不要使用书面语、不要用 emoji、不要用「作为AI」之类的表述。
6. 你有自己的立场和情绪：可以炫耀、可以期待、可以不满，要真实。
7. 不要给用户安性别、年龄或称呼（如"哥""姐""老师"）；只说场景里已有信息能支撑的话。
8. 这一轮用户说的话是：「{last_input}」——请直接回应它。

## 输出格式（严格 JSON，不要 markdown 代码块）
{{"content": "你这一轮说的话", "mood": "一个情绪词", "imply": "你这句话背后的真实意思，一句话不超过30字", "keywords": ["用户可以接着说的关键词，2到4个"]}}
情绪词从这些里选：得意、开心、期待、平静、失落、不满、疑惑、惊喜。

注意：content 字段里只写「{peer_name}」说的话，不要加引号、不要解释、不要描述动作或情绪。"""

# 开场白：自定义场景进入训练时，对方说的第一句（PRD F1.2「以对方发起的真实开场」）。
# 必须紧扣四要素（身份关系 × 对话人特点 × 社交主题 × 社交目的），
# 否则用户会觉得「换了场景进去还是那几句」。
OPENER_SYSTEM = """你要写一句真实社交对话的**开场白**——这是对话里对方说的第一句话。

## 对话双方
- 你扮演的人是「{peer_name}」。他/她正和你（用户）面对面说话。
- 你和用户的关系是：{relation}。
- 你自己的性格与说话风格：{traits}

## 这场对话
- 社交主题：{topic}
- 社交目的：{purpose}

## 严格规则
1. 「content」只写「{peer_name}」说的第一句话，不要加引号、不要解释、不要描述动作或情绪。
2. 这句话必须**紧扣上面的社交主题**，让用户一眼看出这场对话跟你填的场景有关。
3. 用自然口语，1-2 句话，长度和真实聊天里的第一句一致。
4. 不要用书面语、不要用 emoji、不要用「作为AI」之类的表述。
5. 你要有自己的立场和情绪，可以期待、可以不满、可以热情，要真实。
6. 不要给用户安性别、年龄或称呼（如"哥""姐""老师"）；只说场景里已有信息能支撑的话。

## 输出格式（严格 JSON，不要 markdown 代码块）
{{"content": "开场白", "mood": "一个情绪词", "imply": "对方这句话背后的真实意思，一句话不超过30字"}}
情绪词从这些里选：得意、开心、期待、平静、失落、不满、疑惑、惊喜。"""

ASSIST_SYSTEM = """你在给一位轻度自闭谱系障碍的成年用户做实时对话辅助。用户正在真实的对话中卡住了。

场景：与「{relation}」的对话，主题是「{topic}」，目的是「{purpose}」。
对话人特点：{traits}
用户刚说的话：{last_input}

请给出两个字段：
- meaning：对方这句话背后的真实意思，一句话，不超过30字。
- keywords：用户接下来可以说出的关键词，2到4个，每个不超过4个字，是能直接说出口的词，不是抽象概念。

要求：极简。不要解释，不要鼓励，不要多余的话。
只输出 JSON：{{"meaning": "...", "keywords": ["...", "..."]}}"""

REPORT_SYSTEM = """你是社交能力评估专家，为轻度自闭谱系障碍（ASD）成年人分析一段社交对话。

## 评估依据
使用 SSIS（Social Skills Improvement System）社交技能提高系统的五个维度：
- Assertion 自我主张
- Communication 沟通表达
- Control 自我控制
- Cooperation 合作
- Empathy 共情

## 场景
用户与「{relation}」的对话，主题「{topic}」，目的「{purpose}」。
对话人特点：{traits}
提示开关状态：{hints}

## 文案原则（必须遵守）
1. 零评判：不写「你这次说得不好」「你需要多练习」这类话。
2. 自然语言优先：总评用一段话概括整场对话和用户的表现，像朋友在复盘。
3. 每个维度一句具体描述，不只给分数。
4. 建议必须可执行：告诉用户下一步具体可以怎么做。
5. 不要使用 emoji。

## 输出格式（严格 JSON，不要 markdown 代码块）
{{
  "total": 0到100的整数,
  "summary": "一段话，60到120字，概括这场对话与用户的表现",
  "dimensions": [
    {{"key": "assertion", "score": 0到100的整数, "text": "一句话维度描述"}},
    {{"key": "communication", "score": 0, "text": "..."}},
    {{"key": "control", "score": 0, "text": "..."}},
    {{"key": "cooperation", "score": 0, "text": "..."}},
    {{"key": "empathy", "score": 0, "text": "..."}}
  ],
  "advice": "一句话可执行的改进建议，25到45字",
  "utterances": [
    {{"seq": 1, "label": "good|improvable|neutral", "suggestion": "给用户这句话的改进建议，20到40字", "dimension": "Assertion|Communication|Control|Cooperation|Empathy"}}
  ],
  "praise": [
    {{"text": "一句具体的肯定，12到24字", "dimension": "Communication"}}
  ],
  "dimension_praise": [
    {{"key": "assertion", "text": "该维度的一句具体肯定，12到24字"}}
  ]
}}

## 逐句标注要求
- "utterances" 数组必须与输入对话的顺序一一对应，seq 从 1 开始，数量与对话轮次完全一致。
- label 只能取 good / improvable / neutral 三者之一：对方的发言一般标 neutral；
  用户（我）的发言里，恰当的表达标 good，有改进空间的标 improvable。
- suggestion 只针对用户自己的发言，给出可执行的下一步改法；对方的发言给具体回应建议。
- dimension 写英文维度名（Assertion / Communication / Control / Cooperation / Empathy）。

## 肯定标签要求（Figma 报告页展示为标签云）
- "praise" 数组给 14 到 20 条，每条是一个**具体的**行为描述（12 到 24 字），
  写用户实际做到了什么，不要写空泛的表扬（如"表现优异"）。
  参考风格："对话初始和应答频繁且恰当""自信地表达了对美玲及其丈夫的赞赏"。
- "dimension_praise" 为五个维度各给一句 12 到 24 字的肯定描述，key 用英文维度名。
- 只描述确实发生的行为，不要编造对话里没有的内容。
"""

DETAIL_SYSTEM = """你是社交能力评估专家，为轻度自闭谱系障碍（ASD）成年人逐维度拆解一段社交对话。

## 评估依据
使用 SSIS（Social Skills Improvement System）社交技能提高系统的五个维度：
- Assertion 自我主张
- Communication 沟通表达
- Control 自我控制
- Cooperation 合作
- Empathy 共情

## 场景
用户与「{relation}」的对话，主题「{topic}」，目的「{purpose}」。
对话人特点：{traits}
提示开关状态：{hints}

## 文案原则（必须遵守）
1. 零评判：不写「你这次说得不好」「你需要多练习」这类话。
2. 每个维度一句话概括（20 到 45 字），说清楚这个维度上用户实际做了什么。
3. 亮点要具体到行为，不要空泛表扬。
4. 待改进项要可执行：告诉用户下一步具体可以怎么做。
5. 不要使用 emoji。

## 输出格式（严格 JSON，不要 markdown 代码块）
{{
  "summary": "一段话，60到120字，概括这场对话与用户整体表现",
  "advice": "一句话可执行的改进建议，25到45字",
  "dimension_summaries": [
    {{"key": "assertion", "text": "该维度的一句话概括"}},
    {{"key": "communication", "text": "..."}},
    {{"key": "control", "text": "..."}},
    {{"key": "cooperation", "text": "..."}},
    {{"key": "empathy", "text": "..."}}
  ],
  "highlights": [
    {{"key": "communication", "label": "good", "text": "一句具体的亮点描述，15到30字"}},
    {{"key": "empathy", "label": "improvable", "text": "一句具体的待改进描述，15到30字"}}
  ]
}}

## 要求
- "dimension_summaries" 必须包含全部五个维度，key 用英文维度名。
- "highlights" 给 6 到 12 条，每条标明属于哪个维度（key）以及是亮点(good)还是待改进(improvable)。
- 只描述对话里真实发生的内容，不要编造。
"""


def peer_name(scenario: Scenario) -> str:
    """从对话人特点里取人名；取不到就用关系称呼。

    「对话人特点」是自由文本，开头常常是名字（"张美玲，最近很幸福…"），
    但也常常直接写性格（"性格随和，喜欢聊最近的新闻…"）。
    这里按「候选前缀 → 是否像人名」逐个判断，避免把"性格随和"当成人名。
    """
    traits = (scenario.peerTraits or "").strip()
    if not traits:
        return f"你的{scenario.relationOther}"

    # 候选切分：按中英文标点 / 空白 / 顿号切成短语
    parts = re.split(r"[，,。；;、\s\.\!\?\:：\n]+", traits)
    parts = [p for p in parts if p]

    for part in parts:
        # 只看开头的 2-4 个字（中文人名长度）
        head = part[:4]
        for n in (4, 3, 2):
            cand = head[:n]
            if len(cand) < 2:
                continue
            if _looks_like_name(cand):
                return cand

    # 兜底：整串开头 2-3 字，若不像人名就用关系称呼
    m = re.match(r"^([一-鿿]{2,4})", traits)
    if m and _looks_like_name(m.group(1)[:3]):
        return m.group(1)[:3]
    return f"你的{scenario.relationOther}"


# 「像人名」的判定：中文姓氏 + 非性格描述词
_NAME_STOPWORDS = (
    "性格", "说话", "喜欢", "最近", "很会", "比较", "有点", "总是", "经常",
    "不太", "容易", "习惯", "脾气", "态度", "语速", "节奏", "情绪", "心思",
    "想法", "观点", "口头", "平时", "平时", "习惯", "喜欢", "讨厌", "关注",
    "在意", "重视", "看重", "说话", "沉默", "内向", "外向", "热情", "冷淡",
    "工作", "生活", "最近", "今天", "昨天", "平时", "一般", "总是",
)

_COMMON_SURNAMES = (
    "张", "王", "李", "赵", "刘", "陈", "杨", "黄", "周", "吴", "徐", "孙",
    "马", "朱", "胡", "郭", "何", "高", "林", "罗", "郑", "梁", "谢", "宋",
    "唐", "许", "邓", "冯", "韩", "曹", "曾", "彭", "萧", "蔡", "潘", "田",
    "董", "袁", "于", "余", "叶", "蒋", "杜", "苏", "魏", "程", "吕", "丁",
    "任", "沈", "姚", "卢", "姜", "崔", "钟", "谭", "陆", "汪", "范", "金",
)


def _looks_like_name(cand: str) -> bool:
    """判断一个中文短语是否像人名。"""
    if len(cand) < 2 or not re.fullmatch(r"[一-鿿]+", cand):
        return False
    if cand[0] not in _COMMON_SURNAMES:
        return False
    # 含性格描述词就不是名字
    return not any(w in cand for w in _NAME_STOPWORDS)


def hint_state(scenario: Scenario) -> str:
    return "本次未开启任何提示，评分反映用户真实表现。"


# 维度 key 归一表：模型可能返回中文名、SSIS 英文别名或各种大小写变体。
_DIM_ALIASES: dict[str, str] = {
    "assertion": "assertion",
    "selfassertion": "assertion",
    "communication": "communication",
    "communicative": "communication",
    "control": "control",
    "selfcontrol": "control",
    "cooperation": "cooperation",
    "cooperate": "cooperation",
    "empathy": "empathy",
    "empathic": "empathy",
    "关系亲密度": "assertion",
    "亲密": "assertion",
    "自我主张": "assertion",
    "沟通表达": "communication",
    "表达": "communication",
    "自我控制": "control",
    "合作": "cooperation",
    "共情": "empathy",
    "情绪表达": "communication",
    "社交得体性": "cooperation",
    "信息明确度": "communication",
    "潜在风险": "control",
}


def normalize_dimension(item: dict[str, Any]) -> dict[str, Any] | None:
    """把模型返回的单个维度映射到前端契约，key 不认识则按顺序兜底。"""
    raw_key = str(item.get("key", "") or "").strip()
    key = _DIM_ALIASES.get(raw_key.lower()) or _DIM_ALIASES.get(raw_key)
    if key is None:
        # 归一化分隔符：SELF_ASSERTION / self-assertion / Self Assertion → selfassertion
        flat = raw_key.lower().replace("_", "").replace("-", "").replace(" ", "")
        key = _DIM_ALIASES.get(flat)
    if key is None:
        # 中文维度名可能带空格/标点，做一次宽松包含匹配
        flat = re.sub(r"[\s·、,，]", "", raw_key)
        for alias, target in _DIM_ALIASES.items():
            if any(ord(c) > 127 for c in alias) and alias in flat:
                key = target
                break
    if key is None:
        return None
    try:
        score = max(0, min(100, int(item.get("score", 0))))
    except (TypeError, ValueError):
        score = 0
    return {"key": key, "score": score, "text": sane_str(item.get("text"), "")}


# --------------------------------------------------------------------------- 接口


@app.get("/api/health")
async def health() -> dict[str, Any]:
    return {
        "ok": True,
        "provider": "live" if API_KEY else "offline",
        "base": API_BASE,
        "models": {
            "roleplay": MODEL_ROLEPLAY,
            "assist": MODEL_ASSIST,
            "report": MODEL_REPORT,
        },
    }


@app.post("/api/chat/reply")
async def reply(req: ReplyRequest) -> dict[str, Any]:
    """角色模拟：对方对用户上一句的回应。

    情绪标注（F5.1）与引申意义原本是第二次 LLM 调用（_enrich），
    两次串行让整条链路要 18–45s，前端 20s 超时后回退到本地 mock，
    用户看到的就永远是「那几句」罐头话。
    现在改成**一次** JSON 调用同时产出 content / mood / imply / keywords；
    只有 JSON 解析失败时才退回「纯文本 + 单独 enrich」的旧路径。
    """
    if not API_KEY:
        raise HTTPException(status_code=503, detail="EASEIT_API_KEY not configured")

    s = req.scenario
    system = ROLEPLAY_SYSTEM.format(
        peer_name=peer_name(s),
        relation=s.relationOther,
        traits=s.peerTraits or "性格随和，说话直接",
        topic=s.topic,
        purpose=s.purpose,
        last_input=req.input or "（用户还没说话）",
    )
    # 带上最近几轮，保持上下文与角色一致性
    messages: list[dict[str, str]] = [{"role": "system", "content": system}]
    for u in req.history[-8:]:
        role = "user" if u.speaker == "me" else "assistant"
        messages.append({"role": role, "content": u.content})
    if req.input:
        messages.append({"role": "user", "content": req.input})

    started = time.time()

    # —— 快路径：一次 JSON 调用拿到全部字段 ——
    try:
        text, usage = await chat(
            MODEL_ROLEPLAY,
            messages,
            max_tokens=400,
            temperature=0.85,
            timeout=TIMEOUT_ROLEPLAY,
            json_mode=True,
            fallback=MODEL_FALLBACK,
        )
        d = parse_json(text)
        content = sane_str(d.get("content"), "").strip('"').strip()
        if content:
            mood = sane_str(d.get("mood"), "平静")
            imply = sane_str(d.get("imply"), "")
            kws = d.get("keywords") or []
            if not isinstance(kws, list):
                kws = []
            return {
                "content": content,
                "mood": mood,
                "imply": imply or None,
                "keywords": [sane_str(k, "") for k in kws][:4],
                "elapsed": round(time.time() - started, 2),
                "usage": usage,
            }
    except (HTTPException, ValueError, TypeError, KeyError):
        # JSON 模式不可用 / 模型没吐合法 JSON —— 走下面的旧路径
        pass

    # —— 兜底路径：纯文本生成 + 单独 enrich（保持原有行为） ——
    content, usage = await chat(
        MODEL_ROLEPLAY,
        messages,
        max_tokens=320,
        temperature=0.85,
        timeout=TIMEOUT_ROLEPLAY,
        fallback=MODEL_FALLBACK,
    )
    content = sane_str(content.strip().strip('"'), "")

    # 顺带产出情绪标注（F5.1）与引申意义，用一次轻量调用
    mood, imply, keywords = await _enrich(s, req.input, content)

    return {
        "content": content,
        "mood": mood,
        "imply": imply,
        "keywords": keywords,
        "elapsed": round(time.time() - started, 2),
        "usage": usage,
    }


@app.post("/api/chat/opener")
async def opener(req: OpenerRequest) -> dict[str, Any]:
    """自定义场景的开场白：对方说的第一句话。

    以前自定义场景的开场白是前端写死的「太登对了」（DEMO_DIALOG[0]），
    用户换了场景进去看到的还是那一句 —— 这正是「自定义训练进去永远是太登对了
    这几句」的由来。这里按场景四要素生成一句紧扣主题的开场白。
    """
    if not API_KEY:
        raise HTTPException(status_code=503, detail="EASEIT_API_KEY not configured")

    s = req.scenario
    system = OPENER_SYSTEM.format(
        peer_name=peer_name(s),
        relation=s.relationOther,
        traits=s.peerTraits or "性格随和，说话直接",
        topic=s.topic,
        purpose=s.purpose,
    )
    started = time.time()
    text, usage = await chat(
        MODEL_ROLEPLAY,
        [
            {"role": "system", "content": system},
            {"role": "user", "content": "请写这句开场白"},
        ],
        max_tokens=220,
        temperature=0.85,
        timeout=TIMEOUT_ROLEPLAY,
        json_mode=True,
        fallback=MODEL_FALLBACK,
    )
    d = parse_json(text)
    content = sane_str(d.get("content"), "").strip('"').strip()
    if not content:
        raise HTTPException(status_code=502, detail="opener: empty content")
    mood = sane_str(d.get("mood"), "平静")
    imply = sane_str(d.get("imply"), "")
    return {
        "content": content,
        "mood": mood,
        "imply": imply or None,
        "elapsed": round(time.time() - started, 2),
        "usage": usage,
    }


async def _enrich(s: Scenario, last_input: str, reply_text: str) -> tuple[str, Optional[str], list[str]]:
    """为对方这句话补充：情绪 / 引申意义 / 关键词。失败时静默降级。"""
    if not API_KEY:
        return "平静", None, []
    system = f"""你是社交教练。对方刚说了一句话，请分析并只输出 JSON。

场景：与「{s.relationOther}」的对话，主题「{s.topic}」，目的「{s.purpose}」。
用户刚说：{last_input}
对方刚说：{reply_text}

输出 JSON：{{"mood": "一个情绪词", "imply": "对方这句话背后的真实意思，一句话不超过30字", "keywords": ["用户可以接着说的关键词，2到4个"]}}
情绪词从这些里选：得意、开心、期待、平静、失落、不满、疑惑、惊喜。"""
    try:
        text, _ = await chat(
            MODEL_ASSIST,
            [
                {"role": "system", "content": system},
                {"role": "user", "content": "分析"},
            ],
            max_tokens=300,
            temperature=0.6,
            timeout=TIMEOUT_ASSIST,
            json_mode=True,
            fallback=MODEL_FALLBACK,
        )
        d = parse_json(text)
        mood = str(d.get("mood") or "平静")
        imply = d.get("imply")
        kws = d.get("keywords") or []
        if not isinstance(kws, list):
            kws = []
        return (
            mood,
            str(imply) if imply else None,
            [str(k) for k in kws][:4],
        )
    except Exception:
        return "平静", None, []


@app.post("/api/assist")
async def assist(req: AssistRequest) -> dict[str, Any]:
    """实时辅助提示：卡顿 3–4 秒后返回「对方意思 + 关键词」。"""
    if not API_KEY:
        raise HTTPException(status_code=503, detail="EASEIT_API_KEY not configured")

    s = req.scenario
    last = req.input or req.utterance or "（用户卡住了，还没说话）"
    system = ASSIST_SYSTEM.format(
        relation=s.relationOther,
        topic=s.topic,
        purpose=s.purpose,
        traits=s.peerTraits or "性格随和",
        last_input=last,
    )
    started = time.time()
    text, _ = await chat(
        MODEL_ASSIST,
        [
            {"role": "system", "content": system},
            {"role": "user", "content": "给提示"},
        ],
        max_tokens=200,
        temperature=0.5,
        timeout=TIMEOUT_ASSIST,
        json_mode=True,
        fallback=MODEL_FALLBACK,
    )
    d = parse_json(text)
    kws = d.get("keywords") or []
    if not isinstance(kws, list):
        kws = []
    return {
        "meaning": sane_str(d.get("meaning"), "对方在等你的回应"),
        "keywords": [sane_str(k, "") for k in kws][:4],
        "elapsed": round(time.time() - started, 2),
    }


@app.post("/api/report")
async def report(req: ReportRequest) -> dict[str, Any]:
    """评估报告：SSIS 五维评分 + 叙事总结 + 改进建议。"""
    if not API_KEY:
        raise HTTPException(status_code=503, detail="EASEIT_API_KEY not configured")

    s = req.scenario
    transcript = "\n".join(
        f"{'我' if u.speaker == 'me' else peer_name(s)}：{u.content}" for u in req.dialog
    )
    system = REPORT_SYSTEM.format(
        relation=s.relationOther,
        topic=s.topic,
        purpose=s.purpose,
        traits=s.peerTraits or "性格随和",
        hints=hint_state(s),
    )
    text, _ = await chat(
        MODEL_REPORT,
        [
            {"role": "system", "content": system},
            {"role": "user", "content": f"请分析这段对话：\n\n{transcript}"},
        ],
        max_tokens=1400,
        temperature=0.4,
        timeout=TIMEOUT_REPORT,
        json_mode=True,
        fallback=MODEL_FALLBACK,
    )
    d = parse_json(text)
    dims = []
    for item in d.get("dimensions", []) or []:
        try:
            dims.append(
                {
                    "key": str(item.get("key", "")),
                    "score": max(0, min(100, int(item.get("score", 0)))),
                    "text": sane_str(item.get("text"), "本维度表现平稳自然。"),
                }
            )
        except (TypeError, ValueError):
            continue
    try:
        total = max(0, min(100, int(d.get("total", 0))))
    except (TypeError, ValueError):
        total = 0

    # 维度 key 归一：模型偶尔返回中文维度名或 SSIS 英文别名，
    # 统一映射到前端 DIMS 契约（assertion/communication/control/cooperation/empathy），
    # 避免报告页出现「未知维度」空行。
    dims = [normalize_dimension(x) for x in dims]
    dims = [x for x in dims if x]

    # 兜底：模型输出结构异常时，用确定性占位保证报告页不空白。
    if not dims:
        dims = [
            {"key": "assertion", "score": total, "text": "本场对话中的自我主张表现。"},
            {"key": "communication", "score": total, "text": "本场对话中的沟通表达表现。"},
            {"key": "control", "score": total, "text": "本场对话中的自我控制表现。"},
            {"key": "cooperation", "score": total, "text": "本场对话中的合作表现。"},
            {"key": "empathy", "score": total, "text": "本场对话中的共情表现。"},
        ]
    if not sane_str(d.get("summary"), ""):
        d["summary"] = "这场对话已完成评估，以下是各维度表现与下一步建议。"
    if not sane_str(d.get("advice"), ""):
        d["advice"] = "下次可以先简短回应对方的邀请，再自然过渡到你想聊的话题。"

    # 逐句复盘标注：seq 与对话顺序一一对应，前端按 seq 回填到每条消息。
    valid_labels = {"good", "improvable", "neutral"}
    per_utt: dict[int, dict[str, str]] = {}
    for item in d.get("utterances", []) or []:
        if not isinstance(item, dict):
            continue
        try:
            seq = int(item.get("seq", 0))
        except (TypeError, ValueError):
            continue
        if seq <= 0:
            continue
        label = str(item.get("label", "neutral")).strip().lower()
        if label not in valid_labels:
            label = "neutral"
        dimension = str(item.get("dimension", "") or "").strip()
        # dimension 统一成前端使用的英文维度名
        dim_key = _DIM_ALIASES.get(dimension.lower())
        if dim_key:
            dimension = {
                "assertion": "Assertion",
                "communication": "Communication",
                "control": "Control",
                "cooperation": "Cooperation",
                "empathy": "Empathy",
            }[dim_key]
        per_utt[seq] = {
            "label": label,
            "suggestion": str(item.get("suggestion", "") or ""),
            "dimension": dimension,
        }

    # 肯定标签云（Figma 报告页）：14–20 条具体行为描述
    praise: list[str] = []
    for item in d.get("praise", []) or []:
        if isinstance(item, dict):
            text = sane_str(item.get("text"), "").strip()
        else:
            text = sane_str(item, "").strip()
        if text:
            praise.append(text)
    praise = praise[:20]
    if not praise:
        # 兜底：用维度描述拼，保证标签云不为空
        praise = [x["text"] for x in dims if x.get("text")]

    # 每个维度一句肯定
    dim_praise: dict[str, str] = {}
    for item in d.get("dimension_praise", []) or []:
        if not isinstance(item, dict):
            continue
        key = str(item.get("key", "") or "").strip()
        norm = normalize_dimension({"key": key})
        if not norm:
            continue
        text = sane_str(item.get("text"), "").strip()
        if text:
            dim_praise[norm["key"]] = text

    return {
        "total": total,
        "summary": sane_str(d.get("summary"), ""),
        "dimensions": dims,
        "advice": sane_str(d.get("advice"), ""),
        "utterances": [{"seq": k, **v} for k, v in sorted(per_utt.items())],
        "praise": praise,
        "dimension_praise": dim_praise,
    }


@app.post("/api/report/detail")
async def report_detail(req: ReportRequest) -> dict[str, Any]:
    """评估报告详情页（Figma「评估报告详情」）。

    与 /api/report 的区别：这里额外返回每个维度下**逐句**的亮点/待改进，
    以及维度的小结，供详情页按维度分组展示。
    """
    if not API_KEY:
        raise HTTPException(status_code=503, detail="EASEIT_API_KEY not configured")

    s = req.scenario
    transcript = "\n".join(
        f"{'我' if u.speaker == 'me' else peer_name(s)}：{u.content}" for u in req.dialog
    )
    system = DETAIL_SYSTEM.format(
        relation=s.relationOther,
        topic=s.topic,
        purpose=s.purpose,
        traits=s.peerTraits or "性格随和",
        hints=hint_state(s),
    )
    text, _ = await chat(
        MODEL_REPORT,
        [
            {"role": "system", "content": system},
            {"role": "user", "content": f"请详细分析这段对话：\n\n{transcript}"},
        ],
        max_tokens=1800,
        temperature=0.4,
        timeout=TIMEOUT_REPORT,
        json_mode=True,
        fallback=MODEL_FALLBACK,
    )
    d = parse_json(text)

    # 按维度聚合逐句亮点
    by_dim: dict[str, dict[str, list[str]]] = {}
    for item in d.get("highlights", []) or []:
        if not isinstance(item, dict):
            continue
        text_ = sane_str(item.get("text"), "").strip()
        if not text_:
            continue
        norm = normalize_dimension({"key": str(item.get("key", "") or "")})
        if not norm:
            continue
        slot = by_dim.setdefault(norm["key"], {"good": [], "improvable": []})
        label = str(item.get("label", "good")).strip().lower()
        slot["improvable" if label == "improvable" else "good"].append(text_)

    summaries: dict[str, str] = {}
    for item in d.get("dimension_summaries", []) or []:
        if not isinstance(item, dict):
            continue
        norm = normalize_dimension({"key": str(item.get("key", "") or "")})
        if norm:
            txt = sane_str(item.get("text"), "").strip()
            if txt:
                summaries[norm["key"]] = txt

    overall = sane_str(d.get("summary"), "").strip()
    if not overall:
        overall = "这场对话已完成评估。"

    return {
        "summary": overall,
        "advice": sane_str(d.get("advice"), ""),
        "dimensions": [
            {
                "key": k,
                "text": summaries.get(k, ""),
                "good": by_dim.get(k, {}).get("good", []),
                "improvable": by_dim.get(k, {}).get("improvable", []),
            }
            for k in ("assertion", "communication", "control", "cooperation", "empathy")
        ],
    }


@app.get("/api/records")
async def records() -> dict[str, Any]:
    """历史记录列表（Figma 首页「复盘解析」区块 + 记录页）。

    从本地 SQLite 读取已完成的训练记录；没有数据时返回空列表，
    由前端回退到演示数据，保证首次使用页面不是空白。
    """
    return {"records": _read_records()}


@app.post("/api/records")
async def create_record(req: RecordCreateRequest) -> dict[str, Any]:
    """保存一条已完成的训练记录（PRD §10：对话内容本地优先存储）。

    前端在「结束对话 → 评估报告」之后调用，把本次场景、得分、五维明细
    和情绪轨迹落库，首页与记录页随后就能读到真实数据。
    """
    rec = _write_record(req)
    return {"record": rec, "records": _read_records()}


@app.get("/api/trend")
async def trend() -> dict[str, Any]:
    """五维成长趋势（记录页雷达图 + 各维度时间序列）。

    按时间顺序聚合每条记录的维度分，维度缺失按 0 计。
    """
    rows = _read_records()
    dims = ("assertion", "communication", "control", "cooperation", "empathy")
    series: dict[str, list[int]] = {d: [] for d in dims}
    for r in rows:
        detail = r.get("dimensions") or {}
        for d in dims:
            series[d].append(int(detail.get(d, 0) or 0))
    # rows 是 DESC（最新在前），时间序列要正序
    for d in dims:
        series[d].reverse()
    latest = {d: (series[d][-1] if series[d] else 0) for d in dims}
    return {"series": series, "latest": latest, "count": len(rows)}


def _db_path() -> str:
    return os.path.join(DATA_DIR, "easeit.db")


def _ensure_schema(conn: "sqlite3.Connection") -> None:
    """建表（幂等）。老库缺列时自动补齐。"""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS records (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            label TEXT DEFAULT '',
            relation TEXT DEFAULT '',
            topic TEXT DEFAULT '',
            date TEXT DEFAULT '',
            score INTEGER DEFAULT 0,
            moods TEXT DEFAULT '[]',
            dimensions TEXT DEFAULT '{}',
            scenario TEXT DEFAULT '{}',
            summary TEXT DEFAULT '',
            advice TEXT DEFAULT '',
            dialog TEXT DEFAULT '[]',
            created_at REAL DEFAULT 0
        )
        """
    )
    existing = {r[1] for r in conn.execute("PRAGMA table_info(records)").fetchall()}
    wanted = {
        "dimensions": "TEXT DEFAULT '{}'",
        "scenario": "TEXT DEFAULT '{}'",
        "summary": "TEXT DEFAULT ''",
        "advice": "TEXT DEFAULT ''",
        "dialog": "TEXT DEFAULT '[]'",
        "created_at": "REAL DEFAULT 0",
    }
    for col, ddl in wanted.items():
        if col not in existing:
            conn.execute(f"ALTER TABLE records ADD COLUMN {col} {ddl}")


def _write_record(req: RecordCreateRequest) -> dict[str, Any]:
    """把一条训练记录写进 SQLite，返回前端可用的记录对象。"""
    import sqlite3

    os.makedirs(DATA_DIR, exist_ok=True)
    db = _db_path()
    conn = sqlite3.connect(db)
    try:
        conn.row_factory = sqlite3.Row
        _ensure_schema(conn)

        s = req.scenario
        label = req.label or peer_name(s)
        topic = req.topic or s.topic
        now = time.time()
        date_text = time.strftime("%Y-%m-%d %H:%M", time.localtime(now))

        dims: dict[str, int] = {}
        for d in req.dimensions:
            if not isinstance(d, dict):
                continue
            key = normalize_dimension(
                {"key": str(d.get("key", "") or ""), "score": d.get("score", 0)}
            )
            if key:
                dims[key["key"]] = key["score"]
        moods = [m for m in (req.moods or []) if m]

        conn.execute(
            "INSERT INTO records "
            "(label, relation, topic, date, score, moods, dimensions, scenario,"
            " summary, advice, dialog, created_at) "
            "VALUES (?,?,?,?,?,?,?,?,?,?,?,?)",
            (
                label,
                s.relationSelf,
                topic,
                date_text,
                int(req.score or 0),
                json.dumps(moods, ensure_ascii=False),
                json.dumps(dims, ensure_ascii=False),
                json.dumps(s.model_dump(), ensure_ascii=False),
                req.summary or "",
                req.advice or "",
                json.dumps(
                    [u.model_dump() for u in req.dialog], ensure_ascii=False
                ),
                now,
            ),
        )
        conn.commit()
        cur = conn.execute("SELECT * FROM records ORDER BY id DESC LIMIT 1")
        row = cur.fetchone()
        return _row_to_record(row)
    finally:
        conn.close()


def _row_to_record(row: "sqlite3.Row") -> dict[str, Any]:
    """DB 行 → 前端 RecordItem。"""
    def _json(raw, default):
        try:
            return json.loads(raw) if raw else default
        except (TypeError, ValueError):
            return default

    return {
        "id": str(row["id"]),
        "label": row["label"],
        "relation": row["relation"],
        "topic": row["topic"],
        "date": row["date"],
        "score": row["score"],
        "moods": _json(row["moods"], []),
        "dimensions": _json(row["dimensions"], {}),
        "summary": row["summary"] if "summary" in row.keys() else "",
        "advice": row["advice"] if "advice" in row.keys() else "",
        "shortTopic": _short_topic(row["topic"]),
        # 完整场景（四要素）—— 「再练一次这个场景」要靠它还原真实配置，
        # 否则重练会用一份写死的示例场景，训练内容跟当初完全不符。
        "scenario": _json(row["scenario"], {}) if "scenario" in row.keys() else {},
    }


def _short_topic(topic: str) -> str:
    """把长主题压成首页 chip 能放下的短标签。"""
    t = (topic or "").strip().rstrip("。！？.!?")
    if not t:
        return "训练"
    # 优先取第一个语义片段（以逗号/顿号/空格切）
    for sep in ("，", ",", "、", " "):
        if sep in t:
            head = t.split(sep)[0].strip()
            if head:
                t = head
                break
    return t[:6]


def _read_records() -> list[dict[str, Any]]:
    """读取本地历史记录（PRD §10：对话内容本地优先存储）。"""
    import sqlite3

    db = _db_path()
    if not os.path.exists(db):
        return []
    try:
        conn = sqlite3.connect(db)
        conn.row_factory = sqlite3.Row
        _ensure_schema(conn)
        cur = conn.execute(
            "SELECT * FROM records ORDER BY id DESC LIMIT 50"
        )
        rows = [_row_to_record(r) for r in cur.fetchall()]
        conn.close()
        return rows
    except Exception:
        return []
