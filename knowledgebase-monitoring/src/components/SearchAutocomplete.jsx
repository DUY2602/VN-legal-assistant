import { useMemo, useState, useRef, useEffect } from 'react';
import { Search, Layers, FileText, BookOpen, AlertTriangle, X } from 'lucide-react';
import { searchKnowledgeBase } from '../utils/graphData';

export default function SearchAutocomplete({
  snapshot,
  query,
  onQueryChange,
  onSelectShelf,
  onSelectDocument,
  onSelectProvision,
}) {
  const [open, setOpen] = useState(false);
  const boxRef = useRef(null);

  useEffect(() => {
    const onDocClick = (e) => {
      if (boxRef.current && !boxRef.current.contains(e.target)) {
        setOpen(false);
      }
    };
    document.addEventListener('mousedown', onDocClick);
    return () => document.removeEventListener('mousedown', onDocClick);
  }, []);

  const results = useMemo(
    () => searchKnowledgeBase(snapshot, query),
    [snapshot, query],
  );

  const showDropdown = open && query.trim().length >= 2;

  return (
    <div ref={boxRef} className="relative min-w-[220px] flex-1 sm:max-w-md">
      <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
      <input
        id="kb-search-input"
        type="search"
        value={query}
        onFocus={() => setOpen(true)}
        onChange={(e) => {
          onQueryChange(e.target.value);
          setOpen(true);
        }}
        placeholder="Tìm kệ, văn bản, điều khoản (có dấu / không dấu)..."
        className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pr-8 pl-9 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
        aria-label="Tìm kệ, văn bản, điều khoản"
      />
      {query && (
        <button
          type="button"
          onClick={() => {
            onQueryChange('');
            setOpen(false);
          }}
          className="absolute top-1/2 right-2 -translate-y-1/2 rounded p-0.5 text-slate-400 hover:text-slate-700"
          aria-label="Xóa từ khóa"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      )}

      {showDropdown && (
        <div
          id="kb-search-dropdown"
          className="absolute top-full left-0 z-50 mt-1.5 max-h-[70vh] w-full min-w-[300px] overflow-y-auto rounded-xl border border-slate-200 bg-white shadow-2xl sm:w-[460px]"
        >
          {results.total === 0 ? (
            <div className="p-4 text-xs text-slate-600">
              <div className="flex items-start gap-2 text-amber-700">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0" />
                <div>
                  <p className="font-semibold">
                    Không tìm thấy căn cứ khớp trong 211 văn bản chính thức.
                  </p>
                  <p className="mt-1 text-[11px] text-slate-500">
                    Lưu ý: Tìm kiếm & cổng báo thiếu căn cứ hiện ở mức kiểm tra
                    khói; 24 văn bản tồn đọng không nằm trong kết quả.
                  </p>
                </div>
              </div>
            </div>
          ) : (
            <div className="divide-y divide-slate-100">
              {results.shelves.length > 0 && (
                <div className="p-2">
                  <p className="px-2 py-1 text-[10px] font-bold tracking-wider text-slate-400 uppercase">
                    Kệ tri thức ({results.shelves.length})
                  </p>
                  {results.shelves.map((c) => (
                    <button
                      key={c.cluster_id}
                      type="button"
                      onClick={() => {
                        onSelectShelf(c);
                        setOpen(false);
                      }}
                      className="flex w-full items-start gap-2 rounded-lg px-2.5 py-2 text-left text-xs hover:bg-indigo-50"
                    >
                      <Layers className="mt-0.5 h-3.5 w-3.5 shrink-0 text-indigo-600" />
                      <div className="min-w-0 flex-1">
                        <p className="truncate font-semibold text-slate-900">
                          {c.topic_name}
                        </p>
                        <p className="text-[11px] text-slate-500">
                          {c.level === 'overflow_parent'
                            ? 'Kệ cha'
                            : c.level === 'compartment'
                              ? 'Ngăn con'
                              : 'Kệ thường'}{' '}
                          · {c.member_count} điều khoản
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              )}

              {results.documents.length > 0 && (
                <div className="p-2">
                  <p className="px-2 py-1 text-[10px] font-bold tracking-wider text-slate-400 uppercase">
                    Văn bản chính thức ({results.documents.length})
                  </p>
                  {results.documents.map((d) => (
                    <button
                      key={d.vbpl_id}
                      type="button"
                      onClick={() => {
                        onSelectDocument(d);
                        setOpen(false);
                      }}
                      className="flex w-full items-start gap-2 rounded-lg px-2.5 py-2 text-left text-xs hover:bg-emerald-50"
                    >
                      <FileText className="mt-0.5 h-3.5 w-3.5 shrink-0 text-emerald-600" />
                      <div className="min-w-0 flex-1">
                        <p className="font-semibold text-slate-900">
                          {d.so_ky_hieu}
                        </p>
                        <p className="line-clamp-1 text-[11px] text-slate-500">
                          {d.title}
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              )}

              {results.provisions.length > 0 && (
                <div className="p-2">
                  <p className="px-2 py-1 text-[10px] font-bold tracking-wider text-slate-400 uppercase">
                    Điều khoản ({results.provisions.length})
                  </p>
                  {results.provisions.map((p) => (
                    <button
                      key={p.node_id}
                      type="button"
                      onClick={() => {
                        onSelectProvision(p);
                        setOpen(false);
                      }}
                      className="flex w-full items-start gap-2 rounded-lg px-2.5 py-2 text-left text-xs hover:bg-amber-50"
                    >
                      <BookOpen className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                      <div className="min-w-0 flex-1">
                        <p className="font-semibold text-slate-900">
                          {p.so_ky_hieu} — {p.label}
                        </p>
                        <p className="line-clamp-1 text-[11px] text-slate-500">
                          {p.topic_name}
                        </p>
                      </div>
                    </button>
                  ))}
                </div>
              )}
            </div>
          )}

          <div className="border-t border-slate-100 bg-slate-50 px-3 py-2 text-[11px] text-slate-500">
            Kiểm tra khói (tìm kiếm & báo thiếu căn cứ) · 12 kệ lớn nhất chờ
            nhóm duyệt · 0 văn bản tồn đọng.
          </div>
        </div>
      )}
    </div>
  );
}
