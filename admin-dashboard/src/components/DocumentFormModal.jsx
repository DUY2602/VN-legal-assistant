import { useEffect, useState } from 'react';
import { createPortal } from 'react-dom';
import { X } from 'lucide-react';
import GlassDropdown from './GlassDropdown';

const EMPTY = {
  vbpl_id: '',
  so_ky_hieu: '',
  title: '',
  doc_type: 'Nghị định',
  issuing_agency: '',
  tinh_trang_hieu_luc: 'Còn hiệu lực',
  ngay_ban_hanh: '',
  ngay_co_hieu_luc: '',
  source_url: '',
};

const HEADER_AURORA_BG =
  'radial-gradient(ellipse 65% 130% at 8% 0%, rgba(56,189,248,0.22) 0%, transparent 65%), radial-gradient(ellipse 55% 120% at 55% 0%, rgba(216,180,254,0.18) 0%, transparent 65%), radial-gradient(ellipse 60% 130% at 94% 0%, rgba(110,231,183,0.20) 0%, transparent 65%)';

const FIELD_CLS =
  'mt-1 w-full rounded-xl border border-slate-300 bg-white px-3 py-2 text-xs text-slate-900 hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none disabled:bg-slate-100';

export default function DocumentFormModal({
  open,
  initialDoc,
  agencyOptions = [],
  onClose,
  onSubmit,
  submitting,
}) {
  const isEdit = Boolean(initialDoc?.id);
  const [form, setForm] = useState(EMPTY);

  useEffect(() => {
    if (!open) return;
    if (initialDoc) {
      setForm({
        vbpl_id: initialDoc.id || '',
        so_ky_hieu: initialDoc.docNo || '',
        title: initialDoc.title || '',
        doc_type: initialDoc.type || 'Khác',
        issuing_agency: initialDoc.agency || '',
        tinh_trang_hieu_luc: initialDoc.status || 'Chưa xác định',
        ngay_ban_hanh: initialDoc.issuedDate || '',
        ngay_co_hieu_luc: initialDoc.effectiveDate || '',
        source_url: initialDoc.sourceUrl || '',
      });
    } else {
      setForm(EMPTY);
    }
  }, [open, initialDoc]);

  useEffect(() => {
    if (!open) return;
    const onKeyDown = (e) => {
      if (e.key === 'Escape') onClose?.();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [open, onClose]);

  if (!open) return null;

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const handleSubmit = (e) => {
    e.preventDefault();
    const payload = { ...form };
    if (!payload.ngay_ban_hanh) delete payload.ngay_ban_hanh;
    if (!payload.ngay_co_hieu_luc) delete payload.ngay_co_hieu_luc;
    if (!payload.source_url) delete payload.source_url;
    onSubmit(payload, isEdit);
  };

  const title = isEdit ? `Cập nhật ${initialDoc.docNo}` : 'Thêm văn bản pháp luật';

  return createPortal(
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4 backdrop-blur-sm sm:p-6"
      onClick={onClose}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        onClick={(e) => e.stopPropagation()}
        className="animate-modal-pop flex max-h-[90vh] w-full max-w-2xl flex-col overflow-hidden rounded-2xl border border-white/90 bg-white/88 text-slate-900 shadow-2xl ring-1 ring-slate-200/70 backdrop-blur-xl"
      >
        <div
          style={{ backgroundImage: HEADER_AURORA_BG }}
          className="flex shrink-0 items-center justify-between border-b border-slate-200/80 px-6 py-4"
        >
          <h3 className="text-base font-bold tracking-tight text-slate-900">{title}</h3>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-500 hover:bg-white/75 hover:text-slate-900"
            aria-label="Đóng"
          >
            <X className="h-4 w-4" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="flex min-h-0 flex-1 flex-col overflow-hidden text-xs">
          <div className="min-h-0 flex-1 space-y-3.5 overflow-y-auto overscroll-contain px-6 py-4">
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <label className="block">
                <span className="font-semibold text-slate-700">Mã VBPL *</span>
                <input required disabled={isEdit} value={form.vbpl_id} onChange={set('vbpl_id')} className={FIELD_CLS} />
              </label>
              <label className="block">
                <span className="font-semibold text-slate-700">Số hiệu *</span>
                <input required value={form.so_ky_hieu} onChange={set('so_ky_hieu')} placeholder="VD: 356/2025/NĐ-CP" className={FIELD_CLS} />
              </label>
            </div>
            <label className="block">
              <span className="font-semibold text-slate-700">Tên văn bản *</span>
              <input required value={form.title} onChange={set('title')} className={FIELD_CLS} />
            </label>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <span className="mb-1 block font-semibold text-slate-700">Loại văn bản</span>
                <GlassDropdown
                  fullWidth
                  value={form.doc_type}
                  onChange={(val) => setForm((f) => ({ ...f, doc_type: val }))}
                  options={['Luật', 'Bộ luật', 'Nghị định', 'Nghị quyết', 'Thông tư', 'Thông tư liên tịch', 'Quyết định', 'Chỉ thị', 'Văn bản hợp nhất', 'Khác']}
                />
              </div>
              <div>
                <span className="mb-1 block font-semibold text-slate-700">Tình trạng hiệu lực</span>
                <GlassDropdown
                  fullWidth
                  value={form.tinh_trang_hieu_luc}
                  onChange={(val) => setForm((f) => ({ ...f, tinh_trang_hieu_luc: val }))}
                  options={['Còn hiệu lực', 'Hết hiệu lực', 'Hết hiệu lực một phần', 'Chưa xác định']}
                />
              </div>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <label className="block">
                <span className="font-semibold text-slate-700">Cơ quan ban hành</span>
                <input
                  list="vbpl-agency-suggestions"
                  value={form.issuing_agency}
                  onChange={set('issuing_agency')}
                  className={FIELD_CLS}
                />
                {agencyOptions.length > 0 && (
                  <datalist id="vbpl-agency-suggestions">
                    {agencyOptions.map((a) => (
                      <option key={a} value={a} />
                    ))}
                  </datalist>
                )}
              </label>
              <label className="block">
                <span className="font-semibold text-slate-700">Ngày ban hành</span>
                <input type="date" value={form.ngay_ban_hanh} onChange={set('ngay_ban_hanh')} className={`${FIELD_CLS} tabular-nums`} />
              </label>
              <label className="block">
                <span className="font-semibold text-slate-700">Ngày hiệu lực</span>
                <input type="date" value={form.ngay_co_hieu_luc} onChange={set('ngay_co_hieu_luc')} className={`${FIELD_CLS} tabular-nums`} />
              </label>
            </div>
            <label className="block">
              <span className="font-semibold text-slate-700">URL nguồn</span>
              <input value={form.source_url} onChange={set('source_url')} placeholder="https://..." className={FIELD_CLS} />
            </label>
          </div>

          <div className="flex shrink-0 justify-end gap-2 border-t border-slate-200/70 bg-white/80 px-6 py-3.5 backdrop-blur-sm">
            <button
              type="button"
              onClick={onClose}
              className="rounded-xl border border-slate-300 bg-white px-4 py-2 font-medium text-slate-700 hover:bg-slate-50"
            >
              Hủy
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-slate-900 px-4 py-2 font-semibold text-white hover:bg-slate-800 disabled:opacity-60"
            >
              {submitting ? 'Đang lưu...' : isEdit ? 'Cập nhật' : 'Thêm văn bản'}
            </button>
          </div>
        </form>
      </div>
    </div>,
    document.body
  );
}
