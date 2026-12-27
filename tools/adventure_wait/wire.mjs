// Audit-only encoding. Every repeat refers to the immediately preceding
// two rounds. Keep the original bytes whenever it does not pay to compress.
import { createHash } from 'node:crypto';
import { zstdCompressSync, zstdDecompressSync } from 'node:zlib';
import assert from 'node:assert/strict';

export function encodeRun(rows, intervals) {
  let cursor = 0;
  const parts = [];
  for (const [, , , pairs, offset] of intervals) {
    assert(Number.isSafeInteger(pairs) && pairs > 0 && Number.isSafeInteger(offset) && offset >= cursor + 92);
    assert(offset + 92 * pairs <= rows.length);
    parts.push([rows.slice(cursor, offset), pairs]);
    cursor = offset + 92 * pairs;
  }
  parts.push([rows.slice(cursor), 0]);
  return JSON.stringify(parts);
}

export function decodeRun(parts, replay) {
  const rows = [];
  for (const [actual, pairs] of JSON.parse(parts)) {
    assert(Number.isSafeInteger(pairs) && pairs >= 0);
    for (const entry of actual) rows.push(entry);
    if (pairs) {
      assert(pairs <= 415 && actual.length >= 92);
      const at = rows.length;
      replay(rows, at, rows.slice(-92), pairs);
    }
  }
  return rows;
}
export function measure(rows, intervals, replay) {
  const full = JSON.stringify(rows);
  const packed = encodeRun(rows, intervals);
  const direct = zstdCompressSync(full),
    payload = zstdCompressSync(packed);
  assert(zstdDecompressSync(direct).toString() === full);
  const restored = decodeRun(zstdDecompressSync(payload).toString(), replay);
  assert(JSON.stringify(restored) === full, 'incomplete native event reconstruction');
  return {
    records: rows.length,
    raw: Buffer.byteLength(full),
    packed: Buffer.byteLength(packed),
    direct: direct.length,
    stored: payload.length,
    best: Math.min(payload.length, direct.length),
    same: createHash('sha256').update(full).digest('hex'),
  };
}
