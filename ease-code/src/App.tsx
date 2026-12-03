import React, { useEffect, useState } from 'react';
import { BarChart3, Home, MessageSquarePlus } from 'lucide-react';
import { PuzzleLogo } from './components/BrandVisuals';
import { EvaluationReportView } from './components/EvaluationReportView';
import { HomeView } from './components/HomeView';
import { LiveAssistView } from './components/LiveAssistView';
import { ReviewAnalyticsView } from './components/ReviewAnalyticsView';
import { SimulationPracticeView } from './components/SimulationPracticeView';
import { INITIAL_SESSIONS, SCENARIO_PRESETS } from './data/presets';
import {
  ActiveScreen,
  RelationshipType,
  ScenarioConfig,
  SessionRecord,
} from './types';

const STORAGE_KEY = 'easeit_sessions_v2';

export default function App() {
  const [screen, setScreen] = useState<ActiveScreen>('home');
  const [selectedMode, setSelectedMode] = useState<'assist' | 'simulate'>('simulate');
  const [hasSelectedRelationship, setHasSelectedRelationship] = useState<boolean>(false);

  const [scenario, setScenario] = useState<ScenarioConfig>({
    ...SCENARIO_PRESETS[0].scenario,
  });

  const [sessions, setSessions] = useState<SessionRecord[]>(() => {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (raw) {
        const parsed = JSON.parse(raw) as SessionRecord[];
        if (Array.isArray(parsed) && parsed.length > 0) {
          return parsed;
        }
      }
    } catch {
      // Fallback to initial Figma sessions
    }
    return INITIAL_SESSIONS;
  });

  const [activeSessionId, setActiveSessionId] = useState<string>(
    sessions[0]?.id || INITIAL_SESSIONS[0].id
  );

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(sessions));
    } catch {
      // Ignore storage quota errors
    }
  }, [sessions]);

  const handleSelectRelationship = (rel: RelationshipType) => {
    setHasSelectedRelationship(true);
    const matchingPreset = SCENARIO_PRESETS.find((p) => p.scenario.relationship === rel);
    if (matchingPreset) {
      setScenario({
        ...matchingPreset.scenario,
        mode: selectedMode === 'assist' ? 'live_prep' : 'practice',
      });
    } else {
      setScenario((prev) => ({
        ...prev,
        relationship: rel,
        mode: selectedMode === 'assist' ? 'live_prep' : 'practice',
      }));
    }
  };

  const handleLaunchFromHome = () => {
    if (selectedMode === 'assist') {
      setScenario((prev) => ({ ...prev, mode: 'live_prep' }));
      setScreen('assist');
    } else {
      setScenario((prev) => ({ ...prev, mode: 'practice', targetImprovementNote: undefined }));
      setScreen('simulate');
    }
  };

  const handleSessionCompleted = (record: SessionRecord) => {
    setSessions((prev) => [record, ...prev]);
    setActiveSessionId(record.id);
    setScreen('report');
  };

  const handleToggleStar = (sessionId: string) => {
    setSessions((prev) =>
      prev.map((s) => (s.id === sessionId ? { ...s, starred: !s.starred } : s))
    );
  };

  const handleStartTargetedDrill = (
    targetScenario: ScenarioConfig,
    weakNote?: string
  ) => {
    setScenario({
      ...targetScenario,
      mode: 'mistake_review',
      targetImprovementNote: weakNote,
    });
    setScreen('simulate');
  };

  const activeSession =
    sessions.find((s) => s.id === activeSessionId) || sessions[0] || INITIAL_SESSIONS[0];

  const isRecordsTab =
    screen === 'records' || screen === 'review_detail' || screen === 'report';

  return (
    <div className="min-h-screen flex flex-col bg-[#F6F8FC] text-[#0F172A]">
      {/* Strict 3-Zone Top Bar */}
      <header className="sticky top-0 z-40 border-b border-[#DCE6F5] bg-white/95 backdrop-blur-md">
        <div className="max-w-6xl mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-8">
          {/* Zone 1: Brand */}
          <button
            type="button"
            onClick={() => setScreen('home')}
            className="flex items-center gap-2.5 whitespace-nowrap shrink-0 cursor-pointer"
          >
            <PuzzleLogo className="w-8 h-8 shrink-0" />
            <span className="text-lg font-bold tracking-tight text-[#042E5A]">
              Easeit 易思
            </span>
          </button>

          {/* Zone 2: Clean Text Links */}
          <nav
            aria-label="主导航"
            className="hidden md:flex items-center gap-6 text-sm font-medium"
          >
            <button
              type="button"
              onClick={() => setScreen('home')}
              className={`py-1 whitespace-nowrap shrink-0 border-b-2 transition-colors cursor-pointer ${
                screen === 'home'
                  ? 'border-[#042E5A] text-[#042E5A] font-semibold'
                  : 'border-transparent text-[#475569] hover:text-[#042E5A]'
              }`}
            >
              主页
            </button>
            <button
              type="button"
              onClick={() => {
                setScenario((prev) => ({ ...prev, mode: 'practice', targetImprovementNote: undefined }));
                setScreen('simulate');
              }}
              className={`py-1 whitespace-nowrap shrink-0 border-b-2 transition-colors cursor-pointer ${
                screen === 'simulate'
                  ? 'border-[#042E5A] text-[#042E5A] font-semibold'
                  : 'border-transparent text-[#475569] hover:text-[#042E5A]'
              }`}
            >
              自定义训练
            </button>
            <button
              type="button"
              onClick={() => {
                setScenario((prev) => ({ ...prev, mode: 'live_prep' }));
                setScreen('assist');
              }}
              className={`py-1 whitespace-nowrap shrink-0 border-b-2 transition-colors cursor-pointer ${
                screen === 'assist'
                  ? 'border-[#042E5A] text-[#042E5A] font-semibold'
                  : 'border-transparent text-[#475569] hover:text-[#042E5A]'
              }`}
            >
              实战辅助
            </button>
            <button
              type="button"
              onClick={() => setScreen('records')}
              className={`py-1 whitespace-nowrap shrink-0 border-b-2 transition-colors cursor-pointer ${
                isRecordsTab
                  ? 'border-[#042E5A] text-[#042E5A] font-semibold'
                  : 'border-transparent text-[#475569] hover:text-[#042E5A]'
              }`}
            >
              记录与复盘
            </button>
          </nav>

          {/* Zone 3: Single Primary Action */}
          <div className="flex items-center shrink-0">
            <button
              type="button"
              onClick={() => {
                setSelectedMode('simulate');
                setHasSelectedRelationship(true);
                setScreen('home');
              }}
              className="min-h-[40px] inline-flex items-center gap-1.5 rounded-xl bg-[#042E5A] px-4 py-2 text-xs font-medium text-white hover:bg-[#0A3F75] transition-colors whitespace-nowrap shrink-0 cursor-pointer"
            >
              <MessageSquarePlus className="w-4 h-4" />
              <span>新建训练</span>
            </button>
          </div>
        </div>
      </header>

      {/* Main Content */}
      <main className="flex-1 max-w-6xl w-full mx-auto px-4 sm:px-6 py-6 pb-24 md:pb-10">
        {screen === 'home' && (
          <HomeView
            scenario={scenario}
            selectedMode={selectedMode}
            hasSelectedRelationship={hasSelectedRelationship}
            latestSessions={sessions}
            onSelectMode={setSelectedMode}
            onSelectRelationship={handleSelectRelationship}
            onScenarioChange={setScenario}
            onLaunch={handleLaunchFromHome}
            onOpenRecords={(sessionId) => {
              if (sessionId) {
                setActiveSessionId(sessionId);
                setScreen('review_detail');
              } else {
                setScreen('records');
              }
            }}
          />
        )}

        {screen === 'simulate' && (
          <SimulationPracticeView
            scenario={scenario}
            onBack={() => setScreen('home')}
            onSessionCompleted={handleSessionCompleted}
          />
        )}

        {screen === 'assist' && (
          <LiveAssistView
            scenario={scenario}
            onBack={() => setScreen('home')}
            onSessionCompleted={handleSessionCompleted}
          />
        )}

        {screen === 'report' && activeSession && (
          <EvaluationReportView
            session={activeSession}
            onToggleStar={handleToggleStar}
            onCloseToRecords={() => setScreen('records')}
            onOpenDetailReview={() => setScreen('review_detail')}
            onStartTargetedDrill={handleStartTargetedDrill}
          />
        )}

        {(screen === 'records' || screen === 'review_detail') && (
          <ReviewAnalyticsView
            sessions={sessions}
            activeSessionId={activeSession.id}
            initialSubView={screen === 'review_detail' ? 'review_detail' : 'records'}
            onSelectSession={setActiveSessionId}
            onOpenReportModal={(id) => {
              setActiveSessionId(id);
              setScreen('report');
            }}
            onStartTargetedDrill={handleStartTargetedDrill}
          />
        )}
      </main>

      {/* Mobile Bottom Tab Bar (Matches Figma: 主页 | 记录, <=15% viewport height) */}
      <nav
        aria-label="移动端底部导航"
        className="md:hidden fixed bottom-0 left-0 right-0 z-40 h-16 border-t border-[#DCE6F5] bg-white/95 backdrop-blur-md grid grid-cols-2 items-center"
      >
        <button
          type="button"
          onClick={() => setScreen('home')}
          className={`h-full flex flex-col items-center justify-center gap-0.5 text-xs font-medium cursor-pointer ${
            !isRecordsTab ? 'text-[#3081EC]' : 'text-[#64748B]'
          }`}
        >
          <Home className="w-5 h-5" />
          <span>主页</span>
        </button>
        <button
          type="button"
          onClick={() => setScreen('records')}
          className={`h-full flex flex-col items-center justify-center gap-0.5 text-xs font-medium cursor-pointer ${
            isRecordsTab ? 'text-[#3081EC]' : 'text-[#64748B]'
          }`}
        >
          <BarChart3 className="w-5 h-5" />
          <span>记录</span>
        </button>
      </nav>
    </div>
  );
}
