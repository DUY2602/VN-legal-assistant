import { useCallback, useEffect, useRef, useState } from 'react';
import { GitFork, Trash2, AlertCircle, Plus, Pencil, RotateCcw, Eye } from 'lucide-react';
import SearchFilterBar from './SearchFilterBar';
import RelationGraphPanel from './RelationGraphPanel';
import DocumentFormModal from './DocumentFormModal';
import DocumentViewerModal from './DocumentViewerModal';
import { CardListSkeleton } from './Skeletons';
import { fetchDocuments, createDocument, updateDocument, deleteDocument, restoreDocument } from '../services/adminApi';

export default function LawsPageLive({
  initialQuery = '',
  initialTarget = null,
  onConsumeTarget,
  typeOptions = [],
  readOnly = false,
  onNotify,
}) {
  const [query, setQuery] = useState(initialQuery);
  useEffect(() => {
    if (initialQuery) setQuery(initialQuery);
  }, [initialQuery]);

  useEffect(() => {
    if (!initialTarget?.docCode) return;
    setViewingDoc({ id: initialTarget.docCode, docNo: initialTarget.docCode });
    onConsumeTarget?.();
  }, [initialTarget, onConsumeTarget]);
  const [status, setStatus] = useState('');
  const [type, setType] = useState('');
  const [includeDeleted, setIncludeDeleted] = useState(false);
  const [hasRelationsOnly, setHasRelationsOnly] = useState(false);
  const [page, setPage] = useState(1);
  const [pageDir, setPageDir] = useState('next');
  const PAGE_SIZE = 25;
  const [viewMode, setViewMode] = useState('list');

  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState(null);

  const [selectedDoc, setSelectedDoc] = useState(null);
  const [docHistory, setDocHistory] = useState([]);
  const [hoveredId, setHoveredId] = useState(null);
  const [modalOpen, setModalOpen] = useState(false);
  const [editingDoc, setEditingDoc] = useState(null);
  const [viewingDoc, setViewingDoc] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const cardRefs = useRef({});
  const pageByIdRef = useRef(new Map());
  const indexWarmKeyRef = useRef('');

  const scrollToCard = useCallback((docId) => {
    const el = docId ? cardRefs.current[docId] : null;
    if (el && typeof el.scrollIntoView === 'function') {
      el.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, []);

  const focusDocFromGraph = useCallback(async (targetDoc) => {
    if (!targetDoc?.id) return;
    setSelectedDoc(targetDoc);
    if (items.some((it) => it.id === targetDoc.id)) {
      requestAnimationFrame(() => scrollToCard(targetDoc.id));
      return;
    }

    const findIndexInList = async (filters) => {
      const scanSize = 100;
      const first = await fetchDocuments({ ...filters, page: 1, page_size: scanSize });
      const all = [...(first.items || [])];
      const tot = first.total ?? all.length;
      const totalScanPages = Math.ceil(tot / scanSize);
      for (let sp = 2; sp <= totalScanPages; sp += 1) {
        const next = await fetchDocuments({ ...filters, page: sp, page_size: scanSize });
        all.push(...(next.items || []));
      }
      return all.findIndex((it) => it.id === targetDoc.id);
    };

    const cachedPage = pageByIdRef.current.get(targetDoc.id);
    if (cachedPage && cachedPage !== page) {
      setPage(cachedPage);
      return;
    }

    try {
      const curFilters = {
        q: query,
        status,
        type,
        include_deleted: includeDeleted,
        has_relations: hasRelationsOnly,
      };
      let idx = await findIndexInList(curFilters);
      if (idx >= 0) {
        setPage(Math.floor(idx / PAGE_SIZE) + 1);
        return;
      }
      const hadFilters = Boolean(status || type || hasRelationsOnly);
      if (hadFilters) {
        idx = await findIndexInList({
          q: query,
          status: '',
          type: '',
          include_deleted: includeDeleted,
          has_relations: false,
        });
        if (idx >= 0) {
          setStatus('');
          setType('');
          setHasRelationsOnly(false);
          setPage(Math.floor(idx / PAGE_SIZE) + 1);
          onNotify?.(`Đã bỏ bộ lọc để hiện ${targetDoc.docNo || 'văn bản'}`, 'info');
          return;
        }
      }
      onNotify?.(`Không tìm thấy ${targetDoc.docNo || 'văn bản'} trong danh sách hiện tại.`, 'warning');
    } catch {
      onNotify?.(`Không thể định vị trang của ${targetDoc.docNo || 'văn bản'}.`, 'error');
    }
  }, [items, scrollToCard, query, status, type, includeDeleted, hasRelationsOnly, onNotify]);

  useEffect(() => {
    if (selectedDoc?.id && items.some((it) => it.id === selectedDoc.id)) {
      const raf = requestAnimationFrame(() => scrollToCard(selectedDoc.id));
      return () => cancelAnimationFrame(raf);
    }
    return undefined;
  }, [viewMode, selectedDoc?.id, items, scrollToCard]);

  const loadDocs = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const res = await fetchDocuments({
        q: query,
        status,
        type,
        include_deleted: includeDeleted,
        has_relations: hasRelationsOnly,
        page,
        page_size: PAGE_SIZE,
      });
      setItems(res.items || []);
      setTotal(res.total ?? 0);
      const tot = res.total ?? 0;
      for (const it of res.items || []) {
        pageByIdRef.current.set(it.id, page);
      }
      const filterKey = `${query}|${status}|${type}|${includeDeleted}|${hasRelationsOnly}`;
      if (tot > PAGE_SIZE && indexWarmKeyRef.current !== filterKey) {
        indexWarmKeyRef.current = filterKey;
        const nextMap = new Map();
        const scanSize = 100;
        const scanPages = Math.ceil(tot / scanSize);
        Promise.all(
          Array.from({ length: scanPages }, (_, i) =>
            fetchDocuments({
              q: query,
              status,
              type,
              include_deleted: includeDeleted,
              has_relations: hasRelationsOnly,
              page: i + 1,
              page_size: scanSize,
            })
          )
        )
          .then((pages) => {
            if (indexWarmKeyRef.current !== filterKey) return;
            let idx = 0;
            for (const pRes of pages) {
              for (const it of pRes.items || []) {
                nextMap.set(it.id, Math.floor(idx / PAGE_SIZE) + 1);
                idx += 1;
              }
            }
            pageByIdRef.current = nextMap;
          })
          .catch(() => {});
      }
      if (page * PAGE_SIZE < tot) {
        fetchDocuments({
          q: query,
          status,
          type,
          include_deleted: includeDeleted,
          has_relations: hasRelationsOnly,
          page: page + 1,
          page_size: PAGE_SIZE,
        }).catch(() => {});
      }
    } catch (err) {
      setError(err.message || 'Không tải được danh sách văn bản.');
      setItems([]);
      setTotal(0);
    } finally {
      setLoading(false);
    }
  }, [query, status, type, includeDeleted, hasRelationsOnly, page]);

  useEffect(() => {
    setPage(1);
  }, [query, status, type, includeDeleted, hasRelationsOnly]);

  useEffect(() => {
    const t = setTimeout(loadDocs, 150);
    return () => clearTimeout(t);
  }, [loadDocs]);

  const handleSave = async (payload, isEdit) => {
    setSubmitting(true);
    try {
      const res = isEdit
        ? await updateDocument(editingDoc.id, payload)
        : await createDocument(payload);
      const kbv = res?.cache_invalidation?.kb_version;
      const neoMsg = res?.neo4j?.synced ? 'Neo4j OK' : 'Neo4j bỏ qua';
      onNotify?.(
        `${isEdit ? 'Đã cập nhật' : 'Đã thêm'} ${payload.so_ky_hieu} (${neoMsg}, reindex=${res.reindex_status}, kb_v=${kbv ?? '-'})`,
        res?.neo4j?.synced ? 'success' : 'warning'
      );
      setModalOpen(false);
      setEditingDoc(null);
      loadDocs();
    } catch (err) {
      onNotify?.(`Lưu thất bại: ${err.message}`, 'error');
    } finally {
      setSubmitting(false);
    }
  };

  const handleSoftDelete = async (doc) => {
    if (!window.confirm(`Ẩn văn bản ${doc.docNo}? Bạn vẫn có thể khôi phục sau.`)) return;
    try {
      const res = await deleteDocument(doc.id);
      onNotify?.(`Đã ẩn ${doc.docNo} (khôi phục được, kb_v=${res?.cache_invalidation?.kb_version ?? '-'})`, 'success');
      loadDocs();
    } catch (err) {
      onNotify?.(`Không thể ẩn văn bản: ${err.message}`, 'error');
    }
  };

  const handleRestore = async (doc) => {
    try {
      const res = await restoreDocument(doc.id);
      onNotify?.(`Đã khôi phục ${doc.docNo} (kb_v=${res?.cache_invalidation?.kb_version ?? '-'})`, 'success');
      loadDocs();
    } catch (err) {
      onNotify?.(`Không thể khôi phục: ${err.message}`, 'error');
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-end gap-2.5">
        <div className="inline-flex flex-wrap items-center divide-y divide-slate-200 overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs sm:flex-nowrap sm:divide-x sm:divide-y-0">
          {!readOnly && (
            <button
              type="button"
              role="switch"
              aria-checked={includeDeleted}
              onClick={() => setIncludeDeleted((prev) => !prev)}
              className="inline-flex items-center gap-2.5 px-3.5 py-2 text-xs whitespace-nowrap transition-colors hover:!scale-100 hover:bg-slate-50 focus-visible:z-10 focus-visible:ring-2 focus-visible:ring-amber-500/50 focus-visible:outline-none motion-reduce:transition-none"
            >
              <span
                aria-hidden="true"
                className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full p-0.5 transition-colors duration-200 motion-reduce:transition-none ${
                  includeDeleted ? 'bg-amber-500' : 'bg-slate-200'
                }`}
              >
                <span
                  className={`pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow-xs transition-transform duration-200 ease-out motion-reduce:transition-none ${
                    includeDeleted ? 'translate-x-4' : 'translate-x-0'
                  }`}
                />
              </span>
              <span className={includeDeleted ? 'font-semibold text-amber-800' : 'font-medium text-slate-600'}>
                Hiện văn bản đã ẩn
              </span>
            </button>
          )}
          <button
            type="button"
            role="switch"
            aria-checked={hasRelationsOnly}
            onClick={() => setHasRelationsOnly((prev) => !prev)}
            className="inline-flex items-center gap-2.5 px-3.5 py-2 text-xs whitespace-nowrap transition-colors hover:!scale-100 hover:bg-slate-50 focus-visible:z-10 focus-visible:ring-2 focus-visible:ring-teal-500/50 focus-visible:outline-none motion-reduce:transition-none"
          >
            <span
              aria-hidden="true"
              className={`relative inline-flex h-5 w-9 shrink-0 items-center rounded-full p-0.5 transition-colors duration-200 motion-reduce:transition-none ${
                hasRelationsOnly ? 'bg-teal-600' : 'bg-slate-200'
              }`}
            >
              <span
                className={`pointer-events-none inline-block h-4 w-4 rounded-full bg-white shadow-xs transition-transform duration-200 ease-out motion-reduce:transition-none ${
                  hasRelationsOnly ? 'translate-x-4' : 'translate-x-0'
                }`}
              />
            </span>
            <span className={hasRelationsOnly ? 'font-semibold text-teal-800' : 'font-medium text-slate-600'}>
              Chỉ hiện văn bản có quan hệ
            </span>
          </button>
        </div>
        {!readOnly && (
          <button
            type="button"
            onClick={() => {
              setEditingDoc(null);
              setModalOpen(true);
            }}
            className="inline-flex items-center gap-1.5 rounded-lg bg-slate-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Thêm văn bản
          </button>
        )}
      </div>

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
        <div
          className={
            viewMode === 'graph'
              ? 'space-y-2.5 lg:max-h-[calc(100vh-14rem)] lg:overflow-y-auto lg:overscroll-contain lg:pr-1'
              : 'space-y-2.5'
          }
        >
          {loading && <CardListSkeleton rows={5} />}

          {!loading && !error && items.length === 0 && (
            <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
              Không có văn bản nào khớp bộ lọc hiện tại.
            </div>
          )}

          {!loading && items.length > 0 && (
            <div
              key={`${page}-${pageDir}`}
              className={`space-y-2.5 ${pageDir === 'prev' ? 'animate-slide-left' : 'animate-slide-right'}`}
            >
            {items.map((doc) => (
              <div
                key={doc.id}
                ref={(el) => {
                  if (el) cardRefs.current[doc.id] = el;
                  else delete cardRefs.current[doc.id];
                }}
                tabIndex={0}
                onMouseEnter={() => setHoveredId(doc.id)}
                onMouseLeave={() => setHoveredId(null)}
                onClick={() => {
                  setSelectedDoc(doc);
                  if (viewMode === 'list') setViewingDoc(doc);
                }}
                className={`card-hover-lift group cursor-pointer rounded-xl border p-4 shadow-xs hover:border-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-500 ${
                  selectedDoc?.id === doc.id
                    ? 'border-slate-600 bg-slate-100/30 ring-2 ring-slate-300'
                    : 'border-slate-200 bg-white'
                } ${doc.isDeleted ? 'opacity-65' : ''}`}
              >
                <div className="flex items-start justify-between gap-3">
                  <div className="min-w-0">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="text-sm font-bold text-slate-900">{doc.docNo}</span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                        {doc.type}
                      </span>
                      <span
                        className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                          String(doc.status || '').toLowerCase().includes('còn hiệu lực')
                            ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                            : String(doc.status || '').toLowerCase().includes('hết hiệu lực')
                              ? 'border-rose-200 bg-rose-50 text-rose-700'
                              : 'border-amber-200 bg-amber-50 text-amber-800'
                        }`}
                      >
                        {doc.status}
                      </span>
                      {(doc.relationCount || 0) > 0 ? (
                        <span className="inline-flex items-center gap-1 rounded-full border border-slate-300 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-900">
                          <GitFork className="h-3 w-3" />
                          {doc.relationCount} quan hệ
                        </span>
                      ) : (
                        <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-500">
                          Chưa có quan hệ
                        </span>
                      )}
                      {doc.isDeleted && (
                        <span className="rounded-full border border-rose-200 bg-rose-50 px-2 py-0.5 text-[11px] font-medium text-rose-700">
                          Đã ẩn
                        </span>
                      )}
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
                        setViewingDoc(doc);
                      }}
                      title="Xem toàn văn"
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                    >
                      <Eye className="h-4 w-4" />
                    </button>
                    {!readOnly && (
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          setEditingDoc(doc);
                          setModalOpen(true);
                        }}
                        title="Sửa thông tin"
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                      >
                        <Pencil className="h-4 w-4" />
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={(e) => {
                        e.stopPropagation();
                        setSelectedDoc(doc);
                        setViewMode('graph');
                      }}
                      title="Xem quan hệ"
                      className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                    >
                      <GitFork className="h-4 w-4" />
                    </button>
                    {!readOnly && (
                      doc.isDeleted ? (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleRestore(doc);
                          }}
                          title="Khôi phục"
                          className="rounded-lg p-1.5 text-emerald-600 hover:bg-emerald-50"
                        >
                          <RotateCcw className="h-4 w-4" />
                        </button>
                      ) : (
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            handleSoftDelete(doc);
                          }}
                          title="Ẩn văn bản"
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      )
                    )}
                  </div>
                </div>
              </div>
            ))}
          </div>
          )}
        </div>

        {viewMode === 'graph' && (
          <div className="lg:sticky lg:top-36 lg:max-h-[calc(100vh-14rem)] lg:self-start lg:overflow-y-auto lg:overscroll-contain">
            <RelationGraphPanel
              selectedDoc={selectedDoc}
              hoveredId={hoveredId}
              canGoBack={docHistory.length > 0}
              onBack={() => {
                setDocHistory((prev) => {
                  if (!prev.length) return prev;
                  const next = prev[prev.length - 1];
                  focusDocFromGraph(next);
                  return prev.slice(0, -1);
                });
              }}
              onSelectDoc={(targetDoc) => {
                if (!targetDoc?.id || targetDoc.id === selectedDoc?.id) return;
                if (selectedDoc?.id) {
                  setDocHistory((prev) => [...prev, selectedDoc]);
                }
                focusDocFromGraph(targetDoc);
              }}
            />
          </div>
        )}
      </div>

      {!loading && total > PAGE_SIZE && (
        <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600">
          <span className="tabular-nums">
            Trang <strong>{page}</strong> / <strong>{Math.max(1, Math.ceil(total / PAGE_SIZE))}</strong> · Tổng <strong>{total}</strong> văn bản
          </span>
          <div className="flex items-center gap-2">
            <button
              type="button"
              disabled={page <= 1}
              onClick={() => {
                setPageDir('prev');
                setPage((p) => Math.max(1, p - 1));
              }}
              className="rounded-lg border border-slate-200 px-3 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Trước
            </button>
            <button
              type="button"
              disabled={page >= Math.ceil(total / PAGE_SIZE)}
              onClick={() => {
                setPageDir('next');
                setPage((p) => p + 1);
              }}
              className="rounded-lg border border-slate-200 px-3 py-1 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Sau
            </button>
          </div>
        </div>
      )}

      <DocumentViewerModal
        open={Boolean(viewingDoc)}
        doc={viewingDoc}
        readOnly={readOnly}
        onSelectDoc={(targetDoc) => {
          if (!targetDoc?.id) return;
          focusDocFromGraph(targetDoc);
          setViewingDoc(targetDoc);
        }}
        onClose={() => {
          const anchorId = viewingDoc?.id || selectedDoc?.id;
          setViewingDoc(null);
          if (anchorId && items.some((it) => it.id === anchorId)) {
            requestAnimationFrame(() => scrollToCard(anchorId));
          }
        }}
        onNotify={onNotify}
      />

      <DocumentFormModal
        open={modalOpen}
        initialDoc={editingDoc}
        onClose={() => {
          setModalOpen(false);
          setEditingDoc(null);
        }}
        onSubmit={handleSave}
        submitting={submitting}
      />
    </div>
  );
}
