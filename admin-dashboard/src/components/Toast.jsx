import { AlertCircle, AlertTriangle, CheckCircle2, Info, X } from 'lucide-react';

const VARIANT_STYLES = {
  success: {
    border: 'border-emerald-200',
    icon: CheckCircle2,
    iconClass: 'text-emerald-600',
  },
  error: {
    border: 'border-rose-200',
    icon: AlertCircle,
    iconClass: 'text-rose-600',
  },
  warning: {
    border: 'border-amber-200',
    icon: AlertTriangle,
    iconClass: 'text-amber-600',
  },
  info: {
    border: 'border-sky-200',
    icon: Info,
    iconClass: 'text-sky-600',
  },
};

export default function Toast({ toast, onClose }) {
  if (!toast) return null;
  const v = VARIANT_STYLES[toast.variant] || VARIANT_STYLES.success;
  const Icon = v.icon;

  const isError = toast.variant === 'error';
  const isSuccess = !toast.variant || toast.variant === 'success';

  return (
    <div
      role="status"
      className={`fixed right-5 bottom-5 z-50 flex items-center gap-3 rounded-lg border ${v.border} bg-white px-4 py-3 text-sm font-medium text-slate-800 shadow-lg ${
        isError ? 'animate-shake' : 'animate-fade-rise'
      }`}
    >
      {isSuccess ? (
        <svg viewBox="0 0 24 24" className="h-4 w-4 shrink-0 text-emerald-600" fill="none" stroke="currentColor" strokeWidth="2.5" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
          <path d="M5 12.5l4.5 4.5L19 7.5" className="animate-check-draw" />
        </svg>
      ) : (
        <Icon className={`h-4 w-4 shrink-0 ${v.iconClass}`} />
      )}
      <span>{toast.message}</span>
      <button
        type="button"
        onClick={onClose}
        className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
        aria-label="Đóng thông báo"
      >
        <X className="h-3.5 w-3.5" />
      </button>
    </div>
  );
}
