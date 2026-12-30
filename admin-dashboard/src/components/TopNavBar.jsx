import { useState } from 'react';
import {
  LayoutDashboard,
  Scale,
  FileText,
  AlertTriangle,
  Users,
  RefreshCw,
  Menu,
  X,
} from 'lucide-react';
import AdminProfileMenu from './AdminProfileMenu';
import { TOP_NAV_ITEMS } from './navConfig';

const ICONS = {
  LayoutDashboard,
  Scale,
  FileText,
  AlertTriangle,
  Users,
};

const MAIN_IDS = new Set(['overview', 'laws', 'policies']);

export default function TopNavBar({
  activeTab,
  onSelectTab,
  counts = {},
  apiConnected = false,
  loading = false,
  onRefresh,
  currentUser = null,
  onLogout,
}) {
  const isAdmin = currentUser?.systemRole === 'admin';
  const visibleNavItems = isAdmin
    ? TOP_NAV_ITEMS
    : TOP_NAV_ITEMS.filter((it) => it.id !== 'errors' && it.id !== 'employees');
  const mainItems = visibleNavItems.filter((it) => MAIN_IDS.has(it.id));
  const adminItems = visibleNavItems.filter((it) => !MAIN_IDS.has(it.id));
  const [drawerOpen, setDrawerOpen] = useState(false);

  const handleSelect = (id) => {
    setDrawerOpen(false);
    onSelectTab(id);
  };

  const renderGroup = (title, items) => {
    if (!items.length) return null;
    return (
      <div className="space-y-1">
        <p className="px-3 pb-1 text-[10px] font-semibold tracking-wider text-slate-500 uppercase">
          {title}
        </p>
        {items.map((item) => {
          const Icon = ICONS[item.icon] || FileText;
          const isActive = activeTab === item.id;
          const count = counts[item.id];
          return (
            <button
              key={item.id}
              type="button"
              aria-current={isActive ? 'page' : undefined}
              onClick={() => handleSelect(item.id)}
              className={`group flex w-full items-center justify-between gap-2 rounded-lg px-3 py-2 text-left text-sm transition-colors duration-150 motion-reduce:transition-none ${
                isActive
                  ? 'border-l-2 border-sky-300 bg-white/12 font-semibold text-slate-50 ring-1 ring-white/10'
                  : 'text-slate-300 hover:bg-white/10 hover:text-white'
              }`}
            >
              <span className="flex min-w-0 items-center gap-2.5">
                <Icon
                  className={`h-4 w-4 shrink-0 ${
                    isActive ? 'text-sky-200' : 'text-slate-400 group-hover:text-slate-200'
                  }`}
                />
                <span className="truncate">{item.label}</span>
              </span>
              {typeof count === 'number' && count > 0 && (
                <span
                  className={`shrink-0 text-xs tabular-nums ${
                    isActive ? 'font-semibold text-slate-100' : 'text-slate-400'
                  }`}
                >
                  {count}
                </span>
              )}
            </button>
          );
        })}
      </div>
    );
  };

  const sidebarContent = (
    <div className="flex h-full flex-col text-slate-200">
      {/* Brand */}
      <div className="flex items-center justify-between border-b border-white/10 px-4 py-4">
        <button
          type="button"
          onClick={() => handleSelect('overview')}
          className="flex items-center gap-2.5 text-left focus:outline-none"
        >
          <span className="flex h-8 w-8 items-center justify-center rounded-lg bg-white/10 text-white ring-1 ring-white/15">
            <Scale className="h-4 w-4" />
          </span>
          <span className="flex items-center gap-2">
            <span className="text-sm font-bold tracking-tight text-white">VN Legal</span>
            <span
              title={apiConnected ? 'Đang kết nối' : 'Ngoại tuyến'}
              className={`inline-block h-2 w-2 rounded-full ${
                apiConnected ? 'bg-emerald-400' : 'bg-amber-400'
              }`}
            />
          </span>
        </button>
        <button
          type="button"
          onClick={() => setDrawerOpen(false)}
          className="rounded-md p-1 text-slate-400 hover:bg-white/10 hover:text-white lg:hidden"
          aria-label="Đóng menu"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Grouped Navigation */}
      <nav aria-label="Điều hướng chính" className="flex-1 space-y-5 overflow-y-auto px-3 py-4">
        {renderGroup('CHÍNH', mainItems)}
        {renderGroup('QUẢN TRỊ', adminItems)}
      </nav>

      {/* Footer actions */}
      <div className="space-y-2 border-t border-white/10 p-3">
        <button
          type="button"
          onClick={onRefresh}
          className="flex w-full items-center justify-center gap-2 rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-white/10 hover:text-white"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Làm mới</span>
        </button>
        <div className="rounded-lg bg-white/5 px-1 py-1">
          <AdminProfileMenu user={currentUser} onLogout={onLogout} />
        </div>
      </div>
    </div>
  );

  return (
    <>
      {/* Mobile slim header (< lg) */}
      <header
        className="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-white/10 px-4 text-white lg:hidden"
        style={{ backgroundColor: 'var(--surface-sidebar)' }}
      >
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="rounded-md p-1.5 text-slate-200 hover:bg-white/10"
            aria-label="Mở menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-bold tracking-tight">VN Legal</span>
          <span
            className={`inline-block h-2 w-2 rounded-full ${
              apiConnected ? 'bg-emerald-400' : 'bg-amber-400'
            }`}
          />
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded-md p-1.5 text-slate-200 hover:bg-white/10"
          aria-label="Làm mới"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </header>

      {/* Mobile drawer */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setDrawerOpen(false)} />
          <aside
            className="relative z-10 h-full w-60 max-w-[80vw] shadow-xl"
            style={{ backgroundColor: 'var(--surface-sidebar)' }}
          >
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Desktop sticky sidebar (lg+) */}
      <aside
        className="sticky top-0 hidden h-screen w-[252px] shrink-0 border-r border-white/10 lg:block"
        style={{ backgroundColor: 'var(--surface-sidebar)' }}
      >
        {sidebarContent}
      </aside>
    </>
  );
}
