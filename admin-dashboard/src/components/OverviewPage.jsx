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

const BAR_RAMP = [
  '#0f172a',
  '#1e3a8a',
  '#1e40af',
  '#334155',
  '#475569',
  '#64748b',
];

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

  const activePct = totalLaws ? Math.round((activeLaws / totalLaws) * 100) : 0;
  const fullTextPct = totalLaws ? Math.round(((totalLaws - missingFT) / totalLaws) * 100) : 0;
  const recentLaws = useMemo(() => laws.slice(0, 5), [laws]);

  return (
    <div className="grid grid-cols-1 gap-5 xl:grid-cols-12">
      {/* Left column (~33%) */}
      <div className="space-y-4 xl:col-span-4">
        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
            Tình trạng kho dữ liệu
          </h2>
          <p className="mt-0.5 text-xs text-slate-500">Dữ liệu cập nhật trực tiếp</p>
          <div className="mt-4 space-y-3.5 text-xs">
            <div>
              <div className="mb-1 flex justify-between">
                <span className="font-medium text-slate-700">Văn bản còn hiệu lực</span>
                <span className="font-semibold text-slate-900 tabular-nums">{activePct}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-slate-900 transition-[width] duration-300 ease-out motion-reduce:transition-none"
                  style={{ width: `${activePct}%` }}
                />
              </div>
            </div>
            <div>
              <div className="mb-1 flex justify-between">
                <span className="font-medium text-slate-700">Đủ toàn văn</span>
                <span className="font-semibold text-slate-900 tabular-nums">{fullTextPct}%</span>
              </div>
              <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-blue-900 transition-[width] duration-300 ease-out motion-reduce:transition-none"
                  style={{ width: `${fullTextPct}%` }}
                />
              </div>
            </div>
          </div>
        </div>

        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div className="flex items-center gap-2">
              <FileWarning className={`h-4 w-4 ${missingFT > 0 ? 'text-rose-600' : 'text-slate-500'}`} />
              <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
                Điểm cần chú ý
              </h2>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('errors')}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100"
            >
              Xem lỗi
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="mt-3.5 space-y-2.5 text-xs">
            <div
              className={`flex items-center justify-between rounded-lg border px-3 py-2.5 ${
                missingFT > 0
                  ? 'border-rose-200/80 bg-rose-50/80 text-rose-900'
                  : 'border-emerald-200/70 bg-emerald-50/60 text-emerald-900'
              }`}
            >
              <span className="font-medium">Văn bản thiếu file toàn văn</span>
              <span className={`text-sm font-bold tabular-nums ${missingFT > 0 ? 'text-rose-700' : 'text-emerald-700'}`}>
                {missingFT}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-slate-200/80 bg-slate-50 px-3 py-2">
              <span className="text-slate-600">Văn bản đã gỡ mềm</span>
              <span className="font-semibold text-slate-900 tabular-nums">{deletedCount}</span>
            </div>
          </div>
        </div>

        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
              Văn bản gần đây
            </h2>
            <button
              type="button"
              onClick={() => onNavigate('laws')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-slate-700 hover:text-slate-900"
            >
              Xem tất cả
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <ul className="mt-3 divide-y divide-slate-100 text-xs">
            {recentLaws.length === 0 ? (
              <li className="py-4 text-center text-slate-500">Chưa có dữ liệu.</li>
            ) : (
              recentLaws.map((doc) => (
                <li key={doc.id} className="flex items-center justify-between gap-2 py-2.5">
                  <span className="truncate font-medium text-slate-800 tabular-nums">
                    {doc.docNo || doc.title || doc.id}
                  </span>
                  <span className="shrink-0 rounded-full bg-slate-100 px-2 py-0.5 text-[10px] font-medium text-slate-600">
                    {doc.type || 'Khác'}
                  </span>
                </li>
              ))
            )}
          </ul>
        </div>
      </div>

      {/* Right column (~67%) */}
      <div className="space-y-4 xl:col-span-8">
        <div className="grid grid-cols-2 gap-3.5 sm:grid-cols-4">
          {kpis.map((kpi) => {
            const isAlert = kpi.label === 'Thiếu toàn văn / Lỗi' && Number(kpi.value) > 0;
            return (
              <div
                key={kpi.label}
                className={`card-hover-lift rounded-xl border bg-white p-4 shadow-xs ${
                  isAlert ? 'border-rose-200/80' : 'border-slate-200/90'
                }`}
              >
                <p className="animate-fade-rise text-[11px] font-semibold text-slate-600">{kpi.label}</p>
                <div className="mt-2 flex flex-wrap items-baseline gap-2">
                  <span
                    className={`text-[26px] font-bold leading-none tracking-tight tabular-nums ${
                      isAlert ? 'text-rose-700' : 'text-slate-900'
                    }`}
                  >
                    <AnimatedCount value={kpi.value} />
                  </span>
                </div>
                <p className="mt-2 text-[11px] text-slate-500 tabular-nums">{kpi.sub}</p>
              </div>
            );
          })}
        </div>

        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3.5">
            <div>
              <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
                Phân loại Văn bản Pháp luật
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 tabular-nums">
                Tổng {totalLaws} văn bản đang hoạt động
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('laws')}
              className="inline-flex items-center gap-1 rounded-md px-2 py-1 text-xs font-semibold text-slate-700 hover:bg-slate-100 hover:text-slate-900"
            >
              Quản lý
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-4 space-y-3.5">
            {lawTypes.length === 0 ? (
              <p className="py-6 text-center text-xs text-slate-500">Chưa có dữ liệu văn bản.</p>
            ) : (
              lawTypes.map((item, idx) => {
                const pct = totalLaws ? Math.round((item.count / totalLaws) * 100) : 0;
                const barColor = BAR_RAMP[Math.min(idx, BAR_RAMP.length - 1)];
                return (
                  <div key={item.label}>
                    <div className="mb-1.5 flex items-center justify-between text-xs">
                      <span className="font-medium text-slate-700">{item.label}</span>
                      <span className="font-semibold text-slate-900 tabular-nums">
                        {item.count} <span className="font-normal text-slate-500">({pct}%)</span>
                      </span>
                    </div>
                    <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                      <div
                        className="h-full rounded-full transition-[width] duration-300 ease-out motion-reduce:transition-none"
                        style={{ width: `${pct}%`, backgroundColor: barColor }}
                      />
                    </div>
                  </div>
                );
              })
            )}
          </div>
        </div>

        <div className="card-hover-lift overflow-hidden rounded-xl border border-slate-200/90 bg-white shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
            <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
              Danh sách rút gọn
            </h2>
            <span className="text-xs text-slate-500 tabular-nums">
              {recentLaws.length} mục mới nhất
            </span>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-50 text-[11px] font-semibold text-slate-500 uppercase">
                <tr>
                  <th className="px-4 py-2.5">Số hiệu</th>
                  <th className="px-4 py-2.5">Loại</th>
                  <th className="px-4 py-2.5">Trạng thái</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {recentLaws.length === 0 ? (
                  <tr>
                    <td colSpan={3} className="px-4 py-6 text-center text-slate-500">
                      Chưa có dữ liệu văn bản.
                    </td>
                  </tr>
                ) : (
                  recentLaws.map((doc) => (
                    <tr key={doc.id} className="hover:bg-slate-50/80">
                      <td className="px-4 py-2.5 font-semibold text-slate-900 tabular-nums">
                        {doc.docNo || doc.id}
                      </td>
                      <td className="px-4 py-2.5 text-slate-600">{doc.type || 'Khác'}</td>
                      <td className="px-4 py-2.5">
                        <span
                          className={`inline-block rounded-full border px-2 py-0.5 text-[11px] font-medium ${
                            doc.status === 'Còn hiệu lực'
                              ? 'border-emerald-200 bg-emerald-50 text-emerald-700'
                              : 'border-slate-200 bg-slate-100 text-slate-700'
                          }`}
                        >
                          {doc.status || 'Chưa rõ'}
                        </span>
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
