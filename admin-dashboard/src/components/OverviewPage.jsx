import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowRight, PieChart, List } from 'lucide-react';
import { fetchRecentChanges } from '../services/adminApi';
import Modal from './Modal';

const TYPE_COLOR_MAP = {
  'Thông tư': '#2563eb',
  'Nghị định': '#10b981',
  'Nghị quyết': '#f59e0b',
  'Văn bản hợp nhất': '#ef4444',
  'Luật': '#8b5cf6',
  'Thông tư liên tịch': '#06b6d4',
  'Quyết định': '#ec4899',
  'Chỉ thị': '#84cc16',
  'Bộ luật': '#f97316',
};

const FALLBACK_COLORS = ['#14b8a6', '#3b82f6', '#a855f7', '#eab308', '#f43f5e'];

function getTypeColor(label, idx) {
  return TYPE_COLOR_MAP[label] || FALLBACK_COLORS[idx % FALLBACK_COLORS.length];
}

const ACTION_BADGE = {
  add: { label: 'Thêm mới', cls: 'border-emerald-200 bg-emerald-50 text-emerald-800' },
  edit: { label: 'Chỉnh sửa', cls: 'border-sky-200 bg-sky-50 text-sky-800' },
  hide: { label: 'Ẩn văn bản', cls: 'border-rose-200 bg-rose-50 text-rose-800' },
  restore: { label: 'Khôi phục', cls: 'border-teal-200 bg-teal-50 text-teal-800' },
};

const DONUT_COLORS = [
  '#0f172a',
  '#1e3a8a',
  '#2563eb',
  '#475569',
  '#64748b',
  '#94a3b8',
];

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

function monthKey(dateStr) {
  if (!dateStr) return null;
  const m = /^(\d{4})-(\d{2})/.exec(String(dateStr));
  return m ? `${m[1]}-${m[2]}` : null;
}

function formatMonthLabel(ym) {
  const [y, m] = ym.split('-');
  return `${m}/${y.slice(2)}`;
}

function formatMonthFull(ym) {
  const [y, m] = ym.split('-');
  return `${m}/${y}`;
}

function DonutChart({ items, total }) {
  const [hoverIdx, setHoverIdx] = useState(null);
  const [cursor, setCursor] = useState({ x: 0, y: 0 });
  const radius = 56;
  const stroke = 20;
  const circ = 2 * Math.PI * radius;
  let offset = 0;

  const activeItem = hoverIdx !== null ? items[hoverIdx] : null;
  const activePct = activeItem && total ? Math.round((activeItem.count / total) * 100) : 0;

  const updateCursor = (e) => {
    const rect = e.currentTarget.closest('[data-donut-wrap]')?.getBoundingClientRect();
    if (!rect) return;
    setCursor({ x: e.clientX - rect.left, y: e.clientY - rect.top });
  };

  return (
    <div data-donut-wrap className="relative flex flex-col items-center gap-5 sm:flex-row sm:items-center">
      <div
        className="relative h-40 w-40 shrink-0"
        onMouseMove={updateCursor}
        onMouseLeave={() => setHoverIdx(null)}
      >
        <svg viewBox="0 0 150 150" className="h-full w-full -rotate-90">
          {items.map((item, idx) => {
            const pct = total ? item.count / total : 0;
            const dash = pct * circ;
            const gap = items.length > 1 && dash > 1.5 ? 1.5 : 0;
            const isHovered = hoverIdx === idx;
            const dimmed = hoverIdx !== null && !isHovered;
            const color = getTypeColor(item.label, idx);
            const seg = (
              <circle
                key={item.label}
                cx="75"
                cy="75"
                r={radius}
                fill="none"
                stroke={color}
                strokeWidth={isHovered ? stroke + 4 : stroke}
                strokeDasharray={`${Math.max(0, dash - gap)} ${circ - Math.max(0, dash - gap)}`}
                strokeDashoffset={-offset}
                className="cursor-pointer transition-[opacity,stroke-width] duration-150 ease-out motion-reduce:transition-none"
                style={{ opacity: dimmed ? 0.38 : 1 }}
                onMouseEnter={() => setHoverIdx(idx)}
              />
            );
            offset += dash;
            return seg;
          })}
        </svg>
        <div className="pointer-events-none absolute inset-0 flex flex-col items-center justify-center text-center">
          <span className="text-xl font-bold text-slate-900 tabular-nums">
            {activeItem ? activeItem.count : total}
          </span>
          <span className="text-[10px] text-slate-500">
            {activeItem ? `${activePct}%` : 'văn bản'}
          </span>
        </div>
      </div>

      {activeItem && (
        <div
          className="animate-fade-rise pointer-events-none absolute z-30 whitespace-nowrap rounded-lg border border-white/10 bg-[#1e293b] px-3 py-2 text-xs text-slate-100 shadow-xl"
          style={{
            left: `${cursor.x}px`,
            top: `${cursor.y}px`,
            transform: `translate(${cursor.x < 170 ? '14px' : 'calc(-100% - 14px)'}, ${cursor.y < 54 ? '14px' : 'calc(-100% - 14px)'})`,
          }}
        >
          <div className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-full"
              style={{ backgroundColor: DONUT_COLORS[hoverIdx % DONUT_COLORS.length] }}
            />
            <span>
              <strong className="font-semibold text-white">{activeItem.label}:</strong>{' '}
              <span className="font-normal tabular-nums text-slate-200">
                {activeItem.count} ({activePct}%)
              </span>
            </span>
          </div>
        </div>
      )}

      <ul className="w-full flex-1 space-y-1.5 text-xs">
        {items.map((item, idx) => {
          const pct = total ? Math.round((item.count / total) * 100) : 0;
          const isHovered = hoverIdx === idx;
          return (
            <li
              key={item.label}
              onMouseEnter={() => setHoverIdx(idx)}
              onMouseLeave={() => setHoverIdx(null)}
              className={`flex cursor-pointer items-center justify-between gap-2 rounded-md px-1.5 py-0.5 transition-colors duration-150 ${
                isHovered ? 'bg-slate-100' : ''
              }`}
            >
              <span className="flex min-w-0 items-center gap-2">
                <span
                  className="h-2.5 w-2.5 shrink-0 rounded-full"
                  style={{ backgroundColor: getTypeColor(item.label, idx) }}
                />
                <span className="truncate font-medium text-slate-700">{item.label}</span>
              </span>
              <span className="shrink-0 font-semibold text-slate-900 tabular-nums">
                {item.count} <span className="font-normal text-slate-500">({pct}%)</span>
              </span>
            </li>
          );
        })}
      </ul>
    </div>
  );
}

