import { X, Clock, ShieldAlert, FileWarning, ScanText } from 'lucide-react';

export default function BacklogDrawer({ open, onClose, backlogCount, backlogOverlap }) {
  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-40 flex items-center justify-center bg-slate-900/45 p-4 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Khu chờ riêng 24 văn bản tồn đọng"
    >
      <div className="w-full max-w-lg rounded-2xl border border-slate-200 bg-white shadow-2xl">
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
                Ngoài đồ thị chứng cứ · Trùng lặp với 211 văn bản: {backlogOverlap}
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

        <div className="space-y-3 p-5 text-xs text-slate-700">
          <p className="rounded-xl border border-amber-200 bg-amber-50/70 p-3 leading-relaxed text-amber-900">
            24 văn bản này đang được giữ tách biệt hoàn toàn khỏi không gian đồ thị
            211 văn bản chính thức. Chỉ khi vượt qua bước kiểm chứng và trích xuất
            đầy đủ mới được nạp tăng dần vào kho tri thức.
          </p>

          <div className="grid grid-cols-1 gap-2.5 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                <ScanText className="h-4 w-4 text-blue-600" />
                <span>17 bản quét</span>
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                Chờ OCR & duyệt thủ công
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                <FileWarning className="h-4 w-4 text-amber-600" />
                <span>5 nguồn rỗng</span>
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                Chờ kiểm tra lại nguồn
              </p>
            </div>
            <div className="rounded-xl border border-slate-200 bg-slate-50 p-3">
              <div className="flex items-center gap-1.5 font-semibold text-slate-900">
                <ShieldAlert className="h-4 w-4 text-rose-600" />
                <span>2 lệch nguồn</span>
              </div>
              <p className="mt-1 text-[11px] text-slate-500">
                Đang cách ly kiểm tra
              </p>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
