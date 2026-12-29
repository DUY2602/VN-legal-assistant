import { useEffect, useMemo, useState } from 'react';
import {
  FileText,
  CheckCircle2,
  AlertTriangle,
  Users,
  ArrowRight,
  FileWarning,
} from 'lucide-react';

function AnimatedCount({ value, duration = 360 }) {
  const isNumeric = typeof value === 'number' && Number.isFinite(value);
  const target = isNumeric ? value : 0;
  const [display, setDisplay] = useState(target);

  useEffect(() => {
    if (!isNumeric) return undefined;
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;
    if (prefersReduced || target === 0) {
      setDisplay(target);
      return undefined;
    }
    let raf = 0;
    const start = performance.now();
    const tick = (now) => {
      const p = Math.min(1, (now - start) / duration);
      const eased = 1 - Math.pow(1 - p, 3);
      setDisplay(Math.round(target * eased));
      if (p < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [isNumeric, target, duration]);

  return isNumeric ? display : value;
}

export default function OverviewPage({ overview, laws = [], policies = [], employees = [], errorFiles = [], onNavigate }) {
  const totalLaws = overview ? overview.total : laws.length;
  const activeLaws = overview ? overview.active : laws.filter((l) => l.status === 'Còn hiệu lực').length;
  const expiredLaws = overview ? overview.expired : laws.filter((l) => l.status !== 'Còn hiệu lực').length;
  const missingFT = overview ? overview.missingFullTextCount : errorFiles.length;
  const deletedCount = overview ? overview.deletedCount : 0;

  const lawTypes = useMemo(() => {
    if (overview?.byType) {
      return Object.entries(overview.byType)
        .map(([label, count]) => ({ label, count }))
        .sort((a, b) => b.count - a.count);
    }
    const map = new Map();
    for (const item of laws) {
      const val = item.type || 'Khác';
      map.set(val, (map.get(val) || 0) + 1);
    }
    return Array.from(map.entries())
      .map(([label, count]) => ({ label, count }))
      .sort((a, b) => b.count - a.count);
  }, [overview, laws]);

  const activeEmployees = useMemo(
    () => employees.filter((e) => e.status === 'Active').length,
    [employees]
  );

  const issueLaws = useMemo(
    () => laws.filter((l) => l.status !== 'Còn hiệu lực'),
    [laws]
  );

  const kpis = [
    {
      label: 'Văn bản pháp luật',
      value: totalLaws,
      sub: `${deletedCount} đã gỡ mềm`,
      icon: FileText,
      accent: 'bg-indigo-50 text-indigo-700',
    },
    {
      label: 'Còn hiệu lực',
      value: activeLaws,
      sub: `${expiredLaws} hết hiệu lực`,
      icon: CheckCircle2,
      accent: 'bg-emerald-50 text-emerald-700',
    },
    {
      label: 'Thiếu toàn văn / Lỗi',
      value: missingFT,
      sub: `${issueLaws.length} văn bản cần rà soát`,
      icon: AlertTriangle,
      accent: 'bg-rose-50 text-rose-700',
    },
    {
      label: 'Nhân sự hoạt động',
      value: `${activeEmployees} / ${employees.length}`,
      sub: `${policies.length} chính sách nội bộ`,
      icon: Users,
      accent: 'bg-blue-50 text-blue-700',
    },
  ];

  return (
    <div className="space-y-6">
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className="card-hover-lift rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-start justify-between">
                <div>
                  <p className="animate-fade-rise text-xs font-medium text-slate-500">{kpi.label}</p>
                  <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
                    <AnimatedCount value={kpi.value} />
                  </p>
                </div>
                <div className={`rounded-lg p-2.5 ${kpi.accent}`}>
                  <Icon className="h-5 w-5" />
                </div>
              </div>
              <p className="mt-3 text-xs text-slate-500 tabular-nums">{kpi.sub}</p>
            </div>
          );
        })}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Phân loại Văn bản Pháp luật
              </h2>
              <p className="text-xs text-slate-500">
                Tổng {totalLaws} văn bản đang hoạt động
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('laws')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:text-indigo-900"
            >
              Quản lý
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-4 space-y-3">
            {lawTypes.length === 0 ? (
              <p className="py-6 text-center text-xs text-slate-500">Chưa có dữ liệu văn bản.</p>
            ) : (
              lawTypes.map((item) => {
                const pct = totalLaws ? Math.round((item.count / totalLaws) * 100) : 0;
                return (
                  <div key={item.label}>
                    <div className="mb-1 flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-700">{item.label}</span>
                      <span className="font-semibold text-slate-900 tabular-nums">
                        {item.count} ({pct}%)
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full bg-indigo-700"
                        style={{ width: `${pct}%` }}
                      />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <FileWarning className="h-4 w-4 text-rose-600" />
              <h2 className="text-sm font-semibold text-slate-900">
                Tình trạng File Toàn văn
              </h2>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('errors')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-rose-700 hover:text-rose-900"
            >
              Xem lỗi
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="mt-4 space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-rose-100 bg-rose-50 px-3 py-2.5">
              <span className="font-medium text-rose-900">
                Văn bản thiếu file toàn văn
              </span>
              <span className="text-sm font-bold text-rose-700 tabular-nums">
                {missingFT}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
              <span className="text-slate-600">Văn bản đã gỡ mềm</span>
              <span className="font-semibold text-slate-900 tabular-nums">
                {deletedCount}
              </span>
            </div>
          </div>
        </div>
      </div>
    </div>
  );
}
