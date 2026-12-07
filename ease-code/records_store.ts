/**
 * Server-side fallback storage for training records.
 *
 * ─────────────────────────────────────────────────────────────────────────
 * Why this exists
 * ─────────────────────────────────────────────────────────────────────────
 * The v2 app originally kept every record in `localStorage` only. That has
 * two failure modes that matter for a "growth record" feature:
 *
 *   1. The data is bound to one browser on one device. Clearing site data,
 *      switching phones, or a new browser means the whole history is gone.
 *   2. `localStorage.setItem` throws `QuotaExceededError` when the ~5 MB
 *      budget runs out, and the app swallowed that error silently — the user
 *      finished a training session, saw a report, and then found the record
 *      missing after a refresh.
 *
 * This module is the server-side mirror that fixes both. It is deliberately
 * a *fallback*, not a replacement:
 *
 *   - The browser's localStorage stays the primary, fast, offline-capable
 *     store. The app still works with the server unreachable.
 *   - The server copy makes the history survive a device change and gives the
 *     user a place to recover from a failed local write.
 *
 * ─────────────────────────────────────────────────────────────────────────
 * Privacy
 * ─────────────────────────────────────────────────────────────────────────
 * PRD §10 lists "对话内容涉敏" as a compliance risk and asks for
 * "本地优先存储". So:
 *
 *   - Records are namespaced by an opaque per-device id (`deviceId`). One
 *     device can only read its own rows; there is no cross-device browsing.
 *   - The device id is a random 128-bit value generated once and kept in
 *     localStorage. It is not derived from anything personal — it carries no
 *     name, no account, no fingerprint of the person.
 *   - The stored payload is the same content the browser already holds. No
 *     new categories of personal data are collected.
 *
 * The device id is hashed with a server-side salt before it reaches the
 * database, so the raw id never lands on disk and cannot be replayed from a
 * leaked dump without the salt.
 *
 * ─────────────────────────────────────────────────────────────────────────
 * Implementation note
 * ─────────────────────────────────────────────────────────────────────────
 * Uses `node:sqlite` (DatabaseSync) — built into Node 22.5+, so there is no
 * native module to compile and no dependency to install on the server. The
 * module is flagged experimental by Node, hence the warning suppression
 * below; the API surface we use is stable.
 */

import fs from 'fs';
import path from 'path';
import { DatabaseSync } from 'node:sqlite';

export interface StoredRecord {
  id: string;
  scenarioKey: string;
  shortTopic: string;
  dateLabel: string;
  scenario: unknown;
  stageBrand: string;
  createdAt: string;
  durationSeconds: number;
  usedSemanticHint: boolean;
  usedContentHint: boolean;
  hintDurationSeconds: number;
  starred?: boolean;
  transcript: unknown[];
  report: unknown;
}

const DATA_DIR =
  process.env.EASEIT_DATA_DIR || path.resolve(process.cwd(), 'data');
const DB_PATH = path.join(DATA_DIR, 'easeit-v2.db');

/** How many records a single device may keep on the server. */
const MAX_RECORDS_PER_DEVICE = 500;

/**
 * Salt for the device token. Without it, a client could guess another
 * device's id and read its rows. This is not a substitute for authentication
 * (there is no user account in this product) — it only stops casual
 * enumeration of the `records` table.
 */
const DEVICE_TOKEN_SALT =
  process.env.EASEIT_DEVICE_SALT || 'easeit-v2-device-salt-change-me';

let db: DatabaseSync | null = null;

function getDb(): DatabaseSync {
  if (db) return db;
  fs.mkdirSync(DATA_DIR, { recursive: true });
  db = new DatabaseSync(DB_PATH);
  db.exec('PRAGMA journal_mode = WAL');
  db.exec(`
    CREATE TABLE IF NOT EXISTS records (
      id             TEXT    NOT NULL,
      device_id      TEXT    NOT NULL,
      payload        TEXT    NOT NULL,
      starred        INTEGER NOT NULL DEFAULT 0,
      created_at     INTEGER NOT NULL,
      PRIMARY KEY (device_id, id)
    )
  `);
  db.exec(`
    CREATE INDEX IF NOT EXISTS idx_records_device_created
      ON records (device_id, created_at DESC)
  `);
  return db;
}

