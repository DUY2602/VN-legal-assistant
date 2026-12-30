import { useEffect, useRef, useState } from 'react';
import {
  Loader2,
  AlertCircle,
  FileText,
  Bold,
  Italic,
  Underline,
  List,
  Undo2,
  Redo2,
  Save,
  Pencil,
  Eye,
  GitFork,
} from 'lucide-react';
import Modal from './Modal';
import RelationGraphPanel from './RelationGraphPanel';
import { TextSkeleton } from './Skeletons';
import { useSlidingPill } from './useSlidingPill';
import { fetchDocument, fetchDocumentGraph, updateDocumentContent } from '../services/adminApi';

export default function DocumentViewerModal({ open, doc, readOnly = false, onClose, onNotify, onSelectDoc }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  const [graphState, setGraphState] = useState({ loading: false, error: null, hasRelations: null });

  const [mode, setMode] = useState('view');
  const [summary, setSummary] = useState('');
  const [saving, setSaving] = useState(false);
  const [dirty, setDirty] = useState(false);
  const [fontSize, setFontSize] = useState('14px');
  const editorRef = useRef(null);
  const tabBarRef = useRef(null);
  const pillStyle = useSlidingPill(tabBarRef, mode);

  const loadGraphMeta = (docId, isCancelled = () => false) => {
    setGraphState({ loading: true, error: null, hasRelations: null });
    fetchDocumentGraph(docId)
      .then((res) => {
        if (isCancelled()) return;
        const has = Boolean(res?.available && (res.edges || []).length > 0);
        setGraphState({ loading: false, error: null, hasRelations: has });
      })
      .catch((err) => {
        if (isCancelled()) return;
        setGraphState({ loading: false, error: err.message || 'Lỗi tải quan hệ', hasRelations: null });
      });
  };

  useEffect(() => {
    if (!open || !doc?.id) {
      setDetail(null);
      setError(null);
      setGraphState({ loading: false, error: null, hasRelations: null });
      setMode('view');
      setDirty(false);
      setSummary('');
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
    setMode('view');
    setDirty(false);
    fetchDocument(doc.id)
      .then((res) => {
        if (!cancelled) setDetail(res);
      })
      .catch((err) => {
        if (!cancelled) setError(err.message || 'Không tải được toàn văn văn bản.');
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    loadGraphMeta(doc.id, () => cancelled);
    return () => {
      cancelled = true;
    };
  }, [open, doc?.id]);

  useEffect(() => {
    if (!open) return undefined;
    const prev = document.body.style.overflow;
    document.body.style.overflow = 'hidden';
    return () => {
      document.body.style.overflow = prev;
    };
  }, [open]);

  useEffect(() => {
    if (mode === 'edit' && editorRef.current && detail) {
      editorRef.current.textContent = detail.content || '';
      setDirty(false);
    }
  }, [mode, detail]);

  const handleClose = () => {
    if (dirty && !window.confirm('Nội dung chưa được lưu. Bạn có chắc muốn đóng không?')) {
      return;
    }
    setDirty(false);
    onClose?.();
  };

  const execCmd = (cmd, val = null) => {
    editorRef.current?.focus();
    document.execCommand(cmd, false, val);
    setDirty(true);
  };

  const handleSave = async () => {
    if (!doc?.id || !editorRef.current) return;
    setSaving(true);
    try {
      const res = await updateDocumentContent(doc.id, {
        content: editorRef.current.innerHTML,
        summary: summary.trim() || 'Chỉnh sửa nội dung',
      });
      setDetail((prev) => ({ ...(prev || {}), content: res.content, contentSha256: res.sha256 }));
      setDirty(false);
      setMode('view');
      const neoMsg = res?.neo4j?.synced ? 'Neo4j OK' : 'Neo4j bỏ qua';
      const kbv = res?.cache_invalidation?.kb_version ?? '-';
      onNotify?.(
        `Đã lưu phiên bản mới cho ${doc.docNo} (${neoMsg}, reindex=${res.reindex_status}, kb_v=${kbv})`,
        res?.neo4j?.synced ? 'success' : 'warning'
      );
    } catch (err) {
      onNotify?.(`Lưu nội dung thất bại: ${err.message}`, 'error');
    } finally {
      setSaving(false);
    }
  };

  const d = { ...(doc || {}), ...(detail || {}) };

  return (
    <Modal
      open={open}
      onClose={handleClose}
      title={d.docNo ? `Toàn văn: ${d.docNo}` : 'Xem toàn văn văn bản'}
      maxWidth="max-w-5xl"
    >
      <div className="flex h-[78vh] flex-col space-y-3 overflow-hidden">
        <div className="flex shrink-0 flex-wrap items-center justify-between gap-2">
          <div className="flex flex-wrap items-center gap-2 text-sm">
            {d.type && (
              <span className="rounded-full bg-slate-100 px-2.5 py-0.5 font-medium text-slate-700">
                {d.type}
              </span>
            )}
            {d.status && (
              <span className="rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 font-medium text-emerald-700">
                {d.status}
              </span>
            )}
            {d.agency && <span className="text-slate-500">· {d.agency}</span>}
          </div>

          <div ref={tabBarRef} className="relative inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1 text-sm">
            <span
              aria-hidden="true"
              className="pointer-events-none absolute top-1 bottom-1 left-0 rounded-md bg-white shadow-xs transition-[transform,width] duration-200 ease-out motion-reduce:transition-none"
              style={pillStyle}
            />
            <button
              type="button"
              data-tab-key="view"
              onClick={() => {
                if (dirty && !window.confirm('Nội dung chưa lưu. Chuyển về chế độ Xem?')) return;
                setDirty(false);
                setMode('view');
              }}
              className={`relative z-10 inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition-colors duration-150 motion-reduce:transition-none ${
                mode === 'view' ? 'text-slate-900' : 'text-slate-600 hover:text-slate-900'
              }`}
            >
              <Eye className="h-3.5 w-3.5" />
              Xem
            </button>
            {graphState.loading ? (
              <span className="relative z-10 px-2 py-1 text-[11px] text-slate-400">Đang tải quan hệ...</span>
            ) : graphState.error ? (
              <button
                type="button"
                onClick={() => doc?.id && loadGraphMeta(doc.id)}
                className="relative z-10 rounded-md px-2 py-1 text-[11px] font-medium text-rose-700 hover:bg-rose-50"
              >
                Thử lại quan hệ
              </button>
            ) : (graphState.hasRelations === true || (graphState.hasRelations === null && (d.relationCount || 0) > 0)) ? (
              <button
                type="button"
                data-tab-key="graph"
                onClick={() => {
                  if (dirty && !window.confirm('Nội dung chưa lưu. Chuyển sang Xem quan hệ?')) return;
                  setDirty(false);
                  setMode('graph');
                }}
                className={`relative z-10 inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition-colors duration-150 motion-reduce:transition-none ${
                  mode === 'graph' ? 'text-slate-900' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <GitFork className="h-3.5 w-3.5" />
                Xem quan hệ
              </button>
            ) : (
              <span className="relative z-10 px-2 py-1 text-[11px] text-slate-400">Chưa có quan hệ</span>
            )}
            {!readOnly && (
              <button
                type="button"
                data-tab-key="edit"
                onClick={() => setMode('edit')}
                disabled={loading || Boolean(error)}
                className={`relative z-10 inline-flex items-center gap-1 rounded-md px-2.5 py-1 font-medium transition-colors duration-150 motion-reduce:transition-none disabled:opacity-40 ${
                  mode === 'edit' ? 'text-slate-900' : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Pencil className="h-3.5 w-3.5" />
                Chỉnh sửa
              </button>
            )}
          </div>
        </div>

        {mode === 'view' && (
          <div className="animate-tab-swap grid shrink-0 grid-cols-1 gap-2 sm:grid-cols-3">
            {d.title && (
              <div className="rounded-lg border border-slate-200 bg-slate-50/70 px-3 py-1.5 sm:col-span-3">
                <p className="text-[11px] font-bold text-slate-700">Tên văn bản</p>
                <p className="mt-0.5 text-sm font-semibold leading-snug text-slate-900">{d.title}</p>
              </div>
            )}
            {d.type && (
              <div className="rounded-lg border border-slate-200 bg-slate-50/70 px-2.5 py-1.5">
                <p className="text-[11px] font-bold text-slate-700">Loại văn bản</p>
                <p className="mt-0.5 truncate text-xs text-slate-800" title={d.type}>{d.type}</p>
              </div>
            )}
            {d.status && (
              <div className="rounded-lg border border-slate-200 bg-slate-50/70 px-2.5 py-1.5">
                <p className="text-[11px] font-bold text-slate-700">Tình trạng hiệu lực</p>
                <p className="mt-0.5 truncate text-xs font-medium text-slate-800" title={d.status}>{d.status}</p>
              </div>
            )}
            {d.agency && (
              <div className="rounded-lg border border-slate-200 bg-slate-50/70 px-2.5 py-1.5">
                <p className="text-[11px] font-bold text-slate-700">Cơ quan ban hành</p>
                <p className="mt-0.5 truncate text-xs text-slate-800" title={d.agency}>{d.agency}</p>
              </div>
            )}
          </div>
        )}

        {mode === 'edit' && (
          <div className="animate-tab-swap flex flex-wrap items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-1.5">
            <button type="button" onClick={() => execCmd('bold')} title="In đậm" className="rounded p-1.5 hover:bg-white">
              <Bold className="h-3.5 w-3.5" />
            </button>
            <button type="button" onClick={() => execCmd('italic')} title="In nghiêng" className="rounded p-1.5 hover:bg-white">
              <Italic className="h-3.5 w-3.5" />
            </button>
            <button type="button" onClick={() => execCmd('underline')} title="Gạch chân" className="rounded p-1.5 hover:bg-white">
              <Underline className="h-3.5 w-3.5" />
            </button>
            <button type="button" onClick={() => execCmd('insertUnorderedList')} title="Danh sách" className="rounded p-1.5 hover:bg-white">
              <List className="h-3.5 w-3.5" />
            </button>
            <select
              value={fontSize}
              onChange={(e) => {
                setFontSize(e.target.value);
                if (editorRef.current) editorRef.current.style.fontSize = e.target.value;
              }}
              aria-label="Cỡ chữ"
              className="mx-1 rounded border border-slate-200 bg-white px-2 py-0.5 text-xs"
            >
              <option value="12px">12px</option>
              <option value="14px">14px</option>
              <option value="16px">16px</option>
              <option value="18px">18px</option>
              <option value="20px">20px</option>
            </select>
            <button type="button" onClick={() => execCmd('undo')} title="Hoàn tác" className="rounded p-1.5 hover:bg-white">
              <Undo2 className="h-3.5 w-3.5" />
            </button>
            <button type="button" onClick={() => execCmd('redo')} title="Làm lại" className="rounded p-1.5 hover:bg-white">
              <Redo2 className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        <div className="min-h-[44vh] flex-1 max-h-[58vh] overflow-y-auto overscroll-contain rounded-lg border border-slate-200 bg-slate-50 p-4">
          {loading && <TextSkeleton lines={10} />}

          {!loading && error && (
            <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800">
              <div className="flex items-center gap-2">
                <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
                <span>{error}</span>
              </div>
              <button
                type="button"
                onClick={() => {
                  setLoading(true);
                  setError(null);
                  fetchDocument(doc.id)
                    .then((res) => setDetail(res))
                    .catch((err) => setError(err.message || 'Không tải được toàn văn văn bản.'))
                    .finally(() => setLoading(false));
                }}
                className="rounded-lg border border-rose-300 bg-white px-2.5 py-1 text-xs font-semibold text-rose-700 hover:bg-rose-100"
              >
                Thử lại
              </button>
            </div>
          )}

          {!loading && !error && mode === 'graph' && (
            <div className="animate-tab-swap">
              <RelationGraphPanel
                selectedDoc={d}
                onSelectDoc={onSelectDoc}
              />
            </div>
          )}

          {!loading && !error && mode === 'view' && !detail?.content && (
            <div className="flex flex-col items-center gap-1 py-8 text-center text-xs text-slate-500">
              <FileText className="h-6 w-6 text-slate-300" />
              <span>Văn bản này chưa có toàn văn trong kho dữ liệu.</span>
            </div>
          )}

          {!loading && !error && mode === 'view' && detail?.content && (
            <pre className="whitespace-pre-wrap break-words font-sans text-[13.5px] leading-relaxed text-slate-800">
              {detail.content}
            </pre>
          )}

          {!loading && !error && mode === 'edit' && (
            <div
              ref={editorRef}
              contentEditable
              suppressContentEditableWarning
              onInput={() => setDirty(true)}
              style={{ fontSize }}
              className="min-h-[260px] rounded bg-white p-3 text-[13.5px] leading-relaxed text-slate-900 focus:outline-none focus:ring-2 focus:ring-slate-400"
            />
          )}
        </div>

        {mode === 'edit' && (
          <div className="flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
            <input
              type="text"
              value={summary}
              onChange={(e) => setSummary(e.target.value)}
              placeholder="Tóm tắt thay đổi (lưu kèm phiên bản mới)..."
              className="flex-1 rounded-lg border border-slate-200 px-3 py-1.5 text-xs focus:border-slate-500 focus:outline-none"
            />
            <button
              type="button"
              disabled={saving}
              onClick={handleSave}
              className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
            >
              {saving ? <Loader2 className="h-3.5 w-3.5 animate-spin" /> : <Save className="h-3.5 w-3.5" />}
              Lưu phiên bản mới
            </button>
          </div>
        )}
      </div>
    </Modal>
  );
}
