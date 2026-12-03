import React from 'react';
import { EmotionKey, RelationshipType } from '../types';

export function PuzzleLogo({ className = 'w-9 h-9' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 48 48"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className={className}
      aria-hidden="true"
    >
      <path
        d="M8 14C8 9.58172 11.5817 6 16 6H24V11.2C25.4 10.6 26.8 11.4 26.8 13C26.8 14.6 25.4 15.4 24 14.8V21H17.8C18.4 19.6 17.6 18.2 16 18.2C14.4 18.2 13.6 19.6 14.2 21H8V14Z"
        fill="#3081EC"
      />
      <path
        d="M24 6H34C38.4183 6 42 9.58172 42 14V21H35.8C36.4 19.6 35.6 18.2 34 18.2C32.4 18.2 31.6 19.6 32.2 21H24V14.8C25.4 15.4 26.8 14.6 26.8 13C26.8 11.4 25.4 10.6 24 11.2V6Z"
        fill="#F0E487"
      />
      <path
        d="M8 21H14.2C13.6 19.6 14.4 18.2 16 18.2C17.6 18.2 18.4 19.6 17.8 21H24V27.2C22.6 26.6 21.2 27.4 21.2 29C21.2 30.6 22.6 31.4 24 30.8V35H16.5L10.2 41.2C9.5 41.9 8.3 41.4 8.3 40.4V34.9C8.1 34.3 8 33.7 8 33V21Z"
        fill="#042E5A"
      />
      <path
        d="M24 21H32.2C31.6 19.6 32.4 18.2 34 18.2C35.6 18.2 36.4 19.6 35.8 21H42V29C42 32.3137 39.3137 35 36 35H24V30.8C22.6 31.4 21.2 30.6 21.2 29C21.2 27.4 22.6 26.6 24 27.2V21Z"
        fill="#CBE1FF"
      />
      <circle cx="17.5" cy="27.5" r="1.4" fill="#F0E487" />
      <circle cx="25" cy="27.5" r="1.4" fill="#042E5A" />
      <circle cx="32.5" cy="27.5" r="1.4" fill="#042E5A" />
    </svg>
  );
}

/** Circular illustrated user avatar for 林芙 (matches Figma header & report wheel) */
export function LinFuAvatar({ className = 'w-11 h-11' }: { className?: string }) {
  return (
    <svg
      viewBox="0 0 64 64"
      className={className}
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      aria-label="林芙头像"
    >
      <circle cx="32" cy="32" r="31" fill="#FDE68A" stroke="#FFFFFF" strokeWidth="2" />
      {/* Hair back */}
      <path
        d="M14 34C14 20 22 12 32 12C42 12 50 20 50 34V47C50 47 44 52 32 52C20 52 14 47 14 47V34Z"
        fill="#1E293B"
      />
      {/* Neck & sweater */}
      <path d="M27 42H37V50H27V42Z" fill="#FAD7C4" />
      <path d="M16 56C18 49 24 46 32 46C40 46 46 49 48 56" fill="#3081EC" />
      {/* Face */}
      <circle cx="32" cy="30" r="12" fill="#FDE2D2" />
      {/* Bangs */}
      <path
        d="M20 28C21 21 26 17 32 17C38 17 43 21 44 28C40 24 36 24 32 25C28 24 24 24 20 28Z"
        fill="#1E293B"
      />
      {/* Eyes & gentle smile */}
      <circle cx="27.5" cy="30.5" r="1.5" fill="#0F172A" />
      <circle cx="36.5" cy="30.5" r="1.5" fill="#0F172A" />
      <circle cx="25" cy="33" r="1.8" fill="#FCA5A5" opacity="0.65" />
      <circle cx="39" cy="33" r="1.8" fill="#FCA5A5" opacity="0.65" />
      <path
        d="M29 34.8C30.3 36.2 33.7 36.2 35 34.8"
        stroke="#0F172A"
        strokeWidth="1.6"
        strokeLinecap="round"
      />
    </svg>
  );
}

