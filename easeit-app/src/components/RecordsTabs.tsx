/**
 * Figma「记录页面」专属底部 Tab（node 4046:12394 / Frame 390）。
 *
 * 与全局 BottomTabs 的区别：
 *   · 图标是 Figma 导出的位图（public/records/icon-tab-*.png），不是内联 SVG
 *   · 选中项底部有一块渐变底板（主页 #D7E8FA → 透明，记录 #FFF8D3 → 透明）
 *   · 选中项顶部有 6.43px 高亮条
 *   · 中间是四色 metaball 按钮（icon-fab.png）
 *   · 标签 9px：选中 #E9D978，未选中 #666666
 *
 * 只有记录页用这套 —— 首页/设置/训练页仍用全局 BottomTabs，
 * 免得影响其它页面已经对齐的还原度。
 */
import { TAB } from './records_spec'

export interface FigmaTabsProps {
  active: 'home' | 'records'
  onHome: () => void
  onRecords: () => void
  /** 中间按钮（自定义训练） */
  onFab?: () => void
}

export function RecordsTabs({ active, onHome, onRecords, onFab }: FigmaTabsProps) {
  return (
    <nav
      className="absolute inset-x-0 bottom-0 z-30"
      style={{ height: TAB.h }}
      aria-label="主导航"
    >
      {/* 底板：白色 + 上方投影 */}
      <div
        className="absolute inset-0 bg-white"
        style={{
          borderTop: '1px solid #FFF8D3',
          boxShadow: '0 -4px 15.5px rgba(255,245,170,0.5)',
        }}
        aria-hidden="true"
      />

      {/* 主页选中底板 */}
      {active === 'home' ? (
        <div
          className="absolute"
          style={{
            left: TAB.homePlate.x,
            top: TAB.homePlate.y - TAB.y,
            width: TAB.homePlate.w,
            height: TAB.homePlate.h,
            background: TAB.homePlate.grad,
          }}
          aria-hidden="true"
        />
      ) : null}

      {/* 记录选中底板 */}
      {active === 'records' ? (
        <div
          className="absolute"
          style={{
            left: TAB.recPlate.x,
            top: TAB.recPlate.y - TAB.y,
            width: TAB.recPlate.w,
            height: TAB.recPlate.h,
            background: TAB.recPlate.grad,
          }}
          aria-hidden="true"
        />
      ) : null}

      {/* 顶部高亮条 */}
      {active === 'home' ? (
        <div
          className="absolute"
          style={{
            left: TAB.homePlate.x + 0.1,
            top: 0.9,
            width: TAB.homePlate.w,
            height: TAB.barH,
            background:
              'linear-gradient(180deg, rgba(215,232,250,0.63) 0%, rgba(215,232,250,0) 100%)',
            border: '1px solid #99C2F9',
            borderTop: 'none',
          }}
          aria-hidden="true"
        />
      ) : null}
      {active === 'records' ? (
        <div
          className="absolute"
          style={{
            left: TAB.recPlate.x,
            top: 0.9,
            width: TAB.recPlate.w,
            height: TAB.barH,
            background: '#FFFFFF',
            border: '1px solid #E9D978',
            borderTop: 'none',
          }}
          aria-hidden="true"
        />
      ) : null}

      {/* 主页 */}
      <button
        type="button"
        onClick={onHome}
        aria-current={active === 'home' ? 'page' : undefined}
        className="absolute flex flex-col items-center"
        style={{ left: TAB.homeX - 4, top: TAB.iconY - TAB.y, width: 38 }}
      >
        <img
          src={
            active === 'home'
              ? '/records/icon-tab-home-active.png'
              : '/records/icon-tab-home.png'
          }
          alt=""
          width={TAB.iconSize}
          height={TAB.iconSize}
          aria-hidden="true"
        />
        <span
          className="mt-[1px] text-[9px] leading-[13px]"
          style={{
            color: active === 'home' ? TAB.activeLabel : TAB.inactiveLabel,
            fontWeight: active === 'home' ? 500 : 400,
          }}
        >
          主页
        </span>
      </button>

      {/* 中间 metaball 按钮 */}
      {onFab ? (
        <button
          type="button"
          onClick={onFab}
          aria-label="自定义训练"
          className="absolute"
          style={{
            left: TAB.fab.x - TAB.fab.w / 2,
            top: TAB.fab.y - TAB.y,
            width: TAB.fab.w,
            height: TAB.fab.h,
          }}
        >
          <img
            src="/records/icon-fab.png"
            alt=""
            width={TAB.fab.w}
            height={TAB.fab.h}
            aria-hidden="true"
            className="size-full"
          />
        </button>
      ) : null}

      {/* 记录 */}
      <button
        type="button"
        onClick={onRecords}
        aria-current={active === 'records' ? 'page' : undefined}
        className="absolute flex flex-col items-center"
        style={{ left: TAB.recordsX - 4, top: TAB.iconY - TAB.y, width: 38 }}
      >
        <img
          src={
            active === 'records'
              ? '/records/icon-tab-records.png'
              : '/records/icon-tab-records-inactive.png'
          }
          alt=""
          width={TAB.iconSize}
          height={TAB.iconSize}
          aria-hidden="true"
        />
        <span
          className="mt-[1px] text-[9px] leading-[13px]"
          style={{
            color: active === 'records' ? TAB.activeLabel : TAB.inactiveLabel,
            fontWeight: active === 'records' ? 500 : 400,
          }}
        >
          记录
        </span>
      </button>
    </nav>
  )
}
