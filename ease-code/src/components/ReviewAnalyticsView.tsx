import React, { useEffect, useRef, useState } from 'react';
import {
  ChevronDown,
  ChevronLeft,
  ChevronRight,
  Pause,
  Play,
  RefreshCw,
  Sparkles,
} from 'lucide-react';
import {
  RelationshipType,
  SSISDimensionKey,
  ScenarioConfig,
  SessionRecord,
  SentenceReviewItem,
} from '../types';
import { FigmaConversationBanner, LinFuAvatar } from './BrandVisuals';
import { SSISBarChart, SSISTrendChart } from './SSISCharts';

interface ReviewAnalyticsViewProps {
  sessions: SessionRecord[];
  activeSessionId: string;
  initialSubView?: 'records' | 'review_detail';
  onSelectSession: (id: string) => void;
  onOpenReportModal: (id: string) => void;
  onStartTargetedDrill: (scenario: ScenarioConfig, weakNote?: string) => void;
}

const RELATIONSHIP_FILTERS: Array<'全部' | RelationshipType> = [
  '全部',
  '朋友',
  '同学',
  '同事',
  '亲友',
  '领导',
];

const TREND_DIMENSIONS: Array<{ key: SSISDimensionKey | 'overall'; label: string }> = [
  { key: 'overall', label: '综合' },
  { key: 'Communication', label: '沟通' },
  { key: 'Cooperation', label: '合作' },
  { key: 'Assertion', label: '主张' },
  { key: 'Control', label: '控制' },
  { key: 'Empathy', label: '同理心' },
];

function formatHMS(totalSec: number): string {
  const hrs = Math.floor(totalSec / 3600);
  const mins = Math.floor((totalSec % 3600) / 60);
  const secs = Math.floor(totalSec % 60);
  return `${String(hrs).padStart(2, '0')}:${String(mins).padStart(2, '0')}:${String(secs).padStart(2, '0')}`;
}