/** Figma Mode Card 1 Icon: 实战辅助 (head/earpiece glowing blue circle) */
export function ModeAssistIcon({ active }: { active: boolean }) {
  return (
    <svg viewBox="0 0 64 64" className="w-14 h-14" fill="none" aria-hidden="true">
      <circle
        cx="32"
        cy="32"
        r="26"
        fill={active ? '#FFFFFF' : '#3081EC'}
        fillOpacity={active ? '0.2' : '0.14'}
      />
      <circle cx="32" cy="32" r="20" fill={active ? '#FFFFFF' : '#3081EC'} />
      {/* Minimalist profile & earpiece waves */}
      <circle cx="30" cy="27" r="6" fill={active ? '#2563EB' : '#FFFFFF'} />
      <path
        d="M21 42C21 36.5 25 34 30 34C35 34 39 36.5 39 42"
        fill={active ? '#2563EB' : '#FFFFFF'}
      />
      {/* Sound / Earpiece arc */}
      <path
        d="M41 24C43.5 26.5 43.5 31.5 41 34"
        stroke={active ? '#F0E487' : '#F0E487'}
        strokeWidth="2.5"
        strokeLinecap="round"
      />
      <path
        d="M44.5 21.5C48 25.5 48 32.5 44.5 36.5"
        stroke="#F0E487"
        strokeWidth="2"
        strokeLinecap="round"
        opacity="0.85"
      />
    </svg>
  );
}

/** Figma Mode Card 2 Icon: 自定义训练 (puzzle speech bubble) */
export function ModePracticeIcon({ active }: { active: boolean }) {
  return (
    <svg viewBox="0 0 64 64" className="w-14 h-14" fill="none" aria-hidden="true">
      <rect
        x="10"
        y="12"
        width="44"
        height="36"
        rx="12"
        fill={active ? '#FFFFFF' : '#3081EC'}
      />
      <path
        d="M18 47L14 54L25 48"
        fill={active ? '#FFFFFF' : '#3081EC'}
      />
      {/* Puzzle divider lines */}
      <path
        d="M32 12V24C34 23.2 35.5 24.4 35.5 26C35.5 27.6 34 28.8 32 28V48"
        stroke={active ? '#3081EC' : '#CBE1FF'}
        strokeWidth="2"
      />
      <path
        d="M10 30H22C21.2 28 22.4 26.5 24 26.5C25.6 26.5 26.8 28 26 30H54"
        stroke={active ? '#3081EC' : '#CBE1FF'}
        strokeWidth="2"
      />
      <circle cx="21" cy="21" r="2.2" fill="#F0E487" />
      <circle cx="43" cy="39" r="2.2" fill="#F0E487" />
    </svg>
  );
}

export function RelationshipGridIcon({
  relationship,
  active,
}: {
  relationship: RelationshipType;
  active: boolean;
}) {
  const stroke = active ? '#FFFFFF' : '#3081EC';
  const accent = active ? '#F0E487' : '#857E44';

  switch (relationship) {
    case '朋友':
      return (
        <svg viewBox="0 0 36 36" className="w-7 h-7" fill="none" aria-hidden="true">
          <circle cx="13" cy="13" r="4" stroke={stroke} strokeWidth="2.2" />
          <circle cx="24" cy="14" r="3.2" stroke={accent} strokeWidth="2.2" />
          <path d="M6.5 28C6.5 23.5 9.5 21 13 21C16.5 21 19.5 23.5 19.5 28" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" />
          <path d="M20.5 22C24 22 28.5 24 28.5 28" stroke={accent} strokeWidth="2.2" strokeLinecap="round" />
        </svg>
      );
    case '同学':
      return (
        <svg viewBox="0 0 36 36" className="w-7 h-7" fill="none" aria-hidden="true">
          <path d="M6 14L18 8L30 14L18 20L6 14Z" stroke={stroke} strokeWidth="2.2" strokeLinejoin="round" />
          <path d="M11 17V25C11 25 14 27.5 18 27.5C22 27.5 25 25 25 25V17" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" />
          <path d="M30 14V23" stroke={accent} strokeWidth="2.2" strokeLinecap="round" />
        </svg>
      );
    case '同事':
      return (
        <svg viewBox="0 0 36 36" className="w-7 h-7" fill="none" aria-hidden="true">
          <rect x="7" y="13" width="22" height="15" rx="3.5" stroke={stroke} strokeWidth="2.2" />
          <path d="M14 13V10.5C14 9.67157 14.6716 9 15.5 9H20.5C21.3284 9 22 9.67157 22 10.5V13" stroke={stroke} strokeWidth="2.2" />
          <path d="M7 20H29" stroke={accent} strokeWidth="2" />
        </svg>
      );
    case '亲友':
      return (
        <svg viewBox="0 0 36 36" className="w-7 h-7" fill="none" aria-hidden="true">
          <path d="M6 17L18 7L30 17" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M9.5 15V28H26.5V15" stroke={stroke} strokeWidth="2.2" strokeLinejoin="round" />
          <path d="M18 24.5C18 24.5 14 21.5 14 19C14 17.6 15.1 16.5 16.4 16.5C17.2 16.5 17.8 17 18 17.5C18.2 17 18.8 16.5 19.6 16.5C20.9 16.5 22 17.6 22 19C22 21.5 18 24.5 18 24.5Z" fill={accent} />
        </svg>
      );
    case '领导':
      return (
        <svg viewBox="0 0 36 36" className="w-7 h-7" fill="none" aria-hidden="true">
          <circle cx="18" cy="12" r="4.5" stroke={stroke} strokeWidth="2.2" />
          <path d="M9 28C9 23 13 20 18 20C23 20 27 23 27 28" stroke={stroke} strokeWidth="2.2" strokeLinecap="round" />
          <path d="M18 20L16.5 26L18 28L19.5 26L18 20Z" fill={accent} />
        </svg>
      );
    default:
      return (
        <svg viewBox="0 0 36 36" className="w-7 h-7" fill="none" aria-hidden="true">
          <circle cx="10" cy="18" r="2.2" fill={stroke} />
          <circle cx="18" cy="18" r="2.2" fill={accent} />
          <circle cx="26" cy="18" r="2.2" fill={stroke} />
        </svg>
      );
  }
}

