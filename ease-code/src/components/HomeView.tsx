import React, { useState } from 'react';
import { ArrowRight, Plus } from 'lucide-react';
import { SCENARIO_PRESETS } from '../data/presets';
import {
  PartnerGender,
  RelationshipType,
  ScenarioConfig,
  SessionRecord,
  getScenarioKey,
} from '../types';
import {
  LinFuAvatar,
  ModeAssistIcon,
  ModePracticeIcon,
  RelationshipGridIcon,
  TraitFaceIcon,
} from './BrandVisuals';

interface HomeViewProps {
  scenario: ScenarioConfig;
  selectedMode: 'assist' | 'simulate';
  hasSelectedRelationship: boolean;
  latestSessions: SessionRecord[];
  onSelectMode: (mode: 'assist' | 'simulate') => void;
  onSelectRelationship: (rel: RelationshipType) => void;
  onScenarioChange: (next: ScenarioConfig) => void;
  onLaunch: () => void;
  onOpenRecords: (sessionId?: string) => void;
}

const RELATIONSHIPS: RelationshipType[] = ['朋友', '同学', '同事', '亲友', '领导', '更多'];
const TRAIT_OPTIONS: Array<'温柔' | '热情' | '严肃'> = ['温柔', '热情', '严肃'];

export function HomeView({
  scenario,
  selectedMode,
  hasSelectedRelationship,
  latestSessions,
  onSelectMode,
  onSelectRelationship,
  onScenarioChange,
  onLaunch,
  onOpenRecords,
}: HomeViewProps) {
  const [showCustomTraitInput, setShowCustomTraitInput] = useState(false);

  const toggleGender = (gender: PartnerGender) => {
    onScenarioChange({
      ...scenario,
      partnerGender: gender,
      partnerName:
        scenario.partnerName || (gender === 'female' ? '张美玲' : '盛今楠'),
    });
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
      {/* Left/Primary Figma Home Canvas (Soft Blue -> Cream Yellow Vertical Gradient) */}
      <section className="lg:col-span-7 rounded-3xl border border-[#DCE6F5] bg-gradient-to-b from-[#CBE1FF]/75 via-[#F3F7FE] to-[#FFF6C7]/90 p-5 sm:p-7 space-y-6 shadow-xs">
        {/* Top Greeting + Lin Fu Avatar */}
        <div className="flex items-start justify-between gap-4">
          <div>
            <h1 className="text-2xl sm:text-3xl font-bold text-[#042E5A] tracking-tight">
              你好，林芙！
            </h1>
            <p className="text-sm sm:text-base text-[#334155] mt-1">
              想如何开启今天的辅助和练习？
            </p>
          </div>
          <div className="shrink-0">
            <LinFuAvatar className="w-12 h-12 sm:w-14 sm:h-14 drop-shadow-xs" />
          </div>
        </div>

        {/* Two Large Mode Cards: 实战辅助 & 自定义训练 */}
        <div className="grid grid-cols-2 gap-3.5 sm:gap-4">
          <button
            type="button"
            onClick={() => onSelectMode('assist')}
            className={`group rounded-2xl p-4 sm:p-5 flex flex-col items-center justify-center gap-3 transition-all cursor-pointer border ${
              selectedMode === 'assist'
                ? 'bg-gradient-to-br from-[#4C95F6] to-[#1D63D0] border-[#1D63D0] text-white shadow-md shadow-[#3081EC]/20'
                : 'bg-white/80 hover:bg-white border-white text-[#042E5A]'
            }`}
          >
            <ModeAssistIcon active={selectedMode === 'assist'} />
            <span className="text-sm sm:text-base font-semibold whitespace-nowrap">
              实战辅助
            </span>
          </button>

          <button
            type="button"
            onClick={() => onSelectMode('simulate')}
            className={`group rounded-2xl p-4 sm:p-5 flex flex-col items-center justify-center gap-3 transition-all cursor-pointer border ${
              selectedMode === 'simulate'
                ? 'bg-gradient-to-br from-[#4C95F6] to-[#1D63D0] border-[#1D63D0] text-white shadow-md shadow-[#3081EC]/20'
                : 'bg-white/80 hover:bg-white border-white text-[#042E5A]'
            }`}
          >
            <ModePracticeIcon active={selectedMode === 'simulate'} />
            <span className="text-sm sm:text-base font-semibold whitespace-nowrap">
              自定义训练
            </span>
          </button>
        </div>

        {/* 3x2 Relationship Selector Grid */}
        <div className="space-y-2.5">
          <div className="flex items-center justify-between text-xs text-[#475569]">
            <span className="font-medium text-[#042E5A]">选择对话双方身份关系</span>
            <span>点击关系卡片展开四要素定制</span>
          </div>

          <div className="grid grid-cols-3 gap-3">
            {RELATIONSHIPS.map((rel) => {
              const active = hasSelectedRelationship && scenario.relationship === rel;
              return (
                <button
                  key={rel}
                  type="button"
                  onClick={() => onSelectRelationship(rel)}
                  className={`min-h-[82px] rounded-2xl border p-3 flex flex-col items-center justify-center gap-1.5 transition-all cursor-pointer ${
                    active
                      ? 'bg-[#3081EC] border-[#1D63D0] text-white shadow-sm'
                      : 'bg-white/80 hover:bg-white border-white text-[#334155]'
                  }`}
                >
                  <RelationshipGridIcon relationship={rel} active={active} />
                  <span className="text-xs sm:text-sm font-medium whitespace-nowrap">
                    {rel}
                  </span>
                </button>
              );
            })}
          </div>
        </div>

        {/* Progressive Reveal After Selecting Relationship Type (Matches Figma Flow) */}
        {hasSelectedRelationship && (
          <div className="rounded-2xl bg-white/90 border border-[#DCE6F5] p-4 sm:p-5 space-y-4">
            {scenario.relationship === '更多' && (
              <input
                type="text"
                value={scenario.customRelationship || ''}
                onChange={(e) =>
                  onScenarioChange({ ...scenario, customRelationship: e.target.value })
                }
                placeholder="输入自定义关系（例如：物业管家、社区医生）"
                className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2.5 text-sm text-[#0F172A] focus:outline-none focus:border-[#3081EC]"
              />
            )}

            {/* Gender / Avatar Selector Row (♂ / ♀) */}
            <div className="grid grid-cols-2 gap-3">
              <button
                type="button"
                onClick={() => toggleGender('male')}
                className={`min-h-[46px] rounded-xl border flex items-center justify-center gap-2 text-sm font-medium transition-colors cursor-pointer ${
                  scenario.partnerGender === 'male'
                    ? 'bg-[#3081EC] border-[#1D63D0] text-white'
                    : 'bg-[#F8FAFC] border-[#E2E8F0] text-[#334155] hover:bg-[#EDF4FD]'
                }`}
              >
                <span className="text-base" aria-hidden="true">♂</span>
                <span>男性对话人</span>
              </button>
              <button
                type="button"
                onClick={() => toggleGender('female')}
                className={`min-h-[46px] rounded-xl border flex items-center justify-center gap-2 text-sm font-medium transition-colors cursor-pointer ${
                  scenario.partnerGender !== 'male'
                    ? 'bg-[#3081EC] border-[#1D63D0] text-white'
                    : 'bg-[#F8FAFC] border-[#E2E8F0] text-[#334155] hover:bg-[#EDF4FD]'
                }`}
              >
                <span className="text-base" aria-hidden="true">♀</span>
                <span>女性对话人</span>
              </button>
            </div>

            {/* Partner Traits Row (温柔 / 热情 / 严肃 / +) */}
            <div className="grid grid-cols-4 gap-2.5">
              {TRAIT_OPTIONS.map((trait) => {
                const active = scenario.partnerTraits === trait;
                return (
                  <button
                    key={trait}
                    type="button"
                    onClick={() => {
                      setShowCustomTraitInput(false);
                      onScenarioChange({ ...scenario, partnerTraits: trait });
                    }}
                    className={`rounded-xl border py-2.5 px-2 flex flex-col items-center justify-center gap-1 transition-colors cursor-pointer ${
                      active
                        ? 'bg-[#FFF8D3] border-[#E6D673] text-[#6B5B00]'
                        : 'bg-[#F8FAFC] border-[#E2E8F0] text-[#475569] hover:bg-[#FFFDF2]'
                    }`}
                  >
                    <TraitFaceIcon trait={trait} />
                    <span className="text-xs font-medium">{trait}</span>
                  </button>
                );
              })}

              <button
                type="button"
                onClick={() => setShowCustomTraitInput((v) => !v)}
                className={`rounded-xl border py-2.5 px-2 flex flex-col items-center justify-center gap-1 transition-colors cursor-pointer ${
                  showCustomTraitInput
                    ? 'bg-[#EDF4FD] border-[#3081EC] text-[#042E5A]'
                    : 'bg-[#F8FAFC] border-[#E2E8F0] text-[#64748B] hover:bg-[#F1F5F9]'
                }`}
                title="自定义对方特点"
              >
                <Plus className="w-6 h-6" />
                <span className="text-xs font-medium">自定义</span>
              </button>
            </div>

            {showCustomTraitInput && (
              <input
                type="text"
                value={scenario.partnerTraits}
                onChange={(e) =>
                  onScenarioChange({ ...scenario, partnerTraits: e.target.value })
                }
                placeholder="输入对方性格特点，例如：爱面子、说话直接但心善"
                className="w-full rounded-xl border border-[#CBD5E1] bg-white px-3.5 py-2 text-sm text-[#0F172A] focus:outline-none focus:border-[#3081EC]"
              />
            )}

            {/* Partner Name + Topic + Purpose Inputs */}
            <div className="space-y-2.5">
              <div className="flex items-center rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 focus-within:border-[#3081EC] focus-within:bg-white">
                <span className="text-xs font-medium text-[#64748B] shrink-0 w-20">
                  对话人：
                </span>
                <input
                  type="text"
                  value={scenario.partnerName}
                  onChange={(e) =>
                    onScenarioChange({ ...scenario, partnerName: e.target.value })
                  }
                  placeholder="张美玲"
                  className="w-full bg-transparent text-sm text-[#0F172A] focus:outline-none"
                />
              </div>

              <div className="flex items-center rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 focus-within:border-[#3081EC] focus-within:bg-white">
                <span className="text-xs font-medium text-[#64748B] shrink-0 w-20">
                  社交主题：
                </span>
                <input
                  type="text"
                  value={scenario.topic}
                  onChange={(e) =>
                    onScenarioChange({ ...scenario, topic: e.target.value })
                  }
                  placeholder="社团破冰 / 处理炫耀"
                  className="w-full bg-transparent text-sm text-[#0F172A] focus:outline-none"
                />
              </div>

              <div className="flex items-center rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] px-3.5 py-2.5 focus-within:border-[#3081EC] focus-within:bg-white">
                <span className="text-xs font-medium text-[#64748B] shrink-0 w-20">
                  社交目的：
                </span>
                <input
                  type="text"
                  value={scenario.purpose}
                  onChange={(e) =>
                    onScenarioChange({ ...scenario, purpose: e.target.value })
                  }
                  placeholder="交朋友 / 维系关系"
                  className="w-full bg-transparent text-sm text-[#0F172A] focus:outline-none"
                />
              </div>
            </div>

            {/* Primary Launch CTA */}
            <button
              type="button"
              onClick={onLaunch}
              disabled={!scenario.topic.trim()}
              className="w-full min-h-[48px] rounded-xl bg-[#042E5A] text-white text-sm font-semibold flex items-center justify-center gap-2 hover:bg-[#0A3F75] disabled:opacity-50 transition-colors cursor-pointer"
            >
              <span>
                {selectedMode === 'assist'
                  ? `进入「${getScenarioKey(scenario)}」实战辅助`
                  : `进入「${getScenarioKey(scenario)}」模拟练习`}
              </span>
              <ArrowRight className="w-4 h-4" />
            </button>
          </div>
        )}
      </section>

      {/* Right Column (Desktop Presence): Quick Scenario Presets + Recent Records */}
      <aside className="lg:col-span-5 space-y-5">
        <div className="rounded-2xl border border-[#DCE6F5] bg-white p-5 space-y-3.5">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-[#042E5A]">快速载入高频场景</h2>
            <span className="text-xs text-[#64748B]">一键填充四要素</span>
          </div>
          <div className="space-y-2.5">
            {SCENARIO_PRESETS.slice(0, 4).map((preset) => (
              <button
                key={preset.id}
                type="button"
                onClick={() => {
                  onScenarioChange({
                    ...preset.scenario,
                    mode: selectedMode === 'assist' ? 'live_prep' : 'practice',
                  });
                  onSelectRelationship(preset.scenario.relationship);
                }}
                className="w-full text-left rounded-xl border border-[#E2E8F0] bg-[#F8FAFC] hover:border-[#3081EC] hover:bg-[#EDF4FD] p-3.5 transition-colors cursor-pointer"
              >
                <div className="flex items-center justify-between gap-2">
                  <span className="text-xs font-semibold text-[#042E5A]">
                    {preset.tag}
                  </span>
                  <span className="text-[11px] text-[#64748B]">
                    {preset.scenario.partnerName} · {preset.scenario.partnerTraits}
                  </span>
                </div>
                <p className="text-xs text-[#475569] mt-1 line-clamp-1">
                  {preset.shortDesc}
                </p>
              </button>
            ))}
          </div>
        </div>

        <div className="rounded-2xl border border-[#DCE6F5] bg-white p-5 space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-[#042E5A]">近期复盘记录</h2>
            <button
              type="button"
              onClick={() => onOpenRecords()}
              className="text-xs font-medium text-[#3081EC] hover:text-[#042E5A] cursor-pointer"
            >
              全部记录 →
            </button>
          </div>
          <div className="space-y-2">
            {latestSessions.slice(0, 3).map((item) => (
              <button
                key={item.id}
                type="button"
                onClick={() => onOpenRecords(item.id)}
                className="w-full flex items-center justify-between gap-3 rounded-xl border border-[#E2E8F0] bg-[#FFFDF2] hover:border-[#E6D673] px-3.5 py-2.5 transition-colors cursor-pointer"
              >
                <div className="min-w-0 text-left">
                  <div className="text-xs font-semibold text-[#042E5A] truncate">
                    {item.scenario.partnerName} · {item.shortTopic}
                  </div>
                  <div className="text-[11px] text-[#64748B] mt-0.5">{item.dateLabel}</div>
                </div>
                <div className="text-base font-bold font-mono tabular-nums text-[#857E44] shrink-0">
                  {item.report.overallScore.toFixed(1)}
                </div>
              </button>
            ))}
          </div>
        </div>
      </aside>
    </div>
  );
}
