import { useEffect, useRef, useState } from 'react';
import { X, FileCheck2, Loader2, ShieldCheck } from 'lucide-react';
import { fetchDocumentText } from '../utils/graphData';

export default function InternalSourceModal({ citation, onClose }) {
  const [docData, setDocData] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const markRef = useRef(null);

  useEffect(() => {
    if (!citation?.vbpl_id) return;
    let cancelled = false;
    setLoading(true);
    setError('');
    fetchDocumentText(citation.vbpl_id)
      .then((res) => {
        if (!cancelled) {
          setDocData(res);
          setLoading(false);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Không thể tải văn bản gốc nội bộ');
          setLoading(false);
        }
      });
    return () => {
      cancelled = true;
    };
  }, [citation]);

  useEffect(() => {
    if (docData && markRef.current) {
      markRef.current.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
  }, [docData, citation]);

  if (!citation) return null;

  const text = docData?.text || '';
  const start = Math.max(0, Math.min(text.length, citation.start ?? 0));
  const end = Math.max(start, Math.min(text.length, citation.end ?? start));
  const before = text.slice(0, start);
  const highlighted = text.slice(start, end);
  const after = text.slice(end);

  return (
    <div
      id="internal-source-modal"
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/55 p-3 backdrop-blur-xs sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-label="Trình xem văn bản gốc nội bộ"
    >
      <div className="flex h-[88vh] w-full max-w-4xl flex-col rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-start justify-between gap-3 border-b border-slate-200 px-5 py-4">
          <div className="min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
                <ShieldCheck className="h-3.5 w-3.5" />
                Văn bản gốc nội bộ (đã kiểm chứng)
              </span>
              {citation.label && (
                <span className="rounded-full bg-amber-100 px-2.5 py-0.5 text-[11px] font-semibold text-amber-900">
                  {citation.label}
                </span>
              )}
            </div>
            <h2 className="mt-1.5 text-sm font-bold text-slate-900">
              {docData?.so_ky_hieu || citation.so_ky_hieu || citation.vbpl_id}
            </h2>
            {docData?.title && (
              <p className="mt-0.5 line-clamp-2 text-xs text-slate-500">
                {docData.title}
              </p>
            )}
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Đóng trình xem văn bản"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto bg-slate-50/60 p-5">
          {loading ? (
            <div className="flex h-full items-center justify-center gap-2 text-xs text-slate-600">
              <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
              <span>Đang nạp toàn văn đã chuẩn hóa...</span>
            </div>
          ) : error ? (
            <div className="rounded-xl border border-rose-200 bg-rose-50 p-4 text-xs text-rose-700">
              {error}
            </div>
          ) : (
            <pre className="font-sans text-xs leading-relaxed whitespace-pre-wrap text-slate-800">
              {before}
              {highlighted && (
                <mark
                  ref={markRef}
                  className="rounded bg-amber-200 px-0.5 text-slate-950 ring-2 ring-amber-400"
                >
                  {highlighted}
                </mark>
              )}
              {after}
            </pre>
          )}
        </div>

        {docData && (
          <div className="flex flex-wrap items-center justify-between gap-2 border-t border-slate-200 bg-white px-5 py-2.5 text-[11px] text-slate-500">
            <span className="inline-flex items-center gap-1.5">
              <FileCheck2 className="h-3.5 w-3.5 text-emerald-600" />
              Mã văn bản: <strong className="text-slate-700">{docData.vbpl_id}</strong>
            </span>
            <span className="truncate font-mono">
              SHA-256: {docData.normalized_sha256?.slice(0, 16)}…
            </span>
          </div>
        )}
      </div>
    </div>
  );
}
