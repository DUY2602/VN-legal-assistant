import { useState, useMemo, useEffect, useRef } from 'react';
import { createPortal } from 'react-dom';
import { Plus, Search, Eye, History, Pencil, Trash2, ChevronLeft, ChevronRight, ChevronDown, X } from 'lucide-react';
import Modal from './Modal';
import GlassDropdown from './GlassDropdown';
import {
  fetchPolicy,
  fetchPolicyVersions,
  restorePolicyVersion,
  createPolicy,
  updatePolicy,
  deletePolicy,
} from '../services/adminApi';
import { sanitizePolicyHtml } from '../utils/safePolicyHtml';
import { describePolicyChange, diffPolicyLines } from '../utils/policyDiff';
import { useSlidingPill } from './useSlidingPill';

const PAGE_SIZE = 15;

const POLICY_STATUS_STYLE = {
  Approved: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'Pending Review': 'bg-amber-50 text-amber-700 border-amber-200',
  Draft: 'bg-slate-100 text-slate-700 border-slate-200',
};

function handleSpotlight(e) {
  const rect = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty('--mx', `${e.clientX - rect.left}px`);
  e.currentTarget.style.setProperty('--my', `${e.clientY - rect.top}px`);
}

const HEADER_AURORA_BG =
  'radial-gradient(ellipse 65% 130% at 8% 0%, rgba(56,189,248,0.22) 0%, transparent 65%), radial-gradient(ellipse 55% 120% at 55% 0%, rgba(216,180,254,0.18) 0%, transparent 65%), radial-gradient(ellipse 60% 130% at 94% 0%, rgba(110,231,183,0.20) 0%, transparent 65%)';

const EMPTY_FORM = {
  code: '',
  title: '',
  category: 'General People Policies',
  version: '1.0',
  effectiveDate: '2026-01-01',
  jurisdiction: 'Toàn cầu & Việt Nam',
  status: 'Approved',
  content_text: '',
};

