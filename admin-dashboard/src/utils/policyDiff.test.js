import test from 'node:test';
import assert from 'node:assert/strict';
import { describePolicyChange, diffPolicyLines, stripTagsToPlain } from './policyDiff.js';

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

test('describePolicyChange explains add, del, mod, and whitespace-only changes clearly', () => {
  assert.equal(describePolicyChange({ type: 'add', next: '' }), 'Đã thêm dòng trống');
  assert.equal(describePolicyChange({ type: 'del', prev: '' }), 'Đã xóa dòng trống');
  assert.equal(describePolicyChange({ type: 'add', next: '   ' }), 'Đã thêm 3 dấu cách');
  assert.equal(describePolicyChange({ type: 'add', next: 'Mục mới' }), 'Đã thêm: "Mục mới"');
  assert.equal(describePolicyChange({ type: 'del', prev: 'Cũ' }), 'Đã xóa: "Cũ"');
  assert.equal(describePolicyChange({ type: 'mod', prev: 'a b', next: 'a  b' }), 'Đã thêm 1 dấu cách');
  assert.equal(describePolicyChange({ type: 'mod', prev: 'a', next: 'a  ' }), 'Đã thêm 2 dấu cách');
  assert.equal(describePolicyChange({ type: 'mod', prev: '30 ngày', next: '45 ngày' }), 'Thay "30 ngày" → "45 ngày"');
});
