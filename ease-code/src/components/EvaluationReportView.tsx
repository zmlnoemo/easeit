import React, { useState } from 'react';
import { Check, MessageSquareText, RefreshCw, Star, X } from 'lucide-react';
import { SSISDimensionKey, ScenarioConfig, SessionRecord } from '../types';
import { LinFuAvatar } from './BrandVisuals';

interface EvaluationReportViewProps {
  session: SessionRecord;
  onToggleStar: (sessionId: string) => void;
  onCloseToRecords: () => void;
  onOpenDetailReview: () => void;
  onStartTargetedDrill: (scenario: ScenarioConfig, weakNote?: string) => void;
}

const DIMENSION_ORDER: SSISDimensionKey[] = [
  'Assertion',
  'Cooperation',
  'Communication',
  'Control',
  'Empathy',
];

export function EvaluationReportView({
  session,
  onToggleStar,
  onCloseToRecords,
  onOpenDetailReview,
  onStartTargetedDrill,
}: EvaluationReportViewProps) {
  const orderedDimensions = DIMENSION_ORDER.map(
    (key) =>
      session.report.dimensions.find((d) => d.key === key) || {
        key,
        labelZh: key,
        score: session.report.overallScore,
        description: '沟通表现平稳自然',
        bullets: ['表达清晰，内容积极'],
        checked: true,
      }
  );

  const [activeDimKey, setActiveDimKey] = useState<SSISDimensionKey>('Communication');
  const activeDim =
    orderedDimensions.find((d) => d.key === activeDimKey) || orderedDimensions[2];

  const weakSentence = session.report.sentenceReviews.find(
    (r) => r.rating === 'improvable'
  );

  return (
    <div className="max-w-3xl mx-auto">
      {/* Figma Warm-Yellow Puzzle-Piece Evaluation Report Card */}
      <div className="relative overflow-hidden rounded-3xl border border-[#E6D673] bg-gradient-to-b from-[#FFFDF0] via-[#FAF2BD] to-[#EFE08E] text-[#423805] shadow-md">
        {/* Top Bar: Title + Star & Close (Matches Figma) */}
        <div className="flex items-center justify-between px-6 pt-6 pb-2">
          <div className="w-16 text-xs font-medium text-[#857E44]">
            {session.stageBrand}
          </div>
          <h1 className="text-lg font-bold text-[#3D3404]">评估报告</h1>
          <div className="flex items-center gap-2 w-16 justify-end">
            <button
              type="button"
              onClick={() => onToggleStar(session.id)}
              aria-label="收藏报告"
              className="p-1.5 rounded-lg hover:bg-black/5 transition-colors cursor-pointer"
            >
              <Star
                className={`w-5 h-5 ${
                  session.starred
                    ? 'fill-[#CA8A04] text-[#CA8A04]'
                    : 'text-[#6B5B00]'
                }`}
              />
            </button>
            <button
              type="button"
              onClick={onCloseToRecords}
              aria-label="关闭报告返回记录"
              className="p-1.5 rounded-lg hover:bg-black/5 transition-colors cursor-pointer"
            >
              <X className="w-5 h-5 text-[#6B5B00]" />
            </button>
          </div>
        </div>

        {/* Narrative Summary */}
        <div className="px-6 sm:px-12 text-center mt-2">
          <p className="text-xs sm:text-sm text-[#5C4B00] leading-relaxed">
            {session.report.narrativeSummary}
          </p>
        </div>

        {/* Giant Decimal Score + Orbiting Avatar Ring */}
        <div className="py-5 flex flex-col items-center justify-center space-y-4">
          <div className="text-5xl sm:text-6xl font-bold font-mono tabular-nums text-[#857E44] tracking-tight">
            {session.report.overallScore.toFixed(1)}
          </div>

          {/* Concentric Rings + Lin Fu Avatar */}
          <div className="relative w-36 h-36 flex items-center justify-center">
            <div className="absolute inset-0 rounded-full border-2 border-[#E6D673]/80" />
            <div className="absolute inset-3 rounded-full border border-[#D4C25E] bg-[#FFFDF2]/70" />
            <LinFuAvatar className="relative z-10 w-20 h-20 shadow-sm" />
            {/* Subtle orbiting puzzle/score markers */}
            <span className="absolute top-1 left-1/2 -translate-x-1/2 w-2.5 h-2.5 rounded-full bg-[#CA8A04]" />
            <span className="absolute bottom-3 left-4 w-2 h-2 rounded-full bg-[#3081EC]" />
            <span className="absolute bottom-3 right-4 w-2 h-2 rounded-full bg-[#857E44]" />
          </div>
        </div>

        {/* 3 Dimension Feedback Bullets (Dynamic by selected Puzzle Tab) */}
        <div className="px-6 sm:px-12 pb-6 text-center space-y-2">
          <div className="text-xs font-semibold text-[#6B5B00]">
            {activeDim.labelZh} ({activeDim.key}) · {activeDim.score.toFixed(1)} 分
          </div>
          <ul className="space-y-1.5 inline-flex flex-col items-center">
            {(activeDim.bullets && activeDim.bullets.length > 0
              ? activeDim.bullets
              : [activeDim.description]
            ).map((bullet, idx) => (
              <li
                key={idx}
                className="inline-flex items-center gap-2 text-xs sm:text-sm font-medium text-[#423805]"
              >
                <span>{bullet}</span>
                <span className="inline-flex items-center justify-center w-4 h-4 rounded-full bg-[#857E44]/15 text-[#4D7C0F] shrink-0">
                  <Check className="w-3 h-3" />
                </span>
              </li>
            ))}
          </ul>
        </div>

        {/* Bottom Curved Puzzle-Piece Wheel (Matches Figma!) */}
        <div className="px-3 sm:px-6 pt-2 pb-5">
          <div className="grid grid-cols-5 gap-1.5 sm:gap-2.5 items-end">
            {orderedDimensions.map((dim) => {
              const active = dim.key === activeDim.key;
              return (
                <button
                  key={dim.key}
                  type="button"
                  onClick={() => setActiveDimKey(dim.key)}
                  className={`relative rounded-t-2xl rounded-b-xl px-1.5 py-3 flex flex-col items-center justify-center transition-all cursor-pointer border ${
                    active
                      ? 'bg-[#D6C36B] border-[#A6933E] text-[#2F2702] -translate-y-1.5 shadow-sm'
                      : 'bg-[#E9DC94]/80 border-[#D8C979] text-[#6B5B00] hover:bg-[#E2D27C]'
                  }`}
                >
                  {/* Puzzle tab bump */}
                  <span
                    className={`w-5 h-2 rounded-t-full -mt-4 mb-1.5 border-t border-x ${
                      active
                        ? 'bg-[#D6C36B] border-[#A6933E]'
                        : 'bg-[#E9DC94] border-[#D8C979]'
                    }`}
                  />
                  <span className="text-[10px] font-medium opacity-80 truncate max-w-full">
                    {dim.key}
                  </span>
                  <span className="text-xs sm:text-sm font-bold mt-0.5">
                    {dim.labelZh}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Action Footer: Review Details & Targeted Mistake Drill */}
        <div className="bg-white/75 backdrop-blur-sm border-t border-[#E6D673] px-6 py-4 flex flex-wrap items-center justify-between gap-3">
          <button
            type="button"
            onClick={onOpenDetailReview}
            className="min-h-[42px] inline-flex items-center gap-2 rounded-xl border border-[#CBD5E1] bg-white px-4 py-2 text-xs sm:text-sm font-semibold text-[#042E5A] hover:bg-[#EDF4FD] transition-colors cursor-pointer"
          >
            <MessageSquareText className="w-4 h-4 text-[#3081EC]" />
            <span>查看逐句对话复盘</span>
          </button>

          <button
            type="button"
            onClick={() =>
              onStartTargetedDrill(
                session.scenario,
                weakSentence?.reason || session.report.actionableAdvice
              )
            }
            className="min-h-[42px] inline-flex items-center gap-2 rounded-xl bg-[#042E5A] px-5 py-2 text-xs sm:text-sm font-semibold text-white hover:bg-[#0A3F75] transition-colors cursor-pointer"
          >
            <RefreshCw className="w-4 h-4" />
            <span>针对练习（同场景错题考）</span>
          </button>
        </div>
      </div>
    </div>
  );
}
