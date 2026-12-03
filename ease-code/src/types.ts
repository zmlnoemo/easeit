export type RelationshipType = '朋友' | '同学' | '同事' | '亲友' | '领导' | '更多';

export type PartnerGender = 'female' | 'male';

export type PartnerTraitPreset = '温柔' | '热情' | '严肃' | string;

export type AppTab = 'home' | 'records';

export type ActiveScreen =
  | 'home'
  | 'simulate'
  | 'assist'
  | 'report'
  | 'records'
  | 'review_detail';

export type EmotionKey =
  | 'proud'
  | 'happy'
  | 'expectant'
  | 'warm'
  | 'neutral'
  | 'confused'
  | 'impatient';

export type PracticeMode = 'practice' | 'mistake_review' | 'live_prep';

export interface ScenarioConfig {
  relationship: RelationshipType;
  customRelationship?: string;
  partnerGender?: PartnerGender;
  partnerName: string;
  partnerTraits: string;
  topic: string;
  purpose: string;
  mode: PracticeMode;
  targetImprovementNote?: string;
}

export function getRelationshipLabel(scenario: ScenarioConfig): string {
  if (scenario.relationship === '更多' && scenario.customRelationship?.trim()) {
    return scenario.customRelationship.trim();
  }
  return scenario.relationship === '更多' ? '日常社交' : scenario.relationship;
}

export function getScenarioKey(scenario: ScenarioConfig): string {
  const rel = getRelationshipLabel(scenario);
  const topicShort = scenario.topic.trim().slice(0, 14) || '日常沟通';
  const purposeShort = scenario.purpose.trim().slice(0, 12) || '维系关系';
  return `${rel}-${topicShort} ${purposeShort}`;
}

export interface ChatTurn {
  id: string;
  speaker: 'partner' | 'user';
  text: string;
  offsetSeconds: number;
  emotion?: EmotionKey;
  emotionLabel?: string;
  emotionCue?: string;
  whatToSay?: string;
  subtext?: string;
  suggestedStarters?: string[];
  userTurnQuality?: 'good' | 'improvable' | 'neutral';
  userTurnFeedback?: string;
}

export type SSISDimensionKey =
  | 'Communication'
  | 'Cooperation'
  | 'Assertion'
  | 'Control'
  | 'Empathy';

export interface SSISDimensionScore {
  key: SSISDimensionKey;
  labelZh: string;
  score: number; // 0.0 - 10.0 Figma decimal scale
  description: string;
  bullets: string[];
  checked: boolean;
}

export interface SentenceReviewItem {
  turnId: string;
  originalText: string;
  rating: 'good' | 'improvable';
  reason: string;
  suggestedRevision: string;
}

export interface EvaluationReport {
  overallScore: number; // 0.0 - 10.0 Figma decimal scale
  narrativeSummary: string;
  actionableAdvice: string;
  dimensions: SSISDimensionScore[];
  sentenceReviews: SentenceReviewItem[];
}

export interface SessionRecord {
  id: string;
  scenarioKey: string;
  shortTopic: string;
  dateLabel: string;
  scenario: ScenarioConfig;
  stageBrand: 'Easeit-asd' | 'Easeit-ease it!' | 'Easeit-Ease it!';
  createdAt: string;
  durationSeconds: number;
  usedSemanticHint: boolean;
  usedContentHint: boolean;
  hintDurationSeconds: number;
  starred?: boolean;
  transcript: ChatTurn[];
  report: EvaluationReport;
}
