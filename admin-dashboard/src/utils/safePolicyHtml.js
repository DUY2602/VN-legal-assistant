/**
 * Minimal allowlist HTML sanitizer for internal policy view mode.
 * Strips script/style/iframe/object/embed/svg/math blocks, event handlers,
 * inline styles, and unsafe URLs. Plain text without HTML tags returns null.
 */
const ALLOWED_TAGS = new Set([
  'h1', 'h2', 'h3', 'h4', 'p', 'br', 'ul', 'ol', 'li',
  'strong', 'b', 'em', 'i', 'a', 'blockquote', 'hr',
]);

const DROP_WITH_CONTENT_RE = /<\s*(script|style|iframe|object|embed|svg|math)\b[^>]*>[\s\S]*?<\s*\/\s*\1\s*>/gi;
const COMMENT_RE = /<!--[\s\S]*?-->/g;
const TAG_RE = /<\/?([a-zA-Z][a-zA-Z0-9]*)\b([^>]*)>/g;
const HREF_RE = /\bhref\s*=\s*(?:"([^"]*)"|'([^']*)'|([^\s"'=<>`]+))/i;

function escapeHtml(str) {
  return String(str || '')
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

function isSafeHref(url) {
  const trimmed = String(url || '').trim();
  return /^(https?:|mailto:|\/|#)/i.test(trimmed);
}

function renderBasicMarkdown(input) {
  if (!/^(#{1,4}\s+|---+\s*$|[-*]\s+)/m.test(input) && !/\*\*[^*\n]+\*\*/.test(input)) {
    return null;
  }
  const lines = input.replace(/\r\n/g, '\n').split('\n');
  const out = [];
  let inList = false;
  const closeList = () => {
    if (inList) {
      out.push('</ul>');
      inList = false;
    }
  };
  const inline = (s) =>
    escapeHtml(s).replace(/\*\*([^*\n]+)\*\*/g, '<strong>$1</strong>');

  for (const rawLine of lines) {
    const line = rawLine.trimEnd();
    if (/^\s*---+\s*$/.test(line)) {
      closeList();
      out.push('<hr />');
      continue;
    }
    const hm = /^\s*(#{1,4})\s+(.+)$/.exec(line);
    if (hm) {
      closeList();
      const lvl = hm[1].length;
      out.push(`<h${lvl}>${inline(hm[2])}</h${lvl}>`);
      continue;
    }
    const lm = /^\s*[-*]\s+(.+)$/.exec(line);
    if (lm) {
      if (!inList) {
        out.push('<ul>');
        inList = true;
      }
      out.push(`<li>${inline(lm[1])}</li>`);
      continue;
    }
    if (!line.trim()) {
      closeList();
      continue;
    }
    closeList();
    out.push(`<p>${inline(line)}</p>`);
  }
  closeList();
  return out.join('');
}

export function sanitizePolicyHtml(raw) {
  const input = String(raw || '');
  if (!/<[a-zA-Z!/]/.test(input)) return renderBasicMarkdown(input);

  let cleaned = input.replace(COMMENT_RE, '').replace(DROP_WITH_CONTENT_RE, '');
  const parts = [];
  let lastIdx = 0;
  let m;
  TAG_RE.lastIndex = 0;

  while ((m = TAG_RE.exec(cleaned)) !== null) {
    if (m.index > lastIdx) {
      parts.push(escapeHtml(cleaned.slice(lastIdx, m.index)));
    }
    const full = m[0];
    const isClose = full.startsWith('</');
    const tag = m[1].toLowerCase();
    const attrs = m[2] || '';

    if (ALLOWED_TAGS.has(tag)) {
      if (isClose) {
        if (tag !== 'br' && tag !== 'hr') parts.push(`</${tag}>`);
      } else if (tag === 'a') {
        const hm = HREF_RE.exec(attrs);
        const href = hm ? (hm[1] ?? hm[2] ?? hm[3] ?? '') : '';
        if (href && isSafeHref(href)) {
          parts.push(`<a href="${escapeHtml(href)}" target="_blank" rel="noopener noreferrer">`);
        } else {
          parts.push('<a>');
        }
      } else if (tag === 'br' || tag === 'hr') {
        parts.push(`<${tag} />`);
      } else {
        parts.push(`<${tag}>`);
      }
    }
    lastIdx = TAG_RE.lastIndex;
  }

  if (lastIdx < cleaned.length) {
    parts.push(escapeHtml(cleaned.slice(lastIdx)));
  }
  return parts.join('');
}
