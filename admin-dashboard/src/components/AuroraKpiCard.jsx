export default function AuroraKpiCard({ icon: Icon, value, label, bg, alert = false }) {
  return (
    <div
      style={{ background: bg }}
      className={`card-hover-lift flex flex-col items-start justify-between rounded-2xl border p-5 text-left shadow-xs ${
        alert ? 'border-rose-200/80' : 'border-slate-200/70'
      }`}
    >
      <span className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-200/60 bg-white text-slate-800 shadow-sm">
        {Icon && <Icon className="h-4 w-4" />}
      </span>
      <p
        className={`mt-4 text-[32px] font-bold leading-none tracking-tight tabular-nums ${
          alert ? 'text-rose-700' : 'text-slate-900'
        }`}
      >
        {value}
      </p>
      <p className="mt-1.5 text-sm font-semibold text-slate-700">{label}</p>
    </div>
  );
}
