import test from 'node:test';
import assert from 'node:assert/strict';
import {
  TOP_NAV_ITEMS,
  getSearchConfigForTab,
  isNavCollapsed,
  nextNavCollapsed,
  SHARED_DOC_STYLES,
} from './navConfig.js';

test('TOP_NAV_ITEMS defines exact 5 horizontal tabs in order', () => {
  assert.deepEqual(
    TOP_NAV_ITEMS.map((t) => [t.id, t.label]),
    [
      ['overview', 'Tổng quan'],
      ['laws', 'Văn bản Pháp luật'],
      ['policies', 'Chính sách Nội bộ'],
      ['errors', 'Tài liệu Lỗi'],
      ['employees', 'Nhân sự'],
    ],
  );
});

test('isNavCollapsed returns true only after scrolling past threshold', () => {
  assert.equal(isNavCollapsed(0), false);
  assert.equal(isNavCollapsed(40), false);
  assert.equal(isNavCollapsed(80), false);
  assert.equal(isNavCollapsed(81), true);
  assert.equal(isNavCollapsed(200), true);
});

test('nextNavCollapsed uses hysteresis band to prevent sticky-header flicker', () => {
  assert.equal(nextNavCollapsed(90, false), false);
  assert.equal(nextNavCollapsed(101, false), true);
  assert.equal(nextNavCollapsed(80, true), true);
  assert.equal(nextNavCollapsed(41, true), true);
  assert.equal(nextNavCollapsed(40, true), false);
});

test('getSearchConfigForTab returns context-aware fields per tab', () => {
  const ov = getSearchConfigForTab('overview');
  assert.equal(ov.mode, 'global');
  assert.equal(ov.connected, true);

  const laws = getSearchConfigForTab('laws');
  assert.equal(laws.connected, true);
  assert.deepEqual(laws.filters, ['status', 'type']);

  const errors = getSearchConfigForTab('errors');
  assert.equal(errors.connected, true);
  assert.deepEqual(errors.filters, ['errorType', 'resolutionStatus']);

  const policies = getSearchConfigForTab('policies');
  assert.equal(policies.connected, false);
  assert.match(policies.notice, /Chưa kết nối/i);

  const employees = getSearchConfigForTab('employees');
  assert.equal(employees.connected, false);
  assert.match(employees.notice, /Chưa kết nối/i);
});

test('SHARED_DOC_STYLES exposes synchronized tokens and motion-reduce nav classes', () => {
  assert.match(SHARED_DOC_STYLES.navTrack, /overflow-x-auto/);
  assert.match(SHARED_DOC_STYLES.navTrack, /flex-nowrap/);
  assert.match(SHARED_DOC_STYLES.navItem, /whitespace-nowrap/);
  assert.match(SHARED_DOC_STYLES.navItem, /motion-reduce:/);
  assert.match(SHARED_DOC_STYLES.underline, /motion-reduce:/);
  assert.match(SHARED_DOC_STYLES.card, /rounded-xl/);
  assert.match(SHARED_DOC_STYLES.primaryBtn, /bg-indigo-900/);
  assert.match(SHARED_DOC_STYLES.emptyState, /border-dashed/);
  assert.match(SHARED_DOC_STYLES.errorBanner, /border-rose-200/);
});
