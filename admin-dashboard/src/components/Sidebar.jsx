import {
  LayoutDashboard,
  Scale,
  FileCheck2,
  AlertTriangle,
  Users,
  ShieldCheck,
  X,
} from 'lucide-react';

export default function Sidebar({
  activeTab,
  onSelectTab,
  counts,
  apiConnected = false,
  mobileOpen,
  onCloseMobile,
}) {
  const navItems = [
    {
      id: 'overview',
      label: 'Tổng quan',
      icon: LayoutDashboard,
      count: null,
    },
    {
      id: 'laws',
      label: 'Văn bản Pháp luật',
      icon: Scale,
      count: counts.laws,
    },
    {
      id: 'policies',
      label: 'Chính sách Nội bộ',
      icon: FileCheck2,
      count: counts.policies,
    },
    {
      id: 'errors',
      label: 'Tài liệu Lỗi',
      icon: AlertTriangle,
      count: counts.errors,
    },
    {
      id: 'employees',
      label: 'Nhân sự',
      icon: Users,
      count: counts.employees,
    },
  ];

  return (
    <>
      {mobileOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-900/40 backdrop-blur-xs lg:hidden"
          onClick={onCloseMobile}
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex w-64 flex-col border-r border-slate-200 bg-white transition-transform duration-200 lg:static lg:translate-x-0 ${
          mobileOpen ? 'translate-x-0' : '-translate-x-full'
        }`}
      >
        <div className="flex h-16 items-center justify-between border-b border-slate-200 px-5">
          <div className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-indigo-900 text-white shadow-xs">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <p className="text-sm font-bold tracking-tight text-slate-900">
                VN Legal AI
              </p>
              <p className="text-[11px] font-medium text-slate-500">
                Admin Dashboard
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onCloseMobile}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600 lg:hidden"
            aria-label="Đóng menu"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <nav className="flex-1 space-y-1 px-3 py-4">
          <p className="px-3 pb-2 text-[11px] font-semibold tracking-wider text-slate-400 uppercase">
            Điều hướng
          </p>
          {navItems.map((item) => {
            const Icon = item.icon;
            const isActive = activeTab === item.id;
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => {
                  onSelectTab(item.id);
                  onCloseMobile();
                }}
                className={`flex w-full items-center justify-between rounded-lg px-3 py-2.5 text-sm font-medium transition-colors ${
                  isActive
                    ? 'bg-indigo-50 text-indigo-900'
                    : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                }`}
              >
                <span className="flex items-center gap-3">
                  <Icon
                    className={`h-4 w-4 ${
                      isActive ? 'text-indigo-700' : 'text-slate-400'
                    }`}
                  />
                  {item.label}
                </span>
                {item.count !== null && (
                  <span
                    className={`rounded-full px-2 py-0.5 text-xs font-semibold tabular-nums ${
                      isActive
                        ? 'bg-indigo-100 text-indigo-800'
                        : 'bg-slate-100 text-slate-600'
                    }`}
                  >
                    {item.count}
                  </span>
                )}
              </button>
            );
          })}
        </nav>

        <div className="border-t border-slate-200 p-4">
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3">
            <p className="text-xs font-semibold text-slate-700">
              Dữ liệu trực tiếp
            </p>
            <div className="mt-1.5 flex items-center gap-1.5">
              <span
                className={`h-2 w-2 rounded-full ${
                  apiConnected ? 'bg-emerald-500' : 'bg-amber-500'
                }`}
              />
              <span className="text-[11px] font-medium text-slate-600">
                {apiConnected ? 'Đã kết nối Supabase API' : 'Chưa kết nối API'}
              </span>
            </div>
          </div>
        </div>
      </aside>
    </>
  );
}
