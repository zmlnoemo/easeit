import React, { useEffect, useRef, useState } from 'react';
import {
  AlertCircle,
  ChevronLeft,
  Mic,
  MicOff,
  Send,
  Volume2,
  VolumeX,
} from 'lucide-react';
import {
  ChatTurn,
  EmotionKey,
  ScenarioConfig,
  SessionRecord,
  getScenarioKey,
} from '../types';
import { apiUrl, readJson, apiErrorMessage } from '../api';
import { FigmaConversationBanner } from './BrandVisuals';

interface SimulationPracticeViewProps {
  scenario: ScenarioConfig;
  onBack: () => void;
  onSessionCompleted: (record: SessionRecord) => void;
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

export function SimulationPracticeView({
  scenario,
  onBack,
  onSessionCompleted,
}: SimulationPracticeViewProps) {
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [inputText, setInputText] = useState('');
  const [isLoadingTurn, setIsLoadingTurn] = useState(false);
  const [isEvaluating, setIsEvaluating] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [ttsEnabled, setTtsEnabled] = useState(true);
  const [isListening, setIsListening] = useState(false);
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  // Figma Training Page dual hint toggles (语义提示 & 内容提示)
  const [semanticHintEnabled, setSemanticHintEnabled] = useState(true);
  const [contentHintEnabled, setContentHintEnabled] = useState(true);

  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const recognitionRef = useRef<SpeechRecognitionInstance | null>(null);

  const stageBrand =
    scenario.mode === 'mistake_review' ? 'Easeit-Ease it!' : 'Easeit-asd';
  const partnerName = scenario.partnerName?.trim() || scenario.relationship;

  useEffect(() => {
    const timer = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);
    return () => window.clearInterval(timer);
  }, []);

  const speakText = (text: string) => {
    if (!ttsEnabled || typeof window === 'undefined' || !('speechSynthesis' in window)) {
      return;
    }
    try {
      window.speechSynthesis.cancel();
      const utter = new SpeechSynthesisUtterance(text);
      utter.lang = 'zh-CN';
      utter.rate = 0.96;
      window.speechSynthesis.speak(utter);
    } catch {
      // Ignore synthesis failure
    }
  };

  const startSimulation = async () => {
    setErrorMsg(null);
    setIsLoadingTurn(true);
    setTurns([]);
    setElapsedSeconds(0);

    try {
      const res = await fetch(apiUrl('/api/simulate/start'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ scenario }),
      });
      const { ok, status, data } = await readJson(res);
      if (!ok) {
        throw new Error(apiErrorMessage(status, data, '无法开始模拟训练'));
      }