export function TraitFaceIcon({ trait }: { trait: '温柔' | '热情' | '严肃' }) {
  if (trait === '温柔') {
    return (
      <svg viewBox="0 0 32 32" className="w-7 h-7" fill="none" aria-hidden="true">
        <circle cx="16" cy="16" r="13" fill="#FEF08A" stroke="#CA8A04" strokeWidth="1.5" />
        <path d="M10 13.5C11 12 12.5 12 13.5 13.5" stroke="#713F12" strokeWidth="1.8" strokeLinecap="round" />
        <path d="M18.5 13.5C19.5 12 21 12 22 13.5" stroke="#713F12" strokeWidth="1.8" strokeLinecap="round" />
        <path d="M11.5 19C13.5 21.5 18.5 21.5 20.5 19" stroke="#713F12" strokeWidth="1.8" strokeLinecap="round" />
      </svg>
    );
  }
  if (trait === '热情') {
    return (
      <svg viewBox="0 0 32 32" className="w-7 h-7" fill="none" aria-hidden="true">
        <circle cx="16" cy="16" r="13" fill="#FDE047" stroke="#EA580C" strokeWidth="1.5" />
        <circle cx="11.5" cy="13.5" r="1.6" fill="#7C2D12" />
        <circle cx="20.5" cy="13.5" r="1.6" fill="#7C2D12" />
        <path d="M10.5 18C12 22 20 22 21.5 18H10.5Z" fill="#EA580C" />
        <circle cx="9" cy="17" r="1.8" fill="#FB923C" opacity="0.6" />
        <circle cx="23" cy="17" r="1.8" fill="#FB923C" opacity="0.6" />
      </svg>
    );
  }
  return (
    <svg viewBox="0 0 32 32" className="w-7 h-7" fill="none" aria-hidden="true">
      <circle cx="16" cy="16" r="13" fill="#E2E8F0" stroke="#475569" strokeWidth="1.5" />
      <path d="M9.5 12L13.5 13" stroke="#1E293B" strokeWidth="1.8" strokeLinecap="round" />
      <path d="M22.5 12L18.5 13" stroke="#1E293B" strokeWidth="1.8" strokeLinecap="round" />
      <circle cx="11.5" cy="15" r="1.4" fill="#1E293B" />
      <circle cx="20.5" cy="15" r="1.4" fill="#1E293B" />
      <path d="M12 20.5H20" stroke="#1E293B" strokeWidth="1.8" strokeLinecap="round" />
    </svg>
  );
}

