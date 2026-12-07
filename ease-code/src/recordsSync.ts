/**
 * Server-side record sync.
 *
 * The app's primary store is the browser's localStorage. This module mirrors
 * it to the server so the growth record survives a device change and so a
 * failed local write can be recovered.
 *
 * Design rules:
 *
 *   - **Local first, server second.** Every server call is fire-and-forget
 *     from the UI's point of view. A failed upload must never block or
 *     interrupt a training session — the local copy is already written.
 *   - **Idempotent.** Uploading the same record twice replaces it rather
 *     than duplicating it, so retries are safe.
 *   - **Merge, never clobber.** When pulling, records are merged by id. The
 *     local copy wins on conflicts for the fields the user can edit
 *     (`starred`), and the server wins for everything else, because the
 *     server copy may be newer than a stale local one.
 */

import { apiErrorMessage, apiUrl, getDeviceId, readJson } from './api';
import type { SessionRecord } from './types';

const DEVICE_HEADER = 'x-easeit-device-id';

function deviceHeaders(): Record<string, string> {
  return {
    'Content-Type': 'application/json',
    [DEVICE_HEADER]: getDeviceId(),
  };
}

/**
 * Uploads one record. Resolves to true on success.
 *
 * Never throws — a failure here means "the server copy is missing", not
 * "the user's training is lost", and the caller has no useful reaction
 * beyond logging.
 */
export async function uploadRecord(record: SessionRecord): Promise<boolean> {
  try {
    const res = await fetch(apiUrl('/api/records'), {
      method: 'POST',
      headers: deviceHeaders(),
      body: JSON.stringify({ record }),
    });
    const { ok, status, data } = await readJson(res);
    if (!ok) {
      console.warn(
        `[easeit] 记录上传失败 (${status}):`,
        apiErrorMessage(status, data, '未知错误')
      );
      return false;
    }
    return true;
  } catch (error) {
    console.warn('[easeit] 记录上传失败（网络不可达）:', error);
    return false;
  }
}

/**
 * Uploads several records, one request each.
 *
 * Sequential rather than parallel: a phone on a slow link does better with
 * one in-flight request than with twenty, and the payload is small.
 */
export async function uploadRecords(records: SessionRecord[]): Promise<number> {
  let ok = 0;
  for (const record of records) {
    if (await uploadRecord(record)) ok++;
  }
  return ok;
}

/** Pushes only the starred flag for a record — much smaller than a re-upload. */
export async function syncStarred(
  id: string,
  starred: boolean
): Promise<boolean> {
  try {
    const res = await fetch(apiUrl(`/api/records/${encodeURIComponent(id)}`), {
      method: 'PATCH',
      headers: deviceHeaders(),
      body: JSON.stringify({ starred }),
    });
    const { ok } = await readJson(res);
    return ok;
  } catch {
    return false;
  }
}

/** Removes a record from the server copy. */
export async function deleteRemoteRecord(id: string): Promise<boolean> {
  try {
    const res = await fetch(apiUrl(`/api/records/${encodeURIComponent(id)}`), {
      method: 'DELETE',
      headers: deviceHeaders(),
    });
    const { ok } = await readJson(res);
    return ok;
  } catch {
    return false;
  }
}

/**
 * Pulls the server copy of the history.
 *
 * Returns an empty array when the server is unreachable — the app then keeps
 * whatever it already has locally.
 */
export async function fetchRemoteRecords(): Promise<SessionRecord[]> {
  try {
    const res = await fetch(apiUrl('/api/records'), {
      method: 'GET',
      headers: deviceHeaders(),
    });
    const { ok, status, data } = await readJson(res);
    if (!ok || !data || !Array.isArray(data.records)) {
      console.warn(
        `[easeit] 拉取服务端记录失败 (${status}):`,
        apiErrorMessage(status, data, '未知错误')
      );
      return [];
    }
    return data.records as SessionRecord[];
  } catch (error) {
    console.warn('[easeit] 拉取服务端记录失败（网络不可达）:', error);
    return [];
  }
}

