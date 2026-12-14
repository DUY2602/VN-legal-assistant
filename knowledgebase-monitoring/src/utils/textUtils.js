export function normalizeVi(str) {
  if (!str) return '';
  return String(str)
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd')
    .replace(/\s+/g, ' ')
    .trim();
}

/**
 * Deterministic parser for Vietnamese legal documents:
 * Chương -> Mục -> Điều -> Khoản (plus Phụ lục).
 * Preserves exact [start, end] character offsets in `text`.
 */
export function parseProvisionTree(text) {
  if (!text || typeof text !== 'string') return [];
  const lines = text.split('\n');
  const roots = [];
  let curChapter = null;
  let curSection = null;
  let curArticle = null;
  let offset = 0;

  const reChapter = /^(Chương|CHƯƠNG)\s+([IVXLCDM0-9]+)(.*)/;
  const reSection = /^(Mục|MỤC)\s+([0-9IVXLCDM]+)(.*)/;
  const reArticle = /^(Điều)\s+(\d+[a-zA-Z]?)([.:]?)(.*)/;
  const reClause = /^(\d+)\.\s+(.+)/;
  const reAppendix = /^(Phụ lục|PHỤ LỤC)\s*([IVXLCDM0-9]*)(.*)/;

  const closeArticle = (endPos) => {
    if (curArticle) {
      if (curArticle.children.length > 0) {
        curArticle.children[curArticle.children.length - 1].end = endPos;
      }
      curArticle.end = endPos;
      curArticle = null;
    }
  };

  for (let i = 0; i < lines.length; i += 1) {
    const line = lines[i];
    const trimmed = line.trim();
    const lineStart = offset;
    const lineEnd = offset + line.length;
    offset = lineEnd + 1;

    if (!trimmed) continue;

    if (reChapter.test(trimmed) || reAppendix.test(trimmed)) {
      closeArticle(lineStart);
      if (curSection) curSection.end = lineStart;
      if (curChapter) curChapter.end = lineStart;
      curSection = null;
      curChapter = {
        id: `chap-${lineStart}`,
        kind: reAppendix.test(trimmed) ? 'appendix' : 'chapter',
        label: trimmed,
        start: lineStart,
        end: text.length,
        children: [],
      };
      roots.push(curChapter);
      continue;
    }

    if (reSection.test(trimmed)) {
      closeArticle(lineStart);
      if (curSection) curSection.end = lineStart;
      curSection = {
        id: `sec-${lineStart}`,
        kind: 'section',
        label: trimmed,
        start: lineStart,
        end: text.length,
        children: [],
      };
      if (curChapter) {
        curChapter.children.push(curSection);
      } else {
        roots.push(curSection);
      }
      continue;
    }

    if (reArticle.test(trimmed)) {
      closeArticle(lineStart);
      curArticle = {
        id: `art-${lineStart}`,
        kind: 'article',
        label: trimmed.length > 96 ? `${trimmed.slice(0, 94)}…` : trimmed,
        start: lineStart,
        end: text.length,
        children: [],
      };
      if (curSection) {
        curSection.children.push(curArticle);
      } else if (curChapter) {
        curChapter.children.push(curArticle);
      } else {
        roots.push(curArticle);
      }
      continue;
    }

    const mClause = trimmed.match(reClause);
    if (mClause && curArticle) {
      if (curArticle.children.length > 0) {
        curArticle.children[curArticle.children.length - 1].end = lineStart;
      }
      curArticle.children.push({
        id: `cls-${lineStart}`,
        kind: 'clause',
        label: `Khoản ${mClause[1]}: ${
          mClause[2].length > 72 ? `${mClause[2].slice(0, 70)}…` : mClause[2]
        }`,
        start: lineStart,
        end: text.length,
        children: [],
      });
    }
  }

  closeArticle(text.length);
  if (curSection) curSection.end = text.length;
  if (curChapter) curChapter.end = text.length;

  if (roots.length === 0) {
    roots.push({
      id: 'full-doc-0',
      kind: 'article',
      label: 'Toàn văn văn bản (không chia Điều)',
      start: 0,
      end: text.length,
      children: [],
    });
  }

  return roots;
}