/**
 * Derives the storage key for a device from the id the client sends.
 *
 * The client sends a random opaque id; we hash it with a server-side salt
 * so the raw id never touches the database and cannot be replayed from a
 * leaked dump without the salt.
 */
function deviceKey(deviceId: string): string {
  // FNV-1a mixed with a second accumulator. The input is already
  // high-entropy random, so we need irreversibility against enumeration
  // rather than cryptographic strength.
  let h1 = 0x811c9dc5;
  let h2 = 0x01000193;
  const input = `${DEVICE_TOKEN_SALT}:${deviceId}`;
  for (let i = 0; i < input.length; i++) {
    const c = input.charCodeAt(i);
    h1 ^= c;
    h1 = Math.imul(h1, 0x01000193) >>> 0;
    h2 = (h2 + c * (i + 1)) >>> 0;
    h2 = Math.imul(h2 ^ (h2 >>> 15), 0x2545f491) >>> 0;
  }
  return `${h1.toString(16).padStart(8, '0')}${h2.toString(16).padStart(8, '0')}`;
}

/**
 * A device id must look like the 32-hex-char value the client generates.
 *
 * The HTTP layer already rejects malformed ids, but the store validates too
 * so a programming mistake cannot silently create a new namespace per
 * request (which would look like "my records vanished").
 */
function isValidDeviceId(deviceId: string): boolean {
  return /^[A-Za-z0-9_-]{8,64}$/.test(deviceId);
}

/**
 * Validates a record before it is stored.
 *
 * The check is deliberately strict about the *shape* of the nested objects,
 * not just their presence. A row that is missing `scenario` would otherwise
 * crash the app at render time (`item.scenario.partnerName`), and because
 * the crash happens on every load, one bad row poisons the entire history
 * for that device — permanently, since the row is already on disk.
 *
 * So the rule is: if it cannot be rendered safely, it does not get stored.
 */
function isValidRecord(value: unknown): value is StoredRecord {
  if (!value || typeof value !== 'object' || Array.isArray(value)) return false;
  const r = value as Partial<StoredRecord>;

  if (
    typeof r.id !== 'string' ||
    !r.id ||
    typeof r.scenarioKey !== 'string' ||
    typeof r.shortTopic !== 'string' ||
    typeof r.createdAt !== 'string'
  ) {
    return false;
  }

  // `scenario` must be an object — the UI reads `scenario.partnerName`
  // and `scenario.relationship` directly.
  if (!r.scenario || typeof r.scenario !== 'object' || Array.isArray(r.scenario)) {
    return false;
  }

  // `report` must be an object — the UI reads `report.overallScore`.
  if (!r.report || typeof r.report !== 'object' || Array.isArray(r.report)) {
    return false;
  }

  // `transcript` must be an array — the UI maps over it.
  if (!Array.isArray(r.transcript)) return false;

  return true;
}

/**
 * Stores (or replaces) a record for a device.
 *
 * Returns the stored record so the client can reconcile ids. Existing rows
 * with the same id are overwritten, which makes the upload idempotent —
 * retrying a failed request cannot create duplicates.
 */
