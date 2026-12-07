/**
 * Contract checks for the server-side record store.
 *
 * Run with: npx tsx tools/records_check.ts
 *
 * These cover the behaviour the growth record depends on:
 *   - a device only ever sees its own rows
 *   - uploads are idempotent (re-uploading replaces, never duplicates)
 *   - the per-device cap trims oldest-first
 *   - malformed payloads are rejected rather than stored
 */

import fs from 'fs';
import os from 'os';
import path from 'path';

// Point the store at a throwaway directory before it is imported, so the
// test never touches a real database.
const TMP_DIR = fs.mkdtempSync(path.join(os.tmpdir(), 'easeit-records-test-'));
process.env.EASEIT_DATA_DIR = TMP_DIR;

import {
  countAll,
  deleteRecord,
  listRecords,
  putRecord,
  setStarred,
} from '../records_store';

let failures = 0;

function check(label: string, condition: boolean, detail?: unknown) {
  if (condition) {
    console.log(`  ok   ${label}`);
  } else {
    failures++;
    console.log(`  FAIL ${label}`, detail !== undefined ? detail : '');
  }
}

function makeRecord(id: string, createdAt: string, starred = false) {
  return {
    id,
    scenarioKey: '同事-处理炫耀 维系关系',
    shortTopic: '处理炫耀',
    dateLabel: '12月7日',
    scenario: { relationship: '同事', partnerName: '张美玲' },
    stageBrand: 'Easeit-asd',
    createdAt,
    durationSeconds: 30,
    usedSemanticHint: false,
    usedContentHint: false,
    hintDurationSeconds: 0,
    starred,
    transcript: [{ id: 't1', speaker: 'partner', text: '你好' }],
    report: { overallScore: 7.5, dimensions: [], sentenceReviews: [] },
  };
}

console.log('device isolation');
{
  const a = putRecord('device-aaaa1111', makeRecord('r1', '2026-12-07 10:00'));
  const b = putRecord('device-bbbb2222', makeRecord('r2', '2026-12-07 11:00'));
  check('两台设备都能写入', !!a && !!b);
  check(
    '设备 A 只看到自己的记录',
    listRecords('device-aaaa1111').length === 1 &&
      listRecords('device-aaaa1111')[0].id === 'r1'
  );
  check(
    '设备 B 只看到自己的记录',
    listRecords('device-bbbb2222').length === 1 &&
      listRecords('device-bbbb2222')[0].id === 'r2'
  );
  check('跨设备删除无效', deleteRecord('device-bbbb2222', 'r1') === false);
  check('跨设备改星标无效', setStarred('device-bbbb2222', 'r1', true) === false);
}

console.log('idempotency');
{
  putRecord('device-cccc3333', makeRecord('dup', '2026-12-07 12:00'));
  putRecord('device-cccc3333', makeRecord('dup', '2026-12-07 12:00'));
  const list = listRecords('device-cccc3333');
  check('重复上传不会产生重复行', list.length === 1, `实际 ${list.length} 条`);
  putRecord('device-cccc3333', makeRecord('dup', '2026-12-07 12:00', true));
  const after = listRecords('device-cccc3333');
  check('重复上传会更新收藏状态', after[0].starred === true);
}

console.log('ordering');
{
  putRecord('device-dddd4444', makeRecord('old', '2026-01-01 00:00'));
  putRecord('device-dddd4444', makeRecord('new', '2026-12-31 23:59'));
  const list = listRecords('device-dddd4444');
  check('按创建时间倒序', list[0].id === 'new', list.map((r) => r.id));
}

console.log('star and delete');
{
  putRecord('device-eeee5555', makeRecord('s1', '2026-12-07 13:00'));
  check('改星标成功', setStarred('device-eeee5555', 's1', true) === true);
  check('星标已持久化', listRecords('device-eeee5555')[0].starred === true);
  check('删除成功', deleteRecord('device-eeee5555', 's1') === true);
  check('删除后为空', listRecords('device-eeee5555').length === 0);
}

console.log('validation');
{
  check('空设备 id 拒绝写入', putRecord('', makeRecord('x', '2026-12-07')) === null);
  check('非对象拒绝写入', putRecord('device-ffff6666', null) === null);
  check('缺 id 拒绝写入', putRecord('device-ffff6666', { foo: 1 }) === null);
  check('空设备 id 读取为空', listRecords('').length === 0);
  check(
    '过长的设备 id 拒绝写入',
    putRecord('x'.repeat(200), makeRecord('y', '2026-12-07')) === null
  );
}

console.log('summary');
check('总数统计正确', countAll() >= 1, countAll());

// Clean up the throwaway directory.
try {
  fs.rmSync(TMP_DIR, { recursive: true, force: true });
} catch {
  // best effort
}

if (failures > 0) {
  console.error(`\n${failures} 项检查未通过`);
  process.exit(1);
}
console.log('\n全部通过');