/** Rich flat-vector conversation illustration matching the Figma top scene artwork */
export function FigmaConversationBanner({
  relationship,
  partnerName,
  emotion,
  emotionLabel,
  emotionCue,
}: {
  relationship: RelationshipType;
  partnerName: string;
  emotion?: EmotionKey;
  emotionLabel?: string;
  emotionCue?: string;
}) {
  return (
    <div className="relative overflow-hidden rounded-2xl border border-[#DCE6F5] bg-gradient-to-b from-[#EAF2FF] via-[#F4F8FF] to-[#FFF9DF]">
      <svg
        viewBox="0 0 600 190"
        className="w-full h-40 sm:h-48 object-cover"
        fill="none"
        xmlns="http://www.w3.org/2000/svg"
        role="img"
        aria-label={`${relationship}对话场景插图`}
      >
        {/* Soft background botanical & architectural shapes */}
        <circle cx="80" cy="48" r="46" fill="#CBE1FF" opacity="0.65" />
        <circle cx="510" cy="44" r="56" fill="#F0E487" opacity="0.5" />
        <path d="M40 165C70 110 110 95 140 165H40Z" fill="#93C5FD" opacity="0.45" />
        <path d="M450 165C485 100 535 90 565 165H450Z" fill="#93C5FD" opacity="0.45" />
        <rect x="190" y="20" width="220" height="105" rx="16" fill="#FFFFFF" fillOpacity="0.65" />

        {/* Left character (Lin Fu) sitting & listening warmly */}
        <circle cx="185" cy="74" r="17" fill="#1E293B" />
        <circle cx="185" cy="77" r="13" fill="#FDE2D2" />
        <path d="M160 138C162 112 172 98 185 98C198 98 208 112 210 138H160Z" fill="#FACC15" />
        <path d="M198 114L235 124" stroke="#FACC15" strokeWidth="10" strokeLinecap="round" />

        {/* Center-left partner character */}
        <circle cx="285" cy="68" r="16" fill="#334155" />
        <circle cx="285" cy="71" r="12" fill="#FAD7C4" />
        <path d="M262 135C264 108 273 94 285 94C297 94 306 108 308 135H262Z" fill="#3081EC" />

        {/* Right character chatting with gesture */}
        <circle cx="408" cy="70" r="17" fill="#0F172A" />
        <circle cx="408" cy="73" r="12.5" fill="#FDE2D2" />
        <path d="M383 138C385 110 395 96 408 96C421 96 431 110 433 138H383Z" fill="#1D4ED8" />
        <path d="M390 112L356 122" stroke="#1D4ED8" strokeWidth="10" strokeLinecap="round" />

        {/* Table & coffee cups */}
        <rect x="210" y="128" width="180" height="10" rx="5" fill="#042E5A" />
        <rect x="242" y="138" width="8" height="44" fill="#042E5A" />
        <rect x="350" y="138" width="8" height="44" fill="#042E5A" />
        <rect x="255" y="114" width="14" height="14" rx="3" fill="#FFFFFF" stroke="#3081EC" strokeWidth="2" />
        <rect x="328" y="114" width="14" height="14" rx="3" fill="#FFF8D3" stroke="#857E44" strokeWidth="2" />

        {/* Floating puzzle & speech sparkles */}
        <rect x="326" y="34" width="22" height="18" rx="6" fill="#F0E487" />
        <circle cx="232" cy="40" r="8" fill="#3081EC" opacity="0.25" />
      </svg>

      {/* Overlay context strip */}
      <div className="px-4 py-2.5 bg-white/85 backdrop-blur-sm border-t border-[#DCE6F5] flex flex-wrap items-center justify-between gap-2">
        <div className="text-xs font-medium text-[#042E5A]">
          {relationship}场景 · 对话人：{partnerName}
        </div>
        {emotion && (
          <EmotionVisualizer
            emotion={emotion}
            label={emotionLabel}
            cue={emotionCue}
          />
        )}
      </div>
    </div>
  );
}

const EMOTION_META: Record<
  EmotionKey,
  { bg: string; border: string; text: string; faceColor: string; defaultLabel: string }
> = {
  proud: {
    bg: 'bg-[#FFF8D3]',
    border: 'border-[#E6D673]',
    text: 'text-[#6B5B00]',
    faceColor: '#857E44',
    defaultLabel: '欣喜炫耀',
  },
  happy: {
    bg: 'bg-[#ECFCCB]',
    border: 'border-[#BEF264]',
    text: 'text-[#3F6212]',
    faceColor: '#4D7C0F',
    defaultLabel: '开心愉悦',
  },
  expectant: {
    bg: 'bg-[#E6F1FE]',
    border: 'border-[#B6D4FC]',
    text: 'text-[#042E5A]',
    faceColor: '#3081EC',
    defaultLabel: '期待认可',
  },
  warm: {
    bg: 'bg-[#FEF3C7]',
    border: 'border-[#FDE68A]',
    text: 'text-[#78350F]',
    faceColor: '#B45309',
    defaultLabel: '温和亲切',
  },
  neutral: {
    bg: 'bg-[#F1F5F9]',
    border: 'border-[#CBD5E1]',
    text: 'text-[#334155]',
    faceColor: '#475569',
    defaultLabel: '平静客观',
  },
  confused: {
    bg: 'bg-[#FFEDD5]',
    border: 'border-[#FED7AA]',
    text: 'text-[#9A3412]',
    faceColor: '#C2410C',
    defaultLabel: '略感疑惑',
  },
  impatient: {
    bg: 'bg-[#FEE2E2]',
    border: 'border-[#FECACA]',
    text: 'text-[#991B1B]',
    faceColor: '#B91C1C',
    defaultLabel: '有些急切',
  },
};

