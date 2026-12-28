import test from 'node:test';
import assert from 'node:assert/strict';
import { diffPolicyLines, stripTagsToPlain } from './policyDiff.js';

test('stripTagsToPlain removes HTML safely without leaving script text', () => {
  const plain = stripTagsToPlain('<h2>Tiêu đề</h2><p>Dòng 1</p><script>bad()</script><p>Dòng 2</p>');
  assert.equal(plain, 'Tiêu đề\nDòng 1\nDòng 2');
});

test('diffPolicyLines detects same, mod, add, and del entries', () => {
  const prev = 'Dòng A\nDòng cũ\nDòng B\nDòng bị xóa';
  const next = 'Dòng A\nDòng mới\nDòng B\nDòng thêm 1\nDòng thêm 2';
  const ops = diffPolicyLines(prev, next);
  assert.ok(ops.some((o) => o.type === 'same' && o.text === 'Dòng A'));
  assert.ok(ops.some((o) => o.type === 'mod' && o.prev === 'Dòng cũ' && o.next === 'Dòng mới'));
  assert.ok(ops.some((o) => o.type === 'add' && o.next === 'Dòng thêm 2'));
});
