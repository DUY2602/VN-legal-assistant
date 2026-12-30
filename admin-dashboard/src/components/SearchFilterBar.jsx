import { useEffect, useRef, useState } from 'react';
import { Search, X, List, GitFork, AlertCircle, Scale, Landmark, FileText } from 'lucide-react';
import { suggestDocuments } from '../services/adminApi';

function TypeIcon({ type }) {
  const t = String(type || '').toLowerCase();
  if (t.includes('luật')) return <Scale className="h-3.5 w-3.5 shrink-0 text-indigo-600" />;
  if (t.includes('nghị')) return <Landmark className="h-3.5 w-3.5 shrink-0 text-emerald-600" />;
  return <FileText className="h-3.5 w-3.5 shrink-0 text-slate-500" />;
}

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
  const [inputFocused, setInputFocused] = useState(false);
  const [isCompact, setIsCompact] = useState(false);
  const abortRef = useRef(null);
  const boxRef = useRef(null);
  const suppressNextSugRef = useRef(false);

  useEffect(() => {
    const onScroll = () => setIsCompact(window.scrollY > 80);
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useEffect(() => {
    const onDocClick = (e) => {
      if (boxRef.current && !boxRef.current.contains(e.target)) setSugOpen(false);
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  useEffect(() => {
    const q = query.trim();
    if (suppressNextSugRef.current) {
      suppressNextSugRef.current = false;
      if (abortRef.current) abortRef.current.abort();
      setSugOpen(false);
      setSugLoading(false);
      return;
    }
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
      className={`sticky top-14 z-20 rounded-full border border-slate-200 bg-white/95 shadow-xs backdrop-blur-xs transition-[padding,box-shadow] duration-200 lg:top-2 ${
        isCompact ? 'px-2.5 py-1.5' : 'p-2'
      }`}
    >
      <div className="flex flex-col gap-2 lg:flex-row lg:items-center">
        <div
          className={`relative flex-1 rounded-full transition-all duration-200 ${
            inputFocused ? 'bg-white shadow-sm ring-1 ring-slate-200' : 'bg-transparent hover:bg-white/60'
          }`}
        >
          <input
            type="text"
            value={query}
            onFocus={() => {
              setInputFocused(true);
              if (query.trim()) setSugOpen(true);
            }}
            onBlur={() => setInputFocused(false)}
            onKeyDown={(e) => {
              if (e.key === 'Escape') setSugOpen(false);
            }}
            onChange={(e) => onQueryChange(e.target.value)}
            placeholder="Tìm số hiệu hoặc từ khóa (có/không dấu)..."
            className="w-full rounded-full bg-transparent py-2 pr-28 pl-4 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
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
              className="absolute top-1/2 right-20 -translate-y-1/2 rounded-full p-1 text-slate-400 hover:bg-slate-200 hover:text-slate-700"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
          <button
            type="button"
            onClick={() => query.trim() && setSugOpen(true)}
            aria-label="Tìm kiếm"
            className={`absolute top-1/2 right-1 inline-flex -translate-y-1/2 items-center gap-1.5 rounded-full bg-indigo-900 text-xs font-semibold text-white transition-all duration-200 hover:bg-indigo-800 ${
              inputFocused ? 'px-3.5 py-1.5' : 'p-2'
            }`}
          >
            <Search className="h-3.5 w-3.5 shrink-0" />
            {inputFocused && <span>Tìm</span>}
          </button>

          {sugOpen && query.trim() && (
            <div className="absolute right-0 left-0 mt-2 min-h-[120px] overflow-hidden rounded-xl border border-slate-200 bg-white shadow-lg">
              {sugLoading && (
                <div className="flex h-[120px] items-center justify-center gap-1.5 text-xs text-slate-500">
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-500 [animation-delay:-0.2s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-500 [animation-delay:-0.1s]" />
                  <span className="h-1.5 w-1.5 animate-bounce rounded-full bg-indigo-500" />
                </div>
              )}
              {!sugLoading && sugError && (
                <div className="flex items-center gap-2 px-3 py-3 text-xs text-rose-700">
                  <AlertCircle className="h-3.5 w-3.5" />
                  {sugError}
                </div>
              )}
              {!sugLoading && !sugError && suggestions.length === 0 && (
                <div className="px-3 py-4 text-center text-xs text-slate-500">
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
                      suppressNextSugRef.current = true;
                      if (abortRef.current) abortRef.current.abort();
                      setSugOpen(false);
                      setSuggestions([]);
                      onSelectSuggestion?.(s);
                    }}
                    className="flex w-full items-start justify-between gap-3 border-b border-slate-100 px-3 py-2 text-left text-xs last:border-b-0 hover:bg-indigo-50"
                  >
                    <div className="flex min-w-0 items-start gap-2">
                      <span className="mt-0.5 rounded-md bg-slate-100 p-1">
                        <TypeIcon type={s.type} />
                      </span>
                      <div className="min-w-0">
                        <p className="font-semibold text-indigo-900">
                          {highlightVi(s.docNo, query)}
                        </p>
                        <p className="truncate text-slate-600">
                          {highlightVi(s.title, query)}
                        </p>
                      </div>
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
            {loading ? '...' : `Tìm thấy ${totalCount} văn bản`}
          </span>
          <div className="relative inline-grid grid-cols-2 rounded-lg border border-slate-200 bg-slate-50 p-0.5">
            <span
              aria-hidden="true"
              className="pointer-events-none absolute top-0.5 bottom-0.5 left-0.5 w-[calc((100%-0.25rem)/2)] rounded-md bg-white shadow-xs transition-transform duration-200 ease-[cubic-bezier(0.22,1,0.36,1)] motion-reduce:transition-none"
              style={{ transform: `translateX(${viewMode === 'graph' ? 100 : 0}%)` }}
            />
            <button
              type="button"
              onClick={() => onViewModeChange('list')}
              className={`relative z-10 inline-flex items-center justify-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition-colors motion-reduce:transition-none ${
                viewMode === 'list' ? 'text-indigo-900' : 'text-slate-600'
              }`}
            >
              <List className="h-3.5 w-3.5" />
              Danh sách
            </button>
            <button
              type="button"
              onClick={() => onViewModeChange('graph')}
              className={`relative z-10 inline-flex items-center justify-center gap-1 rounded-md px-2.5 py-1 text-xs font-medium transition-colors motion-reduce:transition-none ${
                viewMode === 'graph' ? 'text-indigo-900' : 'text-slate-600'
              }`}
            >
              <GitFork className="h-3.5 w-3.5" />
              Quan hệ
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
