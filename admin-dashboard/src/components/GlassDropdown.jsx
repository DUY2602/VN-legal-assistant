import { useEffect, useRef, useState } from 'react';
import { Check, ChevronDown } from 'lucide-react';

/**
 * Glassmorphism filter dropdown adapted from the dd-05 reference to our Legal SaaS palette.
 * Works as a drop-in replacement for native <select> with click-outside, Escape, and smooth spring animation.
 */
export default function GlassDropdown({
  value,
  onChange,
  options = [],
  placeholder = 'Chọn...',
  disabled = false,
  align = 'left',
  fullWidth = false,
  className = '',
}) {
  const [open, setOpen] = useState(false);
  const wrapRef = useRef(null);

  useEffect(() => {
    if (!open) return undefined;
    const onDown = (e) => {
      if (wrapRef.current && !wrapRef.current.contains(e.target)) setOpen(false);
    };
    const onKey = (e) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', onDown);
    document.addEventListener('keydown', onKey);
    return () => {
      document.removeEventListener('mousedown', onDown);
      document.removeEventListener('keydown', onKey);
    };
  }, [open]);

  const normalized = options.map((opt) =>
    typeof opt === 'string' ? { value: opt, label: opt } : opt
  );
  const active = normalized.find((o) => String(o.value) === String(value));

  return (
    <div ref={wrapRef} className={`relative ${fullWidth ? 'block w-full' : 'inline-block'} ${className}`}>
      <button
        type="button"
        disabled={disabled}
        aria-haspopup="listbox"
        aria-expanded={open}
        onClick={() => !disabled && setOpen((v) => !v)}
        style={fullWidth ? { transform: 'none' } : undefined}
        className={
          fullWidth
            ? 'flex w-full items-center justify-between gap-2 rounded-xl border border-slate-300 bg-white px-3 py-2 text-left text-xs font-medium text-slate-900 shadow-xs transition-colors hover:border-slate-400 focus:border-teal-500 focus:ring-2 focus:ring-teal-500/20 focus:outline-none disabled:cursor-not-allowed disabled:opacity-50'
            : 'inline-flex items-center justify-between gap-2 rounded-full border border-slate-200 bg-white px-3.5 py-1.5 text-sm font-medium text-slate-700 shadow-xs transition-colors hover:border-slate-300 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50'
        }
      >
        <span className="truncate">{active ? active.label : placeholder}</span>
        <ChevronDown
          className={`h-3.5 w-3.5 shrink-0 text-slate-400 transition-transform duration-200 motion-reduce:transition-none ${
            open ? 'rotate-180 text-slate-700' : ''
          }`}
        />
      </button>

      <div
        role="listbox"
        className={`absolute top-[calc(100%+6px)] z-50 max-h-60 overflow-y-auto rounded-2xl border border-slate-200 bg-white p-1.5 shadow-[0_16px_40px_rgba(15,23,42,0.18)] transition-[opacity,transform] duration-200 ease-[cubic-bezier(0.16,1,0.3,1)] motion-reduce:transition-none ${
          fullWidth ? 'left-0 right-0 min-w-full' : `min-w-[210px] ${align === 'right' ? 'right-0' : 'left-0'}`
        } ${
          open
            ? 'pointer-events-auto translate-y-0 opacity-100'
            : 'pointer-events-none -translate-y-2 opacity-0'
        }`}
      >
        {normalized.map((opt) => {
          const isSelected = String(opt.value) === String(value);
          return (
            <button
              key={String(opt.value)}
              type="button"
              role="option"
              aria-selected={isSelected}
              onClick={() => {
                onChange(opt.value);
                setOpen(false);
              }}
              className={`flex w-full items-center justify-between gap-2 rounded-xl px-3 py-2 text-left text-xs font-medium transition-colors ${
                isSelected
                  ? 'bg-slate-900/8 font-semibold text-slate-900'
                  : 'text-slate-700 hover:bg-slate-900/5 hover:text-slate-950'
              }`}
            >
              <span className="truncate">{opt.label}</span>
              {isSelected && <Check className="h-3.5 w-3.5 shrink-0 text-teal-600" />}
            </button>
          );
        })}
      </div>
    </div>
  );
}