function DualLineChart({ laws, policies, rangeMonths }) {
  const wrapRef = useRef(null);
  const [hoverIdx, setHoverIdx] = useState(null);
  const [cursor, setCursor] = useState({ x: 0, y: 0 });

  const series = useMemo(() => {
    const map = new Map();
    const bump = (ym, key) => {
      if (!ym) return;
      if (!map.has(ym)) map.set(ym, { ym, laws: 0, policies: 0 });
      map.get(ym)[key] += 1;
    };
    for (const d of laws) bump(monthKey(d.effectiveDate || d.createdAt || d.updatedAt), 'laws');
    for (const p of policies) bump(monthKey(p.effectiveDate || p.createdAt || p.updatedAt), 'policies');
    const sorted = Array.from(map.values()).sort((a, b) => a.ym.localeCompare(b.ym));
    if (rangeMonths > 0 && sorted.length > rangeMonths) return sorted.slice(-rangeMonths);
    return sorted;
  }, [laws, policies, rangeMonths]);

  if (series.length === 0) {
    return (
      <div className="py-10 text-center text-xs text-slate-500">
        Chưa có đủ mốc thời gian thật để vẽ biểu đồ đường.
      </div>
    );
  }

  const W = 760;
  const H = 230;
  const padL = 42;
  const padR = 20;
  const padT = 18;
  const padB = 36;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const maxVal = Math.max(1, ...series.map((s) => Math.max(s.laws, s.policies)));
  const xAt = (i) => (series.length === 1 ? padL + plotW / 2 : padL + (i / (series.length - 1)) * plotW);
  const yAt = (v) => padT + plotH - (v / maxVal) * plotH;

  const lawPath = series.map((s, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i)} ${yAt(s.laws)}`).join(' ');
  const polPath = series.map((s, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i)} ${yAt(s.policies)}`).join(' ');
  const yTicks = [0, Math.round(maxVal / 2), maxVal];

  // Always show first, last, and peak CSNB month; fill evenly in between without crowding.
  let peakPolIdx = 0;
  for (let i = 1; i < series.length; i += 1) {
    if (series[i].policies > series[peakPolIdx].policies) peakPolIdx = i;
  }
  const labelStep = Math.max(1, Math.ceil(series.length / 8));
  const mustShowIdx = new Set([0, series.length - 1, peakPolIdx]);
  const isTickVisible = (i) => {
    if (mustShowIdx.has(i)) return true;
    if (i % labelStep !== 0) return false;
    // Avoid overlapping with peak/end labels
    for (const m of mustShowIdx) {
      if (Math.abs(i - m) === 1 && series.length > 6) return false;
    }
    return true;
  };

  const handlePointEnter = (idx, e) => {
    setHoverIdx(idx);
    const wrapRect = wrapRef.current?.getBoundingClientRect();
    if (wrapRect) {
      setCursor({ x: e.clientX - wrapRect.left, y: e.clientY - wrapRect.top });
    }
  };

  const hovered = hoverIdx !== null ? series[hoverIdx] : null;
  const flipRight = cursor.x < 165;
  const flipDown = cursor.y < 92;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center gap-4 text-xs">
        <span className="inline-flex items-center gap-1.5 font-medium text-slate-700">
          <span className="h-2.5 w-2.5 rounded-full bg-blue-900" />
          Văn bản Pháp luật
        </span>
        <span className="inline-flex items-center gap-1.5 font-medium text-slate-700">
          <span className="h-2.5 w-2.5 rounded-full bg-teal-600" />
          Chính sách Nội bộ
        </span>
      </div>

      <div ref={wrapRef} className="relative">
        <div className="overflow-x-auto">
          <svg
            viewBox={`0 0 ${W} ${H}`}
            className="h-[230px] w-full min-w-[520px]"
            onMouseLeave={() => setHoverIdx(null)}
          >
          {/* Y gridlines & bold ticks */}
          {yTicks.map((t) => (
            <g key={t}>
              <line
                x1={padL}
                x2={W - padR}
                y1={yAt(t)}
                y2={yAt(t)}
                stroke="#e2e8f0"
                strokeDasharray="3 3"
              />
              <text
                x={padL - 8}
                y={yAt(t) + 4}
                textAnchor="end"
                fontSize="11"
                fontWeight="700"
                fill="#334155"
                style={{ fontVariantNumeric: 'tabular-nums' }}
              >
                {t}
              </text>
            </g>
          ))}

          {/* Subtle Y & X axis border lines */}
          <line x1={padL} x2={padL} y1={padT} y2={padT + plotH} stroke="#cbd5e1" strokeWidth="1.2" strokeOpacity="0.9" />
          <line x1={padL} x2={W - padR} y1={padT + plotH} y2={padT + plotH} stroke="#cbd5e1" strokeWidth="1.2" strokeOpacity="0.9" />

          {/* Crosshair vertical guide line */}
          {hovered && (
            <line
              x1={xAt(hoverIdx)}
              x2={xAt(hoverIdx)}
              y1={padT}
              y2={padT + plotH}
              stroke="#64748b"
              strokeWidth="1"
              strokeDasharray="3 3"
              strokeOpacity="0.7"
              className="pointer-events-none"
            />
          )}

          <path d={lawPath} fill="none" stroke="#1e3a8a" strokeWidth="2.2" strokeLinejoin="round" />
          <path d={polPath} fill="none" stroke="#0d9488" strokeWidth="2.2" strokeLinejoin="round" />

          {series.map((s, i) => {
            const active = i === hoverIdx;
            return (
              <g key={s.ym}>
                <circle
                  cx={xAt(i)}
                  cy={yAt(s.laws)}
                  r={active ? 5 : 3}
                  fill="#1e3a8a"
                  stroke={active ? '#ffffff' : 'none'}
                  strokeWidth={active ? 1.8 : 0}
                  className="transition-[r] duration-150 ease-out motion-reduce:transition-none"
                />
                <circle
                  cx={xAt(i)}
                  cy={yAt(s.policies)}
                  r={active ? 5 : 3}
                  fill="#0d9488"
                  stroke={active ? '#ffffff' : 'none'}
                  strokeWidth={active ? 1.8 : 0}
                  className="transition-[r] duration-150 ease-out motion-reduce:transition-none"
                />
                <circle
                  cx={xAt(i)}
                  cy={yAt(s.laws)}
                  r="12"
                  fill="transparent"
                  className="cursor-pointer"
                  onMouseEnter={(e) => handlePointEnter(i, e)}
                  onMouseMove={(e) => handlePointEnter(i, e)}
                  onMouseLeave={() => setHoverIdx(null)}
                />
                <circle
                  cx={xAt(i)}
                  cy={yAt(s.policies)}
                  r="12"
                  fill="transparent"
                  className="cursor-pointer"
                  onMouseEnter={(e) => handlePointEnter(i, e)}
                  onMouseMove={(e) => handlePointEnter(i, e)}
                  onMouseLeave={() => setHoverIdx(null)}
                />
                {isTickVisible(i) && (
                  <text
                    x={xAt(i)}
                    y={H - 12}
                    textAnchor="middle"
                    fontSize="11"
                    fontWeight="700"
                    fill="#334155"
                    style={{ fontVariantNumeric: 'tabular-nums' }}
                  >
                    {formatMonthLabel(s.ym)}
                  </text>
                )}
              </g>
            );
          })}
          </svg>
        </div>

        {hovered && (
          <div
            className="animate-fade-rise pointer-events-none absolute z-30 min-w-[144px] rounded-lg border border-white/10 bg-[#1e293b] px-3 py-2 text-xs text-slate-100 shadow-xl"
            style={{
              left: `${cursor.x}px`,
              top: `${cursor.y}px`,
              transform: `translate(${flipRight ? '14px' : 'calc(-100% - 14px)'}, ${flipDown ? '14px' : 'calc(-100% - 14px)'})`,
            }}
          >
            <p className="mb-1.5 border-b border-white/10 pb-1 text-[11px] font-semibold text-slate-300 tabular-nums">
              {formatMonthFull(hovered.ym)}
            </p>
            <div className="space-y-1">
              <p className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-blue-500" />
                  <strong className="font-semibold text-white">VBPL:</strong>
                </span>
                <span className="font-normal tabular-nums text-slate-200">{hovered.laws}</span>
              </p>
              <p className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-teal-400" />
                  <strong className="font-semibold text-white">CSNB:</strong>
                </span>
                <span className="font-normal tabular-nums text-slate-200">{hovered.policies}</span>
              </p>
            </div>
          </div>
        )}
      </div>
      <p className="text-center text-xs font-semibold text-slate-600">
        Biểu Đồ So Sánh Số Lượng VBPL và CSNB Theo Thời Gian
      </p>
    </div>
  );
}

