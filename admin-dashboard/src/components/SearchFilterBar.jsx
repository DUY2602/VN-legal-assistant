import { useEffect, useRef, useState } from 'react';
import { Search, X, List, GitFork, Loader2, AlertCircle } from 'lucide-react';
import { suggestDocuments } from '../services/adminApi';

/** Fold Vietnamese accents keeping 1:1 character index alignment where possible. */
export function foldVi(text) {
  return String(text || '')
    .toLowerCase()
    .normalize('NFD')
    .replace(/[\u0300-\u036f]/g, '')
    .replace(/đ/g, 'd');
}

/** Highlight matching substring on original accented Vietnamese text. */
export function highlightVi(text, query) {
  const src = String(text || '');
  const qf = foldVi(query).trim();
  if (!qf) return src;
  const sf = foldVi(src);
  const idx = sf.indexOf(qf);
  if (idx === -1) return src;
  return (
    <>
      {src.slice(0, idx)}
      <mark className="rounded bg-amber-100 px-0.5 font-semibold text-slate-900">
        {src.slice(idx, idx + qf.length)}
      </mark>
      {src.slice(idx + qf.length)}
    </>
  );
}

const STATUS_OPTIONS = [
  { value: '', label: 'Tất cả hiệu lực' },
  { value: 'Còn hiệu lực', label: 'Còn hiệu lực' },
  { value: 'Hết hiệu lực', label: 'Hết hiệu lực' },
  { value: 'Chưa xác định', label: 'Chưa xác định' },
];

export default function SearchFilterBar({
  query,
  onQueryChange,
  status,
  onStatusChange,
  type,
  onTypeChange,
  typeOptions = [],
  totalCount,
  loading,
  viewMode,
  onViewModeChange,
  onSelectSuggestion,
}) {
  const [suggestions, setSuggestions] = useState([]);
  const [sugOpen, setSugOpen] = useState(false);
  const [sugLoading, setSugLoading] = useState(false);
  const [sugError, setSugError] = useState(null);
  const abortRef = useRef(null);
  const boxRef = useRef(null);

  useEffect(() => {
    const onDocClick = (e) => {
      if (boxRef.current && !boxRef.current.contains(e.target)) setSugOpen(false);
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  useEffect(() => {
    const q = query.trim();
    if (!q) {
      if (abortRef.current) abortRef.current.abort();
      setSuggestions([]);
      setSugError(null);
      setSugLoading(false);
      return;
    }
    const timer = setTimeout(async () => {
      if (abortRef.current) abortRef.current.abort();
      const ctrl = new AbortController();
      abortRef.current = ctrl;
      setSugLoading(true);
      setSugError(null);
      try {
        const res = await suggestDocuments(q, 6, { signal: ctrl.signal });
        setSuggestions(res.items || []);
        setSugOpen(true);
      } catch (err) {
        if (err.name === 'AbortError') return;
        setSugError(err.message || 'Lỗi tải gợi ý');
        setSuggestions([]);
        setSugOpen(true);
      } finally {
        if (!ctrl.signal.aborted) setSugLoading(false);
      }
    }, 150);
    return () => clearTimeout(timer);
  }, [query]);

  return (
    <div
      ref={boxRef}
      className="sticky top-16 z-10 rounded-xl border border-slate-200 bg-white/95 p-3 shadow-xs backdrop-blur-xs"
    >
      <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            type="text"
            value={query}
            onFocus={() => query.trim() && setSugOpen(true)}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Tìm số hiệu hoặc từ khóa (có/không dấu)..."
            className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pr-9 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
          />
          {query && (
            <button
              type="button"
              onClick={() => {
                onQueryChange('');
                setSuggestions([]);
                setSugOpen(false);
              }}
              aria-label="Xóa tìm kiếm"
              className="absolute top-1/2 right-2.5 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:bg-slate-200 hover:text-slate-700"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}

          {sugOpen && query.trim() && (
            <div className="absolute right-0 left-0 mt-1.5 overflow-hidden rounded-lg border border-slate-200 bg-white shadow-lg">
              {sugLoading && (
                <div className="flex items-center gap-2 px-3 py-2.5 text-xs text-slate-500">
                  <Loader2 className="h-3.5 w-3.5 animate-spin" />
                  Đang tìm gợi ý...
                </div>
              )}
              {!sugLoading && sugError && (
                <div className="flex items-center gap-2 px-3 py-2.5 text-xs text-rose-700">
                  <AlertCircle className="h-3.5 w-3.5" />
                  {sugError}
                </div>
              )}
              {!sugLoading && !sugError && suggestions.length === 0 && (
                <div className="px-3 py-2.5 text-xs text-slate-500">
                  Không tìm thấy gợi ý phù hợp.
                </div>
              )}
              {!sugLoading &&
                !sugError &&
                suggestions.map((s) => (
                  <button
                    key={s.id}
                    type="button"
                    onClick={() => {
                      setSugOpen(false);
                      onSelectSuggestion?.(s);
                    }}
                    className="flex w-full items-start justify-between gap-3 border-b border-slate-100 px-3 py-2 text-left text-xs last:border-b-0 hover:bg-indigo-50"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-indigo-900">
                        {highlightVi(s.docNo, query)}
                      </p>
                      <p className="truncate text-slate-600">
                        {highlightVi(s.title, query)}
                      </p>
                    </div>
                    <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600">
                      {s.type}
                    </span>
                  </button>
                ))}
            </div>
          )}
        </div>

        <select
          value={status}
          onChange={(e) => onStatusChange(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:bg-white focus:outline-none"
        >
          {STATUS_OPTIONS.map((o) => (
            <option key={o.value} value={o.value}>
              {o.label}
            </option>
          ))}
        </select>

        <select
          value={type}
          onChange={(e) => onTypeChange(e.target.value)}
          className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-2 text-xs font-medium text-slate-700 focus:border-indigo-500 focus:bg-white focus:outline-none"
        >
          <option value="">Tất cả loại</option>
          {typeOptions.map((t) => (
            <option key={t} value={t}>
              {t}
            </option>
          ))}
        </select>

        <div className="flex items-center justify-between gap-2 lg:justify-end">
          <span className="rounded-full bg-indigo-50 px-2.5 py-1 text-xs font-semibold text-indigo-800 tabular-nums">
            {loading ? '...' : `${totalCount} văn bản`}
          </span>
          <div className="inline-flex rounded-lg border border-slate-200 bg-slate-50 p-0.5">
            <button
              type="button"
              onClick={() => onViewModeChange('list')}
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
                viewMode === 'list' ? 'bg-white text-indigo-900 shadow-xs' : 'text-slate-600'
              }`}
            >
              <List className="h-3.5 w-3.5" />
              Danh sách
            </button>
            <button
              type="button"
              onClick={() => onViewModeChange('graph')}
              className={`inline-flex items-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium ${
                viewMode === 'graph' ? 'bg-white text-indigo-900 shadow-xs' : 'text-slate-600'
              }`}
            >
              <GitFork className="h-3.5 w-3.5" />
              Đồ thị
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
