export const NAV_COLLAPSE_THRESHOLD = 80;
export const NAV_COLLAPSE_ENTER = 100;
export const NAV_COLLAPSE_EXIT = 40;

export function nextNavCollapsed(scrollY, currentlyCollapsed) {
  const y = Number(scrollY) || 0;
  if (currentlyCollapsed) return y > NAV_COLLAPSE_EXIT;
  return y > NAV_COLLAPSE_ENTER;
}

export const TOP_NAV_ITEMS = [
  { id: 'overview', label: 'Tổng quan', icon: 'LayoutDashboard' },
  { id: 'laws', label: 'Văn bản Pháp luật', icon: 'Scale' },
  { id: 'policies', label: 'Chính sách Nội bộ', icon: 'FileText' },
  { id: 'errors', label: 'Tài liệu Lỗi', icon: 'AlertTriangle' },
  { id: 'employees', label: 'Nhân sự', icon: 'Users' },
];

export const SEARCH_CONFIG_BY_TAB = {
  overview: {
    mode: 'global',
    connected: true,
    placeholder: 'Tìm nhanh văn bản trong toàn kho...',
    filters: [],
    notice: '',
  },
  laws: {
    mode: 'laws',
    connected: true,
    placeholder: 'Tìm số hiệu hoặc từ khóa văn bản pháp luật...',
    filters: ['status', 'type'],
    notice: '',
  },
  errors: {
    mode: 'errors',
    connected: true,
    placeholder: 'Tìm số hiệu hoặc từ khóa tài liệu lỗi...',
    filters: ['errorType', 'resolutionStatus'],
    notice: '',
  },
  policies: {
    mode: 'policies',
    connected: true,
    placeholder: 'Tìm mã POL hoặc tên chính sách...',
    filters: ['category', 'status'],
    notice: '',
  },
  employees: {
    mode: 'employees',
    connected: true,
    placeholder: 'Tìm mã NV, họ tên hoặc email...',
    filters: ['department', 'role'],
    notice: '',
  },
};

export function getSearchConfigForTab(tabId) {
  return SEARCH_CONFIG_BY_TAB[tabId] || SEARCH_CONFIG_BY_TAB.overview;
}

export function isNavCollapsed(scrollY) {
  return Number(scrollY) > NAV_COLLAPSE_THRESHOLD;
}

export function getLawStatusBadgeClass(status) {
  const s = String(status || '').toLowerCase();
  if (s.includes('hết hiệu lực một phần')) {
    return 'border-orange-200 bg-orange-50 text-orange-800';
  }
  if (s.includes('hết hiệu lực')) {
    return 'border-rose-200 bg-rose-50 text-rose-700';
  }
  if (s.includes('còn hiệu lực')) {
    return 'border-emerald-200 bg-emerald-50 text-emerald-700';
  }
  return 'border-amber-200 bg-amber-50 text-amber-800';
}

export const SHARED_DOC_STYLES = {
  navTrack: 'relative flex min-w-0 flex-nowrap items-center gap-0.5 overflow-x-auto no-scrollbar sm:gap-1',
  navItem:
    'group relative inline-flex shrink-0 flex-col items-center gap-0.5 whitespace-nowrap rounded-lg px-2 py-1.5 text-[11px] font-medium transition-colors duration-200 hover:text-slate-900 active:scale-95 motion-reduce:transition-none motion-reduce:active:scale-100 sm:flex-row sm:gap-1.5 sm:px-2.5 sm:text-[13px]',
  underline:
    'pointer-events-none absolute bottom-0 h-0.5 rounded-full bg-indigo-900 transition-all duration-300 ease-out motion-reduce:transition-none',
  card: 'group cursor-pointer rounded-xl border bg-white p-4 shadow-xs transition-all hover:border-indigo-300 focus:outline-none focus-visible:ring-2 focus-visible:ring-indigo-400',
  primaryBtn:
    'inline-flex items-center gap-1.5 rounded-lg bg-indigo-900 px-3.5 py-2 text-xs font-semibold text-white hover:bg-indigo-800',
  emptyState:
    'rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center text-sm text-slate-500',
  errorBanner:
    'flex items-center gap-2 rounded-lg border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-800',
  noticeBanner:
    'flex items-center gap-2 rounded-lg border border-amber-200 bg-amber-50 px-4 py-2.5 text-xs text-amber-800',
};
