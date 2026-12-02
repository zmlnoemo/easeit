import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { NavBar, RelationChip, StatusBar, Toast } from '../components/ui'
import {
  EXAMPLE_PURPOSE,
  EXAMPLE_TOPIC,
  EXAMPLE_TRAITS,
  PRESET_SCENARIOS,
  PURPOSES,
  RELATIONS,
  scenarioLabel,
  type Purpose,
  type Relation,
  type Scenario,
} from '../data/model'
import { useApp } from '../state/app'

interface FieldProps {
  label: string
  required?: boolean
  example?: string
  value: string
  onChange: (v: string) => void
  multiline?: boolean
  shake?: boolean
  id: string
}

function Field({
  label,
  required,
  example,
  value,
  onChange,
  multiline,
  shake,
  id,
}: FieldProps) {
  return (
    <div className={shake ? 'shake' : undefined}>
      <div className="flex items-baseline justify-between">
        <label htmlFor={id} className="text-[15px] font-medium text-ink">
          {label}
          {required ? <span className="ml-1 text-[12px] text-ink-faint">必填</span> : null}
        </label>
        {example ? (
          <button
            type="button"
            onClick={() => onChange(example)}
            className="rounded-pill px-2 py-1 text-[12px] text-primary-ink active:bg-primary-pale"
          >
            💡 示例
          </button>
        ) : null}
      </div>
      <textarea
        id={id}
        value={value}
        rows={multiline ? 3 : 1}
        onChange={(e) => onChange(e.target.value)}
        className="mt-2 w-full resize-none rounded-xl border border-[#E3E7EE] bg-white px-3 py-2.5 text-[15px] leading-6 text-ink placeholder:text-ink-faint focus:border-primary-light"
        placeholder={multiline ? '描述对话人的性格、关注点与说话风格…' : undefined}
      />
    </div>
  )
}