export default function OverviewPage({ overview, laws = [], policies = [], employees = [], errorFiles = [], onNavigate }) {
  const [typeMode, setTypeMode] = useState('donut');
  const [rangeMonths, setRangeMonths] = useState(12);
  const [allChangesOpen, setAllChangesOpen] = useState(false);

  const totalLaws = overview ? overview.total : laws.length;
  const activeLaws = overview ? overview.active : laws.filter((l) => l.status === 'Còn hiệu lực').length;
  const expiredLaws = overview ? overview.expired : laws.filter((l) => l.status !== 'Còn hiệu lực').length;
  const missingFT = overview ? overview.missingFullTextCount : errorFiles.length;

  const activeEmployees = useMemo(
    () => employees.filter((e) => e.status === 'Active').length,
    [employees]
  );

  const statusBreakdown = useMemo(() => {
    const counts = new Map();
    for (const item of laws) {
      const s = item.status || 'Chưa xác định';
      counts.set(s, (counts.get(s) || 0) + 1);
    }
    const baseTotal = laws.length || totalLaws || 1;
    const rows = [
      { label: 'Còn hiệu lực', count: counts.get('Còn hiệu lực') ?? activeLaws, color: '#059669' },
      { label: 'Hết hiệu lực', count: counts.get('Hết hiệu lực') ?? expiredLaws, color: '#be123c' },
      { label: 'Còn hiệu lực một phần', count: counts.get('Còn hiệu lực một phần') ?? 0, color: '#d97706' },
    ];
    const used = rows.reduce((acc, r) => acc + r.count, 0);
    const other = Math.max(0, baseTotal - used);
    if (other > 0) rows.push({ label: 'Chưa xác định', count: other, color: '#94a3b8' });
    return { rows: rows.filter((r) => r.count > 0 || r.label !== 'Chưa xác định'), total: baseTotal };
  }, [laws, totalLaws, activeLaws, expiredLaws]);

  const needReviewCount = useMemo(
    () => laws.filter((l) => l.status && l.status !== 'Còn hiệu lực').length,
    [laws]
  );
  const reviewTotal = missingFT + needReviewCount;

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

  const [recentEvents, setRecentEvents] = useState([]);
  useEffect(() => {
    let alive = true;
    fetchRecentChanges(20)
      .then((res) => {
        if (alive) setRecentEvents(Array.isArray(res?.items) ? res.items : []);
      })
      .catch(() => {
        if (alive) setRecentEvents([]);
      });
    return () => {
      alive = false;
    };
  }, [overview]);

  const kpis = [
    { label: 'Văn bản pháp luật', value: totalLaws, alert: false },
    { label: 'Còn hiệu lực', value: activeLaws, alert: false },
    { label: 'Văn bản cần rà soát / lỗi', value: reviewTotal, alert: missingFT > 0 },
    { label: 'Nhân sự hoạt động', value: `${activeEmployees} / ${employees.length}`, alert: false },
  ];

  return (
    <div className="space-y-5">
      {/* Row 1: 4 KPIs full-width (badge title + crisp number only) */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {kpis.map((kpi) => (
          <div
            key={kpi.label}
            className={`card-hover-lift rounded-xl border bg-white p-4 shadow-xs ${
              kpi.alert ? 'border-rose-200/80' : 'border-slate-200/90'
            }`}
          >
            <span
              className={`animate-fade-rise inline-flex items-center rounded-md border px-2.5 py-0.5 text-xs font-semibold ${
                kpi.alert
                  ? 'border-rose-200 bg-rose-50 text-rose-800'
                  : 'border-slate-200 bg-slate-100 text-slate-700'
              }`}
            >
              {kpi.label}
            </span>
            <p
              className={`mt-3 text-[30px] font-bold leading-none tracking-tight tabular-nums ${
                kpi.alert ? 'text-rose-700' : 'text-slate-900'
              }`}
            >
              <AnimatedCount value={kpi.value} />
            </p>
          </div>
        ))}
      </div>

      {/* Row 2: 2 balanced columns */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
              Tình trạng kho dữ liệu
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 tabular-nums">
              Thống kê theo {statusBreakdown.total} văn bản đang tải
            </p>
          </div>
          <div className="mt-4 space-y-3.5 text-xs">
            {statusBreakdown.rows.map((r) => {
              const pct = Math.round((r.count / statusBreakdown.total) * 100);
              return (
                <div key={r.label}>
                  <div className="mb-1 flex items-center justify-between">
                    <span className="font-medium text-slate-700">{r.label}</span>
                    <span className="font-semibold text-slate-900 tabular-nums">
                      {r.count}/{statusBreakdown.total}{' '}
                      <span className="font-normal text-slate-500">({pct}%)</span>
                    </span>
                  </div>
                  <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100">
                    <div
                      className="h-full rounded-full transition-[width] duration-300 ease-out motion-reduce:transition-none"
                      style={{ width: `${pct}%`, backgroundColor: r.color }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>

        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
                Phân loại Văn bản Pháp luật
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 tabular-nums">
                Tổng {totalLaws} văn bản đang hoạt động
              </p>
            </div>
            <div className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setTypeMode('donut')}
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium ${
                  typeMode === 'donut' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                <PieChart className="h-3.5 w-3.5" />
                Biểu đồ
              </button>
              <button
                type="button"
                onClick={() => setTypeMode('list')}
                className={`inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium ${
                  typeMode === 'list' ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                <List className="h-3.5 w-3.5" />
                Chi tiết
              </button>
            </div>
          </div>

          <div className="mt-4">
            {lawTypes.length === 0 ? (
              <p className="py-6 text-center text-xs text-slate-500">Chưa có dữ liệu văn bản.</p>
            ) : typeMode === 'donut' ? (
              <DonutChart items={lawTypes} total={totalLaws} />
            ) : (
              <div className="space-y-2.5 text-xs">
                {lawTypes.map((item, idx) => {
                  const pct = totalLaws ? Math.round((item.count / totalLaws) * 100) : 0;
                  return (
                    <div key={item.label} className="flex items-center justify-between border-b border-slate-100 pb-2 last:border-0">
                      <span className="flex items-center gap-2 font-medium text-slate-700">
                        <span
                          className="h-2 w-2 rounded-full"
                          style={{ backgroundColor: DONUT_COLORS[idx % DONUT_COLORS.length] }}
                        />
                        {item.label}
                      </span>
                      <span className="font-semibold text-slate-900 tabular-nums">
                        {item.count} ({pct}%)
                      </span>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      </div>

      {/* Row 3: Full-width Dual-Line Chart */}
      <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
            Quản Lý Số Lượng File
          </h2>
          <div className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
            {[
              { label: '3 tháng', val: 3 },
              { label: '6 tháng', val: 6 },
              { label: '12 tháng', val: 12 },
              { label: 'Tất cả', val: 0 },
            ].map((opt) => (
              <button
                key={opt.label}
                type="button"
                onClick={() => setRangeMonths(opt.val)}
                className={`rounded-md px-2.5 py-1 font-medium ${
                  rangeMonths === opt.val ? 'bg-white text-slate-900 shadow-xs' : 'text-slate-600'
                }`}
              >
                {opt.label}
              </button>
            ))}
          </div>
        </div>
        <DualLineChart laws={laws} policies={policies} rangeMonths={rangeMonths} />
      </div>

      {/* Row 4: Full-width Real Admin Change Log */}
      <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white shadow-xs">
        <div className="flex items-center justify-between border-b border-slate-100 px-5 py-3.5">
          <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
            Thông báo thay đổi gần đây
          </h2>
          <button
            type="button"
            onClick={() => setAllChangesOpen(true)}
            className="inline-flex items-center gap-1 text-xs font-semibold text-slate-700 hover:text-slate-900"
          >
            Xem tất cả
            <ArrowRight className="h-3.5 w-3.5" />
          </button>
        </div>
        <ul className="divide-y divide-slate-100 text-xs">
          {recentEvents.length === 0 ? (
            <li className="px-5 py-8 text-center text-slate-500">
              Chưa có thay đổi nào được ghi nhận từ quản trị viên.
            </li>
          ) : (
            recentEvents.map((ev, idx) => {
              const badge = ACTION_BADGE[ev.action] || ACTION_BADGE.edit;
              return (
                <li
                  key={ev.id}
                  style={{ animationDelay: `${Math.min(idx * 35, 210)}ms` }}
                  className="animate-fade-rise flex flex-wrap items-center justify-between gap-2 px-5 py-3 hover:bg-slate-50/70"
                >
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-900 tabular-nums">{ev.doc_code}</span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                        {ev.store_type === 'policy' ? 'CSNB' : 'VBPL'}
                      </span>
                      <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${badge.cls}`}>
                        {badge.label}
                      </span>
                    </div>
                    <p className="mt-0.5 truncate text-slate-600">{ev.change_summary}</p>
                  </div>
                  <div className="shrink-0 text-right text-[11px] text-slate-500 tabular-nums">
                    <span className="block font-medium text-slate-700">{ev.actor_code || '—'}</span>
                    <span>{ev.created_at ? String(ev.created_at).slice(0, 16).replace('T', ' ') : '—'}</span>
                  </div>
                </li>
              );
            })
          )}
        </ul>
      </div>

      <Modal
        open={allChangesOpen}
        onClose={() => setAllChangesOpen(false)}
        title="Tất cả thay đổi gần đây"
        maxWidth="max-w-3xl"
      >
        {recentEvents.length === 0 ? (
          <div className="py-10 text-center text-sm text-slate-500">
            Hiện chưa có thay đổi gì
          </div>
        ) : (
          <ul className="max-h-[60vh] divide-y divide-slate-100 overflow-y-auto text-xs">
            {recentEvents.map((ev) => {
              const badge = ACTION_BADGE[ev.action] || ACTION_BADGE.edit;
              return (
                <li key={ev.id} className="flex flex-wrap items-center justify-between gap-2 py-3">
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2">
                      <span className="font-semibold text-slate-900 tabular-nums">{ev.doc_code}</span>
                      <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-600">
                        {ev.store_type === 'policy' ? 'CSNB' : 'VBPL'}
                      </span>
                      <span className={`rounded-full border px-2 py-0.5 text-[10px] font-medium ${badge.cls}`}>
                        {badge.label}
                      </span>
                    </div>
                    <p className="mt-0.5 text-slate-600">{ev.change_summary}</p>
                  </div>
                  <div className="shrink-0 text-right text-[11px] text-slate-500 tabular-nums">
                    <span className="block font-medium text-slate-700">{ev.actor_code || '—'}</span>
                    <span>{ev.created_at ? String(ev.created_at).slice(0, 16).replace('T', ' ') : '—'}</span>
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </Modal>
    </div>
  );
}
