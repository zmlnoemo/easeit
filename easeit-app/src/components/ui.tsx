/**
 * 共享 UI 原子组件。
 * 设计令牌见 tailwind.config.js；文案原则见 PRD §5.5（疑问句引导 / 零评判 / 明示代价）。
 */
import type { ReactNode } from 'react'

/* ------------------------------------------------------------------ 状态栏 */
export function StatusBar({ dark = false, h = 44 }: { dark?: boolean; h?: number }) {
  return (
    <div
      className={`status-bar ${dark ? 'text-white' : 'text-ink'}`}
      style={{ height: h }}
      aria-hidden="true"
    >
      <span>9:41</span>
      <span className="flex items-center gap-1.5">
        <svg width="17" height="11" viewBox="0 0 17 11" fill="none" aria-hidden="true">
          <rect x="0" y="7" width="3" height="4" rx="1" fill="currentColor" />
          <rect x="4.5" y="5" width="3" height="6" rx="1" fill="currentColor" />
          <rect x="9" y="2.5" width="3" height="8.5" rx="1" fill="currentColor" />
          <rect x="13.5" y="0" width="3" height="11" rx="1" fill="currentColor" opacity="0.35" />
        </svg>
        <svg width="16" height="11" viewBox="0 0 16 11" fill="none" aria-hidden="true">
          <path
            d="M1 3.6a10 10 0 0 1 14 0M3.6 6.3a6.4 6.4 0 0 1 8.8 0"
            stroke="currentColor"
            strokeWidth="1.6"
            strokeLinecap="round"
          />
          <circle cx="8" cy="9.2" r="1.2" fill="currentColor" />
        </svg>
        <svg width="25" height="12" viewBox="0 0 25 12" fill="none" aria-hidden="true">
          <rect
            x="0.6"
            y="0.6"
            width="20.4"
            height="10.8"
            rx="2.6"
            stroke="currentColor"
            strokeOpacity="0.4"
            strokeWidth="1.1"
          />
          <rect x="2.2" y="2.2" width="15.6" height="7.6" rx="1.4" fill="currentColor" />
          <path
            d="M22.4 4.2v3.6a2 2 0 0 0 0-3.6Z"
            fill="currentColor"
            fillOpacity="0.4"
          />
        </svg>
      </span>
    </div>
  )
}

/* ------------------------------------------------------------------ 导航栏 */
export function NavBar({
  title,
  onBack,
  right,
  subtitle,
}: {
  title?: string
  onBack?: () => void
  right?: ReactNode
  subtitle?: string
}) {
  return (
    <header className="nav-bar shrink-0">
      {onBack ? (
        <button
          type="button"
          onClick={onBack}
          aria-label="返回"
          className="-ml-2 flex h-11 w-11 items-center justify-center rounded-full active:bg-surface-subtle"
        >
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
            <path
              d="M15 5l-7 7 7 7"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </button>
      ) : null}

      {title ? (
        <div className="min-w-0 flex-1">
          <h1 className="truncate text-[19px] font-semibold leading-7 text-primary-dark">
            {title}
          </h1>
          {subtitle ? (
            <p className="truncate text-[12px] leading-4 text-ink-faint">{subtitle}</p>
          ) : null}
        </div>
      ) : (
        <div className="flex-1" />
      )}

      {right}
    </header>
  )
}

/* ------------------------------------------------------------------ 头像入口 */
export function AvatarMenu() {
  return (
    <button
      type="button"
      aria-label="用户菜单"
      className="flex h-11 w-11 items-center justify-center rounded-full active:bg-surface-subtle"
    >
      {/* 渐变从 #99C2F9 → #1F63B8：白字在最深处仍有 5.94:1 */}
      <span className="relative flex h-9 w-9 items-center justify-center rounded-full bg-gradient-to-br from-primary-light to-primary-ink text-[15px] font-semibold text-white">
        林
        <svg
          width="10"
          height="10"
          viewBox="0 0 10 10"
          fill="none"
          className="absolute -bottom-0.5 -right-0.5 rounded-full bg-white"
          aria-hidden="true"
        >
          <path d="M2 4l3 3 3-3" stroke="#345684" strokeWidth="1.4" strokeLinecap="round" strokeLinejoin="round" />
        </svg>
      </span>
    </button>
  )
}

