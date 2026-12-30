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

test('renders basic markdown headings, hr, bold, and lists safely', () => {
  const md = '# CHÍNH SÁCH PIP\n---\n## Điều 1. Mục đích\n- Mục **quan trọng**\nNội dung thường.';
  const out = sanitizePolicyHtml(md);
  assert.ok(out);
  assert.ok(out.includes('<h1>CHÍNH SÁCH PIP</h1>'));
  assert.ok(out.includes('<hr />'));
  assert.ok(out.includes('<h2>Điều 1. Mục đích</h2>'));
  assert.ok(out.includes('<ul><li>Mục <strong>quan trọng</strong></li></ul>'));
  assert.ok(out.includes('<p>Nội dung thường.</p>'));
});