export function EmotionVisualizer({
  emotion = 'neutral',
  label,
  cue,
}: {
  emotion?: EmotionKey;
  label?: string;
  cue?: string;
}) {
  const meta = EMOTION_META[emotion] || EMOTION_META.neutral;

  return (
    <div
      className={`inline-flex items-center gap-2 rounded-xl border ${meta.border} ${meta.bg} px-2.5 py-1`}
      title={cue || label || meta.defaultLabel}
    >
      <EmotionFace emotion={emotion} color={meta.faceColor} />
      <div className="leading-tight">
        <div className={`text-xs font-semibold ${meta.text}`}>
          {label || meta.defaultLabel}
        </div>
        {cue && <div className={`text-[11px] opacity-90 ${meta.text}`}>{cue}</div>}
      </div>
    </div>
  );
}

function EmotionFace({ emotion, color }: { emotion: EmotionKey; color: string }) {
  return (
    <svg viewBox="0 0 28 28" className="w-5 h-5 shrink-0" fill="none" aria-hidden="true">
      <circle cx="14" cy="14" r="11" fill="#FFFFFF" stroke={color} strokeWidth="2" />
      {emotion === 'proud' && (
        <>
          <path d="M9 11.5L11 10.5L9 9.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M19 11.5L17 10.5L19 9.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />
          <path d="M9.5 16.5C11 18.8 17 18.8 18.5 16.5" stroke={color} strokeWidth="2" strokeLinecap="round" />
          <path d="M23.5 3.5V7.5M21.5 5.5H25.5" stroke="#857E44" strokeWidth="1.6" strokeLinecap="round" />
        </>
      )}
      {emotion === 'happy' && (
        <>
          <circle cx="10" cy="11.5" r="1.3" fill={color} />
          <circle cx="18" cy="11.5" r="1.3" fill={color} />
          <path d="M9.5 16C11 18.5 17 18.5 18.5 16" stroke={color} strokeWidth="2" strokeLinecap="round" />
        </>
      )}
      {emotion === 'expectant' && (
        <>
          <circle cx="10" cy="11" r="1.6" fill={color} />
          <circle cx="18" cy="11" r="1.6" fill={color} />
          <path d="M10.5 17C12 18 16 18 17.5 17" stroke={color} strokeWidth="2" strokeLinecap="round" />
        </>
      )}
      {emotion === 'warm' && (
        <>
          <path d="M8.5 11.5C9.5 10.2 11 10.2 12 11.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
          <path d="M16 11.5C17 10.2 18.5 10.2 19.5 11.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
          <path d="M10 16.5C11.5 18.2 16.5 18.2 18 16.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
      {emotion === 'neutral' && (
        <>
          <circle cx="10" cy="11.5" r="1.3" fill={color} />
          <circle cx="18" cy="11.5" r="1.3" fill={color} />
          <path d="M10.5 17H17.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
      {emotion === 'confused' && (
        <>
          <circle cx="10" cy="12" r="1.3" fill={color} />
          <circle cx="18" cy="11" r="1.3" fill={color} />
          <path d="M10.5 17.5C12 16.3 15.5 17.8 17.5 16.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
      {emotion === 'impatient' && (
        <>
          <path d="M8.5 10L12 11.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
          <path d="M19.5 10L16 11.5" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
          <circle cx="10.2" cy="12.8" r="1.2" fill={color} />
          <circle cx="17.8" cy="12.8" r="1.2" fill={color} />
          <path d="M10.5 18C12 16.5 16 16.5 17.5 18" stroke={color} strokeWidth="1.8" strokeLinecap="round" />
        </>
      )}
    </svg>
  );
}
