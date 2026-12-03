import React from 'react';
import { SSISDimensionKey, SSISDimensionScore, SessionRecord } from '../types';

/** Figma Records Page: 多维度社交评分（竖向金色圆角柱状图 + 左侧 Avg 总均分） */
export function SSISBarChart({
  dimensions,
  avgScore,
}: {
  dimensions: SSISDimensionScore[];
  avgScore: number;
}) {
  return (
    <div className="rounded-2xl bg-[#FFFDF2] border border-[#F0E487] p-4 sm:p-5">
      <div className="flex items-stretch gap-4">
        {/* Left Average Summary */}
        <div className="flex flex-col justify-between pr-4 border-r border-[#F0E487] shrink-0 py-1">
          <div className="text-xs font-medium text-[#857E44]">Avg</div>
          <div className="text-3xl font-bold font-mono tabular-nums text-[#857E44]">
            {avgScore.toFixed(1)}
          </div>
          <div className="text-[11px] text-[#64748B]">10分制</div>
        </div>

        {/* Rounded Gold Bars */}
        <div className="flex-1 grid grid-cols-5 gap-2 sm:gap-3 items-end pt-2">
          {dimensions.map((dim) => {
            const pct = Math.max(12, Math.min(100, (dim.score / 10) * 100));
            return (
              <div key={dim.key} className="flex flex-col items-center gap-1.5">
                <span className="text-xs font-semibold font-mono tabular-nums text-[#6B5B00]">
                  {dim.score.toFixed(1)}
                </span>
                <div className="w-full max-w-[34px] h-28 rounded-xl bg-[#FEF9C3] flex items-end overflow-hidden p-0.5">
                  <div
                    style={{ height: `${pct}%` }}
                    className="w-full rounded-lg bg-gradient-to-t from-[#F59E0B] to-[#FACC15] transition-all duration-300"
                  />
                </div>
                <span className="text-xs font-medium text-[#475569] whitespace-nowrap">
                  {dim.labelZh}
                </span>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}

/** Figma Records Page: 社交评分曲线（暖黄色平滑面积折线图） */
export function SSISTrendChart({
  sessions,
  selectedDimension,
}: {
  sessions: SessionRecord[];
  selectedDimension: SSISDimensionKey | 'overall';
}) {
  const ordered = [...sessions].reverse();
  const width = 560;
  const height = 200;
  const padLeft = 32;
  const padRight = 24;
  const padTop = 28;
  const padBottom = 34;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;

  if (ordered.length === 0) {
    return (
      <div className="h-44 rounded-2xl bg-[#FFFDF2] border border-[#F0E487] flex items-center justify-center text-sm text-[#64748B]">
        当前筛选条件下暂无趋势记录
      </div>
    );
  }

  const getValue = (s: SessionRecord) => {
    if (selectedDimension === 'overall') return s.report.overallScore;
    const found = s.report.dimensions.find((d) => d.key === selectedDimension);
    return found ? found.score : s.report.overallScore;
  };

  const points = ordered.map((s, idx) => {
    const x =
      ordered.length === 1
        ? padLeft + plotW / 2
        : padLeft + (idx / (ordered.length - 1)) * plotW;
    const val = getValue(s);
    const y = padTop + ((10 - Math.max(0, Math.min(10, val))) / 10) * plotH;
    return { x, y, val, session: s };
  });

  const linePath = points.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.y}`).join(' ');
  const areaPath =
    points.length > 1
      ? `${linePath} L ${points[points.length - 1].x} ${padTop + plotH} L ${points[0].x} ${padTop + plotH} Z`
      : '';

  return (
    <div className="rounded-2xl bg-[#FFFDF2] border border-[#F0E487] p-3 sm:p-4 overflow-x-auto">
      <svg
        viewBox={`0 0 ${width} ${height}`}
        className="w-full min-w-[340px] h-auto"
        role="img"
        aria-label="社交评分曲线图"
      >
        <defs>
          <linearGradient id="figmaGoldArea" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%" stopColor="#FACC15" stopOpacity="0.45" />
            <stop offset="100%" stopColor="#FEF9C3" stopOpacity="0.06" />
          </linearGradient>
        </defs>

        {[4, 6, 8, 10].map((tick) => {
          const y = padTop + ((10 - tick) / 10) * plotH;
          return (
            <g key={tick}>
              <line
                x1={padLeft}
                y1={y}
                x2={width - padRight}
                y2={y}
                stroke="#F0E487"
                strokeDasharray="3 3"
                strokeWidth="1"
              />
              <text
                x={padLeft - 8}
                y={y + 3}
                textAnchor="end"
                className="fill-[#857E44] text-[10px] font-mono tabular-nums"
              >
                {tick}
              </text>
            </g>
          );
        })}

        {areaPath && <path d={areaPath} fill="url(#figmaGoldArea)" />}
        {points.length > 1 && (
          <path
            d={linePath}
            fill="none"
            stroke="#CA8A04"
            strokeWidth="2.5"
            strokeLinecap="round"
            strokeLinejoin="round"
          />
        )}

        {points.map((pt) => (
          <g key={pt.session.id}>
            <circle
              cx={pt.x}
              cy={pt.y}
              r="5"
              fill="#FACC15"
              stroke="#854D0E"
              strokeWidth="2"
            />
            <text
              x={pt.x}
              y={pt.y - 10}
              textAnchor="middle"
              className="fill-[#6B5B00] text-[11px] font-semibold font-mono tabular-nums"
            >
              {pt.val.toFixed(1)}
            </text>
            <text
              x={pt.x}
              y={height - 10}
              textAnchor="middle"
              className="fill-[#64748B] text-[10px]"
            >
              {pt.session.dateLabel}
            </text>
          </g>
        ))}
      </svg>
    </div>
  );
}