export function ReviewAnalyticsView({
  sessions,
  activeSessionId,
  initialSubView = 'records',
  onSelectSession,
  onOpenReportModal,
  onStartTargetedDrill,
}: ReviewAnalyticsViewProps) {
  const [subView, setSubView] = useState<'records' | 'review_detail'>(initialSubView);
  const [chartTab, setChartTab] = useState<'bar' | 'curve'>('bar');
  const [relFilter, setRelFilter] = useState<'全部' | RelationshipType>('全部');
  const [trendDim, setTrendDim] = useState<SSISDimensionKey | 'overall'>('overall');
  const [expandedRowId, setExpandedRowId] = useState<string>(sessions[0]?.id || '');
  const [selectedSentence, setSelectedSentence] = useState<SentenceReviewItem | null>(null);

  // Audio playback state (1X speed + timeline 00:00:00 -> 00:01:02)
  const [isPlayingAudio, setIsPlayingAudio] = useState(false);
  const [playbackSpeed, setPlaybackSpeed] = useState<1 | 1.5>(1);
  const [audioCurrentSec, setAudioCurrentSec] = useState(0);
  const audioIntervalRef = useRef<number | null>(null);

  useEffect(() => {
    setSubView(initialSubView);
  }, [initialSubView]);

  const filteredSessions =
    relFilter === '全部'
      ? sessions
      : sessions.filter((s) => s.scenario.relationship === relFilter);

  const activeSession =
    sessions.find((s) => s.id === activeSessionId) || filteredSessions[0] || sessions[0];

  useEffect(() => {
    if (!activeSession) return;
    const improvable = activeSession.report.sentenceReviews.find(
      (r) => r.rating === 'improvable'
    );
    setSelectedSentence(
      improvable || activeSession.report.sentenceReviews[0] || null
    );
    setAudioCurrentSec(0);
    setIsPlayingAudio(false);
    if (typeof window !== 'undefined' && 'speechSynthesis' in window) {
      window.speechSynthesis.cancel();
    }
  }, [activeSession?.id]);

  useEffect(() => {
    if (!isPlayingAudio || !activeSession) {
      if (audioIntervalRef.current) {
        window.clearInterval(audioIntervalRef.current);
        audioIntervalRef.current = null;
      }
      return;
    }

    const total = Math.max(15, activeSession.durationSeconds);
    const intervalMs = playbackSpeed === 1.5 ? 680 : 1000;
    audioIntervalRef.current = window.setInterval(() => {
      setAudioCurrentSec((prev) => {
        const next = prev + 1;
        if (next >= total) {
          setIsPlayingAudio(false);
          return total;
        }
        const matchingTurn = activeSession.transcript.find(
          (t) => t.offsetSeconds === next
        );
        if (
          matchingTurn &&
          typeof window !== 'undefined' &&
          'speechSynthesis' in window
        ) {
          try {
            window.speechSynthesis.cancel();
            const utter = new SpeechSynthesisUtterance(matchingTurn.text);
            utter.lang = 'zh-CN';
            utter.rate = playbackSpeed;
            window.speechSynthesis.speak(utter);
          } catch {
            // Ignore unsupported browser audio
          }
        }
        return next;
      });
    }, intervalMs);

    return () => {
      if (audioIntervalRef.current) {
        window.clearInterval(audioIntervalRef.current);
      }
    };
  }, [isPlayingAudio, playbackSpeed, activeSession]);

  if (!activeSession) {
    return (
      <div className="rounded-2xl border border-[#DCE6F5] bg-white p-10 text-center text-sm text-[#64748B]">
        暂无复盘记录，先去首页开启一次社交模拟吧。
      </div>
    );
  }

  // Compute aggregated average & dimension averages for the Records chart
  const sourceList = filteredSessions.length > 0 ? filteredSessions : sessions;
  const avgScore =
    sourceList.reduce((sum, s) => sum + s.report.overallScore, 0) / sourceList.length;

  const aggregatedDims = activeSession.report.dimensions.map((dim) => {
    const vals = sourceList.map(
      (s) =>
        s.report.dimensions.find((d) => d.key === dim.key)?.score ??
        s.report.overallScore
    );
    const avg = vals.reduce((a, b) => a + b, 0) / vals.length;
    return { ...dim, score: Number(avg.toFixed(1)) };
  });

  const partnerName =
    activeSession.scenario.partnerName?.trim() || activeSession.scenario.relationship;
  const totalSec = Math.max(15, activeSession.durationSeconds);

  const weakSentence = activeSession.report.sentenceReviews.find(
    (r) => r.rating === 'improvable'
  );

  // Sub-view 2: Figma 对话复盘界面 (Conversation Review Detail)
  if (subView === 'review_detail') {
    return (
      <div className="max-w-4xl mx-auto space-y-5">
        {/* Top Bar: < Back + Scenario Title + Timestamp + Report Button */}
        <div className="flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={() => setSubView('records')}
            className="min-h-[40px] inline-flex items-center gap-1 rounded-xl border border-[#DCE6F5] bg-white px-3 py-1.5 text-sm font-medium text-[#042E5A] hover:bg-[#F8FAFC] cursor-pointer"
          >
            <ChevronLeft className="w-4 h-4" />
            <span>返回记录</span>
          </button>

          <div className="text-center">
            <h1 className="text-base font-bold text-[#042E5A]">
              {activeSession.scenarioKey}
            </h1>
            <div className="text-xs text-[#64748B] tabular-nums">
              {activeSession.createdAt}
            </div>
          </div>

          <button
            type="button"
            onClick={() => onOpenReportModal(activeSession.id)}
            className="min-h-[40px] rounded-xl bg-[#FFF8D3] border border-[#E6D673] px-3.5 py-1.5 text-xs font-semibold text-[#6B5B00] hover:bg-[#F0E487] cursor-pointer"
          >
            评估报告 ({activeSession.report.overallScore.toFixed(1)})
          </button>
        </div>

        {/* Illustrated Scene Banner */}
        <FigmaConversationBanner
          relationship={activeSession.scenario.relationship}
          partnerName={partnerName}
          emotion={
            activeSession.transcript.find((t) => t.speaker === 'partner')?.emotion
          }
          emotionLabel={
            activeSession.transcript.find((t) => t.speaker === 'partner')?.emotionLabel
          }
        />

        {/* Dialogue Stream with Inline Expandable Coaching Box (Matches Figma!) */}
        <div className="rounded-3xl border border-[#DCE6F5] bg-white p-5 sm:p-6 space-y-4">
          <div className="flex items-center justify-between text-xs text-[#64748B] border-b border-[#E2E8F0] pb-3">
            <span>点击林芙（我）的任意对话气泡，展开逐句建议与示范句</span>
            <span className="font-mono tabular-nums">时长 {formatHMS(totalSec)}</span>
          </div>

          <div className="space-y-4">
            {activeSession.transcript.map((turn) => {
              const isPartner = turn.speaker === 'partner';
              const review = activeSession.report.sentenceReviews.find(
                (r) => r.turnId === turn.id || r.originalText === turn.text
              );
              const isSelected =
                selectedSentence &&
                (selectedSentence.turnId === turn.id ||
                  selectedSentence.originalText === turn.text);

              if (isPartner) {
                return (
                  <div key={turn.id} className="flex items-start gap-3">
                    <div className="w-9 h-9 rounded-full bg-[#3081EC] text-white text-xs font-bold flex items-center justify-center shrink-0 mt-1">
                      {partnerName.slice(0, 1)}
                    </div>
                    <div className="space-y-1 max-w-[82%]">
                      <div className="flex items-center gap-2 text-xs text-[#64748B]">
                        <span className="font-medium text-[#334155]">{partnerName}</span>
                        <span className="font-mono tabular-nums">
                          {formatHMS(turn.offsetSeconds)}
                        </span>
                      </div>
                      <div className="rounded-2xl rounded-tl-sm bg-[#F1F5F9] px-4 py-3 text-sm text-[#0F172A] leading-relaxed">
                        {turn.text}
                      </div>
                    </div>
                  </div>
                );
              }

              const isImprovable = review?.rating === 'improvable';
              return (
                <div key={turn.id} className="space-y-2.5">
                  <div className="flex items-start justify-end gap-3">
                    <div className="space-y-1 max-w-[82%] flex flex-col items-end">
                      <div className="flex items-center gap-2 text-xs text-[#64748B]">
                        <span className="font-mono tabular-nums">
                          {formatHMS(turn.offsetSeconds)}
                        </span>
                        <span className="font-medium text-[#042E5A]">林芙</span>
                      </div>
                      <button
                        type="button"
                        onClick={() =>
                          review &&
                          setSelectedSentence(isSelected ? null : review)
                        }
                        className={`text-left rounded-2xl rounded-tr-sm px-4 py-3 text-sm leading-relaxed border transition-all cursor-pointer ${
                          isImprovable
                            ? 'bg-[#FFFDF2] border-[#E6D673] text-[#0F172A]'
                            : 'bg-[#EDF4FD] border-[#BFDBFE] text-[#0F172A]'
                        } ${isSelected ? 'ring-2 ring-[#3081EC]' : ''}`}
                      >
                        {turn.text}
                      </button>
                    </div>
                    <LinFuAvatar className="w-9 h-9 shrink-0 mt-1" />
                  </div>

                  {/* Inline Coaching Expansion Box (Matches Figma Review Screenshot!) */}
                  {isSelected && review && (
                    <div className="mx-auto max-w-xl rounded-2xl border border-[#93C5FD] bg-[#D4E7FF]/75 px-4 py-3.5 text-xs sm:text-sm text-[#042E5A] space-y-1.5">
                      <div className="font-semibold flex items-center gap-1.5">
                        <Sparkles className="w-4 h-4 text-[#3081EC]" />
                        <span>
                          {review.rating === 'improvable' ? '改进建议' : '表达亮点'}
                        </span>
                      </div>
                      <p className="leading-relaxed">{review.reason}</p>
                      <p className="font-medium text-[#1D4ED8] pt-0.5">
                        示例：{review.suggestedRevision}
                      </p>
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Figma Bottom Audio Timeline Bar + Targeted Practice CTA */}
          <div className="border-t border-[#E2E8F0] pt-4 space-y-4">
            <div className="flex flex-wrap items-center gap-3 rounded-2xl bg-[#F8FAFC] border border-[#E2E8F0] px-4 py-3">
              <button
                type="button"
                onClick={() => setPlaybackSpeed((s) => (s === 1 ? 1.5 : 1))}
                className="rounded-lg border border-[#CBD5E1] bg-white px-2.5 py-1 text-xs font-bold font-mono text-[#042E5A] cursor-pointer shrink-0"
              >
                {playbackSpeed}X
              </button>

              <span className="text-xs font-mono tabular-nums text-[#475569] shrink-0">
                {formatHMS(audioCurrentSec)}
              </span>

              <input
                type="range"
                min={0}
                max={totalSec}
                value={audioCurrentSec}
                onChange={(e) => setAudioCurrentSec(Number(e.target.value))}
                aria-label="对话音频回放进度"
                className="flex-1 min-w-[120px] accent-[#3081EC] cursor-pointer"
              />

              <span className="text-xs font-mono tabular-nums text-[#475569] shrink-0">
                {formatHMS(totalSec)}
              </span>

              <button
                type="button"
                onClick={() => {
                  if (audioCurrentSec >= totalSec) setAudioCurrentSec(0);
                  setIsPlayingAudio((v) => !v);
                }}
                className="w-9 h-9 rounded-full bg-[#3081EC] text-white flex items-center justify-center hover:bg-[#2563EB] cursor-pointer shrink-0"
                aria-label={isPlayingAudio ? '暂停播放' : '播放原声'}
              >
                {isPlayingAudio ? (
                  <Pause className="w-4 h-4" />
                ) : (
                  <Play className="w-4 h-4 ml-0.5" />
                )}
              </button>
            </div>

            <button
              type="button"
              onClick={() =>
                onStartTargetedDrill(
                  activeSession.scenario,
                  weakSentence?.reason || activeSession.report.actionableAdvice
                )
              }
              className="w-full min-h-[48px] rounded-2xl bg-[#042E5A] text-white text-sm font-semibold flex items-center justify-center gap-2 hover:bg-[#0A3F75] transition-colors cursor-pointer"
            >
              <RefreshCw className="w-4 h-4" />
              <span>针对练习</span>
            </button>
          </div>
        </div>
      </div>
    );
  }

  // Sub-view 1: Figma 记录页面 (Records & Analytics)
  return (
    <div className="space-y-6">
      {/* Top Illustrated Banner */}
      <FigmaConversationBanner
        relationship={activeSession.scenario.relationship}
        partnerName={partnerName}
      />

      {/* 评分 Section: Toggle between 多维度社交评分 & 社交评分曲线 + Relationship Filter */}
      <section className="rounded-3xl border border-[#DCE6F5] bg-white p-5 sm:p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <h2 className="text-lg font-bold text-[#042E5A]">评分</h2>
            <div className="inline-flex items-center gap-1 rounded-xl bg-[#F1F5F9] p-1">
              <button
                type="button"
                onClick={() => setChartTab('bar')}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                  chartTab === 'bar'
                    ? 'bg-white text-[#042E5A] shadow-xs'
                    : 'text-[#64748B] hover:text-[#042E5A]'
                }`}
              >
                多维度社交评分
              </button>
              <button
                type="button"
                onClick={() => setChartTab('curve')}
                className={`px-3 py-1.5 rounded-lg text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                  chartTab === 'curve'
                    ? 'bg-white text-[#042E5A] shadow-xs'
                    : 'text-[#64748B] hover:text-[#042E5A]'
                }`}
              >
                社交评分曲线
              </button>
            </div>
          </div>

          {/* Relationship Filter Dropdown/Buttons */}
          <div className="flex flex-wrap items-center gap-1.5">
            {RELATIONSHIP_FILTERS.map((rel) => (
              <button
                key={rel}
                type="button"
                onClick={() => setRelFilter(rel)}
                className={`px-3 py-1.5 rounded-xl text-xs font-medium transition-colors cursor-pointer whitespace-nowrap ${
                  relFilter === rel
                    ? 'bg-[#3081EC] text-white'
                    : 'bg-[#F1F5F9] text-[#475569] hover:bg-[#E2E8F0]'
                }`}
              >
                {rel}
              </button>
            ))}
          </div>
        </div>

        {chartTab === 'bar' ? (
          <SSISBarChart dimensions={aggregatedDims} avgScore={avgScore} />
        ) : (
          <div className="space-y-3">
            <div className="flex flex-wrap gap-1.5">
              {TREND_DIMENSIONS.map((d) => (
                <button
                  key={d.key}
                  type="button"
                  onClick={() => setTrendDim(d.key)}
                  className={`px-2.5 py-1 rounded-lg text-xs font-medium cursor-pointer ${
                    trendDim === d.key
                      ? 'bg-[#857E44] text-white'
                      : 'bg-[#FFFDF2] border border-[#F0E487] text-[#6B5B00]'
                  }`}
                >
                  {d.label}
                </button>
              ))}
            </div>
            <SSISTrendChart sessions={sourceList} selectedDimension={trendDim} />
          </div>
        )}
      </section>

      {/* 复盘 Section: 社交复盘，同题训练 (Expandable List matching Figma!) */}
      <section className="rounded-3xl border border-[#DCE6F5] bg-white p-5 sm:p-6 space-y-4">
        <div className="flex items-baseline gap-2.5">
          <h2 className="text-lg font-bold text-[#042E5A]">复盘</h2>
          <span className="text-xs text-[#64748B]">社交复盘，同题训练</span>
        </div>

        <div className="space-y-3">
          {sourceList.map((item) => {
            const isExpanded = expandedRowId === item.id;
            return (
              <div
                key={item.id}
                className={`rounded-2xl border transition-all ${
                  isExpanded
                    ? 'border-[#E6D673] bg-[#FFFDF2]'
                    : 'border-[#E2E8F0] bg-[#FAFBFD] hover:border-[#CBD5E1]'
                }`}
              >
                <button
                  type="button"
                  onClick={() => {
                    onSelectSession(item.id);
                    setExpandedRowId(isExpanded ? '' : item.id);
                  }}
                  className="w-full px-4 py-3.5 flex items-center justify-between gap-3 cursor-pointer"
                >
                  <div className="flex items-center gap-3 min-w-0">
                    <div className="w-10 h-10 rounded-full bg-[#3081EC] text-white font-bold text-sm flex items-center justify-center shrink-0">
                      {item.scenario.partnerName.slice(0, 1)}
                    </div>
                    <div className="text-left min-w-0">
                      <div className="text-sm font-semibold text-[#042E5A] truncate">
                        {item.scenario.partnerName}
                      </div>
                      <div className="text-xs text-[#64748B] truncate">
                        {item.shortTopic} · {item.dateLabel}
                      </div>
                    </div>
                  </div>

                  <div className="flex items-center gap-3 shrink-0">
                    <span className="text-xl font-bold font-mono tabular-nums text-[#857E44]">
                      {item.report.overallScore.toFixed(1)}
                    </span>
                    <ChevronDown
                      className={`w-4 h-4 text-[#64748B] transition-transform ${
                        isExpanded ? 'rotate-180' : ''
                      }`}
                    />
                  </div>
                </button>

                {isExpanded && (
                  <div className="px-4 pb-4 pt-1 border-t border-[#F0E487]/70 space-y-3">
                    <p className="text-xs sm:text-sm text-[#475569] leading-relaxed">
                      {item.report.narrativeSummary}
                    </p>
                    <div className="flex flex-wrap items-center justify-end gap-2.5">
                      <button
                        type="button"
                        onClick={() => onOpenReportModal(item.id)}
                        className="rounded-xl border border-[#E6D673] bg-white px-3.5 py-2 text-xs font-semibold text-[#6B5B00] hover:bg-[#FFF8D3] cursor-pointer"
                      >
                        评估报告
                      </button>
                      <button
                        type="button"
                        onClick={() => {
                          onSelectSession(item.id);
                          setSubView('review_detail');
                        }}
                        className="inline-flex items-center gap-1 rounded-xl bg-[#042E5A] px-4 py-2 text-xs font-semibold text-white hover:bg-[#0A3F75] cursor-pointer"
                      >
                        <span>对话复盘</span>
                        <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      </section>
    </div>
  );
}
