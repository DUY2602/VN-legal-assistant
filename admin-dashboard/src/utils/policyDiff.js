/**
 * Pure line-level diff helper on plain text (HTML tags stripped) for policy version preview.
 * Produces safe, easy-to-scan change entries: 'same' | 'add' | 'del' | 'mod'.
 */
export function stripTagsToPlain(raw) {
  return String(raw || '')
    .replace(/<\s*(script|style)\b[^>]*>[\s\S]*?<\s*\/\s*\1\s*>/gi, '')
    .replace(/<\s*br\s*\/?>/gi, '\n')
    .replace(/<\/\s*(p|div|li|h[1-6]|tr)\s*>/gi, '\n')
    .replace(/<[^>]+>/g, '')
    .replace(/&nbsp;/gi, ' ')
    .replace(/&amp;/gi, '&')
    .replace(/&lt;/gi, '<')
    .replace(/&gt;/gi, '>')
    .replace(/\r\n/g, '\n')
    .trim();
}

export function diffPolicyLines(prevRaw, nextRaw) {
  const prevLines = stripTagsToPlain(prevRaw).split('\n');
  const nextLines = stripTagsToPlain(nextRaw).split('\n');
  const m = prevLines.length;
  const n = nextLines.length;

  // LCS matrix
  const dp = Array.from({ length: m + 1 }, () => new Array(n + 1).fill(0));
  for (let i = m - 1; i >= 0; i -= 1) {
    for (let j = n - 1; j >= 0; j -= 1) {
      dp[i][j] = prevLines[i] === nextLines[j] ? 1 + dp[i + 1][j + 1] : Math.max(dp[i + 1][j], dp[i][j + 1]);
    }
  }

  const rawOps = [];
  let i = 0;
  let j = 0;
  while (i < m && j < n) {
    if (prevLines[i] === nextLines[j]) {
      rawOps.push({ type: 'same', text: nextLines[j] });
      i += 1;
      j += 1;
    } else if (dp[i + 1][j] >= dp[i][j + 1]) {
      rawOps.push({ type: 'del', prev: prevLines[i] });
      i += 1;
    } else {
      rawOps.push({ type: 'add', next: nextLines[j] });
      j += 1;
    }
  }
  while (i < m) rawOps.push({ type: 'del', prev: prevLines[i++] });
  while (j < n) rawOps.push({ type: 'add', next: nextLines[j++] });

  // Collapse adjacent del + add into a single 'mod' entry for clearer hover tooltip.
  const out = [];
  for (let k = 0; k < rawOps.length; k += 1) {
    const cur = rawOps[k];
    const nxt = rawOps[k + 1];
    if (cur.type === 'del' && nxt && nxt.type === 'add') {
      out.push({ type: 'mod', prev: cur.prev, next: nxt.next });
      k += 1;
    } else {
      out.push(cur);
    }
  }
  return out;
}

export function describePolicyChange(op) {
  if (!op || op.type === 'same') return '';
  if (op.type === 'add') {
    if (String(op.next ?? '') === '') return 'Đã thêm dòng trống';
    if (!String(op.next || '').trim()) return `Đã thêm ${String(op.next).length} dấu cách`;
    return `Đã thêm: "${op.next}"`;
  }
  if (op.type === 'del') {
    if (String(op.prev ?? '') === '') return 'Đã xóa dòng trống';
    if (!String(op.prev || '').trim()) return `Đã xóa ${String(op.prev).length} dấu cách`;
    return `Đã xóa: "${op.prev}"`;
  }
  const p = String(op.prev ?? '');
  const n = String(op.next ?? '');
  if (p.replace(/\s+/g, '') === n.replace(/\s+/g, '')) {
    return n.length > p.length
      ? `Đã thêm ${n.length - p.length} dấu cách`
      : n.length < p.length
        ? `Đã xóa ${p.length - n.length} dấu cách`
        : 'Đã thay đổi khoảng trắng';
  }
  return `Thay "${p}" → "${n}"`;
}
