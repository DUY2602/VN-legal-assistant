import { useCallback, useEffect, useState } from 'react';
import { GitFork, Trash2, AlertCircle } from 'lucide-react';
import SearchFilterBar from './SearchFilterBar';
import RelationGraphPanel from './RelationGraphPanel';
import { fetchDocuments, deleteDocument } from '../services/adminApi';

export default function LawsPageLive({ typeOptions = [], onNotify }) {
  const [query, setQuery] = useState('');
  const [status, setStatus] = useState('');
  const [type, setType] = useState('');
  const [viewMode, setViewMode] = useState('list');

  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [selectedDoc, setSelectedDoc] = useState(null);
  const [hoveredId, setHoveredId] = useState(null);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchDocuments({ q: query, status, type, page: 1, page_size: 50 });
      setItems(res.items || []);
      setTotal(res.total ?? 0);
    } catch (err) {
      setError(err.message || 'Không tải được danh sách văn bản.');
      setItems([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [query, status, type]);

  useEffect(() => {
    const t = setTimeout(loadDocs, 150);
    return () => clearTimeout(t);
  }, [loadDocs]);

  const handleSoftDelete = async (doc) => {
    try {
      await deleteDocument(doc.id);
      onNotify?.(`Đã gỡ mềm ${doc.docNo} (có thể khôi phục)`, 'success');
      loadDocs();
    } catch (err) {
      onNotify?.(`Không thể gỡ mềm: ${err.message}`, 'error');
    }
  };

  return (
    <div className="space-y-4">
      <SearchFilterBar
        query={query}
        onQueryChange={setQuery}
        status={status}
        onStatusChange={setStatus}
        type={type}
        onTypeChange={setType}
        typeOptions={typeOptions}
        totalCount={total}
        loading={loading}
        viewMode={viewMode}
        onViewModeChange={setViewMode}
        onSelectSuggestion={(s) => {
          setQuery(s.docNo);
          setSelectedDoc(s);
        }}
      />

      {error && (
        <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800">
          <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
          <span>{error}</span>
        </div>
      )}

      <div className={viewMode === 'graph' ? 'grid grid-cols-1 gap-4 lg:grid-cols-2' : ''}>
        <div className="space-y-2.5">
          {loading && (
            <div className="space-y-2.5">
              {[1, 2, 3].map((k) => (
                <div key={k} className="h-20 animate-pulse rounded-xl border border-slate-200 bg-slate-100" />
              ))}
            </div>
          )}

          {!loading && !error && items.length === 0 && (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
              Không có văn bản nào khớp bộ lọc hiện tại.
            </div>
          )}

          {!loading &&
            items.map((doc) => (
              <div
                key={doc.id}
                tabIndex={0}
                onMouseEnter={() => setHoveredId(doc.id)}
                onMouseLeave={() => setHoveredId(null)}
                onClick={() => setSelectedDoc(doc)}
                className={`group cursor-pointer rounded-xl border bg-white p-4 shadow-xs transition-all hover:border-indigo-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400 ${
                  selectedDoc?.id === doc.id ? 'border-indigo-400 ring-1 ring-indigo-200' : 'border-slate-200'
                }`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-indigo-900">{doc.docNo}</span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                        {doc.type}
                      </span>
                      <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2 py-0.5 text-[11px] font-medium text-emerald-700">
                        {doc.status}
                      </span>
                    </div>
                    <p className="mt-1 line-clamp-2 text-xs text-slate-700">{doc.title}</p>
                    {doc.agency && <p className="mt-1 text-[11px] text-slate-400">{doc.agency}</p>}
                  </div>

                  <div className="flex shrink-0 items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedDoc(doc);
                        setViewMode('graph');
                      }}
                      title="Xem quan hệ"
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-indigo-50 hover:text-indigo-700"
                    >
                      <GitFork className="h-4 w-4" />
                    </button>
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        handleSoftDelete(doc);
                      }}
                      title="Gỡ mềm"
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700"
                    >
                      <Trash2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </div>
            ))}
        </div>

        {viewMode === 'graph' && (
          <div className="lg:sticky lg:top-36 lg:self-start">
            <RelationGraphPanel selectedDoc={selectedDoc} hoveredId={hoveredId} />
          </div>
        )}
      </div>
    </div>
  );
}
