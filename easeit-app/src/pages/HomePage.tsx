import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { FigmaEntryCard, IntroCard, RecordRow, RelationBadge } from '../components/figma'
import { TabShell, UserMenu } from '../components/layout'
import { StatusBar, Toast } from '../components/ui'
import { DEMO_RECORDS, RELATIONS, shortDate, type Relation } from '../data/model'
import { useApp } from '../state/app'

/**
 * 首页 —— 按 Figma「主页面」(node 1213:1809) 还原。
 *
 * Figma 结构（absolute 坐标）：
 *   问候语   left 31,  top 67    "你好，Myeong！" 24px Medium #333
 *   副标题   left 33,  top 101   "你今天过得怎么样？" 16px Regular #333
 *   头像     left 296, top 58    65×65
 *   入口卡   top 158  左 31(152宽) / 右 190(172宽)
 *   复盘解析 top 339  标题 20px #3081EC，列表 top 373
 *   记录行   top 465  3 行，每行 48px + 12px 间距
 *   相关介绍 top 663  标题 20px #3081EC，卡片 top 689
 */
export default function HomePage() {
  const nav = useNavigate()
  const { scenario, setScenario, records } = useApp()
  const [relation, setRelation] = useState<Relation>(scenario.relationSelf)
  const [toast, setToast] = useState<string | null>(null)

  useEffect(() => {
    if (records.length) setRelation(records[0].relation as Relation)
  }, [records])

  const flash = (msg: string) => {
    setToast(msg)
    setTimeout(() => setToast(null), 1800)
  }

  const pick = (r: Relation) => {
    setRelation(r)
    setScenario({ ...scenario, relationSelf: r })
  }

  const goAssist = () => {
    if (!relation) {
      flash('先选一个对话对象？')
      return
    }
    setScenario({ ...scenario, relationSelf: relation })
    nav('/assist')
  }

  const goSetup = () => {
    setScenario({ ...scenario, relationSelf: relation })
    nav('/setup')
  }

  // 有后端记录用后端，否则用示例
  const list = records.length ? records : DEMO_RECORDS

  return (
    <TabShell>
      {/* 顶部蓝色渐变（1213:1810）：#D7E8FA → 透明 */}
      <div
        className="pointer-events-none absolute inset-x-0 top-0 h-[260px] bg-gradient-to-b from-[#D7E8FA] to-transparent"
        aria-hidden="true"
      />

      <div className="relative flex min-h-0 flex-1 flex-col overflow-y-auto">
        <StatusBar />

        {/* 问候语 + 头像 */}
        <div className="flex items-start justify-between px-[31px] pt-[33px]">
          <div className="min-w-0 flex-1">
            <p className="text-[24px] font-medium leading-8 text-[#333]">你好，Myeong！</p>
            <p className="mt-[2px] text-[16px] leading-[22px] text-[#333]">你今天过得怎么样？</p>
          </div>
          <UserMenu />
        </div>

        {/* 两大入口 */}
        <div className="mt-[35px] flex items-start justify-between px-[31px]">
          <FigmaEntryCard
            label="实战辅助"
            variant="assist"
            onClick={goAssist}
            icon={
              <svg width="52" height="52" viewBox="0 0 52 52" fill="none" aria-hidden="true">
                <rect x="18" y="8" width="16" height="24" rx="8" fill="currentColor" />
                <path
                  d="M26 32v6M20 38h12"
                  stroke="currentColor"
                  strokeWidth="3"
                  strokeLinecap="round"
                />
                <circle cx="26" cy="20" r="4" fill="#3081EC" />
              </svg>
            }
          />
          <FigmaEntryCard
            label="模拟训练"
            variant="train"
            onClick={goSetup}
            icon={
              <svg width="52" height="52" viewBox="0 0 52 52" fill="none" aria-hidden="true">
                <path
                  d="M26 8c-2 0-3.6 1.6-3.6 3.6V16h-2.8a3 3 0 0 0-3 3v18a3 3 0 0 0 3 3h20.8a3 3 0 0 0 3-3V19a3 3 0 0 0-3-3h-2.8v-4.4c0-2-1.6-3.6-3.6-3.6Z"
                  fill="currentColor"
                />
                <path
                  d="M26 24v6M23 27h6"
                  stroke="#3081EC"
                  strokeWidth="2.6"
                  strokeLinecap="round"
                />
              </svg>
            }
          />
        </div>

        {/* 复盘解析 */}
        <section className="mt-[30px]">
          <h2 className="px-[32px] text-[20px] font-medium text-[#3081EC]">复盘解析</h2>

          {/* 关系 chip 行 */}
          <div className="mt-[20px] flex gap-3 px-[32px]">            {RELATIONS.filter((r) => r !== '更多').map((r) => (
              <RelationBadge
                key={r}
                label={r}
                active={relation === r}
                onClick={() => pick(r)}
                icon={
                  <span className="flex size-full items-center justify-center rounded-full bg-white/70 text-[#3081EC]">
                    <svg width="22" height="22" viewBox="0 0 24 24" fill="none" aria-hidden="true">
                      <circle cx="12" cy="8" r="4" stroke="currentColor" strokeWidth="1.8" />
                      <path
                        d="M4.5 20a7.5 7.5 0 0 1 15 0"
                        stroke="currentColor"
                        strokeWidth="1.8"
                        strokeLinecap="round"
                      />
                    </svg>
                  </span>
                }
              />
            ))}
          </div>

          {/* 历史记录行 */}
          <div className="mt-[24px] flex flex-col gap-3 px-[32px]">
            {list.slice(0, 3).map((r) => (
              <RecordRow
                key={r.id}
                name={r.label}
                date={shortDate(r.date)}
                topic={r.shortTopic ?? r.topic.slice(0, 6)}
                onClick={() => nav('/records')}
              />
            ))}
          </div>
        </section>

        {/* 相关介绍 */}
        <section className="mt-[20px]">
          <h2 className="px-[32px] text-[20px] font-medium text-[#3081EC]">相关介绍</h2>
          <div className="mt-[26px] flex gap-4 overflow-x-auto px-[32px] pb-4">
            <IntroCard
              title="神经多样性指南"
              lines={[
                '对神经多样性及三类常见障碍的简单介绍',
                '要如何知道自己是不是有可能',
                '如果自我怀疑，下一步要做什么',
              ]}
            />
            <IntroCard
              title="孤独商在线测试"
              lines={[
                '筛查智力正常成人中的孤独症谱系倾向',
                '最广泛使用的高功能孤独症谱系（包括阿斯伯格综合征）人士的自诊工具',
              ]}
            />
            <IntroCard
              title="康复社区"
              lines={['找到同频的人', '分享真实的社交经验', '一起练习，慢慢变好']}
            />
          </div>
        </section>

        <div className="flex-1" />

        {/* 底部记录入口 */}
        <div className="px-[32px] pb-4 pt-6">
          <button
            type="button"
            onClick={() => nav('/records')}
            className="btn-outline w-full"
          >
            <svg width="18" height="18" viewBox="0 0 24 24" fill="none" aria-hidden="true">
              <path
                d="M4 12a8 8 0 1 0 2.3-5.6M4 5v4h4"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
              <path
                d="M12 8v4.4l3 1.8"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              />
            </svg>
            查看全部社交记录
          </button>
        </div>
      </div>

      <Toast text={toast} />
    </TabShell>
  )
}
