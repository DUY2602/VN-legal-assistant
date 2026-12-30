import { useEffect, useMemo, useRef, useState } from 'react';
import { ArrowRight, PieChart, List, Scale, CheckCircle2, AlertTriangle, Users } from 'lucide-react';
import { fetchRecentChanges } from '../services/adminApi';
import Modal from './Modal';
import { useSlidingPill } from './useSlidingPill';
import GlassDropdown from './GlassDropdown';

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
    <div data-donut-wrap className="animate-tab-swap relative flex flex-col items-center gap-6 sm:flex-row sm:items-center">
      <div
        className="relative h-56 w-56 shrink-0"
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
            transform: `translate(${cursor.x < 170 ? '26px' : 'calc(-100% - 26px)'}, ${cursor.y < 64 ? '26px' : 'calc(-100% - 26px)'})`,
          }}
        >
          <div className="flex items-center gap-2">
            <span
              className="h-2.5 w-2.5 shrink-0 rounded-full"
              style={{ backgroundColor: getTypeColor(activeItem.label, hoverIdx) }}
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
              onMouseEnter={(e) => {
                updateCursor(e);
                setHoverIdx(idx);
              }}
              onMouseMove={updateCursor}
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

function ExpiryLineChart({ laws }) {
  const wrapRef = useRef(null);
  const [hoverIdx, setHoverIdx] = useState(null);
  const [cursor, setCursor] = useState({ x: 0, y: 0 });
  const [yearFilter, setYearFilter] = useState('ALL');
  const [monthFilter, setMonthFilter] = useState('ALL');

  const expiryDocs = useMemo(() => {
    return laws
      .filter((d) => d.expiryDate || d.ngayHetHieuLuc || (d.status && d.status !== 'Còn hiệu lực'))
      .map((d) => {
        const rawDate = d.expiryDate || d.ngayHetHieuLuc || d.updatedAt || d.effectiveDate || '';
        const m = /^(\d{4})-(\d{2})(?:-(\d{2}))?/.exec(String(rawDate));
        if (!m) return null;
        return {
          id: d.id,
          year: m[1],
          month: m[2],
          day: m[3] || '01',
          isExpired: String(d.status || '').toLowerCase().includes('hết hiệu lực'),
        };
      })
      .filter(Boolean);
  }, [laws]);

  const availableYears = useMemo(
    () => Array.from(new Set(expiryDocs.map((d) => d.year))).sort((a, b) => a.localeCompare(b)),
    [expiryDocs]
  );

  const series = useMemo(() => {
    const filtered = expiryDocs.filter((d) => {
      if (yearFilter !== 'ALL' && d.year !== yearFilter) return false;
      if (monthFilter !== 'ALL' && d.month !== monthFilter) return false;
      return true;
    });
    const map = new Map();
    for (const d of filtered) {
      let key;
      let label;
      if (yearFilter === 'ALL') {
        key = d.year;
        label = d.year;
      } else if (monthFilter === 'ALL') {
        key = `${d.year}-${d.month}`;
        label = `T${d.month}`;
      } else {
        key = `${d.year}-${d.month}-${d.day}`;
        label = `${d.day}/${d.month}`;
      }
      if (!map.has(key)) map.set(key, { key, label, count: 0 });
      map.get(key).count += 1;
    }
    return Array.from(map.values()).sort((a, b) => a.key.localeCompare(b.key));
  }, [expiryDocs, yearFilter, monthFilter]);

  const W = 760;
  const H = 230;
  const padL = 42;
  const padR = 20;
  const padT = 18;
  const padB = 36;
  const plotW = W - padL - padR;
  const plotH = H - padT - padB;
  const maxVal = Math.max(1, ...series.map((s) => s.count));
  const xAt = (i) => (series.length === 1 ? padL + plotW / 2 : padL + (i / (series.length - 1)) * plotW);
  const yAt = (v) => padT + plotH - (v / maxVal) * plotH;
  const linePath = series.map((s, i) => `${i === 0 ? 'M' : 'L'} ${xAt(i)} ${yAt(s.count)}`).join(' ');
  const yTicks = [0, Math.round(maxVal / 2), maxVal];
  const labelStep = Math.max(1, Math.ceil(series.length / 10));

  const handlePointEnter = (idx, e) => {
    setHoverIdx(idx);
    const wrapRect = wrapRef.current?.getBoundingClientRect();
    if (wrapRect) setCursor({ x: e.clientX - wrapRect.left, y: e.clientY - wrapRect.top });
  };

  const hovered = hoverIdx !== null ? series[hoverIdx] : null;
  const flipRight = cursor.x < 165;
  const flipDown = cursor.y < 92;

  return (
    <div className="space-y-3">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <span className="inline-flex items-center gap-1.5 text-xs font-medium text-slate-700">
          <span className="h-2.5 w-2.5 rounded-full bg-rose-700" />
          Văn bản hết hiệu lực / cần thay thế
        </span>
        <div className="flex flex-wrap items-center gap-2 text-xs">
          <GlassDropdown
            value={yearFilter}
            onChange={(val) => {
              setYearFilter(val);
              if (val === 'ALL') setMonthFilter('ALL');
            }}
            options={[
              { value: 'ALL', label: 'Tất cả năm' },
              ...availableYears.map((y) => ({ value: y, label: `Năm ${y}` })),
            ]}
            align="right"
          />
          <GlassDropdown
            value={monthFilter}
            disabled={yearFilter === 'ALL'}
            onChange={(val) => setMonthFilter(val)}
            options={[
              { value: 'ALL', label: 'Tất cả tháng' },
              ...Array.from({ length: 12 }, (_, i) => String(i + 1).padStart(2, '0')).map((m) => ({
                value: m,
                label: `Tháng ${m}`,
              })),
            ]}
            align="right"
          />
        </div>
      </div>

      {series.length === 0 ? (
        <div className="rounded-lg border border-dashed border-slate-200 bg-slate-50/70 py-12 text-center text-xs text-slate-500">
          Không có văn bản nào hết hiệu lực trong khoảng thời gian này.
        </div>
      ) : (
        <div ref={wrapRef} className="relative">
          <div className="overflow-x-auto">
            <svg
              viewBox={`0 0 ${W} ${H}`}
              className="h-[230px] w-full min-w-[520px]"
              onMouseLeave={() => setHoverIdx(null)}
            >
              {yTicks.map((t) => (
                <g key={t}>
                  <line x1={padL} x2={W - padR} y1={yAt(t)} y2={yAt(t)} stroke="#e2e8f0" strokeDasharray="3 3" />
                  <text x={padL - 8} y={yAt(t) + 4} textAnchor="end" fontSize="11" fontWeight="700" fill="#334155">
                    {t}
                  </text>
                </g>
              ))}
              <line x1={padL} x2={padL} y1={padT} y2={padT + plotH} stroke="#cbd5e1" strokeWidth="1.2" />
              <line x1={padL} x2={W - padR} y1={padT + plotH} y2={padT + plotH} stroke="#cbd5e1" strokeWidth="1.2" />
              {hovered && (
                <line
                  x1={xAt(hoverIdx)}
                  x2={xAt(hoverIdx)}
                  y1={padT}
                  y2={padT + plotH}
                  stroke="#64748b"
                  strokeWidth="1"
                  strokeDasharray="3 3"
                  className="pointer-events-none"
                />
              )}
              <path d={linePath} fill="none" stroke="#be123c" strokeWidth="2.4" strokeLinejoin="round" />
              {series.map((s, i) => {
                const active = i === hoverIdx;
                return (
                  <g key={s.key}>
                    <circle
                      cx={xAt(i)}
                      cy={yAt(s.count)}
                      r={active ? 5.5 : 3.5}
                      fill="#be123c"
                      stroke={active ? '#ffffff' : 'none'}
                      strokeWidth={active ? 1.8 : 0}
                    />
                    <circle
                      cx={xAt(i)}
                      cy={yAt(s.count)}
                      r="12"
                      fill="transparent"
                      className="cursor-pointer"
                      onMouseEnter={(e) => handlePointEnter(i, e)}
                      onMouseMove={(e) => handlePointEnter(i, e)}
                      onMouseLeave={() => setHoverIdx(null)}
                    />
                    {(i % labelStep === 0 || i === series.length - 1) && (
                      <text x={xAt(i)} y={H - 12} textAnchor="middle" fontSize="11" fontWeight="700" fill="#334155">
                        {s.label}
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
              <p className="mb-1 border-b border-white/10 pb-1 text-[11px] font-semibold text-slate-300 tabular-nums">
                {hovered.label}
              </p>
              <p className="flex items-center justify-between gap-3">
                <span className="inline-flex items-center gap-1.5">
                  <span className="h-2 w-2 rounded-full bg-rose-400" />
                  <strong className="font-semibold text-white">Hết hiệu lực:</strong>
                </span>
                <span className="font-normal tabular-nums text-slate-200">{hovered.count}</span>
              </p>
            </div>
          )}
        </div>
      )}
      <p className="text-center text-xs font-semibold text-slate-600">
        Biểu Đồ Theo Dõi Thời Gian Hết Hiệu Lực Văn Bản Pháp Luật
      </p>
    </div>
  );
}

export default function OverviewPage({ overview, laws = [], policies = [], employees = [], errorFiles = [], onNavigate, onOpenChange }) {
  const [typeMode, setTypeMode] = useState('donut');
  const [rangeMonths, setRangeMonths] = useState(12);
  const [allChangesOpen, setAllChangesOpen] = useState(false);
  const modeBarRef = useRef(null);
  const modePill = useSlidingPill(modeBarRef, typeMode);

  const totalLaws = overview ? overview.total : laws.length;
  const activeLaws = overview ? overview.active : laws.filter((l) => l.status === 'Còn hiệu lực').length;
  const expiredLaws = overview ? overview.expired : laws.filter((l) => l.status !== 'Còn hiệu lực').length;
  const missingFT = overview ? overview.missingFullTextCount : errorFiles.length;

  const activeEmployees = useMemo(
    () => employees.filter((e) => e.status === 'Active').length,
    [employees]
  );

  const statusBreakdown = useMemo(() => {
    if (overview) {
      const baseTotal = overview.total || 1;
      const act = overview.active || 0;
      const exp = overview.expired || 0;
      const unk = Math.max(0, overview.unknown ?? (baseTotal - act - exp));
      const rows = [
        { label: 'Còn hiệu lực', count: act, color: '#059669' },
        { label: 'Hết hiệu lực', count: exp, color: '#be123c' },
        { label: 'Chưa xác định / Cần rà soát', count: unk, color: '#f59e0b' },
      ];
      return { rows, total: baseTotal };
    }
    const counts = new Map();
    for (const item of laws) {
      const s = item.status || 'Chưa xác định';
      counts.set(s, (counts.get(s) || 0) + 1);
    }
    const baseTotal = laws.length || 1;
    const act = counts.get('Còn hiệu lực') || 0;
    const exp = counts.get('Hết hiệu lực') || 0;
    const unk = Math.max(0, baseTotal - act - exp);
    return {
      rows: [
        { label: 'Còn hiệu lực', count: act, color: '#059669' },
        { label: 'Hết hiệu lực', count: exp, color: '#be123c' },
        { label: 'Chưa xác định / Cần rà soát', count: unk, color: '#f59e0b' },
      ],
      total: baseTotal,
    };
  }, [overview, laws]);

  const unknownCount = overview ? Math.max(0, overview.unknown ?? (overview.total - overview.active - overview.expired)) : 0;
  const reviewTotal = missingFT + (overview ? unknownCount : laws.filter((l) => l.status && l.status !== 'Còn hiệu lực').length);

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
    {
      label: 'Văn bản pháp luật',
      value: totalLaws,
      alert: false,
      icon: Scale,
      bg: 'radial-gradient(ellipse 85% 95% at 96% 10%, rgba(56,189,248,0.55) 0%, rgba(125,211,252,0.28) 38%, transparent 72%), radial-gradient(ellipse 70% 80% at 58% 0%, rgba(216,180,254,0.38) 0%, transparent 65%), radial-gradient(ellipse 55% 65% at 15% 0%, rgba(226,232,240,0.45) 0%, transparent 60%), #ffffff',
    },
    {
      label: 'Còn hiệu lực',
      value: activeLaws,
      alert: false,
      icon: CheckCircle2,
      bg: 'radial-gradient(ellipse 85% 95% at 96% 18%, rgba(251,146,60,0.45) 0%, rgba(253,186,116,0.22) 38%, transparent 72%), radial-gradient(ellipse 70% 85% at 52% 5%, rgba(110,231,183,0.42) 0%, transparent 66%), radial-gradient(ellipse 55% 65% at 15% 0%, rgba(207,250,254,0.45) 0%, transparent 60%), #ffffff',
    },
    {
      label: 'Văn bản cần rà soát / lỗi',
      value: reviewTotal,
      alert: missingFT > 0,
      icon: AlertTriangle,
      bg: 'radial-gradient(ellipse 85% 95% at 96% 18%, rgba(251,191,36,0.48) 0%, rgba(253,224,71,0.20) 38%, transparent 72%), radial-gradient(ellipse 70% 80% at 58% 5%, rgba(244,114,182,0.32) 0%, transparent 66%), radial-gradient(ellipse 55% 65% at 12% 0%, rgba(226,232,240,0.45) 0%, transparent 60%), #ffffff',
    },
    {
      label: 'Nhân sự hoạt động',
      value: `${activeEmployees} / ${employees.length}`,
      alert: false,
      icon: Users,
      bg: 'radial-gradient(ellipse 85% 95% at 96% 15%, rgba(34,211,238,0.52) 0%, rgba(103,232,249,0.24) 38%, transparent 72%), radial-gradient(ellipse 70% 80% at 56% 5%, rgba(251,146,60,0.24) 0%, transparent 65%), radial-gradient(ellipse 55% 65% at 18% 0%, rgba(252,231,243,0.45) 0%, transparent 60%), #ffffff',
    },
  ];

  return (
    <div className="space-y-5">
      {/* Row 1: 4 KPIs full-width (left-aligned aurora mesh cards: icon -> number -> plain title) */}
      <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              style={{ background: kpi.bg }}
              className={`card-hover-lift flex flex-col items-start justify-between rounded-2xl border p-5 text-left shadow-xs ${
                kpi.alert ? 'border-rose-200/80' : 'border-slate-200/70'
              }`}
            >
              <span className="flex h-9 w-9 items-center justify-center rounded-full border border-slate-200/60 bg-white text-slate-800 shadow-sm">
                <Icon className="h-4 w-4" />
              </span>
              <p
                className={`mt-4 text-[32px] font-bold leading-none tracking-tight tabular-nums ${
                  kpi.alert ? 'text-rose-700' : 'text-slate-900'
                }`}
              >
                <AnimatedCount value={kpi.value} />
              </p>
              <p className="mt-1.5 text-sm font-semibold text-slate-700">
                {kpi.label}
              </p>
            </div>
          );
        })}
      </div>

      {/* Row 2: 1/3 : 2/3 asymmetric columns */}
      <div className="grid grid-cols-1 gap-5 lg:grid-cols-3">
        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs lg:col-span-1">
          <div className="border-b border-slate-100 pb-3">
            <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
              Tình trạng kho dữ liệu
            </h2>
            <p className="mt-0.5 text-xs text-slate-500 tabular-nums">
              Thống kê trên tổng {statusBreakdown.total} văn bản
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

        <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
                Phân loại Văn bản Pháp luật
              </h2>
              <p className="mt-0.5 text-xs text-slate-500 tabular-nums">
                Tổng {totalLaws} văn bản đang hoạt động
              </p>
            </div>
            <div ref={modeBarRef} className="relative inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 p-0.5 text-xs">
              <span
                aria-hidden="true"
                className="pointer-events-none absolute top-0.5 bottom-0.5 left-0 rounded-md bg-white shadow-xs transition-[transform,width] duration-200 ease-out motion-reduce:transition-none"
                style={modePill}
              />
              <button
                type="button"
                data-tab-key="donut"
                onClick={() => setTypeMode('donut')}
                className={`relative z-10 inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium transition-colors ${
                  typeMode === 'donut' ? 'text-slate-900' : 'text-slate-600'
                }`}
              >
                <PieChart className="h-3.5 w-3.5" />
                Biểu đồ
              </button>
              <button
                type="button"
                data-tab-key="list"
                onClick={() => setTypeMode('list')}
                className={`relative z-10 inline-flex items-center gap-1 rounded-md px-2 py-1 font-medium transition-colors ${
                  typeMode === 'list' ? 'text-slate-900' : 'text-slate-600'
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
                          style={{ backgroundColor: getTypeColor(item.label, idx) }}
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

      {/* Row 3: Full-width Expiry Tracking Chart */}
      <div className="card-hover-lift rounded-xl border border-slate-200/90 bg-white p-5 shadow-xs">
        <div className="mb-4 flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
          <h2 className="text-[15px] font-semibold tracking-tight text-slate-900">
            Theo Dõi Thời Gian Hết Hiệu Lực
          </h2>
        </div>
        <ExpiryLineChart laws={laws} />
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
              const openEv = () => onOpenChange?.(ev);
              return (
                <li
                  key={ev.id}
                  role="button"
                  tabIndex={0}
                  onClick={openEv}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      openEv();
                    }
                  }}
                  style={{ animationDelay: `${Math.min(idx * 35, 210)}ms` }}
                  className="animate-fade-rise flex cursor-pointer flex-wrap items-center justify-between gap-2 px-5 py-3 transition-colors hover:bg-slate-50"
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
              const openEv = () => {
                setAllChangesOpen(false);
                onOpenChange?.(ev);
              };
              return (
                <li
                  key={ev.id}
                  role="button"
                  tabIndex={0}
                  onClick={openEv}
                  onKeyDown={(e) => {
                    if (e.key === 'Enter' || e.key === ' ') {
                      e.preventDefault();
                      openEv();
                    }
                  }}
                  className="flex cursor-pointer flex-wrap items-center justify-between gap-2 rounded-lg px-2 py-3 transition-colors hover:bg-slate-50"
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
