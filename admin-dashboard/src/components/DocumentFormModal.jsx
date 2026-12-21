import { useEffect, useState } from 'react';
import Modal from './Modal';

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

export default function DocumentFormModal({ open, initialDoc, onClose, onSubmit, submitting }) {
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

  const set = (k) => (e) => setForm((f) => ({ ...f, [k]: e.target.value }));

  const handleSubmit = (e) => {
    e.preventDefault();
    const payload = { ...form };
    if (!payload.ngay_ban_hanh) delete payload.ngay_ban_hanh;
    if (!payload.ngay_co_hieu_luc) delete payload.ngay_co_hieu_luc;
    if (!payload.source_url) delete payload.source_url;
    onSubmit(payload, isEdit);
  };

  return (
    <Modal open={open} title={isEdit ? `Cập nhật ${initialDoc.docNo}` : 'Thêm văn bản pháp luật'} onClose={onClose} maxWidth="max-w-xl">
      <form onSubmit={handleSubmit} className="space-y-3 text-xs">
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block">
            <span className="font-medium text-slate-700">Mã VBPL *</span>
            <input required disabled={isEdit} value={form.vbpl_id} onChange={set('vbpl_id')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2 disabled:bg-slate-100" />
          </label>
          <label className="block">
            <span className="font-medium text-slate-700">Số hiệu *</span>
            <input required value={form.so_ky_hieu} onChange={set('so_ky_hieu')} placeholder="VD: 356/2025/NĐ-CP" className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
          </label>
        </div>
        <label className="block">
          <span className="font-medium text-slate-700">Tên văn bản *</span>
          <input required value={form.title} onChange={set('title')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
        </label>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          <label className="block">
            <span className="font-medium text-slate-700">Loại văn bản</span>
            <select value={form.doc_type} onChange={set('doc_type')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2">
              {['Luật', 'Bộ luật', 'Nghị định', 'Nghị quyết', 'Thông tư', 'Thông tư liên tịch', 'Quyết định', 'Chỉ thị', 'Văn bản hợp nhất', 'Khác'].map((t) => (
                <option key={t} value={t}>{t}</option>
              ))}
            </select>
          </label>
          <label className="block">
            <span className="font-medium text-slate-700">Tình trạng hiệu lực</span>
            <select value={form.tinh_trang_hieu_luc} onChange={set('tinh_trang_hieu_luc')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2">
              {['Còn hiệu lực', 'Hết hiệu lực', 'Hết hiệu lực một phần', 'Chưa xác định'].map((s) => (
                <option key={s} value={s}>{s}</option>
              ))}
            </select>
          </label>
        </div>
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
          <label className="block">
            <span className="font-medium text-slate-700">Cơ quan ban hành</span>
            <input value={form.issuing_agency} onChange={set('issuing_agency')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
          </label>
          <label className="block">
            <span className="font-medium text-slate-700">Ngày ban hành</span>
            <input type="date" value={form.ngay_ban_hanh} onChange={set('ngay_ban_hanh')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
          </label>
          <label className="block">
            <span className="font-medium text-slate-700">Ngày hiệu lực</span>
            <input type="date" value={form.ngay_co_hieu_luc} onChange={set('ngay_co_hieu_luc')} className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
          </label>
        </div>
        <label className="block">
          <span className="font-medium text-slate-700">URL nguồn</span>
          <input value={form.source_url} onChange={set('source_url')} placeholder="https://..." className="mt-1 w-full rounded-lg border border-slate-200 px-3 py-2" />
        </label>
        <div className="flex justify-end gap-2 pt-2">
          <button type="button" onClick={onClose} className="rounded-lg border border-slate-200 px-4 py-2 font-medium text-slate-700 hover:bg-slate-50">
            Hủy
          </button>
          <button type="submit" disabled={submitting} className="rounded-lg bg-indigo-900 px-4 py-2 font-semibold text-white hover:bg-indigo-800 disabled:opacity-60">
            {submitting ? 'Đang lưu...' : isEdit ? 'Cập nhật' : 'Thêm văn bản'}
          </button>
        </div>
      </form>
    </Modal>
  );
}