/* ------------------------------------------------------------------ 开关 */
export function Switch({
  on,
  onChange,
  label,
  variant = 'default',
}: {
  on: boolean
  onChange: (v: boolean) => void
  label: string
  /** pill = 大号药丸开关（深蓝），mini = 小号圆角开关 */
  variant?: 'default' | 'pill' | 'mini'
}) {
  if (variant === 'pill') {
    return (
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-label={label}
        onClick={() => onChange(!on)}
        className="relative h-[30px] w-[58px] shrink-0 rounded-pill transition-colors duration-200"
        style={{ background: on ? '#042E5A' : '#D8DCE4' }}
      >
        <span
          className="absolute top-[3px] h-6 w-6 rounded-full bg-white shadow transition-transform duration-200"
          style={{ left: on ? 29 : 3 }}
        />
      </button>
    )
  }
  if (variant === 'mini') {
    return (
      // 视觉 24×42，用透明 padding 把可点区域撑到 44×44（WCAG 2.5.5）
      <button
        type="button"
        role="switch"
        aria-checked={on}
        aria-label={label}
        onClick={() => onChange(!on)}
        className="relative h-11 w-11 shrink-0 rounded-pill transition-colors duration-200"
        style={{ background: 'transparent' }}
      >
        <span
          className="absolute left-1 top-1/2 h-[24px] w-[42px] -translate-y-1/2 rounded-pill transition-colors duration-200"
          style={{ background: on ? '#042E5A' : '#D8DCE4' }}
        >
          <span
            className="absolute top-[2px] h-5 w-5 rounded-full bg-white shadow transition-transform duration-200"
            style={{ left: on ? 18 : 2 }}
          />
        </span>
      </button>
    )
  }
  return (
    <button
      type="button"
      role="switch"
      aria-checked={on}
      aria-label={label}
      onClick={() => onChange(!on)}
      className="switch"
      data-on={on}
    >
      <span className="switch-knob" />
    </button>
  )
}

/* ------------------------------------------------------------------ 关系 chip */
export function RelationChip({
  label,
  active,
  onClick,
}: {
  label: string
  active: boolean
  onClick: () => void
}) {
  return (
    <button type="button" className="chip shrink-0" data-active={active} onClick={onClick}>
      {label}
    </button>
  )
}

/* ------------------------------------------------------------------ 提示条 */
export function Notice({ children }: { children: ReactNode }) {
  return (
    <div className="notice" role="note">
      <span aria-hidden="true" className="mt-px shrink-0">
        ⚠️
      </span>
      <span>{children}</span>
    </div>
  )
}

/* ------------------------------------------------------------------ 入口卡 */
export function EntryCard({
  label,
  sub,
  icon,
  tone,
  onClick,
}: {
  label: string
  sub?: string
  icon: ReactNode
  tone: 'accent' | 'primary'
  onClick: () => void
}) {
  return (
    <button
      type="button"
      onClick={onClick}
      className={`group relative flex flex-1 flex-col items-center justify-center gap-2 rounded-[18px] py-5 transition-transform active:scale-[0.97] ${
        tone === 'accent' ? 'bg-accent' : 'bg-primary-ink'
      }`}
    >
      <span
        className={`flex h-11 w-11 items-center justify-center rounded-full ${
          tone === 'accent' ? 'bg-white/70 text-primary-ink' : 'bg-white/20 text-white'
        }`}
        aria-hidden="true"
      >
        {icon}
      </span>
      <span
        className={`text-[17px] font-semibold ${
          tone === 'accent' ? 'text-primary-dark' : 'text-white'
        }`}
      >
        {label}
      </span>
      {sub ? (
        <span
          className={`text-[12px] leading-4 ${
            tone === 'accent' ? 'text-ink-soft' : 'text-white/80'
          }`}
        >
          {sub}
        </span>
      ) : null}
    </button>
  )
}

/* ------------------------------------------------------------------ 底部 Tab */
export type TabKey = 'home' | 'train' | 'records'

