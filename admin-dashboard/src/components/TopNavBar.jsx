import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import {
  LayoutDashboard,
  Scale,
  FileText,
  AlertTriangle,
  Users,
  Search,
  RefreshCw,
} from 'lucide-react';
import AdminProfileMenu from './AdminProfileMenu';
import {
  TOP_NAV_ITEMS,
  getSearchConfigForTab,
  nextNavCollapsed,
  SHARED_DOC_STYLES,
} from './navConfig';

const ICONS = {
  LayoutDashboard,
  Scale,
  FileText,
  AlertTriangle,
  Users,
};

export default function TopNavBar({
  activeTab,
  onSelectTab,
  counts = {},
  apiConnected = false,
  loading = false,
  onRefresh,
  onNotify,
  onGlobalSearch,
  currentUser = null,
  onLogout,
}) {
  const isAdmin = currentUser?.systemRole === 'admin';
  const visibleNavItems = isAdmin
    ? TOP_NAV_ITEMS
    : TOP_NAV_ITEMS.filter((it) => it.id !== 'errors' && it.id !== 'employees');
  const [collapsed, setCollapsed] = useState(false);
  const [quickQuery, setQuickQuery] = useState('');
  const [indicator, setIndicator] = useState({ left: 0, width: 0 });
  const navTrackRef = useRef(null);
  const btnRefs = useRef({});

  useEffect(() => {
    const onScroll = () => setCollapsed((prev) => nextNavCollapsed(window.scrollY, prev));
    onScroll();
    window.addEventListener('scroll', onScroll, { passive: true });
    return () => window.removeEventListener('scroll', onScroll);
  }, []);

  useLayoutEffect(() => {
    const updateIndicator = () => {
      const btn = btnRefs.current[activeTab];
      if (btn && navTrackRef.current) {
        setIndicator({ left: btn.offsetLeft, width: btn.offsetWidth });
      }
    };
    updateIndicator();
    window.addEventListener('resize', updateIndicator);
    return () => window.removeEventListener('resize', updateIndicator);
  }, [activeTab, collapsed]);

  const searchCfg = getSearchConfigForTab(activeTab);

  const handleQuickSubmit = (e) => {
    e.preventDefault();
    if (!quickQuery.trim()) return;
    if (onGlobalSearch) {
      onGlobalSearch(quickQuery.trim());
    } else if (activeTab === 'overview') {
      onSelectTab('laws');
    }
  };

  return (
    <header
      className={`sticky top-0 z-30 h-20 border-b border-slate-200 bg-white/95 backdrop-blur-xs transition-shadow duration-200 motion-reduce:transition-none ${
        collapsed ? 'shadow-sm' : ''
      }`}
    >
      <div className="mx-auto flex h-full max-w-7xl items-center justify-between gap-3 px-4 sm:px-6">
        {/* Brand */}
        <button
          type="button"
          onClick={() => onSelectTab('overview')}
          className="flex shrink-0 items-center gap-2.5 text-left focus:outline-none"
        >
          <span className="flex h-9 w-9 items-center justify-center rounded-xl bg-indigo-900 text-white shadow-xs">
            <Scale className="h-5 w-5" />
          </span>
          <span className="hidden leading-tight md:block">
            <span className="block text-sm font-bold text-slate-900">VN Legal</span>
            <span className="flex items-center gap-1 text-[11px] text-slate-500">
              <span
                className={`inline-block h-1.5 w-1.5 rounded-full ${
                  apiConnected ? 'bg-emerald-500' : 'bg-amber-400'
                }`}
              />
              {apiConnected ? 'Supabase Live' : 'Offline'}
            </span>
          </span>
        </button>

        {/* Center: Navigation tabs OR collapsed slim search */}
        <div className="flex min-w-0 flex-1 justify-center">
          {!collapsed ? (
            <nav
              ref={navTrackRef}
              aria-label="Điều hướng chính"
              className={SHARED_DOC_STYLES.navTrack}
            >
              {visibleNavItems.map((item) => {
                const Icon = ICONS[item.icon] || FileText;
                const isActive = activeTab === item.id;
                const count = counts[item.id];
                return (
                  <button
                    key={item.id}
                    ref={(el) => {
                      btnRefs.current[item.id] = el;
                    }}
                    type="button"
                    aria-current={isActive ? 'page' : undefined}
                    onClick={() => onSelectTab(item.id)}
                    className={`${SHARED_DOC_STYLES.navItem} ${
                      isActive ? 'font-semibold text-indigo-900' : 'text-slate-600'
                    }`}
                  >
                    <Icon
                      className={`h-4 w-4 shrink-0 transition-transform duration-200 group-hover:scale-110 motion-reduce:transform-none ${
                        isActive ? 'text-indigo-900' : 'text-slate-400 group-hover:text-slate-700'
                      }`}
                    />
                    <span>{item.label}</span>
                    {typeof count === 'number' && count > 0 && (
                      <span
                        className={`hidden rounded-full px-1.5 py-0.5 text-[10px] font-semibold lg:inline-block ${
                          isActive
                            ? 'bg-indigo-100 text-indigo-900'
                            : 'bg-slate-100 text-slate-600'
                        }`}
                      >
                        {count}
                      </span>
                    )}
                  </button>
                );
              })}
              <span
                aria-hidden="true"
                className={SHARED_DOC_STYLES.underline}
                style={{ left: indicator.left, width: indicator.width }}
              />
            </nav>
          ) : (
            <form
              onSubmit={handleQuickSubmit}
              className="flex w-full max-w-md items-center gap-2 rounded-full border border-slate-300 bg-white px-4 py-1.5 shadow-sm transition-shadow focus-within:border-indigo-400 focus-within:ring-2 focus-within:ring-indigo-100"
            >
              <Search className="h-4 w-4 shrink-0 text-slate-400" />
              <input
                type="text"
                value={quickQuery}
                onChange={(e) => setQuickQuery(e.target.value)}
                placeholder={searchCfg.placeholder}
                className="w-full min-w-0 bg-transparent text-xs text-slate-800 placeholder:text-slate-400 focus:outline-none"
              />
              {!searchCfg.connected && (
                <span className="shrink-0 rounded-full bg-amber-100 px-2 py-0.5 text-[10px] font-medium text-amber-800">
                  Chưa kết nối
                </span>
              )}
              <button
                type="submit"
                className="shrink-0 rounded-full bg-indigo-900 px-3 py-1 text-[11px] font-semibold text-white hover:bg-indigo-800"
              >
                Tìm
              </button>
            </form>
          )}
        </div>

        {/* Right actions */}
        <div className="flex shrink-0 items-center gap-2">
          <button
            type="button"
            onClick={onRefresh}
            className="inline-flex items-center gap-1.5 rounded-full border border-slate-200 bg-white px-3 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50"
          >
            <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin' : ''}`} />
            <span className="hidden sm:inline">Làm mới</span>
          </button>
          <AdminProfileMenu user={currentUser} onLogout={onLogout} />
        </div>
      </div>
    </header>
  );
}