export default function PoliciesPage({
  policies,
  setPolicies,
  initialTarget = null,
  onConsumeTarget,
  readOnly = false,
  onNotify,
}) {
  const [search, setSearch] = useState('');
  const [categoryFilter, setCategoryFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [page, setPage] = useState(1);
  const [pageDir, setPageDir] = useState('next');

  const [modalMode, setModalMode] = useState(null);
  const [detailTab, setDetailTab] = useState('view');
  const [editMetaOpen, setEditMetaOpen] = useState(false);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState(null);
  const [detailLoaded, setDetailLoaded] = useState(false);
  const [showHistory, setShowHistory] = useState(false);
  const [versions, setVersions] = useState([]);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [versionsError, setVersionsError] = useState(null);
  const [previewVersion, setPreviewVersion] = useState(null);
  const [restoringVersion, setRestoringVersion] = useState(null);
  const [confirmRestoreVer, setConfirmRestoreVer] = useState(null);
  const [anchorId, setAnchorId] = useState(null);
  const cardRefs = useRef(new Map());
  const detailTabBarRef = useRef(null);
  const detailPillStyle = useSlidingPill(
    detailTabBarRef,
    detailTab,
    `${modalMode === 'view'}-${Boolean(selected)}-${readOnly}`
  );

  useEffect(() => {
    if (!modalMode || confirmRestoreVer) return;
    if (modalMode === 'view' && !selected) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') closeModal();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [modalMode, selected, confirmRestoreVer]);

  useEffect(() => {
    window.scrollTo({ top: 0, behavior: 'auto' });
  }, []);

  useEffect(() => {
    if (!confirmRestoreVer) return undefined;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') {
        e.stopPropagation();
        e.preventDefault();
        setConfirmRestoreVer(null);
      }
    };
    window.addEventListener('keydown', onKeyDown, true);
    return () => window.removeEventListener('keydown', onKeyDown, true);
  }, [confirmRestoreVer]);

  const categories = useMemo(
    () =>
      Array.from(new Set(policies.map((p) => String(p.category || '').trim()).filter(Boolean))).sort((a, b) =>
        a.localeCompare(b, 'vi')
      ),
    [policies]
  );

  const jurisdictions = useMemo(
    () =>
      Array.from(new Set(policies.map((p) => String(p.jurisdiction || '').trim()).filter(Boolean))).sort((a, b) =>
        a.localeCompare(b, 'vi')
      ),
    [policies]
  );

  useEffect(() => {
    setPage(1);
  }, [search, categoryFilter, statusFilter]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return policies.filter((item) => {
      const matchSearch =
        !q ||
        item.code.toLowerCase().includes(q) ||
        item.title.toLowerCase().includes(q) ||
        item.category.toLowerCase().includes(q);
      const matchCat = categoryFilter === 'ALL' || item.category === categoryFilter;
      const matchStatus = statusFilter === 'ALL' || item.status === statusFilter;
      return matchSearch && matchCat && matchStatus;
    });
  }, [policies, search, categoryFilter, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return filtered.slice(start, start + PAGE_SIZE);
  }, [filtered, safePage]);

  const openAdd = () => {
    setForm({
      ...EMPTY_FORM,
      code: `POL-${String(policies.length + 1).padStart(2, '0')}`,
    });
    setSelected(null);
    setModalMode('add');
  };

  const loadPolicyDetail = async (item, forEdit = false) => {
    const key = item.code || item.id;
    setDetailLoading(true);
    setDetailError(null);
    setDetailLoaded(false);
    try {
      const res = await fetchPolicy(key);
      const full = res?.policy || res;
      const text = full?.contentText ?? full?.content_text ?? full?.content ?? '';
      setSelected((prev) => (prev && (prev.id === item.id || prev.code === item.code) ? { ...prev, ...full, content_text: text } : prev));
      if (forEdit) {
        setForm((prev) => ({ ...prev, ...full, content_text: text }));
      }
      setDetailLoaded(true);
    } catch (err) {
      setDetailError(err?.message || 'Không tải được chi tiết chính sách.');
    } finally {
      setDetailLoading(false);
    }
  };

  const openEdit = (item) => {
    setAnchorId(item.id);
    setSelected(item);
    setForm({
      ...EMPTY_FORM,
      ...item,
      content_text: item.contentText ?? item.content_text ?? item.content ?? '',
    });
    setDetailTab('edit');
    setModalMode('view');
    loadPolicyDetail(item, true);
  };

  const openView = (item) => {
    setAnchorId(item.id);
    setSelected(item);
    setDetailTab('view');
    setModalMode('view');
    loadPolicyDetail(item, false);
  };

  const openDelete = (item) => {
    setSelected(item);
    setModalMode('delete');
  };

  const loadHistory = async (item, targetVersionId = null, targetCreatedAt = null) => {
    const key = item.code || item.id;
    setVersionsLoading(true);
    setVersionsError(null);
    try {
      const res = await fetchPolicyVersions(key);
      const list = res?.items || [];
      setVersions(list);
      if (targetVersionId || targetCreatedAt) {
        const matched =
          list.find((v) => targetVersionId && String(v.version_id) === String(targetVersionId)) ||
          list.find((v) => targetCreatedAt && String(v.created_at) === String(targetCreatedAt)) ||
          list[0] ||
          null;
        if (matched) setPreviewVersion(matched);
      }
    } catch (err) {
      setVersionsError(err?.message || 'Không tải được lịch sử phiên bản.');
    } finally {
      setVersionsLoading(false);
    }
  };

  useEffect(() => {
    if (!initialTarget?.docCode || !policies.length) return;
    const match = policies.find(
      (p) =>
        String(p.code || '').toLowerCase() === String(initialTarget.docCode).toLowerCase() ||
        String(p.id || '') === String(initialTarget.docCode)
    );
    if (!match) {
      onConsumeTarget?.();
      return;
    }
    setAnchorId(match.id);
    setSelected(match);
    setModalMode('view');
    loadPolicyDetail(match, false);
    if (!readOnly) {
      setDetailTab('history');
      setShowHistory(true);
      setPreviewVersion(null);
      loadHistory(match, initialTarget.versionId, initialTarget.createdAt);
    } else {
      setDetailTab('view');
    }
    onConsumeTarget?.();
  }, [initialTarget, policies, readOnly]);

  const handleToggleHistory = () => {
    if (!selected) return;
    setDetailTab('history');
    setShowHistory(true);
    setPreviewVersion(null);
    loadHistory(selected);
  };

  const handleRestoreVersion = async (ver) => {
    if (!selected || !ver) return;
    setConfirmRestoreVer(null);
    setRestoringVersion(ver.version_id);
    try {
      const key = selected.code || selected.id;
      const res = await restorePolicyVersion(key, ver.version_id);
      const updated = res?.policy;
      if (updated) {
        setSelected((prev) => ({ ...prev, ...updated }));
        setPolicies((prev) => prev.map((it) => (it.id === selected.id ? { ...it, ...updated } : it)));
      }
      setPreviewVersion(null);
      await loadHistory(selected);
      onNotify(`Đã khôi phục từ v${ver.version_number} thành phiên bản mới`);
    } catch (err) {
      onNotify(`Khôi phục thất bại: ${err.message}`, 'error');
    } finally {
      setRestoringVersion(null);
    }
  };

  const closeModal = () => {
    const prevAnchor = selected?.id || anchorId;
    setModalMode(null);
    setDetailTab('view');
    setSelected(null);
    setDetailLoading(false);
    setDetailError(null);
    setDetailLoaded(false);
    setShowHistory(false);
    setVersions([]);
    setVersionsError(null);
    setPreviewVersion(null);
    setConfirmRestoreVer(null);
    if (prevAnchor) {
      requestAnimationFrame(() => {
        const el = cardRefs.current.get(prevAnchor);
        if (el && typeof el.scrollIntoView === 'function') {
          el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        }
      });
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.code.trim() || !form.title.trim()) return;
    const isEdit = modalMode === 'edit' || (modalMode === 'view' && detailTab === 'edit');
    if (isEdit && !detailLoaded) {
      onNotify('Chưa tải xong nội dung đầy đủ, vui lòng thử lại trước khi lưu.', 'error');
      return;
    }
    const contentVal = String(form.content_text ?? '');
    if (!contentVal.trim()) {
      onNotify('Nội dung chính sách không được để trống.', 'error');
      return;
    }
    const payload = { ...form, content: contentVal };

    try {
      if (modalMode === 'add') {
        const res = await createPolicy(payload);
        const created = res?.policy || { ...payload, id: form.code };
        setPolicies((prev) => [created, ...prev]);
        onNotify(`Đã thêm chính sách ${created.code}`);
        closeModal();
      } else if (isEdit && selected) {
        const res = await updatePolicy(selected.code || selected.id, payload);
        const updated = res?.policy || { ...payload, id: selected.id };
        setPolicies((prev) =>
          prev.map((item) => (item.id === selected.id ? updated : item))
        );
        setSelected((prev) => (prev ? { ...prev, ...updated } : prev));
        setDetailTab('view');
        onNotify(`Đã cập nhật chính sách ${updated.code}`);
      }
    } catch (err) {
      onNotify(`Lưu chính sách thất bại: ${err.message}`, 'error');
    }
  };

  const handleDelete = async () => {
    if (!selected) return;
    try {
      await deletePolicy(selected.code || selected.id);
      setPolicies((prev) => prev.filter((item) => item.id !== selected.id));
      onNotify(`Đã ẩn chính sách ${selected.code}`);
      closeModal();
    } catch (err) {
      onNotify(`Ẩn chính sách thất bại: ${err.message}`, 'error');
    }
  };

  return (
    <div className="space-y-4">
      {/* Pill Toolbar (exact SearchFilterBar design) */}
      <div className="sticky top-14 z-20 flex flex-wrap items-center gap-2 rounded-full border border-slate-200 bg-white/95 p-2 shadow-xs backdrop-blur-xs lg:top-2">
        <div className="flex min-w-[200px] flex-1 items-center gap-2">
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Tìm mã POL, tên chính sách..."
            className="w-full bg-transparent py-1.5 pr-2 pl-4 text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none"
          />
          <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-slate-900 text-white">
            <Search className="h-4 w-4" />
          </span>
        </div>

        <GlassDropdown
          value={categoryFilter}
          onChange={(val) => setCategoryFilter(val)}
          options={[
            { value: 'ALL', label: 'Tất cả danh mục' },
            ...categories.map((cat) => ({ value: cat, label: cat })),
          ]}
        />

        <GlassDropdown
          value={statusFilter}
          onChange={(val) => setStatusFilter(val)}
          options={[
            { value: 'ALL', label: 'Tất cả trạng thái' },
            { value: 'Approved', label: 'Approved' },
            { value: 'Pending Review', label: 'Pending Review' },
            { value: 'Draft', label: 'Draft' },
          ]}
        />

        <span className="shrink-0 rounded-full bg-slate-100 px-3 py-1.5 text-xs font-semibold text-slate-800 tabular-nums">
          Tìm thấy {filtered.length} chính sách
        </span>

        {!readOnly && (
          <button
            type="button"
            onClick={openAdd}
            className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-full bg-slate-900 px-4 py-2 text-xs font-semibold text-white shadow-xs transition-colors hover:bg-slate-800"
          >
            <Plus className="h-3.5 w-3.5" />
            Thêm chính sách
          </button>
        )}
      </div>

      {/* Synchronized Card List */}
      <div className="space-y-2.5">
        {paginated.length === 0 ? (
          <div className="rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500">
            Không tìm thấy chính sách nào phù hợp.
          </div>
        ) : (
          <div
            key={`${safePage}-${pageDir}`}
            className={`space-y-2.5 ${pageDir === 'prev' ? 'animate-slide-left' : 'animate-slide-right'}`}
          >
            {paginated.map((item, idx) => (
              <div
                key={item.id}
                ref={(el) => {
                  if (el) cardRefs.current.set(item.id, el);
                  else cardRefs.current.delete(item.id);
                }}
                tabIndex={0}
                style={{ animationDelay: `${Math.min(idx * 30, 240)}ms` }}
                onClick={() => openView(item)}
                className={`animate-fade-rise card-hover-lift group cursor-pointer rounded-xl border bg-white p-4 shadow-xs focus:outline-none focus-visible:ring-2 focus-visible:ring-slate-500 ${
                  anchorId === item.id ? 'border-slate-500 ring-2 ring-slate-300' : 'border-slate-200 hover:border-slate-400'
                }`}
              >
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-bold text-slate-900 tabular-nums">{item.code}</span>
                    <span className="rounded-full bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600">
                      {item.category}
                    </span>
                    <span
                      className={`rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                        POLICY_STATUS_STYLE[item.status] || POLICY_STATUS_STYLE.Draft
                      }`}
                    >
                      {item.status}
                    </span>
                    <span className="rounded-full border border-slate-200 bg-slate-50 px-2 py-0.5 text-[11px] font-medium text-slate-500 tabular-nums">
                      v{item.version}
                    </span>
                  </div>
                  <p className="mt-1 line-clamp-2 text-xs text-slate-700">{item.title}</p>
                  <p className="mt-1 text-[11px] text-slate-400 tabular-nums">
                    Phạm vi: {item.jurisdiction} · Hiệu lực: {item.effectiveDate}
                  </p>
                </div>

                <div className="flex shrink-0 items-center gap-1 opacity-0 transition-opacity group-hover:opacity-100 group-focus-within:opacity-100">
                  <button
                    type="button"
                    onClick={(e) => {
                      e.stopPropagation();
                      openView(item);
                    }}
                    className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                    title="Xem chi tiết"
                  >
                    <Eye className="h-4 w-4" />
                  </button>
                  {!readOnly && (
                    <>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          openEdit(item);
                        }}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                        title="Chỉnh sửa"
                      >
                        <Pencil className="h-4 w-4" />
                      </button>
                      <button
                        type="button"
                        onClick={(e) => {
                          e.stopPropagation();
                          openDelete(item);
                        }}
                        className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-700"
                        title="Ẩn chính sách"
                      >
                        <Trash2 className="h-4 w-4" />
                      </button>
                    </>
                  )}
                </div>
              </div>
            </div>
            ))}
          </div>
        )}
      </div>

      {/* Pagination */}
      <div className="flex items-center justify-between rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-xs text-slate-600">
        <span className="tabular-nums">
          Hiển thị {filtered.length === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1}–
            {Math.min(safePage * PAGE_SIZE, filtered.length)} trên tổng{' '}
            <strong className="text-slate-900">{filtered.length}</strong> chính sách
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => {
                setPageDir('prev');
                setPage((p) => Math.max(1, p - 1));
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Trước
            </button>
            <span className="px-2 font-semibold text-slate-800 tabular-nums">
              {safePage} / {totalPages}
            </span>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => {
                setPageDir('next');
                setPage((p) => Math.min(totalPages, p + 1));
              }}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Sau
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
      </div>

      {/* Add / Edit Modal — Light Liquid Glass + Aurora */}
      {(modalMode === 'add' || modalMode === 'edit') && createPortal(
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm sm:p-6"
          onClick={closeModal}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label={modalMode === 'add' ? 'Thêm chính sách nội bộ' : 'Chỉnh sửa chính sách'}
            onClick={(e) => e.stopPropagation()}
            className="animate-modal-pop flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-white/90 bg-white/88 text-slate-900 shadow-2xl ring-1 ring-slate-200/70 backdrop-blur-xl"
          >
            <div
              style={{ backgroundImage: HEADER_AURORA_BG }}
              className="flex shrink-0 items-center justify-between border-b border-slate-200/80 px-6 py-4"
            >
              <h3 className="text-base font-bold tracking-tight text-slate-900">
                {modalMode === 'add' ? 'Thêm chính sách nội bộ' : 'Chỉnh sửa chính sách'}
              </h3>
              <button
                type="button"
                onClick={closeModal}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-white/75 hover:text-slate-900"
                aria-label="Đóng"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <form onSubmit={handleSubmit} className="flex min-h-0 flex-1 flex-col overflow-hidden">
              <div className="min-h-0 flex-1 space-y-4 overflow-y-auto overscroll-contain px-6 py-4">
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Mã chính sách *
                    </label>
                    <input
                      type="text"
                      required
                      value={form.code}
                      onChange={(e) => setForm({ ...form, code: e.target.value })}
                      placeholder="VD: POL-11"
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Phiên bản
                    </label>
                    <input
                      type="text"
                      value={form.version}
                      onChange={(e) => setForm({ ...form, version: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 tabular-nums hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                    />
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Tên chính sách *
                  </label>
                  <textarea
                    required
                    rows={2}
                    value={form.title}
                    onChange={(e) => setForm({ ...form, title: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                  />
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Danh mục
                    </label>
                    <select
                      value={form.category ?? ''}
                      onChange={(e) => setForm({ ...form, category: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                    >
                      {form.category && !categories.includes(form.category) && (
                        <option value={form.category}>{form.category}</option>
                      )}
                      {categories.map((cat) => (
                        <option key={cat} value={cat}>{cat}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Phạm vi áp dụng
                    </label>
                    <select
                      value={form.jurisdiction ?? ''}
                      onChange={(e) => setForm({ ...form, jurisdiction: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                    >
                      {form.jurisdiction && !jurisdictions.includes(form.jurisdiction) && (
                        <option value={form.jurisdiction}>{form.jurisdiction}</option>
                      )}
                      {jurisdictions.map((jur) => (
                        <option key={jur} value={jur}>{jur}</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Ngày hiệu lực
                    </label>
                    <input
                      type="date"
                      value={form.effectiveDate}
                      onChange={(e) => setForm({ ...form, effectiveDate: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 tabular-nums hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                    />
                  </div>
                  <div>
                    <label className="mb-1 block text-xs font-semibold text-slate-700">
                      Trạng thái
                    </label>
                    <select
                      value={form.status}
                      onChange={(e) => setForm({ ...form, status: e.target.value })}
                      className="w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-sm text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                    >
                      <option value="Approved">Approved</option>
                      <option value="Pending Review">Pending Review</option>
                      <option value="Draft">Draft</option>
                    </select>
                  </div>
                </div>

                <div>
                  <label className="mb-1 block text-xs font-semibold text-slate-700">
                    Nội dung chính sách (văn bản thuần)
                  </label>
                  {modalMode === 'edit' && detailLoading ? (
                    <div className="rounded-xl border border-slate-300 bg-white px-3 py-6 text-center text-xs text-slate-500">
                      Đang tải nội dung đầy đủ...
                    </div>
                  ) : modalMode === 'edit' && detailError ? (
                    <div className="flex items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-3 text-xs text-rose-700">
                      <span>{detailError}</span>
                      <button
                        type="button"
                        onClick={() => selected && loadPolicyDetail(selected, true)}
                        className="shrink-0 rounded border border-rose-300 bg-white px-2 py-1 font-medium text-rose-700 hover:bg-rose-50"
                      >
                        Thử lại
                      </button>
                    </div>
                  ) : (
                    <textarea
                      rows={8}
                      value={form.content_text ?? ''}
                      onChange={(e) => setForm({ ...form, content_text: e.target.value })}
                      placeholder="Nhập nội dung chính sách..."
                      className="w-full rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 font-mono text-xs leading-relaxed text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                    />
                  )}
                </div>
              </div>

              <div className="flex shrink-0 justify-end gap-2 border-t border-slate-200/70 bg-white/80 px-6 py-3.5 backdrop-blur-sm">
                <button
                  type="button"
                  onClick={closeModal}
                  className="rounded-xl border border-slate-300 bg-white px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
                >
                  Hủy
                </button>
                <button
                  type="submit"
                  disabled={modalMode === 'edit' && (detailLoading || !detailLoaded)}
                  className="rounded-xl bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                >
                  {modalMode === 'add' ? 'Thêm chính sách' : 'Lưu thay đổi'}
                </button>
              </div>
            </form>
          </div>
        </div>,
        document.body
      )}

      {/* View Detail Modal — Light Liquid Glass + Aurora (synced with DocumentViewerModal) */}
      {modalMode === 'view' && selected && createPortal(
        <div
          className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm sm:p-6"
          onClick={closeModal}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label={`Thông tin chi tiết văn bản: (${selected.code})`}
            onClick={(e) => e.stopPropagation()}
            className="animate-modal-pop flex h-[86vh] max-h-[90vh] w-full max-w-5xl flex-col overflow-hidden rounded-2xl border border-white/90 bg-white/88 text-slate-900 shadow-2xl ring-1 ring-slate-200/70 backdrop-blur-xl"
          >
            {/* Header with subtle top aurora wash */}
            <div
              style={{ backgroundImage: HEADER_AURORA_BG }}
              className="flex shrink-0 items-center justify-between border-b border-slate-200/80 px-6 py-4"
            >
              <h3 className="truncate pr-4 text-base font-bold tracking-tight text-slate-900">
                Thông tin chi tiết văn bản: ({selected.code})
              </h3>
              <button
                type="button"
                onClick={closeModal}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-white/75 hover:text-slate-900"
                aria-label="Đóng"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            {/* Body: flex-col with single scroll area inside */}
            <div className="flex min-h-0 flex-1 flex-col gap-3 overflow-hidden px-6 py-4 text-sm">
              {/* 5 labeled metadata chips + sliding pill tab bar */}
              <div className="flex shrink-0 flex-wrap items-center justify-between gap-2">
                <div className="flex flex-wrap items-center gap-2 text-xs">
                  <span
                    className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 ${
                      POLICY_STATUS_STYLE[selected.status] || POLICY_STATUS_STYLE.Draft
                    }`}
                  >
                    <span className="font-medium opacity-80">Trạng thái:</span>
                    <span className="font-semibold">{selected.status}</span>
                  </span>
                  {selected.category && (
                    <span className="inline-flex items-center gap-1 rounded-full border border-slate-200/80 bg-white/80 px-2.5 py-0.5 text-slate-700">
                      <span className="font-medium opacity-80">Danh mục:</span>
                      <span className="font-semibold text-slate-900">{selected.category}</span>
                    </span>
                  )}
                  <span className="inline-flex items-center gap-1 rounded-full border border-slate-200/80 bg-white/80 px-2.5 py-0.5 text-slate-700 tabular-nums">
                    <span className="font-medium opacity-80">Phiên bản:</span>
                    <span className="font-semibold text-slate-900">v{selected.version}</span>
                  </span>
                  {selected.effectiveDate && (
                    <span className="inline-flex items-center gap-1 rounded-full border border-slate-200/80 bg-white/80 px-2.5 py-0.5 text-slate-700 tabular-nums">
                      <span className="font-medium opacity-80">Hiệu lực:</span>
                      <span className="font-semibold text-slate-900">{selected.effectiveDate}</span>
                    </span>
                  )}
                  {selected.jurisdiction && (
                    <span className="inline-flex items-center gap-1 rounded-full border border-slate-200/80 bg-white/80 px-2.5 py-0.5 text-slate-700">
                      <span className="font-medium opacity-80">Phạm vi:</span>
                      <span className="font-semibold text-slate-900">{selected.jurisdiction}</span>
                    </span>
                  )}
                </div>

                <div ref={detailTabBarRef} className="relative inline-flex items-center gap-1 rounded-xl border border-slate-200/70 bg-slate-100/80 p-1 text-sm">
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute top-1 bottom-1 left-0 rounded-lg border border-teal-500/45 bg-white shadow-sm transition-[transform,width] duration-200 ease-out motion-reduce:transition-none"
                    style={detailPillStyle}
                  />
                  <button
                    type="button"
                    data-tab-key="view"
                    onClick={() => {
                      setDetailTab('view');
                      setShowHistory(false);
                    }}
                    className={`relative z-10 inline-flex items-center gap-1.5 rounded-lg px-3 py-1 transition-colors duration-150 motion-reduce:transition-none ${
                      detailTab === 'view'
                        ? 'font-semibold text-slate-900'
                        : 'font-medium text-slate-600 hover:text-slate-900'
                    }`}
                  >
                    <Eye className={`h-3.5 w-3.5 ${detailTab === 'view' ? 'text-teal-600' : 'text-slate-500'}`} />
                    Xem
                  </button>
                  {!readOnly && (
                    <>
                      <button
                        type="button"
                        data-tab-key="history"
                        onClick={handleToggleHistory}
                        className={`relative z-10 inline-flex items-center gap-1.5 rounded-lg px-3 py-1 transition-colors duration-150 motion-reduce:transition-none ${
                          detailTab === 'history'
                            ? 'font-semibold text-slate-900'
                            : 'font-medium text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        <History className={`h-3.5 w-3.5 ${detailTab === 'history' ? 'text-teal-600' : 'text-slate-500'}`} />
                        Lịch sử phiên bản
                      </button>
                      <button
                        type="button"
                        data-tab-key="edit"
                        onClick={() => {
                          setForm({
                            ...EMPTY_FORM,
                            ...selected,
                            content_text: selected.contentText ?? selected.content_text ?? selected.content ?? '',
                          });
                          setDetailTab('edit');
                          setEditMetaOpen(false);
                          setShowHistory(false);
                          loadPolicyDetail(selected, true);
                        }}
                        className={`relative z-10 inline-flex items-center gap-1.5 rounded-lg px-3 py-1 transition-colors duration-150 motion-reduce:transition-none ${
                          detailTab === 'edit'
                            ? 'font-semibold text-slate-900'
                            : 'font-medium text-slate-600 hover:text-slate-900'
                        }`}
                      >
                        <Pencil className={`h-3.5 w-3.5 ${detailTab === 'edit' ? 'text-teal-600' : 'text-slate-500'}`} />
                        Chỉnh sửa
                      </button>
                    </>
                  )}
                </div>
              </div>

              {detailTab === 'view' && selected.title && (
                <div
                  onMouseMove={handleSpotlight}
                  className="animate-tab-swap spotlight-item shrink-0 rounded-xl border border-slate-200/70 bg-white/70 px-3.5 py-2.5 hover:border-teal-400/40"
                >
                  <p className="text-xs font-semibold text-slate-500">Tên chính sách</p>
                  <p className="mt-0.5 text-[15px] font-semibold leading-snug text-slate-900 sm:text-base">{selected.title}</p>
                </div>
              )}

            {detailTab === 'edit' && !readOnly && (
              <form onSubmit={handleSubmit} className="animate-tab-swap flex min-h-0 flex-1 flex-col gap-3 overflow-hidden">
                <div className="shrink-0 rounded-xl border border-slate-200/80 bg-white/75">
                  <button
                    type="button"
                    onClick={() => setEditMetaOpen((prev) => !prev)}
                    aria-expanded={editMetaOpen}
                    className="flex w-full items-center justify-between px-3.5 py-2 text-left text-xs font-semibold text-slate-700 hover:!scale-100 hover:text-slate-950"
                  >
                    <span>Thông tin metadata · Chỉnh sửa khi cần</span>
                    <ChevronDown
                      className={`h-4 w-4 text-slate-500 transition-transform duration-200 motion-reduce:transition-none ${
                        editMetaOpen ? 'rotate-180' : ''
                      }`}
                    />
                  </button>
                  {editMetaOpen && (
                    <div className="grid grid-cols-1 gap-2.5 border-t border-slate-200/70 px-3.5 py-3 sm:grid-cols-4">
                      <div className="sm:col-span-3">
                        <label className="mb-1 block text-xs font-semibold text-slate-700">Tên chính sách *</label>
                        <input
                          type="text"
                          required
                          value={form.title}
                          onChange={(e) => setForm({ ...form, title: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-semibold text-slate-700">Phiên bản</label>
                        <input
                          type="text"
                          value={form.version}
                          onChange={(e) => setForm({ ...form, version: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 tabular-nums hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-semibold text-slate-700">Danh mục</label>
                        <select
                          value={form.category ?? ''}
                          onChange={(e) => setForm({ ...form, category: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                        >
                          {form.category && !categories.includes(form.category) && (
                            <option value={form.category}>{form.category}</option>
                          )}
                          {categories.map((cat) => (
                            <option key={cat} value={cat}>{cat}</option>
                          ))}
                        </select>
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-semibold text-slate-700">Trạng thái</label>
                        <select
                          value={form.status ?? 'Approved'}
                          onChange={(e) => setForm({ ...form, status: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                        >
                          <option value="Approved">Approved</option>
                          <option value="Pending Review">Pending Review</option>
                          <option value="Draft">Draft</option>
                        </select>
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-semibold text-slate-700">Ngày hiệu lực</label>
                        <input
                          type="text"
                          value={form.effectiveDate ?? ''}
                          onChange={(e) => setForm({ ...form, effectiveDate: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 tabular-nums hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                        />
                      </div>
                      <div>
                        <label className="mb-1 block text-xs font-semibold text-slate-700">Phạm vi áp dụng</label>
                        <select
                          value={form.jurisdiction ?? ''}
                          onChange={(e) => setForm({ ...form, jurisdiction: e.target.value })}
                          className="w-full rounded-xl border border-slate-300 bg-white px-3 py-1.5 text-xs text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                        >
                          {form.jurisdiction && !jurisdictions.includes(form.jurisdiction) && (
                            <option value={form.jurisdiction}>{form.jurisdiction}</option>
                          )}
                          {jurisdictions.map((jur) => (
                            <option key={jur} value={jur}>{jur}</option>
                          ))}
                        </select>
                      </div>
                    </div>
                  )}
                </div>

                {detailLoading ? (
                  <div className="flex flex-1 items-center justify-center rounded-xl border border-slate-300 bg-white px-3 py-6 text-center text-xs text-slate-500">
                    Đang tải nội dung đầy đủ...
                  </div>
                ) : detailError ? (
                  <div className="flex items-center justify-between gap-2 rounded-xl border border-rose-200 bg-rose-50 px-3 py-3 text-xs text-rose-700">
                    <span>{detailError}</span>
                    <button
                      type="button"
                      onClick={() => loadPolicyDetail(selected, true)}
                      className="shrink-0 rounded border border-rose-300 bg-white px-2 py-1 font-medium text-rose-700 hover:bg-rose-50"
                    >
                      Thử lại
                    </button>
                  </div>
                ) : (
                  <div className="grid min-h-0 flex-1 grid-cols-1 items-stretch gap-4 lg:grid-cols-2">
                    <div className="flex min-h-0 flex-col">
                      <label className="mb-1.5 shrink-0 text-xs font-semibold text-slate-700">
                        Nội dung chính sách (văn bản thuần)
                      </label>
                      <textarea
                        value={form.content_text ?? ''}
                        onChange={(e) => setForm({ ...form, content_text: e.target.value })}
                        className="min-h-[200px] flex-1 resize-none overflow-y-auto overscroll-contain rounded-xl border border-slate-300 bg-white px-3.5 py-2.5 font-mono text-[13.5px] leading-relaxed text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none"
                      />
                    </div>
                    <div className="flex min-h-0 flex-col">
                      <p className="mb-1.5 shrink-0 text-xs font-semibold text-slate-700">
                        Xem trước (chưa lưu — lưu xong mới tạo phiên bản mới)
                      </p>
                      <div className="min-h-[200px] flex-1 overflow-y-auto overscroll-contain rounded-xl border border-slate-300 bg-white px-4 py-3 text-[13.5px] leading-relaxed text-slate-800 hover:border-slate-400">
                        {(() => {
                          const pRaw = form.content_text ?? '';
                          const pSafe = sanitizePolicyHtml(pRaw);
                          return pSafe ? (
                            <div
                              className="space-y-2 [&_h1]:text-base [&_h1]:font-bold [&_h2]:text-sm [&_h2]:font-semibold [&_h3]:text-[13.5px] [&_h3]:font-semibold [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_a]:text-slate-900 [&_a]:underline"
                              dangerouslySetInnerHTML={{ __html: pSafe }}
                            />
                          ) : (
                            <div className="whitespace-pre-wrap break-words">
                              {pRaw || '(Nội dung trống)'}
                            </div>
                          );
                        })()}
                      </div>
                    </div>
                  </div>
                )}

                <div className="flex shrink-0 justify-end gap-2 border-t border-slate-200/70 bg-white/80 pt-3 backdrop-blur-sm">
                  <button
                    type="button"
                    onClick={() => setDetailTab('view')}
                    className="rounded-xl border border-slate-300 bg-white px-4 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
                  >
                    Hủy
                  </button>
                  <button
                    type="submit"
                    disabled={detailLoading || !detailLoaded}
                    className="rounded-xl bg-slate-900 px-4 py-1.5 text-xs font-semibold text-white hover:bg-slate-800 disabled:cursor-not-allowed disabled:opacity-50"
                  >
                    Lưu thay đổi
                  </button>
                </div>
              </form>
            )}
            {detailTab !== 'edit' && (
            <div className="flex min-h-0 flex-1 flex-col overflow-hidden">
              {!readOnly && showHistory && (
                <div className="animate-tab-swap mb-3 space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
                  {versionsLoading ? (
                    <p className="text-xs text-slate-500">Đang tải lịch sử phiên bản...</p>
                  ) : versionsError ? (
                    <div className="flex items-center justify-between gap-2 text-xs text-rose-700">
                      <span>{versionsError}</span>
                      <button
                        type="button"
                        onClick={() => loadHistory(selected)}
                        className="rounded border border-rose-300 bg-white px-2 py-0.5 font-medium"
                      >
                        Thử lại
                      </button>
                    </div>
                  ) : versions.length === 0 ? (
                    <p className="text-xs text-slate-500">Chưa có lịch sử chỉnh sửa nào.</p>
                  ) : (
                    <ul className="max-h-48 space-y-2 overflow-y-auto text-sm">
                      {versions.map((v) => (
                        <li key={v.version_id} className="flex items-center justify-between gap-2 rounded border border-slate-200 bg-white px-2.5 py-1.5">
                          <div className="min-w-0">
                            <span className="font-semibold text-slate-900 tabular-nums">v{v.version_number}</span>
                            <span className="ml-2 text-slate-600">{v.edited_by_code || '—'}</span>
                            <span className="ml-2 text-slate-400 tabular-nums">
                              {v.created_at ? new Date(v.created_at).toLocaleString('vi-VN') : ''}
                            </span>
                          </div>
                          <div className="flex shrink-0 items-center gap-1.5">
                            <button
                              type="button"
                              onClick={() => setPreviewVersion(previewVersion?.version_id === v.version_id ? null : v)}
                              className="rounded border border-slate-200 px-2 py-0.5 text-[11px] font-medium text-slate-700 hover:bg-slate-50"
                            >
                              {previewVersion?.version_id === v.version_id ? 'Đóng' : 'Xem'}
                            </button>
                            <button
                              type="button"
                              disabled={restoringVersion === v.version_id}
                              onClick={() => setConfirmRestoreVer(v)}
                              className="rounded border border-slate-300 bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-900 hover:bg-slate-200 disabled:opacity-50"
                            >
                              Khôi phục
                            </button>
                          </div>
                        </li>
                      ))}
                    </ul>
                  )}
                  {previewVersion && (() => {
                    const idx = versions.findIndex((x) => x.version_id === previewVersion.version_id);
                    const prevVer = idx >= 0 && idx + 1 < versions.length ? versions[idx + 1] : null;
                    if (!prevVer) {
                      const pRaw = previewVersion.content_text || '';
                      const pSafe = sanitizePolicyHtml(pRaw);
                      return (
                        <div className="rounded border border-slate-300 bg-white p-2.5">
                          <p className="mb-1 text-[11px] font-semibold text-slate-900">
                            Xem trước phiên bản v{previewVersion.version_number}
                            <span className="ml-2 font-normal text-slate-500">(Phiên bản đầu tiên, chưa có bản trước để so sánh)</span>
                          </p>
                          {pSafe ? (
                            <div
                              className="max-h-40 overflow-y-auto text-xs leading-relaxed text-slate-800 [&_ul]:list-disc [&_ul]:pl-5"
                              dangerouslySetInnerHTML={{ __html: pSafe }}
                            />
                          ) : (
                            <div className="max-h-40 overflow-y-auto whitespace-pre-wrap break-words text-xs leading-relaxed text-slate-800">
                              {pRaw || '(Nội dung trống)'}
                            </div>
                          )}
                        </div>
                      );
                    }
                    const ops = diffPolicyLines(prevVer.content_text || '', previewVersion.content_text || '');
                    return (
                      <div className="rounded border border-slate-300 bg-white p-2.5">
                        <div className="mb-1.5 flex flex-wrap items-center justify-between gap-2">
                          <p className="text-[11px] font-semibold text-slate-900">
                            So sánh v{prevVer.version_number} → v{previewVersion.version_number}
                          </p>
                          <div className="flex items-center gap-2 text-[10px] text-slate-500">
                            <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-emerald-800">Thêm</span>
                            <span className="rounded bg-amber-100 px-1.5 py-0.5 text-amber-800">Sửa</span>
                            <span className="rounded bg-rose-100 px-1.5 py-0.5 text-rose-800">Xóa</span>
                          </div>
                        </div>
                        <div className="max-h-56 space-y-1 overflow-y-auto font-mono text-[13.5px] leading-relaxed">
                          {ops.map((op, i) => {
                            const desc = describePolicyChange(op);
                            if (op.type === 'add') {
                              return (
                                <div
                                  key={i}
                                  title={desc}
                                  className="rounded bg-emerald-50 px-2 py-0.5 text-emerald-900"
                                >
                                  + {op.next || '(dấu cách)'}
                                </div>
                              );
                            }
                            if (op.type === 'del') {
                              return (
                                <div
                                  key={i}
                                  title={desc}
                                  className="rounded bg-rose-50 px-2 py-0.5 text-rose-800 line-through"
                                >
                                  - {op.prev || '(dấu cách)'}
                                </div>
                              );
                            }
                            if (op.type === 'mod') {
                              return (
                                <div
                                  key={i}
                                  title={desc}
                                  className="rounded bg-amber-50 px-2 py-0.5 text-amber-900"
                                >
                                  <span className="mr-1.5 text-rose-700 line-through">{op.prev}</span>
                                  <span className="font-semibold">→ {op.next}</span>
                                  <span className="ml-2 font-sans text-[10px] text-amber-700">({desc})</span>
                                </div>
                              );
                            }
                            return (
                              <div key={i} className="px-2 py-0.5 text-slate-600">
                                {op.text || ' '}
                              </div>
                            );
                          })}
                        </div>
                      </div>
                    );
                  })()}
                </div>
              )}
              {detailLoading ? (
                <div className="rounded-lg border border-slate-200 bg-slate-50 px-3 py-6 text-center text-xs text-slate-500">
                  Đang tải nội dung chi tiết...
                </div>
              ) : detailError ? (
                <div className="flex items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-3 text-xs text-rose-700">
                  <span>{detailError}</span>
                  <button
                    type="button"
                    onClick={() => loadPolicyDetail(selected, false)}
                    className="shrink-0 rounded border border-rose-300 bg-white px-2 py-1 font-medium text-rose-700 hover:bg-rose-50"
                  >
                    Thử lại
                  </button>
                </div>
              ) : (selected.content_text || selected.content) ? (() => {
                const raw = selected.content_text || selected.content;
                const safeHtml = sanitizePolicyHtml(raw);
                return safeHtml ? (
                  <div
                    className="min-h-0 flex-1 overflow-y-auto overscroll-contain space-y-2.5 rounded-xl border border-slate-200/70 bg-white/85 px-6 py-5 text-[13.5px] leading-relaxed text-slate-800 [&_h1]:text-base [&_h1]:font-bold [&_h2]:text-sm [&_h2]:font-semibold [&_h3]:text-[13.5px] [&_h3]:font-semibold [&_ul]:list-disc [&_ul]:pl-5 [&_ol]:list-decimal [&_ol]:pl-5 [&_a]:text-slate-900 [&_a]:underline"
                    dangerouslySetInnerHTML={{ __html: safeHtml }}
                  />
                ) : (
                  <div className="min-h-0 flex-1 overflow-y-auto overscroll-contain whitespace-pre-wrap break-words rounded-xl border border-slate-200/70 bg-white/85 px-6 py-5 text-[13.5px] leading-relaxed text-slate-800">
                    {raw}
                  </div>
                );
              })() : (
                <div className="rounded-xl border border-dashed border-slate-200 bg-white/75 px-3 py-4 text-center text-xs text-slate-500">
                  Chưa có nội dung chi tiết.
                </div>
              )}
            </div>
            )}
            </div>
          </div>
        </div>,
        document.body
      )}

      {/* In-page Restore Confirmation Modal */}
      <Modal
        open={Boolean(confirmRestoreVer)}
        title="Xác nhận khôi phục phiên bản"
        onClose={() => setConfirmRestoreVer(null)}
        maxWidth="max-w-md"
      >
        {confirmRestoreVer && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">
              Khôi phục từ phiên bản{' '}
              <span className="font-semibold text-slate-900">v{confirmRestoreVer.version_number}</span>{' '}
              sẽ <strong>tạo một phiên bản mới</strong> và <strong>không xóa lịch sử</strong>. Bạn có muốn tiếp tục?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setConfirmRestoreVer(null)}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Hủy
              </button>
              <button
                type="button"
                disabled={Boolean(restoringVersion)}
                onClick={() => handleRestoreVersion(confirmRestoreVer)}
                className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800 disabled:opacity-50"
              >
                Khôi phục
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Soft-Hide Confirmation Modal */}
      <Modal
        open={modalMode === 'delete' && !!selected}
        title="Xác nhận ẩn chính sách"
        onClose={closeModal}
        maxWidth="max-w-md"
      >
        {selected && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">
              Bạn có chắc chắn muốn ẩn mềm chính sách{' '}
              <span className="font-semibold text-slate-900">{selected.code}</span>? Dữ liệu không bị xóa cứng.
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={closeModal}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleDelete}
                className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
              >
                Ẩn chính sách
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
