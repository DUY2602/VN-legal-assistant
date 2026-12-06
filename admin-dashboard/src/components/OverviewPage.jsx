import { useMemo } from 'react';
import {
  FileText,
  CheckCircle2,
  AlertTriangle,
  Users,
  ArrowRight,
  FileWarning,
  FolderOpen,
} from 'lucide-react';
import { SYSTEM_HEALTH } from '../data/dashboardData';

function groupBy(items, key) {
  const map = new Map();
  for (const item of items) {
    const val = item[key] || 'Khác';
    map.set(val, (map.get(val) || 0) + 1);
  }
  return Array.from(map.entries())
    .map(([label, count]) => ({ label, count }))
    .sort((a, b) => b.count - a.count);
}

export default function OverviewPage({ laws, policies, employees, onNavigate }) {
  const totalDocs = laws.length + policies.length;

  const activeLaws = useMemo(
    () => laws.filter((l) => l.status === 'Còn hiệu lực').length,
    [laws]
  );
  const issueLaws = useMemo(
    () => laws.filter((l) => l.status !== 'Còn hiệu lực'),
    [laws]
  );

  const approvedPolicies = useMemo(
    () => policies.filter((p) => p.status === 'Approved').length,
    [policies]
  );
  const issuePolicies = useMemo(
    () => policies.filter((p) => p.status !== 'Approved'),
    [policies]
  );

  const activeEmployees = useMemo(
    () => employees.filter((e) => e.status === 'Active').length,
    [employees]
  );

  const lawTypes = useMemo(() => groupBy(laws, 'type'), [laws]);
  const policyCategories = useMemo(() => groupBy(policies, 'category'), [policies]);

  const totalErrorOrPending =
    SYSTEM_HEALTH.missingFullText + issueLaws.length + issuePolicies.length;

  const kpis = [
    {
      label: 'Tổng số tài liệu',
      value: totalDocs,
      sub: `${laws.length} Pháp luật · ${policies.length} Chính sách`,
      icon: FileText,
      accent: 'bg-indigo-50 text-indigo-700',
    },
    {
      label: 'Đang hiệu lực / Đã duyệt',
      value: activeLaws + approvedPolicies,
      sub: `${activeLaws} Luật hiệu lực · ${approvedPolicies} Policy đã duyệt`,
      icon: CheckCircle2,
      accent: 'bg-emerald-50 text-emerald-700',
    },
    {
      label: 'File lỗi / Cần kiểm tra',
      value: totalErrorOrPending,
      sub: `${SYSTEM_HEALTH.missingFullText} thiếu file · ${issueLaws.length} luật · ${issuePolicies.length} policy`,
      icon: AlertTriangle,
      accent: 'bg-rose-50 text-rose-700',
    },
    {
      label: 'Nhân sự hoạt động',
      value: `${activeEmployees} / ${employees.length}`,
      sub: `${employees.filter((e) => e.accessLevel === 'Admin').length} Admin · ${employees.filter((e) => e.accessLevel === 'Editor').length} Editor`,
      icon: Users,
      accent: 'bg-blue-50 text-blue-700',
    },
  ];

  return (
    <div className="space-y-6">
      {/* 4 Operational KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
        {kpis.map((kpi) => {
          const Icon = kpi.icon;
          return (
            <div
              key={kpi.label}
              className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs"
            >
              <div className="flex items-start justify-between">
                <div>
                  <p className="text-xs font-medium text-slate-500">{kpi.label}</p>
                  <p className="mt-2 text-2xl font-bold tracking-tight text-slate-900 tabular-nums">
                    {kpi.value}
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

      {/* Middle Row: Per-type Breakdown */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        {/* Laws by Type */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Phân loại Văn bản Pháp luật
              </h2>
              <p className="text-xs text-slate-500">
                Tổng {laws.length} văn bản theo loại hình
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
            {lawTypes.map((item) => {
              const pct = laws.length ? Math.round((item.count / laws.length) * 100) : 0;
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
            })}
          </div>
        </div>

        {/* Policies by Category */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Phân loại Chính sách Nội bộ
              </h2>
              <p className="text-xs text-slate-500">
                Tổng {policies.length} chính sách theo danh mục
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('policies')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:text-indigo-900"
            >
              Quản lý
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-4 space-y-3">
            {policyCategories.map((item) => {
              const pct = policies.length
                ? Math.round((item.count / policies.length) * 100)
                : 0;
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
                      className="h-full rounded-full bg-blue-600"
                      style={{ width: `${pct}%` }}
                    />
                  </div>
                </div>
              );
            })}
          </div>
        </div>
      </div>

      {/* Bottom Row: File Errors & Items Needing Attention */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Missing / Failed Files */}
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
              Phân tích lỗi
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>
          <div className="mt-4 space-y-3 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-rose-100 bg-rose-50 px-3 py-2.5">
              <span className="font-medium text-rose-900">
                Tổng file bị lỗi / thiếu toàn văn
              </span>
              <span className="text-sm font-bold text-rose-700 tabular-nums">
                {SYSTEM_HEALTH.missingFullText}
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
              <span className="text-slate-600">Lỗi nguồn / giới hạn tốc độ tải</span>
              <span className="font-semibold text-slate-900 tabular-nums">
                {SYSTEM_HEALTH.missingRateLimit} file
              </span>
            </div>
            <div className="flex items-center justify-between rounded-lg border border-slate-100 bg-slate-50 px-3 py-2">
              <span className="text-slate-600">Không có tệp đính kèm tải được</span>
              <span className="font-semibold text-slate-900 tabular-nums">
                {SYSTEM_HEALTH.missingNoAttachment} file
              </span>
            </div>
            <div className="flex items-center justify-between border-t border-slate-100 pt-2.5 text-slate-500">
              <span className="inline-flex items-center gap-1.5">
                <FolderOpen className="h-3.5 w-3.5" />
                File cục bộ hiện có
              </span>
              <span className="font-semibold text-slate-800 tabular-nums">
                {SYSTEM_HEALTH.localLegalTxt} .txt · {SYSTEM_HEALTH.localPolicyMd} .md
              </span>
            </div>
          </div>
        </div>

        {/* Documents Needing Review */}
        <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs lg:col-span-2">
          <div className="flex items-center justify-between border-b border-slate-100 pb-3">
            <div>
              <h2 className="text-sm font-semibold text-slate-900">
                Tài liệu Cần Kiểm tra / Chờ duyệt
              </h2>
              <p className="text-xs text-slate-500">
                {issueLaws.length} văn bản pháp luật chưa xác định/hết hiệu lực ·{' '}
                {issuePolicies.length} chính sách chưa duyệt
              </p>
            </div>
            <button
              type="button"
              onClick={() => onNavigate('laws')}
              className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-700 hover:text-indigo-900"
            >
              Xem tất cả
              <ArrowRight className="h-3.5 w-3.5" />
            </button>
          </div>

          <div className="mt-4 overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-200 bg-slate-50 font-semibold text-slate-600">
                <tr>
                  <th className="px-3 py-2">Mã / Số hiệu</th>
                  <th className="px-3 py-2">Tên tài liệu</th>
                  <th className="px-3 py-2">Loại</th>
                  <th className="px-3 py-2">Trạng thái</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {issueLaws.slice(0, 4).map((l) => (
                  <tr key={l.id} className="hover:bg-slate-50/70">
                    <td className="px-3 py-2 font-semibold whitespace-nowrap text-indigo-900 tabular-nums">
                      {l.docNo}
                    </td>
                    <td className="max-w-xs truncate px-3 py-2 text-slate-800">
                      {l.title}
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap text-slate-500">
                      {l.type}
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      <span className="inline-flex rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                        {l.status}
                      </span>
                    </td>
                  </tr>
                ))}
                {issuePolicies.slice(0, 2).map((p) => (
                  <tr key={p.id} className="hover:bg-slate-50/70">
                    <td className="px-3 py-2 font-semibold whitespace-nowrap text-indigo-900 tabular-nums">
                      {p.code}
                    </td>
                    <td className="max-w-xs truncate px-3 py-2 text-slate-800">
                      {p.title}
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap text-slate-500">
                      Chính sách
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">
                      <span className="inline-flex rounded-full border border-amber-200 bg-amber-50 px-2 py-0.5 text-[11px] font-medium text-amber-700">
                        {p.status}
                      </span>
                    </td>
                  </tr>
                ))}
                {issueLaws.length === 0 && issuePolicies.length === 0 && (
                  <tr>
                    <td colSpan={4} className="px-3 py-6 text-center text-slate-500">
                      Tất cả tài liệu đều đang có hiệu lực / đã duyệt.
                    </td>
                  </tr>
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