export default function SetupPage() {
  const nav = useNavigate()
  const { scenario, startScenario } = useApp()
  const [traits, setTraits] = useState(scenario.peerTraits)
  const [topic, setTopic] = useState(scenario.topic)
  const [purpose, setPurpose] = useState<Purpose>(scenario.purpose)
  const [relation, setRelation] = useState<Relation>(scenario.relationSelf)
  const [missing, setMissing] = useState<string[]>([])
  const [toast, setToast] = useState<string | null>(null)

  const label = scenarioLabel({ relationSelf: relation, topic, purpose })

  const start = () => {
    const miss: string[] = []
    if (!relation) miss.push('relation')
    if (!traits.trim()) miss.push('traits')
    if (!topic.trim()) miss.push('topic')
    if (!purpose) miss.push('purpose')

    if (miss.length) {
      setMissing(miss)
      setToast('还差几项，想先补齐吗？')
      setTimeout(() => setToast(null), 1800)
      return
    }

    // 关键：不要 `{ ...scenario }` —— 那会把上一轮的 relationOther / id 一起带过来。
    // 自定义场景必须自己拼一份全新的：
    //   · id 用自定义前缀 + 时间戳，绝不能撞上预设 id（撞了会被当成预设，
    //     拿到「太登对了」那条策划开场白）；
    //   · relationOther 用当前选的身份关系 —— 自定义构建器的 chip 表达的是
    //     双方相互的身份（模型里 relationSelf/relationOther 是同一套角色关系），
    //     沿用旧值会让后端提示词里的关系张冠李戴。
    const custom: Scenario = {
      id: `custom-${Date.now()}`,
      relationSelf: relation,
      relationOther: relation,
      peerTraits: traits.trim(),
      topic: topic.trim(),
      purpose,
    }
    startScenario(custom)
    nav('/train')
  }

  return (
    <div className="phone-frame relative flex flex-col">
      <StatusBar />
      <NavBar title="自定义训练" onBack={() => nav('/')} />

      <div className="min-h-0 flex-1 overflow-y-auto px-6 pb-6">
        {/* 预设场景（Figma「社交训练功能页面」顶部的场景分类） */}
        <section>
          <div className="flex items-baseline justify-between">
            <h2 className="text-[15px] font-medium text-ink">选一个场景</h2>
            <span className="text-[12px] text-ink-faint">或者自己填</span>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {PRESET_SCENARIOS.map((p) => (
              <button
                key={p.id}
                type="button"
                onClick={() => {
                  setRelation(p.relationSelf)
                  setTraits(p.peerTraits)
                  setTopic(p.topic)
                  setPurpose(p.purpose)
                  setMissing([])
                  // 直接开始训练
                  startScenario({
                    id: p.id,
                    relationSelf: p.relationSelf,
                    relationOther: p.relationOther,
                    peerTraits: p.peerTraits,
                    topic: p.topic,
                    purpose: p.purpose,
                  })
                  nav('/train')
                }}
                className="rounded-pill border border-[#E3E7EE] bg-white px-3.5 py-2 text-[13px] text-ink transition-transform active:scale-95"
              >
                {p.label}
              </button>
            ))}
          </div>
        </section>

        {/* ① 身份关系 */}
        <section className="mt-7">
          <div className="flex items-baseline justify-between">
            <h2 className="text-[15px] font-medium text-ink">对话双方身份关系</h2>
            <span className="text-[12px] text-ink-faint">必填</span>
          </div>
          <div className="h-scroll mt-3">
            {RELATIONS.map((r) => (
              <RelationChip
                key={r}
                label={r}
                active={relation === r}
                onClick={() => {
                  setRelation(r)
                  setMissing((m) => m.filter((x) => x !== 'relation'))
                }}
              />
            ))}
          </div>
          {missing.includes('relation') ? (
            <p className="mt-2 text-[12px] text-danger-ink">选一个身份关系？</p>
          ) : null}
        </section>

        {/* ② 对话人特点 */}
        <section className="mt-7">
          <Field
            id="traits"
            label="对话人特点"
            required
            example={EXAMPLE_TRAITS}
            value={traits}
            onChange={(v) => {
              setTraits(v)
              setMissing((m) => m.filter((x) => x !== 'traits'))
            }}
            multiline
            shake={missing.includes('traits')}
          />
        </section>

        {/* ③ 社交主题 */}
        <section className="mt-6">
          <Field
            id="topic"
            label="社交主题"
            required
            example={EXAMPLE_TOPIC}
            value={topic}
            onChange={(v) => {
              setTopic(v)
              setMissing((m) => m.filter((x) => x !== 'topic'))
            }}
            multiline
            shake={missing.includes('topic')}
          />
        </section>

        {/* ④ 社交目的 */}
        <section className="mt-6">
          <div className="flex items-baseline justify-between">
            <h2 className="text-[15px] font-medium text-ink">社交目的</h2>
            <span className="text-[12px] text-ink-faint">必填</span>
          </div>
          <div className="mt-3 flex flex-wrap gap-2">
            {PURPOSES.map((p) => (
              <RelationChip
                key={p}
                label={p}
                active={purpose === p}
                onClick={() => {
                  setPurpose(p)
                  setMissing((m) => m.filter((x) => x !== 'purpose'))
                }}
              />
            ))}
          </div>
        </section>

        {/* 场景标识实时预览（F3.7 三段式） */}
        <section className="mt-7 rounded-xl bg-primary-pale/60 px-4 py-3">
          <p className="text-[12px] text-ink-soft">场景标识预览</p>
          <p className="mt-1 text-[17px] font-semibold text-primary-dark">{label}</p>
          <p className="mt-1 text-[12px] leading-4 text-ink-faint">
            身份-主题-目的，用于复盘时快速定位这次对话。
          </p>
        </section>
      </div>

      <div className="shrink-0 border-t border-[#EDEFF3] bg-white px-6 py-4">
        <button type="button" onClick={start} className="btn-primary w-full">
          开始训练
        </button>
      </div>

      <Toast text={toast} />
    </div>
  )
}