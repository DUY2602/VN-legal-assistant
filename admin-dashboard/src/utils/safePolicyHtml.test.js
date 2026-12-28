import test from 'node:test';
import assert from 'node:assert/strict';
import { sanitizePolicyHtml } from './safePolicyHtml.js';

test('plain text without tags returns null', () => {
  assert.equal(sanitizePolicyHtml('Nội dung thuần không có thẻ.'), null);
});

test('keeps safe structural tags and escapes script/style/event/javascript href', () => {
  const dirty = [
    '<h2 onclick="alert(1)" style="color:red">Tiêu đề</h2>',
    '<p>Đoạn <strong>đậm</strong> và <em>nghiêng</em>.</p>',
    '<ul><li>Mục 1</li></ul>',
    '<script>alert("xss")</script>',
    '<style>body{display:none}</style>',
    '<a href="javascript:alert(1)">Bad</a>',
    '<a href="https://example.com" onclick="x()">Good</a>',
  ].join('');
  const safe = sanitizePolicyHtml(dirty);
  assert.ok(safe);
  assert.ok(safe.includes('<h2>Tiêu đề</h2>'));
  assert.ok(safe.includes('<strong>đậm</strong>'));
  assert.ok(safe.includes('<em>nghiêng</em>'));
  assert.ok(safe.includes('<ul><li>Mục 1</li></ul>'));
  assert.ok(!/script|style|onclick|javascript:/i.test(safe));
  assert.ok(safe.includes('<a href="https://example.com" target="_blank" rel="noopener noreferrer">Good</a>'));
});
