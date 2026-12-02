/**
 * 页面外壳：统一底部 Tab（首页 / 训练 / 记录）+ 右上角头像下拉菜单。
 *
 * 交互逻辑说明.md §导航规则：
 *   - 底部 Tab：首页 / 训练 / 记录 三项
 *   - 右上角头像 ▾：历史记录 / 设置 / 退出
 *   - 训练页与实战页顶部固定返回箭头，训练进度不丢失
 */
import { useEffect, useRef, useState, type ReactNode } from 'react'
import { useLocation, useNavigate } from 'react-router-dom'
import { BottomTabs, type TabKey } from './ui'

/** 头像下拉菜单 */
export function UserMenu() {
  const nav = useNavigate()
  const [open, setOpen] = useState(false)
  const ref = useRef<HTMLDivElement>(null)

  // 点击外部关闭
  useEffect(() => {
    if (!open) return
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) setOpen(false)
    }
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') setOpen(false)
    }
    document.addEventListener('mousedown', onDown)
    document.addEventListener('keydown', onKey)
    return () => {
      document.removeEventListener('mousedown', onDown)
      document.removeEventListener('keydown', onKey)
    }
  }, [open])

  return (
    <div ref={ref} className="relative">
      <button
        type="button"
        aria-label="用户菜单"
        aria-haspopup="menu"
        aria-expanded={open}
        onClick={() => setOpen((v) => !v)}
        className="flex h-11 w-11 items-center justify-center rounded-full active:bg-surface-subtle"
      >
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
            <path
              d="M2 4l3 3 3-3"
              stroke="#345684"
              strokeWidth="1.4"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </span>
      </button>

      {open ? (
        <div
          role="menu"
          className="absolute right-0 top-12 z-50 w-44 overflow-hidden rounded-2xl border border-[#EDEFF3] bg-white py-1 shadow-float fade-in"
        >
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false)
              nav('/records')
            }}
            className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[14px] text-ink active:bg-surface-subtle"
          >
            <span aria-hidden="true">🗂</span> 历史记录
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false)
              nav('/setup')
            }}
            className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[14px] text-ink active:bg-surface-subtle"
          >
            <span aria-hidden="true">⚙️</span> 自定义训练
          </button>
          <button
            type="button"
            role="menuitem"
            onClick={() => {
              setOpen(false)
              // 退出 = 清掉本地会话并回到首页
              try {
                localStorage.removeItem('easeit.session.v1')
              } catch {
                /* ignore */
              }
              nav('/')
            }}
            className="flex w-full items-center gap-2 px-4 py-2.5 text-left text-[14px] text-danger-ink active:bg-surface-subtle"
          >
            <span aria-hidden="true">↩</span> 退出当前会话
          </button>
        </div>
      ) : null}
    </div>
  )
}

/** 当前路由 → 底部 Tab 高亮项 */
function activeTab(pathname: string): TabKey {
  if (pathname.startsWith('/records')) return 'records'
  if (
    pathname.startsWith('/train') ||
    pathname.startsWith('/setup') ||
    pathname.startsWith('/assist')
  ) {
    return 'train'
  }
  return 'home'
}

/**
 * 带底部 Tab 的页面外壳。
 * children 必须是可滚动的 flex-1 容器。
 */
export function TabShell({
  children,
  className = '',
}: {
  children: ReactNode
  className?: string
}) {
  const nav = useNavigate()
  const loc = useLocation()
  const tab = activeTab(loc.pathname)

  const go = (t: TabKey) => {
    if (t === tab) return
    if (t === 'home') nav('/')
    else if (t === 'records') nav('/records')
    else nav('/setup')
  }

  return (
    <div className={`phone-frame relative flex flex-col overflow-hidden ${className}`}>
      <div className="relative flex min-h-0 flex-1 flex-col overflow-hidden">{children}</div>
      {/* 底部 Tab 会盖住滚动区底部，给内容留出安全高度 */}
      <BottomTabs active={tab} onChange={go} />
    </div>
  )
}
