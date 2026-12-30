import { useLayoutEffect, useRef, useState } from 'react';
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

function handleSpotlight(e) {
  const rect = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty('--mx', `${e.clientX - rect.left}px`);
  e.currentTarget.style.setProperty('--my', `${e.clientY - rect.top}px`);
}

function SidebarNavList({ items, activeTab, counts, onSelect, label, btnRefs }) {
  if (!items.length) return null;
  return (
    <div className="space-y-1">
      <p className="px-3 pb-1 text-[10px] font-semibold tracking-wider text-slate-400 uppercase">
        {label}
      </p>
      {items.map((item) => {
        const Icon = ICONS[item.icon] || FileText;
        const isActive = activeTab === item.id;
        const count = counts[item.id];
        return (
          <button
            key={item.id}
            ref={(el) => {
              if (btnRefs && el) btnRefs.current[item.id] = el;
            }}
            type="button"
            aria-current={isActive ? 'page' : undefined}
            onMouseMove={handleSpotlight}
            onClick={() => onSelect(item.id)}
            className={`spotlight-item group relative z-10 flex w-full items-center justify-between gap-2 rounded-lg border px-3 py-2 text-left text-sm ${
              isActive
                ? 'border-transparent font-semibold text-white'
                : 'border-transparent font-medium text-slate-300 hover:border-teal-400/35 hover:bg-white/[0.04] hover:text-white'
            }`}
          >
            <span className="flex min-w-0 items-center gap-2.5">
              <Icon
                className={`h-4 w-4 shrink-0 ${
                  isActive ? 'text-teal-300' : 'text-slate-400 group-hover:text-slate-200'
                }`}
              />
              <span className="truncate">{item.label}</span>
            </span>
            {typeof count === 'number' && count > 0 && (
              <span
                className={`shrink-0 text-xs tabular-nums ${
                  isActive ? 'font-semibold text-teal-200' : 'text-slate-400'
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
}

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

  const navRef = useRef(null);
  const btnRefs = useRef({});
  const [pill, setPill] = useState({ opacity: 0, y: 0, height: 36 });

  useLayoutEffect(() => {
    const update = () => {
      const btn = btnRefs.current[activeTab];
      const nav = navRef.current;
      if (!btn || !nav) {
        setPill((p) => ({ ...p, opacity: 0 }));
        return;
      }
      setPill({
        opacity: 1,
        y: btn.offsetTop,
        height: btn.offsetHeight,
      });
    };
    update();
    window.addEventListener('resize', update);
    return () => window.removeEventListener('resize', update);
  }, [activeTab, isAdmin, drawerOpen]);

  const handleSelect = (id) => {
    setDrawerOpen(false);
    onSelectTab(id);
  };

  const renderSidebarContent = (withSlider) => (
    <div className="flex h-full flex-col text-slate-200">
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

      <nav
        ref={withSlider ? navRef : undefined}
        aria-label="Điều hướng chính"
        className="relative flex-1 space-y-5 overflow-y-auto px-3 py-4"
      >
        {withSlider && (
          <span
            aria-hidden="true"
            className="pointer-events-none absolute right-3 left-3 top-0 rounded-lg border border-teal-400/70 bg-teal-400/15 transition-transform duration-150 ease-out will-change-transform motion-reduce:transition-none"
            style={{
              opacity: pill.opacity,
              height: `${pill.height}px`,
              transform: `translateY(${pill.y}px)`,
            }}
          />
        )}
        <SidebarNavList
          label="CHÍNH"
          items={mainItems}
          activeTab={activeTab}
          counts={counts}
          onSelect={handleSelect}
          btnRefs={withSlider ? btnRefs : null}
        />
        <SidebarNavList
          label="QUẢN TRỊ"
          items={adminItems}
          activeTab={activeTab}
          counts={counts}
          onSelect={handleSelect}
          btnRefs={withSlider ? btnRefs : null}
        />
      </nav>

      <div className="space-y-2 border-t border-white/10 p-3">
        <button
          type="button"
          onMouseMove={handleSpotlight}
          onClick={onRefresh}
          className="spotlight-item flex w-full items-center justify-center gap-2 rounded-lg border border-white/15 bg-white/5 px-3 py-2 text-xs font-medium text-slate-200 hover:border-teal-400/35 hover:bg-white/[0.08] hover:text-white"
        >
          <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
          <span>Làm mới</span>
        </button>
        <AdminProfileMenu user={currentUser} onLogout={onLogout} />
      </div>
    </div>
  );

  return (
    <>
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

      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setDrawerOpen(false)} />
          <aside
            className="relative z-10 h-full w-64 max-w-[82vw] shadow-xl"
            style={{ backgroundColor: 'var(--surface-sidebar)' }}
          >
            {renderSidebarContent(false)}
          </aside>
        </div>
      )}

      <aside
        className="sticky top-0 hidden h-screen w-[252px] shrink-0 border-r border-white/10 lg:block"
        style={{ backgroundColor: 'var(--surface-sidebar)' }}
      >
        {renderSidebarContent(true)}
      </aside>
    </>
  );
}