/**
 * Makes a record safe to render.
 *
 * The server validates what it stores, but a record can also arrive from the
 * browser's own localStorage — which may hold data written by an older
 * build, or by a partially-failed write. A single malformed record used to
 * crash the whole app (`item.scenario.partnerName` on undefined), which made
 * the entire history unreadable, not just the bad row.
 *
 * So every record is normalised on the way in: missing pieces get sensible
 * defaults, and a record that cannot be salvaged is dropped.
 */
export function sanitizeRecord(value: unknown): SessionRecord | null {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return null;
  const r = value as Partial<SessionRecord>;

  if (typeof r.id !== 'string' || !r.id) return null;

  const scenario =
    r.scenario && typeof r.scenario === 'object' && !Array.isArray(r.scenario)
      ? (r.scenario as SessionRecord['scenario'])
      : ({} as SessionRecord['scenario']);

  // The UI reads these directly, so they must be strings.
  if (typeof scenario.relationship !== 'string') scenario.relationship = '同事';
  if (typeof scenario.partnerName !== 'string') scenario.partnerName = '';
  if (typeof scenario.topic !== 'string') scenario.topic = '';

  const report =
    r.report && typeof r.report === 'object' && !Array.isArray(r.report)
      ? (r.report as SessionRecord['report'])
      : ({
          overallScore: 0,
          narrativeSummary: '',
          actionableAdvice: '',
          dimensions: [],
          sentenceReviews: [],
        } as SessionRecord['report']);

  if (typeof report.overallScore !== 'number' || !isFinite(report.overallScore)) {
    report.overallScore = 0;
  }
  if (!Array.isArray(report.dimensions)) report.dimensions = [];
  if (!Array.isArray(report.sentenceReviews)) report.sentenceReviews = [];
  if (typeof report.narrativeSummary !== 'string') report.narrativeSummary = '';
  if (typeof report.actionableAdvice !== 'string') report.actionableAdvice = '';

  const transcript = Array.isArray(r.transcript) ? r.transcript : [];

  return {
    id: r.id,
    scenarioKey: typeof r.scenarioKey === 'string' ? r.scenarioKey : '',
    shortTopic: typeof r.shortTopic === 'string' ? r.shortTopic : '训练',
    dateLabel: typeof r.dateLabel === 'string' ? r.dateLabel : '',
    scenario,
    stageBrand: (r.stageBrand as SessionRecord['stageBrand']) || 'Easeit-asd',
    createdAt: typeof r.createdAt === 'string' ? r.createdAt : '',
    durationSeconds:
      typeof r.durationSeconds === 'number' ? r.durationSeconds : 0,
    usedSemanticHint: !!r.usedSemanticHint,
    usedContentHint: !!r.usedContentHint,
    hintDurationSeconds:
      typeof r.hintDurationSeconds === 'number' ? r.hintDurationSeconds : 0,
    starred: !!r.starred,
    transcript,
    report,
  };
}

/**
 * Merges local and remote record lists.
 *
 * Rules:
 *   - Union by id; a record present in only one list is kept as-is.
 *   - For a record in both, the remote payload wins — it is the copy that
 *     survived a device change and may be newer.
 *   - `starred` is taken from whichever side has it set, so starring on one
 *     device is not undone by a sync from another.
 */
export function mergeRecords(
  local: SessionRecord[],
  remote: SessionRecord[]
): SessionRecord[] {
  const byId = new Map<string, SessionRecord>();
  for (const raw of local) {
    const r = sanitizeRecord(raw);
    if (r) byId.set(r.id, r);
  }
  for (const raw of remote) {
    const r = sanitizeRecord(raw);
    if (!r) continue;
    const existing = byId.get(r.id);
    if (!existing) {
      byId.set(r.id, r);
      continue;
    }
    byId.set(r.id, {
      ...existing,
      ...r,
      starred: existing.starred || r.starred,
    });
  }
  return Array.from(byId.values()).sort((a, b) =>
    (Date.parse(b.createdAt) || 0) - (Date.parse(a.createdAt) || 0)
  );
}
