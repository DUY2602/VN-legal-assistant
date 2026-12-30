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

const SIDEBAR_AURORA_BG =
  'radial-gradient(ellipse 140% 34% at 8% 6%, rgba(56,189,248,0.45) 0%, rgba(125,211,252,0.20) 45%, transparent 75%), radial-gradient(ellipse 130% 30% at 96% 32%, rgba(216,180,254,0.40) 0%, rgba(244,114,182,0.16) 45%, transparent 75%), radial-gradient(ellipse 140% 32% at 10% 62%, rgba(110,231,183,0.42) 0%, rgba(34,211,238,0.18) 45%, transparent 75%), radial-gradient(ellipse 130% 30% at 92% 94%, rgba(251,146,60,0.36) 0%, rgba(251,191,36,0.16) 45%, transparent 75%), #ffffff';

function handleSpotlight(e) {
  const rect = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty('--mx', `${e.clientX - rect.left}px`);
  e.currentTarget.style.setProperty('--my', `${e.clientY - rect.top}px`);
}

function SidebarNavList({ items, activeTab, counts, onSelect, label, btnRefs }) {
  if (!items.length) return null;
  return (
    <div className="space-y-1">
      <p className="px-3 pb-1 text-[10px] font-semibold tracking-wider text-slate-500 uppercase">
        {label}
      </p>
      {items.map((item) => {
        const Icon = ICONS[item.icon] || FileText;
        const isActive = activeTab === item.id;
        const count = counts[item.id];
        const isErrorBadge = item.id === 'errors' && typeof count === 'number' && count > 0;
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
                ? 'border-transparent font-semibold text-slate-900'
                : 'border-transparent font-medium text-slate-700 hover:border-teal-500/35 hover:bg-white/60 hover:text-slate-900'
            }`}
          >
            <span className="flex min-w-0 items-center gap-2.5">
              <Icon
                className={`h-4 w-4 shrink-0 ${
                  isActive ? 'text-teal-600' : 'text-slate-500 group-hover:text-slate-800'
                }`}
              />
              <span className="truncate">{item.label}</span>
            </span>
            {typeof count === 'number' && count > 0 && (
              <span
                className={
                  isActive
                    ? 'inline-flex shrink-0 items-center justify-center rounded-full border border-teal-200/70 bg-teal-50 px-2 py-0.5 text-xs font-bold text-teal-700 tabular-nums'
                    : `inline-flex min-w-[26px] shrink-0 items-center justify-center rounded-full border border-white/95 bg-white/80 px-2 py-0.5 text-xs font-semibold shadow-[0_1px_2px_rgba(15,23,42,0.06)] tabular-nums ${
                        isErrorBadge ? 'text-amber-700' : 'text-slate-700'
                      }`
                }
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
    <div className="flex h-full flex-col text-slate-800">
      <div className="flex items-center justify-between border-b border-slate-300/90 px-4 py-4">
        <button
          type="button"
          onClick={() => handleSelect('overview')}
          className="flex items-center gap-3 text-left focus:outline-none"
        >
          <span className="flex h-10 w-10 items-center justify-center rounded-xl border border-slate-300 bg-white/95 text-slate-900 shadow-xs">
            <Scale className="h-5 w-5" />
          </span>
          <span className="flex items-center gap-2.5">
            <span className="text-lg font-extrabold tracking-tight text-slate-900">VN Legal</span>
            <span
              title={apiConnected ? 'Đang kết nối' : 'Ngoại tuyến'}
              className={`inline-block h-2.5 w-2.5 rounded-full ${
                apiConnected ? 'bg-emerald-500' : 'bg-amber-500'
              }`}
            />
          </span>
        </button>
        <button
          type="button"
          onClick={() => setDrawerOpen(false)}
          className="rounded-md p-1 text-slate-500 hover:bg-white/70 hover:text-slate-900 lg:hidden"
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
            className="pointer-events-none absolute right-3 left-3 top-0 rounded-lg border border-teal-500/65 bg-white/95 shadow-sm backdrop-blur-sm transition-transform duration-150 ease-out will-change-transform motion-reduce:transition-none"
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

      <div className="space-y-2 border-t border-slate-300/90 p-3">
        <button
          type="button"
          onMouseMove={handleSpotlight}
          onClick={onRefresh}
          className="spotlight-item flex w-full items-center justify-center gap-2 rounded-lg border border-slate-300 bg-white/75 px-3 py-2 text-xs font-medium text-slate-800 shadow-xs backdrop-blur-sm hover:border-teal-500/60 hover:bg-white/90 hover:text-slate-900"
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
        className="sticky top-0 z-40 flex h-14 items-center justify-between border-b border-slate-300 px-4 text-slate-900 lg:hidden"
        style={{ background: SIDEBAR_AURORA_BG }}
      >
        <div className="flex items-center gap-2.5">
          <button
            type="button"
            onClick={() => setDrawerOpen(true)}
            className="rounded-md p-1.5 text-slate-700 hover:bg-white/70"
            aria-label="Mở menu"
          >
            <Menu className="h-5 w-5" />
          </button>
          <span className="text-sm font-bold tracking-tight text-slate-900">VN Legal</span>
          <span
            className={`inline-block h-2 w-2 rounded-full ${
              apiConnected ? 'bg-emerald-500' : 'bg-amber-500'
            }`}
          />
        </div>
        <button
          type="button"
          onClick={onRefresh}
          className="rounded-md p-1.5 text-slate-700 hover:bg-white/70"
          aria-label="Làm mới"
        >
          <RefreshCw className={`h-4 w-4 ${loading ? 'animate-spin' : ''}`} />
        </button>
      </header>

      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex lg:hidden">
          <div className="fixed inset-0 bg-slate-900/35 backdrop-blur-[1px]" onClick={() => setDrawerOpen(false)} />
          <aside
            className="relative z-10 h-full w-64 max-w-[82vw] border-r border-slate-300 shadow-xl"
            style={{ background: SIDEBAR_AURORA_BG }}
          >
            {renderSidebarContent(false)}
          </aside>
        </div>
      )}

      <aside
        className="sticky top-0 hidden h-screen w-[252px] shrink-0 border-r border-slate-300 lg:block"
        style={{ background: SIDEBAR_AURORA_BG }}
      >
        {renderSidebarContent(true)}
      </aside>
    </>
  );
}
