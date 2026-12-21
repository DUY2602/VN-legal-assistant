import { useEffect, useState } from 'react';
import { Loader2, AlertCircle, FileText } from 'lucide-react';
import Modal from './Modal';
import { fetchDocument } from '../services/adminApi';

export default function DocumentViewerModal({ open, doc, onClose }) {
  const [detail, setDetail] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);

  useEffect(() => {
    if (!open || !doc?.id) {
      setDetail(null);
      setError(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    setError(null);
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
    return () => {
      cancelled = true;
    };
  }, [open, doc?.id]);

  const d = detail || doc || {};

  return (
    <Modal
      open={open}
      onClose={onClose}
      title={d.docNo ? `Toàn văn: ${d.docNo}` : 'Xem toàn văn văn bản'}
      maxWidth="max-w-3xl"
    >
      <div className="space-y-4">
        <div className="flex flex-wrap items-center gap-2 text-xs">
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

        {d.title && <h4 className="text-sm font-semibold text-slate-900">{d.title}</h4>}

        <div className="max-h-[60vh] overflow-y-auto rounded-lg border border-slate-200 bg-slate-50 p-4">
          {loading && (
            <div className="flex items-center gap-2 py-8 text-xs text-slate-500">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              Đang tải toàn văn từ Supabase...
            </div>
          )}

          {!loading && error && (
            <div className="flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2.5 text-xs text-rose-800">
              <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />
              <span>{error}</span>
            </div>
          )}

          {!loading && !error && !detail?.content && (
            <div className="flex flex-col items-center gap-1 py-8 text-center text-xs text-slate-500">
              <FileText className="h-6 w-6 text-slate-300" />
              <span>Văn bản này chưa có toàn văn trong kho dữ liệu.</span>
            </div>
          )}

          {!loading && !error && detail?.content && (
            <pre className="whitespace-pre-wrap break-words font-sans text-xs leading-relaxed text-slate-800">
              {detail.content}
            </pre>
          )}
        </div>
      </div>
    </Modal>
  );
}