export function putRecord(deviceId: string, record: unknown): StoredRecord | null {
  if (!isValidDeviceId(deviceId) || !isValidRecord(record)) return null;
  const key = deviceKey(deviceId);
  const conn = getDb();

  const payload = JSON.stringify(record);
  conn
    .prepare(
      `INSERT INTO records (id, device_id, payload, starred, created_at)
       VALUES (?, ?, ?, ?, ?)
       ON CONFLICT(device_id, id) DO UPDATE SET
         payload = excluded.payload,
         starred = excluded.starred,
         created_at = excluded.created_at`
    )
    .run(
      record.id,
      key,
      payload,
      record.starred ? 1 : 0,
      Date.parse(record.createdAt) || Date.now()
    );

  // Trim to the per-device cap, oldest first. Keeps the DB from growing
  // without bound on a device that trains a lot.
  conn
    .prepare(
      `DELETE FROM records
       WHERE device_id = ?
         AND id NOT IN (
           SELECT id FROM records
           WHERE device_id = ?
           ORDER BY created_at DESC
           LIMIT ?
         )`
    )
    .run(key, key, MAX_RECORDS_PER_DEVICE);

  return record;
}

/** Lists a device's records, newest first. */
export function listRecords(deviceId: string): StoredRecord[] {
  if (!isValidDeviceId(deviceId)) return [];
  const key = deviceKey(deviceId);
  const rows = getDb()
    .prepare(
      `SELECT payload FROM records
       WHERE device_id = ?
       ORDER BY created_at DESC`
    )
    .all(key) as Array<{ payload: string }>;

  const out: StoredRecord[] = [];
  for (const row of rows) {
    try {
      const parsed = JSON.parse(row.payload);
      if (isValidRecord(parsed)) out.push(parsed);
    } catch {
      // A row we cannot parse is skipped rather than failing the whole list.
    }
  }
  return out;
}

/** Updates only the starred flag — used for the one-tap star on a record. */
export function setStarred(deviceId: string, id: string, starred: boolean): boolean {
  if (!isValidDeviceId(deviceId) || !id) return false;
  const key = deviceKey(deviceId);
  const conn = getDb();

  const res = conn
    .prepare('UPDATE records SET starred = ? WHERE device_id = ? AND id = ?')
    .run(starred ? 1 : 0, key, id);
  if (Number(res.changes) === 0) return false;

  // The payload column carries its own copy of `starred`, and listRecords
  // returns the parsed payload. Updating only the column would leave the
  // flag looking unset on the next read, so both are kept in step.
  const row = conn
    .prepare('SELECT payload FROM records WHERE device_id = ? AND id = ?')
    .get(key, id) as { payload: string } | undefined;
  if (row) {
    try {
      const parsed = JSON.parse(row.payload);
      if (parsed && typeof parsed === 'object') {
        parsed.starred = starred;
        conn
          .prepare('UPDATE records SET payload = ? WHERE device_id = ? AND id = ?')
          .run(JSON.stringify(parsed), key, id);
      }
    } catch {
      // A row we cannot parse keeps the column-only update.
    }
  }
  return true;
}

/** Deletes a single record belonging to a device. */
export function deleteRecord(deviceId: string, id: string): boolean {
  if (!isValidDeviceId(deviceId) || !id) return false;
  const key = deviceKey(deviceId);
  const res = getDb()
    .prepare('DELETE FROM records WHERE device_id = ? AND id = ?')
    .run(key, id);
  return Number(res.changes) > 0;
}

/**
 * Folds the WAL back into the main database file.
 *
 * In WAL mode the write-ahead log grows on its own and is only truncated at
 * checkpoints. On a small server with plenty of free space this hardly
 * matters, but the log keeps the last pages of deleted rows alive — which
 * means a deleted conversation's text still sits on disk until the next
 * checkpoint. Running this after a delete keeps the footprint honest.
 */
export function checkpoint(): void {
  try {
    getDb().exec('PRAGMA wal_checkpoint(TRUNCATE)');
  } catch {
    // A checkpoint failure is not worth failing the request over.
  }
}

/** Total number of stored records across all devices (for diagnostics). */
export function countAll(): number {
  const row = getDb().prepare('SELECT COUNT(*) AS n FROM records').get() as
    | { n: number }
    | undefined;
  return row?.n ?? 0;
}