export function BottomTabs({
  active,
  onChange,
}: {
  active: TabKey
  onChange: (t: TabKey) => void
}) {
  const items: { key: TabKey; label: string; icon: ReactNode }[] = [
    {
      key: 'home',
      label: '首页',
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M3.5 10.4 12 3.6l8.5 6.8V20a1 1 0 0 1-1 1h-5v-6h-5v6h-5a1 1 0 0 1-1-1v-9.6Z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
          />
        </svg>
      ),
    },
    {
      key: 'train',
      label: '训练',
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <path
            d="M4 5.5A1.5 1.5 0 0 1 5.5 4H10a3 3 0 0 1 3 3v13a2.5 2.5 0 0 0-2.5-2.5H4V5.5Z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
          />
          <path
            d="M20 5.5A1.5 1.5 0 0 0 18.5 4H14a3 3 0 0 0-3 3v13a2.5 2.5 0 0 1 2.5-2.5H20V5.5Z"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
          />
        </svg>
      ),
    },
    {
      key: 'records',
      label: '记录',
      icon: (
        <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
          <rect x="4" y="3.5" width="16" height="17" rx="2.5" stroke="currentColor" strokeWidth="1.8" />
          <path d="M8 9h8M8 13h8M8 17h5" stroke="currentColor" strokeWidth="1.8" strokeLinecap="round" />
        </svg>
      ),
    },
  ]

  return (
    <nav
      className="shrink-0 border-t border-[#EDEFF3] bg-white px-2 pb-[env(safe-area-inset-bottom)] pt-1.5"
      aria-label="主导航"
    >
      <ul className="flex">
        {items.map((it) => {
          const on = active === it.key
          return (
            <li key={it.key} className="flex-1">
              <button
                type="button"
                onClick={() => onChange(it.key)}
                aria-current={on ? 'page' : undefined}
                className={`flex w-full flex-col items-center gap-0.5 rounded-xl py-1.5 text-[11px] ${
                  on ? 'text-primary-ink' : 'text-ink-faint'
                }`}
              >
                <span className={on ? 'text-primary-ink' : ''}>{it.icon}</span>
                <span className={on ? 'font-medium' : ''}>{it.label}</span>
              </button>
            </li>
          )
        })}
      </ul>
    </nav>
  )
}

/* ------------------------------------------------------------------ 评分环 */
export function ScoreRing({ value, size = 76 }: { value: number; size?: number }) {
  const r = size / 2 - 5
  const c = 2 * Math.PI * r
  const pct = Math.max(0, Math.min(100, value)) / 100
  return (
    <svg width={size} height={size} viewBox={`0 0 ${size} ${size}`} aria-hidden="true">
      <circle cx={size / 2} cy={size / 2} r={r} fill="none" stroke="#E7EBF2" strokeWidth="7" />
      <circle
        cx={size / 2}
        cy={size / 2}
        r={r}
        fill="none"
        stroke="#3081EC"
        strokeWidth="7"
        strokeLinecap="round"
        strokeDasharray={c}
        strokeDashoffset={c * (1 - pct)}
        transform={`rotate(-90 ${size / 2} ${size / 2})`}
      />
    </svg>
  )
}

/* ------------------------------------------------------------------ 情绪表情 */
export function MoodEmoji({ mood }: { mood: string }) {
  const map: Record<string, string> = {
    开心: '😊',
    得意: '😌',
    期待: '🙂',
    平静: '😐',
    失落: '😔',
    不满: '😕',
    疑惑: '🤔',
    惊喜: '😲',
  }
  return (
    <span
      className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-white text-[17px] shadow-sm"
      aria-label={`情绪：${mood}`}
      role="img"
    >
      {map[mood] ?? '😐'}
    </span>
  )
}

/* ------------------------------------------------------------------ Toast */
export function Toast({ text }: { text: string | null }) {
  if (!text) return null
  return (
    <div
      role="status"
      className="pointer-events-none absolute bottom-28 left-1/2 z-50 -translate-x-1/2 rounded-pill bg-primary-dark/92 px-4 py-2 text-[13px] text-white shadow-float fade-in"
    >
      {text}
    </div>
  )
}
