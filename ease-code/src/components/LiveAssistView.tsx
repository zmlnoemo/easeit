import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  CheckCircle2,
  ChevronLeft,
  Ear,
  Headphones,
  Mic,
  MicOff,
  PauseCircle,
  Play,
  Volume2,
  VolumeX,
} from 'lucide-react';
import {
  ChatTurn,
  ScenarioConfig,
  SessionRecord,
  getScenarioKey,
} from '../types';
import { apiUrl, readJson, apiErrorMessage } from '../api';

interface LiveAssistViewProps {
  scenario: ScenarioConfig;
  onBack: () => void;
  onSessionCompleted: (record: SessionRecord) => void;
}

interface EarpieceHint {
  partnerIntent: string;
  keywords: string[];
  quickLine: string;
}

interface SpeechRecognitionInstance {
  lang: string;
  interimResults: boolean;
  continuous: boolean;
  onresult: ((event: { results: ArrayLike<ArrayLike<{ transcript: string }>> }) => void) | null;
  onerror: (() => void) | null;
  onend: (() => void) | null;
  start: () => void;
  stop: () => void;
}

function formatTimer(seconds: number): string {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

const SAMPLE_LIVE_UTTERANCES: Record<string, string[]> = {
  同事: [
    '给你介绍一下，这是我先生。',
    '你要是赶飞机不着急的话，要不要跟我们一块去吃饭啊？我先生订了一个新开的法餐厅……',
  ],
  领导: [
    '这季度大家项目都辛苦了，今天聚餐别拘束，平时除了工作你还有什么爱好？',
    '周末我带孩子去城郊水库露营了，空气比城里舒服多了。',
  ],
  朋友: [
    '林芙！你能专程过来参加我们的婚礼我真的太开心了，今天玩得还习惯吗？',
    '这周六新开了一家超火的火锅店，咱们晚上一起去打卡吧！',
  ],
};

export function LiveAssistView({
  scenario,
  onBack,
  onSessionCompleted,
}: LiveAssistViewProps) {
  const [assistMasterEnabled, setAssistMasterEnabled] = useState(true);
  const [semanticHintEnabled, setSemanticHintEnabled] = useState(true);
  const [contentHintEnabled, setContentHintEnabled] = useState(true);
  const [whisperAudioEnabled, setWhisperAudioEnabled] = useState(true);

  const [hintDurationSeconds, setHintDurationSeconds] = useState(0);
  const [everUsedSemantic, setEverUsedSemantic] = useState(false);
  const [everUsedContent, setEverUsedContent] = useState(false);

  const [partnerInput, setPartnerInput] = useState('');
  const [userResponseInput, setUserResponseInput] = useState('');
  const [transcript, setTranscript] = useState<ChatTurn[]>([]);
  const [startedAt] = useState<number>(Date.now());

  const [pauseCountdown, setPauseCountdown] = useState<number | null>(null);
  const [activeHint, setActiveHint] = useState<EarpieceHint | null>({
    partnerIntent: '炫耀丈夫的浪漫，希望得到你的认可。',
    keywords: ['赞美眼光', '祝福幸福'],
    quickLine: '你们看起来真是幸福的一对，真让人羡慕！',
  });
  const [hintVisibleSecondsLeft, setHintVisibleSecondsLeft] = useState<number>(0);
  const [isFetchingHint, setIsFetchingHint] = useState(false);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [isListeningPartner, setIsListeningPartner] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);
  const partnerName = scenario.partnerName?.trim() || scenario.relationship;
  const sampleLines =
    SAMPLE_LIVE_UTTERANCES[scenario.relationship] || SAMPLE_LIVE_UTTERANCES['同事'];

  useEffect(() => {
    if (hintVisibleSecondsLeft <= 0) return;
    const timer = window.setInterval(() => {
      setHintVisibleSecondsLeft((prev) => Math.max(0, prev - 1));
      setHintDurationSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, [hintVisibleSecondsLeft]);

  useEffect(() => {
    if (pauseCountdown === null) return;
    if (pauseCountdown <= 0) {
      setPauseCountdown(null);
      triggerLiveHint(partnerInput);
      return;
    }
    const timer = window.setTimeout(() => {
      setPauseCountdown((prev) => (prev !== null ? Number((prev - 0.5).toFixed(1)) : null));
    }, 500);
    return () => window.clearTimeout(timer);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [pauseCountdown]);

  const speakWhisper = (hint: EarpieceHint) => {
    if (!whisperAudioEnabled || typeof window === 'undefined' || !('speechSynthesis' in window)) {
      return;
    }
    const parts: string[] = [];
    if (hint.partnerIntent) parts.push(hint.partnerIntent);
    if (hint.keywords.length > 0) parts.push(`关键词：${hint.keywords.join('、')}`);
    if (parts.length === 0) return;

    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(parts.join('。'));
      utter.lang = 'zh-CN';
      utter.rate = 1.06;
      window.speechSynthesis.speak(utter);
    } catch {
      // Ignore unsupported audio
    }
  };

  const triggerLiveHint = async (utteranceText: string) => {
    const text = utteranceText.trim();
    if (!text) return;
    if (!assistMasterEnabled) {
      setErrorMsg('实战辅助总开关当前已关闭。');
      return;
    }

    setErrorMsg(null);
    setIsFetchingHint(true);
    try {
      const res = await fetch(apiUrl('/api/assist/hint'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario,
          partnerUtterance: text,
          semanticHintEnabled,
          contentHintEnabled,
        }),
      });
      const { ok, status, data } = await readJson(res);
      if (!ok) {
        throw new Error(apiErrorMessage(status, data, '实时提示生成失败'));
      }

      if (semanticHintEnabled) setEverUsedSemantic(true);
      if (contentHintEnabled) setEverUsedContent(true);

      const hint: EarpieceHint = {
        partnerIntent: data.partnerIntent || '',
        keywords: Array.isArray(data.keywords) ? data.keywords : [],
        quickLine: data.quickLine || '',
      };
      setActiveHint(hint);
      setHintVisibleSecondsLeft(3);
      speakWhisper(hint);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '无法获取实时辅助提示');
    } finally {
      setIsFetchingHint(false);
    }
  };

  const recordPartnerUtterance = (utterance: string, startStutterWait: boolean) => {
    const clean = utterance.trim();
    if (!clean) return;
    const elapsed = Math.max(2, Math.round((Date.now() - startedAt) / 1000));
    setTranscript((prev) => [
      ...prev,
      {
        id: `live-p-${Date.now()}`,
        speaker: 'partner',
        text: clean,
        offsetSeconds: elapsed,
        emotion: 'expectant',
        emotionLabel: '等待回应',
      },
    ]);
    setPartnerInput(clean);

    if (startStutterWait && assistMasterEnabled && (semanticHintEnabled || contentHintEnabled)) {
      setPauseCountdown(3.5);
    }
  };

  const recordUserReply = () => {
    const clean = userResponseInput.trim();
    if (!clean) return;
    setPauseCountdown(null);
    const elapsed = Math.max(4, Math.round((Date.now() - startedAt) / 1000));
    setTranscript((prev) => [
      ...prev,
      {
        id: `live-u-${Date.now()}`,
        speaker: 'user',
        text: clean,
        offsetSeconds: elapsed,
      },
    ]);
    setUserResponseInput('');
  };

  const toggleDictation = () => {
    if (isListeningPartner && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListeningPartner(false);
      return;
    }
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstance;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorMsg('当前浏览器不支持实时语音拾音，请直接输入或点击现场例句测试。');
      return;
    }
    const rec = new SpeechRec();
    rec.lang = 'zh-CN';
    rec.interimResults = false;
    rec.continuous = false;
    rec.onresult = (event) => {
      const spoken = event.results[0]?.[0]?.transcript || '';
      if (spoken) recordPartnerUtterance(spoken, true);
    };
    rec.onerror = () => setIsListeningPartner(false);
    rec.onend = () => setIsListeningPartner(false);
    recognitionRef.current = rec;
    setIsListeningPartner(true);
    rec.start();
  };

  const handleFinishLiveSession = async () => {
    if (transcript.filter((t) => t.speaker === 'user').length === 0) {
      setErrorMsg('请至少记录一句你的实际回应，再结束并评估。');
      return;
    }

    setErrorMsg(null);
    setIsEvaluating(true);
    try {
      const res = await fetch(apiUrl('/api/evaluate'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario,
          transcript,
          usedSemanticHint: everUsedSemantic,
          usedContentHint: everUsedContent,
          hintDurationSeconds,
        }),
      });
      const { ok, status, data: report } = await readJson(res);
      if (!ok) {
        throw new Error(apiErrorMessage(status, report, '评估生成失败'));
      }
      if (!report) {
        throw new Error('评估生成失败：服务返回了无法解析的内容。');
      }

      const now = new Date();
      onSessionCompleted({
        id: `live-${Date.now()}`,
        scenarioKey: getScenarioKey(scenario),
        shortTopic: scenario.topic.slice(0, 8),
        dateLabel: `${now.getMonth() + 1}月${now.getDate()}日`,
        scenario: { ...scenario, mode: 'live_prep' },
        stageBrand: 'Easeit-ease it!',
        createdAt: now.toLocaleString('zh-CN', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
        }),
        durationSeconds: Math.max(20, Math.round((Date.now() - startedAt) / 1000)),
        usedSemanticHint: everUsedSemantic,
        usedContentHint: everUsedContent,
        hintDurationSeconds,
        transcript,
        report,
      });
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '生成评估失败');
    } finally {
      setIsEvaluating(false);
    }
  };

  return (
    <div className="space-y-5">
      {/* Header */}
      <div className="flex flex-wrap items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="min-h-[40px] inline-flex items-center gap-1 rounded-xl border border-[#DCE6F5] bg-white px-3 py-1.5 text-sm font-medium text-[#042E5A] hover:bg-[#F8FAFC] cursor-pointer"
        >
          <ChevronLeft className="w-4 h-4" />
          <span>返回主页</span>
        </button>

        <div className="text-center">
          <div className="text-sm sm:text-base font-semibold text-[#042E5A]">
            {getScenarioKey(scenario)}
          </div>
          <div className="text-[11px] text-[#64748B]">实战辅助 · Easeit-ease it!</div>
        </div>

        <div className="flex items-center gap-2">
          <button
            type="button"
            onClick={() => setWhisperAudioEnabled((v) => !v)}
            className="min-h-[40px] min-w-[40px] rounded-xl border border-[#DCE6F5] bg-white flex items-center justify-center text-[#042E5A] cursor-pointer"
            title={whisperAudioEnabled ? '耳机播报开启' : '仅显示文字'}
          >
            {whisperAudioEnabled ? <Volume2 className="w-4 h-4 text-[#3081EC]" /> : <VolumeX className="w-4 h-4" />}
          </button>
          <button
            type="button"
            disabled={isEvaluating}
            onClick={handleFinishLiveSession}
            className="min-h-[40px] inline-flex items-center gap-1.5 rounded-xl bg-[#042E5A] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0A3F75] disabled:opacity-50 cursor-pointer whitespace-nowrap"
          >
            <CheckCircle2 className="w-4 h-4" />
            <span>{isEvaluating ? '正在评估...' : '结束并评估'}</span>
          </button>
        </div>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#991B1B]"
        >
          {errorMsg}
        </div>
      )}

      {/* Figma Dark-Blue Frosted Earpiece Card + Live Transcript */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Figma Dark-Blue Frosted Overlay Card */}
        <div className="lg:col-span-5 rounded-3xl bg-gradient-to-b from-[#174182] via-[#0E2B57] to-[#081A38] text-white p-6 space-y-5 shadow-lg">
          <div className="flex items-center justify-between border-b border-white/15 pb-4">
            <div className="flex items-center gap-2.5">
              <div className="w-10 h-10 rounded-full bg-white/15 flex items-center justify-center">
                <Headphones className="w-5 h-5 text-[#F0E487]" />
              </div>
              <div>
                <div className="text-sm font-semibold">实战耳机实时辅助</div>
                <div className="text-xs text-[#CBE1FF] font-mono tabular-nums">
                  - {formatTimer(hintDurationSeconds)} -
                </div>
              </div>
            </div>

            <button
              type="button"
              role="switch"
              aria-checked={assistMasterEnabled}
              onClick={() => setAssistMasterEnabled((v) => !v)}
              className={`relative inline-flex h-6 w-11 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer ${
                assistMasterEnabled ? 'bg-[#3081EC]' : 'bg-white/25'
              }`}
            >
              <span
                className={`inline-block h-5 w-5 rounded-full bg-white shadow transition-transform ${
                  assistMasterEnabled ? 'translate-x-5' : 'translate-x-0'
                }`}
              />
            </button>
          </div>

          {/* Highlighted Butter-Yellow 1-3s Prompt Pill (Matches Figma Live Assist Screen) */}
          <div className="space-y-3">
            <div className="flex items-center justify-between text-xs text-[#CBE1FF]">
              <span className="inline-flex items-center gap-1.5">
                <Ear className="w-3.5 h-3.5 text-[#F0E487]" />
                极简提示窗（卡顿 3–4 秒触发）
              </span>
              <span className="font-mono tabular-nums">
                {pauseCountdown !== null
                  ? `${pauseCountdown.toFixed(1)}s`
                  : hintVisibleSecondsLeft > 0
                  ? `${hintVisibleSecondsLeft}s`
                  : '待机'}
              </span>
            </div>

            {isFetchingHint ? (
              <div className="rounded-2xl bg-white/10 p-4 text-sm text-[#CBE1FF]">
                正在提炼对方意图与关键词...
              </div>
            ) : activeHint ? (
              <div className="space-y-3">
                {semanticHintEnabled && activeHint.partnerIntent && (
                  <div className="rounded-2xl bg-[#FFF3B0] text-[#5C4B00] px-4 py-3 text-sm font-semibold shadow-xs">
                    {activeHint.partnerIntent}
                  </div>
                )}

                {contentHintEnabled && activeHint.keywords.length > 0 && (
                  <div className="rounded-2xl bg-white/12 border border-white/15 p-3.5 space-y-2">
                    <div className="text-[11px] text-[#CBE1FF]">关键词速读</div>
                    <div className="flex flex-wrap gap-2">
                      {activeHint.keywords.map((kw, i) => (
                        <span
                          key={i}
                          className="rounded-lg bg-[#3081EC] px-2.5 py-1 text-xs font-semibold text-white"
                        >
                          {kw}
                        </span>
                      ))}
                    </div>
                    {activeHint.quickLine && (
                      <button
                        type="button"
                        onClick={() => setUserResponseInput(activeHint.quickLine)}
                        className="w-full text-left text-xs text-[#F0E487] hover:underline pt-1 cursor-pointer"
                      >
                        开口参考：{activeHint.quickLine}（点击填入）
                      </button>
                    )}
                  </div>
                )}
              </div>
            ) : null}
          </div>

          {/* Dual Independent Switches + Explicit Side-Effect Warning */}
          <div className="rounded-2xl bg-white/10 p-4 space-y-3">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium">语义提示</span>
              <button
                type="button"
                role="switch"
                aria-checked={semanticHintEnabled}
                disabled={!assistMasterEnabled}
                onClick={() => setSemanticHintEnabled((v) => !v)}
                className={`relative inline-flex h-5 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer disabled:opacity-40 ${
                  semanticHintEnabled ? 'bg-[#3081EC]' : 'bg-white/25'
                }`}
              >
                <span
                  className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform ${
                    semanticHintEnabled ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            <div className="flex items-center justify-between">
              <span className="text-xs font-medium">内容提示</span>
              <button
                type="button"
                role="switch"
                aria-checked={contentHintEnabled}
                disabled={!assistMasterEnabled}
                onClick={() => setContentHintEnabled((v) => !v)}
                className={`relative inline-flex h-5 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer disabled:opacity-40 ${
                  contentHintEnabled ? 'bg-[#3081EC]' : 'bg-white/25'
                }`}
              >
                <span
                  className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform ${
                    contentHintEnabled ? 'translate-x-5' : 'translate-x-0'
                  }`}
                />
              </button>
            </div>

            <div className="flex items-center gap-1.5 text-[11px] text-[#F0E487] pt-1">
              <AlertCircle className="w-3.5 h-3.5 shrink-0" />
              <span>开启内容/语义提示会影响总评分数噢</span>
            </div>
          </div>
        </div>

        {/* Right Column: Real-Time Audio/Text Capture */}
        <div className="lg:col-span-7 rounded-2xl border border-[#DCE6F5] bg-white p-5 space-y-5">
          <div className="space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <h2 className="text-sm font-semibold text-[#042E5A]">
                1. 采集 {partnerName} 刚刚说的话
              </h2>
              <button
                type="button"
                onClick={toggleDictation}
                className={`min-h-[38px] inline-flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium cursor-pointer ${
                  isListeningPartner
                    ? 'bg-[#FEF3C7] text-[#92400E] border border-[#FDE68A]'
                    : 'bg-[#EDF4FD] text-[#042E5A] hover:bg-[#DCEAFE]'
                }`}
              >
                {isListeningPartner ? <MicOff className="w-3.5 h-3.5" /> : <Mic className="w-3.5 h-3.5" />}
                <span>{isListeningPartner ? '拾音中...' : '麦克风拾取对方原话'}</span>
              </button>
            </div>

            <div className="flex flex-wrap gap-2">
              {sampleLines.map((line, i) => (
                <button
                  key={i}
                  type="button"
                  onClick={() => recordPartnerUtterance(line, true)}
                  className="text-left rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3 py-2 text-xs text-[#334155] hover:border-[#3081EC] hover:bg-[#EDF4FD] cursor-pointer"
                >
                  测试现场话语：{line}
                </button>
              ))}
            </div>

            <div className="flex flex-wrap sm:flex-nowrap gap-2 pt-1">
              <input
                type="text"
                value={partnerInput}
                onChange={(e) => setPartnerInput(e.target.value)}
                placeholder={`输入 ${partnerName} 刚才说的话...`}
                className="flex-1 min-h-[42px] rounded-xl border border-[#CBD5E1] px-3.5 py-2 text-sm focus:outline-none focus:border-[#3081EC]"
              />
              <button
                type="button"
                onClick={() => recordPartnerUtterance(partnerInput, true)}
                disabled={!partnerInput.trim()}
                className="min-h-[42px] rounded-xl bg-[#3081EC] px-3.5 py-2 text-xs font-medium text-white hover:bg-[#2563EB] disabled:opacity-50 cursor-pointer whitespace-nowrap"
              >
                3.5s 卡顿触发
              </button>
              <button
                type="button"
                onClick={() => {
                  setPauseCountdown(null);
                  triggerLiveHint(partnerInput);
                }}
                disabled={!partnerInput.trim() || isFetchingHint}
                className="min-h-[42px] inline-flex items-center gap-1 rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2 text-xs font-medium text-[#042E5A] hover:bg-[#F8FAFC] disabled:opacity-50 cursor-pointer whitespace-nowrap"
              >
                <Play className="w-3.5 h-3.5" />
                <span>立即提示</span>
              </button>
            </div>

            {pauseCountdown !== null && (
              <div className="flex items-center justify-between rounded-xl bg-[#FFFBEB] border border-[#FDE68A] px-3.5 py-2 text-xs text-[#78350F]">
                <span>卡顿检测倒计时（{pauseCountdown.toFixed(1)}s 后送出耳机提示）...</span>
                <button
                  type="button"
                  onClick={() => setPauseCountdown(null)}
                  className="inline-flex items-center gap-1 font-medium underline cursor-pointer"
                >
                  <PauseCircle className="w-3.5 h-3.5" />
                  已接话，取消
                </button>
              </div>
            )}
          </div>

          <div className="border-t border-[#E2E8F0] pt-4 space-y-2.5">
            <div className="text-xs font-semibold text-[#475569]">
              实时对话记录（{transcript.length} 句）
            </div>
            <div className="max-h-48 overflow-y-auto space-y-2 pr-1">
              {transcript.length === 0 ? (
                <div className="rounded-xl bg-[#F8FAFC] px-4 py-6 text-center text-xs text-[#64748B]">
                  点击上方现场例句或语音拾取对方话语，体验 3–4 秒卡顿辅助。
                </div>
              ) : (
                transcript.map((item) => (
                  <div
                    key={item.id}
                    className={`rounded-xl px-3.5 py-2.5 text-sm ${
                      item.speaker === 'partner'
                        ? 'bg-[#EDF4FD] text-[#0F172A]'
                        : 'bg-[#042E5A] text-white ml-8'
                    }`}
                  >
                    <div className="text-[11px] opacity-75 mb-0.5 font-mono tabular-nums">
                      {item.speaker === 'partner' ? partnerName : '我（林芙）'} ·{' '}
                      {formatTimer(item.offsetSeconds)}
                    </div>
                    <div>{item.text}</div>
                  </div>
                ))
              )}
            </div>
          </div>

          <div className="border-t border-[#E2E8F0] pt-4">
            <label
              htmlFor="live-reply"
              className="block text-sm font-semibold text-[#042E5A] mb-2"
            >
              2. 记录我的实际开口回应
            </label>
            <div className="flex gap-2">
              <input
                id="live-reply"
                type="text"
                value={userResponseInput}
                onChange={(e) => setUserResponseInput(e.target.value)}
                onKeyDown={(e) => {
                  if (e.key === 'Enter') {
                    e.preventDefault();
                    recordUserReply();
                  }
                }}
                placeholder="输入你刚说出的回应..."
                className="flex-1 min-h-[44px] rounded-xl border border-[#CBD5E1] px-3.5 py-2 text-sm focus:outline-none focus:border-[#3081EC]"
              />
              <button
                type="button"
                onClick={recordUserReply}
                disabled={!userResponseInput.trim()}
                className="min-h-[44px] rounded-xl bg-[#042E5A] px-5 py-2 text-sm font-medium text-white hover:bg-[#0A3F75] disabled:opacity-50 cursor-pointer whitespace-nowrap"
              >
                记录回应
              </button>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