      const firstTurn: ChatTurn = {
        id: `turn-${Date.now()}`,
        speaker: 'partner',
        text: data.partnerMessage,
        offsetSeconds: 3,
        emotion: (data.emotion as EmotionKey) || 'proud',
        emotionLabel: data.emotionLabel,
        emotionCue: data.emotionCue,
        whatToSay: data.whatToSay,
        subtext: data.subtext,
        suggestedStarters: data.suggestedStarters || [],
      };
      setTurns([firstTurn]);
      speakText(data.partnerMessage);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '启动对话失败，请稍后重试。');
    } finally {
      setIsLoadingTurn(false);
    }
  };

  useEffect(() => {
    startSimulation();
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [scenario.relationship, scenario.topic, scenario.purpose, scenario.mode, scenario.targetImprovementNote]);

  useEffect(() => {
    chatEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [turns, isLoadingTurn]);

  const handleSendMessage = async (textOverride?: string) => {
    const content = (textOverride ?? inputText).trim();
    if (!content || isLoadingTurn) return;

    setErrorMsg(null);
    const userTurn: ChatTurn = {
      id: `user-${Date.now()}`,
      speaker: 'user',
      text: content,
      offsetSeconds: Math.max(4, elapsedSeconds),
    };

    setTurns((prev) => [...prev, userTurn]);
    setInputText('');
    setIsLoadingTurn(true);

    try {
      const res = await fetch(apiUrl('/api/simulate/turn'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          scenario,
          history: turns,
          userMessage: content,
        }),
      });
      const { ok, status, data } = await readJson(res);
      if (!ok) {
        throw new Error(apiErrorMessage(status, data, '回应生成失败'));
      }

      const partnerTurn: ChatTurn = {
        id: `partner-${Date.now() + 1}`,
        speaker: 'partner',
        text: data.partnerMessage,
        offsetSeconds: elapsedSeconds + 3,
        emotion: (data.emotion as EmotionKey) || 'neutral',
        emotionLabel: data.emotionLabel,
        emotionCue: data.emotionCue,
        whatToSay: data.whatToSay,
        subtext: data.subtext,
        suggestedStarters: data.suggestedStarters || [],
      };

      setTurns((prev) =>
        prev
          .map((t) =>
            t.id === userTurn.id
              ? {
                  ...t,
                  userTurnQuality: data.userTurnQuality,
                  userTurnFeedback: data.userTurnFeedback,
                }
              : t
          )
          .concat(partnerTurn)
      );
      speakText(data.partnerMessage);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '发送失败，请检查网络连接。');
    } finally {
      setIsLoadingTurn(false);
    }
  };

  const handleFinishAndEvaluate = async () => {
    if (turns.filter((t) => t.speaker === 'user').length === 0) {
      setErrorMsg('请至少完成一轮回应后，再点击结束并评估。');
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
          transcript: turns,
          usedSemanticHint: semanticHintEnabled,
          usedContentHint: contentHintEnabled,
          hintDurationSeconds: semanticHintEnabled || contentHintEnabled ? elapsedSeconds : 0,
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
      const newRecord: SessionRecord = {
        id: `session-${Date.now()}`,
        scenarioKey: getScenarioKey(scenario),
        shortTopic: scenario.topic.slice(0, 8),
        dateLabel: `${now.getMonth() + 1}月${now.getDate()}日`,
        scenario: { ...scenario },
        stageBrand,
        createdAt: now.toLocaleString('zh-CN', {
          year: 'numeric',
          month: '2-digit',
          day: '2-digit',
          hour: '2-digit',
          minute: '2-digit',
        }),
        durationSeconds: Math.max(24, elapsedSeconds),
        usedSemanticHint: semanticHintEnabled,
        usedContentHint: contentHintEnabled,
        hintDurationSeconds: semanticHintEnabled || contentHintEnabled ? elapsedSeconds : 0,
        transcript: turns,
        report,
      };
      onSessionCompleted(newRecord);
    } catch (err) {
      setErrorMsg(err instanceof Error ? err.message : '生成评估报告失败。');
    } finally {
      setIsEvaluating(false);
    }
  };

  const toggleVoiceInput = () => {
    if (isListening && recognitionRef.current) {
      recognitionRef.current.stop();
      setIsListening(false);
      return;
    }
    const win = window as unknown as {
      SpeechRecognition?: new () => SpeechRecognitionInstance;
      webkitSpeechRecognition?: new () => SpeechRecognitionInstance;
    };
    const SpeechRec = win.SpeechRecognition || win.webkitSpeechRecognition;
    if (!SpeechRec) {
      setErrorMsg('当前浏览器暂不支持语音听写，请直接用键盘输入。');
      return;
    }
    const rec = new SpeechRec();
    rec.lang = 'zh-CN';
    rec.interimResults = false;
    rec.continuous = false;
    rec.onresult = (event) => {
      const spoken = event.results[0]?.[0]?.transcript || '';
      if (spoken) {
        setInputText((prev) => (prev ? `${prev} ${spoken}` : spoken));
      }
    };
    rec.onerror = () => setIsListening(false);
    rec.onend = () => setIsListening(false);
    recognitionRef.current = rec;
    setIsListening(true);
    rec.start();
  };

  const latestPartnerTurn = [...turns].reverse().find((t) => t.speaker === 'partner');
  const userTurnCount = turns.filter((t) => t.speaker === 'user').length;

  return (
    <div className="space-y-5">
      {/* Figma Top Bar: < + Scenario Title + Audio Toggle */}
      <div className="flex items-center justify-between gap-3">
        <button
          type="button"
          onClick={onBack}
          className="min-h-[40px] inline-flex items-center gap-1 rounded-xl border border-[#DCE6F5] bg-white px-3 py-1.5 text-sm font-medium text-[#042E5A] hover:bg-[#F8FAFC] cursor-pointer shrink-0"
        >
          <ChevronLeft className="w-4 h-4" />
          <span>返回</span>
        </button>

        <div className="text-center min-w-0">
          <div className="text-sm sm:text-base font-semibold text-[#042E5A] truncate">
            {getScenarioKey(scenario)}
          </div>
          <div className="text-[11px] text-[#64748B]">
            {scenario.mode === 'mistake_review' ? '错题考强化 · ' : '自定义训练 · '}
            {stageBrand}
          </div>
        </div>

        <button
          type="button"
          onClick={() => setTtsEnabled((v) => !v)}
          className="min-h-[40px] min-w-[40px] rounded-xl border border-[#DCE6F5] bg-white flex items-center justify-center text-[#042E5A] hover:bg-[#F8FAFC] cursor-pointer shrink-0"
          title={ttsEnabled ? '关闭语音朗读' : '开启语音朗读'}
        >
          {ttsEnabled ? <Volume2 className="w-4 h-4 text-[#3081EC]" /> : <VolumeX className="w-4 h-4" />}
        </button>
      </div>

      {errorMsg && (
        <div
          role="alert"
          className="rounded-xl border border-[#FECACA] bg-[#FEF2F2] px-4 py-3 text-sm text-[#991B1B] flex flex-wrap items-center justify-between gap-3"
        >
          <span>{errorMsg}</span>
          {turns.length === 0 && (
            <button
              type="button"
              disabled={isLoadingTurn}
              onClick={startSimulation}
              className="rounded-lg bg-[#991B1B] px-3 py-1.5 text-xs font-medium text-white hover:bg-[#7F1D1D] disabled:opacity-50 cursor-pointer whitespace-nowrap shrink-0"
            >
              {isLoadingTurn ? '重试中...' : '重新连接'}
            </button>
          )}
        </div>
      )}

      {/* Figma Layout: Top Dual Guidance + Scene Banner + Timer/Switches + Dialogue */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-5 items-start">
        {/* Left Column: Figma Visual Stage (Guidance Cards + Scene Illustration + Switches) */}
        <div className="lg:col-span-5 space-y-3.5">
          {/* Stacked Dual Guidance Cards (Blue Content Hint + Yellow Semantic Subtext) */}
          {contentHintEnabled && (
            <div className="rounded-2xl bg-[#D4E7FF] border border-[#93C5FD] px-4 py-3.5 text-[#042E5A] space-y-2">
              <div className="text-[11px] font-semibold text-[#1D4ED8]">
                内容提示 · 此时“我”可以回应
              </div>
              <p className="text-sm font-medium leading-relaxed">
                {latestPartnerTurn?.whatToSay || '等待对方开场后为你提供回应方向...'}
              </p>
              {latestPartnerTurn?.suggestedStarters &&
                latestPartnerTurn.suggestedStarters.length > 0 && (
                  <div className="pt-1.5 space-y-1.5">
                    {latestPartnerTurn.suggestedStarters.map((starter, i) => (
                      <button
                        key={i}
                        type="button"
                        onClick={() => setInputText(starter)}
                        className="w-full text-left rounded-xl bg-white/85 hover:bg-white px-3 py-2 text-xs text-[#042E5A] border border-[#BFDBFE] transition-colors cursor-pointer"
                      >
                        参考：{starter}
                      </button>
                    ))}
                  </div>
                )}
            </div>
          )}

          {semanticHintEnabled && (
            <div className="rounded-2xl bg-[#FFF3B0] border border-[#E6D673] px-4 py-3.5 text-[#5C4B00]">
              <div className="text-[11px] font-semibold text-[#857E44]">
                语义提示 · 对方这句话的引申含义
              </div>
              <p className="text-sm font-medium mt-1 leading-relaxed">
                {latestPartnerTurn?.subtext || '等待对方开场后解析话语背后的真实心理诉求...'}
              </p>
            </div>
          )}

          {/* Figma Illustrated Scene Banner + Emotion Micro-badge */}
          <FigmaConversationBanner
            relationship={scenario.relationship}
            partnerName={partnerName}
            emotion={latestPartnerTurn?.emotion}
            emotionLabel={latestPartnerTurn?.emotionLabel}
            emotionCue={latestPartnerTurn?.emotionCue}
          />

          {/* Timer & Dual Independent Toggle Switches (Matches Figma Training Screen) */}
          <div className="rounded-2xl border border-[#DCE6F5] bg-white p-4 space-y-3">
            <div className="flex items-center justify-between gap-4">
              <div className="text-xl font-bold font-mono tabular-nums text-[#042E5A]">
                - {formatTimer(elapsedSeconds)} -
              </div>

              <div className="space-y-2">
                <label className="flex items-center justify-end gap-2.5 cursor-pointer">
                  <span className="text-xs font-medium text-[#334155]">语义提示</span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={semanticHintEnabled}
                    onClick={() => setSemanticHintEnabled((v) => !v)}
                    className={`relative inline-flex h-5 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer ${
                      semanticHintEnabled ? 'bg-[#3081EC]' : 'bg-[#CBD5E1]'
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform ${
                        semanticHintEnabled ? 'translate-x-5' : 'translate-x-0'
                      }`}
                    />
                  </button>
                </label>

                <label className="flex items-center justify-end gap-2.5 cursor-pointer">
                  <span className="text-xs font-medium text-[#334155]">内容提示</span>
                  <button
                    type="button"
                    role="switch"
                    aria-checked={contentHintEnabled}
                    onClick={() => setContentHintEnabled((v) => !v)}
                    className={`relative inline-flex h-5 w-10 shrink-0 rounded-full border-2 border-transparent transition-colors cursor-pointer ${
                      contentHintEnabled ? 'bg-[#3081EC]' : 'bg-[#CBD5E1]'
                    }`}
                  >
                    <span
                      className={`inline-block h-4 w-4 rounded-full bg-white shadow transition-transform ${
                        contentHintEnabled ? 'translate-x-5' : 'translate-x-0'
                      }`}
                    />
                  </button>
                </label>
              </div>
            </div>

            <div className="flex items-center gap-1.5 text-[11px] text-[#78350F] bg-[#FFFBEB] rounded-lg px-3 py-2 border border-[#FDE68A]">
              <AlertCircle className="w-3.5 h-3.5 shrink-0 text-[#857E44]" />
              <span>开启内容/语义提示会影响总评分数噢</span>
            </div>
          </div>
        </div>

        {/* Right Column: Live Conversation Transcript & Input Footer */}
        <div className="lg:col-span-7 rounded-2xl border border-[#DCE6F5] bg-white flex flex-col min-h-[470px] max-h-[620px]">
          <div className="px-5 py-3.5 border-b border-[#E2E8F0] flex items-center justify-between gap-2">
            <span className="text-sm font-semibold text-[#042E5A]">
              对话实录（{partnerName}）
            </span>
            <button
              type="button"
              disabled={isEvaluating || userTurnCount === 0}
              onClick={handleFinishAndEvaluate}
              className="min-h-[38px] rounded-xl bg-[#042E5A] px-4 py-1.5 text-xs font-semibold text-white hover:bg-[#0A3F75] disabled:opacity-50 cursor-pointer whitespace-nowrap shrink-0"
            >
              {isEvaluating ? '正在生成评估报告...' : '结束并评估'}
            </button>
          </div>

          <div className="flex-1 overflow-y-auto p-5 space-y-4">
            {turns.length === 0 && isLoadingTurn && (
              <div className="py-12 text-center text-sm text-[#64748B]">
                正在生成 {partnerName} 的开场对话...
              </div>
            )}

            {turns.map((turn) => {
              const isPartner = turn.speaker === 'partner';
              return (
                <div
                  key={turn.id}
                  className={`flex flex-col ${isPartner ? 'items-start' : 'items-end'}`}
                >
                  <div className="text-xs text-[#64748B] mb-1 px-1">
                    {isPartner ? partnerName : '我（林芙）'}
                  </div>
                  <div
                    className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                      isPartner
                        ? 'bg-[#EDF4FD] text-[#0F172A] border border-[#D4E4FA]'
                        : 'bg-[#042E5A] text-white'
                    }`}
                  >
                    {turn.text}
                  </div>
                  {!isPartner && turn.userTurnFeedback && (
                    <div
                      className={`mt-1.5 max-w-[85%] rounded-lg px-3 py-1.5 text-xs ${
                        turn.userTurnQuality === 'improvable'
                          ? 'bg-[#FEF3C7] text-[#92400E]'
                          : 'bg-[#ECFCCB] text-[#3F6212]'
                      }`}
                    >
                      {turn.userTurnFeedback}
                    </div>
                  )}
                </div>
              );
            })}

            {turns.length > 0 && isLoadingTurn && (
              <div className="text-xs text-[#64748B]">{partnerName} 正在回应中...</div>
            )}
            <div ref={chatEndRef} />
          </div>

          {/* Input Bar + End & Evaluate Footer */}
          <div className="p-4 border-t border-[#E2E8F0] bg-[#F8FAFC] rounded-b-2xl">
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleSendMessage();
              }}
              className="flex items-center gap-2"
            >
              <button
                type="button"
                onClick={toggleVoiceInput}
                title={isListening ? '停止语音输入' : '语音输入'}
                className={`min-h-[44px] min-w-[44px] rounded-xl border flex items-center justify-center transition-colors cursor-pointer shrink-0 ${
                  isListening
                    ? 'border-[#B45309] bg-[#FEF3C7] text-[#B45309]'
                    : 'border-[#CBD5E1] bg-white text-[#475569] hover:bg-[#F1F5F9]'
                }`}
              >
                {isListening ? <MicOff className="w-4 h-4" /> : <Mic className="w-4 h-4" />}
              </button>
              <input
                type="text"
                value={inputText}
                onChange={(e) => setInputText(e.target.value)}
                placeholder={`输入你想对 ${partnerName} 说的话...`}
                className="flex-1 min-h-[44px] rounded-xl border border-[#CBD5E1] bg-white px-4 py-2 text-sm focus:outline-none focus:border-[#3081EC]"
              />
              <button
                type="submit"
                disabled={isLoadingTurn || !inputText.trim()}
                className="min-h-[44px] inline-flex items-center gap-1.5 rounded-xl bg-[#3081EC] px-4 py-2 text-sm font-medium text-white hover:bg-[#2563EB] disabled:opacity-50 cursor-pointer shrink-0 whitespace-nowrap"
              >
                <Send className="w-4 h-4" />
                <span>发送</span>
              </button>
            </form>
          </div>
        </div>
      </div>
    </div>
  );
}
