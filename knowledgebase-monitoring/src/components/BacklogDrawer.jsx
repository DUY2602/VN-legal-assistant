import { useMemo, useState } from 'react';
import { X, Clock, ShieldAlert, FileWarning, ScanText } from 'lucide-react';

export default function BacklogDrawer({
  open,
  onClose,
  backlogCount,
  backlogOverlap,
  items = [],
}) {
  const [activeGroup, setActiveGroup] = useState('ocr'); // 'ocr' | 'empty' | 'quarantined'

  const grouped = useMemo(() => {
    const ocr = items.filter((i) => i.group === 'ocr');
    const empty = items.filter((i) => i.group === 'empty');
    const quarantined = items.filter((i) => i.group === 'quarantined');
    return { ocr, empty, quarantined };
  }, [items]);

  if (!open) return null;

  const list = grouped[activeGroup] || [];

  return (
    <div
      id="backlog-drawer"
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Khu chờ riêng 24 văn bản tồn đọng"
    >
      <div className="flex max-h-[85vh] w-full max-w-2xl flex-col rounded-2xl border border-slate-200 bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-4">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-amber-100 text-amber-700">
              <Clock className="h-5 w-5" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Khu chờ riêng — {backlogCount} văn bản tồn đọng
              </h2>
              <p className="text-xs text-slate-500">
                Ngoài đồ thị chứng cứ & tìm kiếm · Trùng lặp với 211 văn bản:{' '}
                {backlogOverlap}
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Đóng khu chờ riêng"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="border-b border-slate-100 px-5 py-3">
          <div className="grid grid-cols-3 gap-2">
            <button
              type="button"
              onClick={() => setActiveGroup('ocr')}
              className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                activeGroup === 'ocr'
                  ? 'border-blue-500 bg-blue-50 text-blue-800'
                  : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              <ScanText className="h-4 w-4 text-blue-600" />
              <span>Quét chưa kiểm chứng ({grouped.ocr.length})</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveGroup('empty')}
              className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                activeGroup === 'empty'
                  ? 'border-amber-500 bg-amber-50 text-amber-900'
                  : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              <FileWarning className="h-4 w-4 text-amber-600" />
              <span>Nguồn trống ({grouped.empty.length})</span>
            </button>
            <button
              type="button"
              onClick={() => setActiveGroup('quarantined')}
              className={`flex items-center justify-center gap-1.5 rounded-xl border px-3 py-2 text-xs font-semibold transition ${
                activeGroup === 'quarantined'
                  ? 'border-rose-500 bg-rose-50 text-rose-800'
                  : 'border-slate-200 bg-slate-50 text-slate-700 hover:bg-slate-100'
              }`}
            >
              <ShieldAlert className="h-4 w-4 text-rose-600" />
              <span>Cách ly ({grouped.quarantined.length})</span>
            </button>
          </div>
        </div>

        <div className="flex-1 space-y-2 overflow-y-auto p-5 text-xs">
          {list.map((item) => (
            <div
              key={item.id}
              className="rounded-xl border border-slate-200 bg-slate-50/70 p-3"
            >
              <div className="flex items-center justify-between gap-2">
                <span className="font-bold text-slate-900">
                  {item.so_ky_hieu || item.id}
                </span>
                <span className="rounded bg-white px-2 py-0.5 font-mono text-[10px] text-slate-600 ring-1 ring-slate-200">
                  ID: {item.id} · {item.crawl_status} / {item.review_status}
                </span>
              </div>
              <p className="mt-1 text-[11px] leading-snug text-slate-600">
                {item.title}
              </p>
            </div>
          ))}
        </div>
      </div>
    </div>
  );
}
