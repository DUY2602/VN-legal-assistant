import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const dataDir = path.resolve(__dirname, '../src/data');

const laws = JSON.parse(fs.readFileSync(path.join(dataDir, 'lawsData.json'), 'utf8'));
const policies = JSON.parse(fs.readFileSync(path.join(dataDir, 'policiesData.json'), 'utf8'));
const errorFiles = JSON.parse(fs.readFileSync(path.join(dataDir, 'errorFilesData.json'), 'utf8'));

function groupBy(items, key) {
  const map = new Map();
  for (const item of items) {
    const val = item[key] || 'Khác';
    map.set(val, (map.get(val) || 0) + 1);
  }
  return Array.from(map.entries())
    .map(([label, count]) => ({ label, count }))
    .sort((a, b) => b.count - a.count);
}

test('TC-01: Tổng số tài liệu và số tài liệu đang hiệu lực / đã duyệt', () => {
  const totalDocs = laws.length + policies.length;
  const activeLaws = laws.filter((l) => l.status === 'Còn hiệu lực').length;
  const approvedPolicies = policies.filter((p) => p.status === 'Approved').length;

  assert.equal(laws.length, 195);
  assert.equal(policies.length, 50);
  assert.equal(totalDocs, 245);
  assert.ok(activeLaws > 0 && activeLaws <= laws.length);
  assert.equal(approvedPolicies, 50);
  console.log(`  [TC-01] totalDocs=${totalDocs}, activeLaws=${activeLaws}, approvedPolicies=${approvedPolicies}, sum=${activeLaws + approvedPolicies}`);
});

test('TC-02: Số tài liệu lỗi và tài liệu cần kiểm tra', () => {
  const missingFiles = errorFiles.length;
  const issueLaws = laws.filter((l) => l.status !== 'Còn hiệu lực').length;
  const issuePolicies = policies.filter((p) => p.status !== 'Approved').length;
  const totalErrorOrPending = missingFiles + issueLaws + issuePolicies;

  assert.equal(missingFiles, 16);
  assert.equal(issueLaws, laws.length - laws.filter((l) => l.status === 'Còn hiệu lực').length);
  assert.equal(issuePolicies, 0);
  assert.equal(totalErrorOrPending, missingFiles + issueLaws + issuePolicies);
  console.log(`  [TC-02] missingFiles=${missingFiles}, issueLaws=${issueLaws}, issuePolicies=${issuePolicies}, total=${totalErrorOrPending}`);
});

test('TC-03: Phân loại văn bản pháp luật và danh mục chính sách bảo toàn tổng số', () => {
  const lawGroups = groupBy(laws, 'type');
  const policyGroups = groupBy(policies, 'category');

  const lawSum = lawGroups.reduce((acc, g) => acc + g.count, 0);
  const policySum = policyGroups.reduce((acc, g) => acc + g.count, 0);

  assert.equal(lawSum, 195);
  assert.equal(policySum, 50);
  assert.ok(lawGroups.length >= 3);
  assert.ok(policyGroups.length >= 2);
  console.log(`  [TC-03] lawTypes=${lawGroups.length} (sum=${lawSum}), policyCategories=${policyGroups.length} (sum=${policySum})`);
});

test('TC-04: Tất cả 16 file lỗi có đủ chẩn đoán và trích xuất gốc', () => {
  assert.equal(errorFiles.length, 16);
  for (const item of errorFiles) {
    assert.ok(item.docNo && item.docNo.length > 0);
    assert.ok(item.errorType && item.errorType.length > 0);
    assert.ok(item.reason && item.reason.length > 0);
    assert.ok(item.violation && item.violation.length > 0);
    assert.ok(item.remediation && item.remediation.length > 0);
    assert.ok(item.sourceFile && item.sourceFile.length > 0);
    assert.ok(item.rawExcerpt && item.rawExcerpt.length > 0);
  }
  console.log(`  [TC-04] verified=${errorFiles.length}/16 error files with full diagnostics & rawExcerpt`);
});

test('TC-05: Phân trang bảng dữ liệu (PAGE_SIZE = 15)', () => {
  const PAGE_SIZE = 15;
  const lawPages = Math.ceil(laws.length / PAGE_SIZE);
  const policyPages = Math.ceil(policies.length / PAGE_SIZE);

  assert.equal(lawPages, 13);
  assert.equal(policyPages, 4);
  console.log(`  [TC-05] lawPages=${lawPages}, policyPages=${policyPages}`);
});
