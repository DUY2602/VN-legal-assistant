import { useState, useRef, useEffect, useLayoutEffect } from 'react';
import { createPortal } from 'react-dom';
import {
  LogOut,
  ChevronUp,
  ShieldCheck,
  Mail,
  User,
  Building2,
  Eye,
  X,
  Activity,
  CheckCircle2,
  Lock,
} from 'lucide-react';

function getInitials(name) {
  const parts = String(name || 'U').trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

function handleSpotlight(e) {
  const rect = e.currentTarget.getBoundingClientRect();
  e.currentTarget.style.setProperty('--mx', `${e.clientX - rect.left}px`);
  e.currentTarget.style.setProperty('--my', `${e.clientY - rect.top}px`);
}

const MODAL_TABS = [
  { id: 'profile', label: 'Hồ sơ', icon: User },
  { id: 'permissions', label: 'Quyền hạn', icon: ShieldCheck },
  { id: 'session', label: 'Phiên làm việc', icon: Activity },
];

export default function AdminProfileMenu({ user, onLogout }) {
  const [open, setOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [activeTab, setActiveTab] = useState('profile');
  const menuRef = useRef(null);
  const railRef = useRef(null);
  const tabBtnRefs = useRef({});
  const [pill, setPill] = useState({ opacity: 0, y: 0, height: 36 });

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) setOpen(false);
    };
    const handleEscape = (e) => {
      if (e.key === 'Escape') {
        if (profileOpen) setProfileOpen(false);
        else setOpen(false);
      }
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
    };
  }, [profileOpen]);

  useLayoutEffect(() => {
    if (!profileOpen) return;
    const btn = tabBtnRefs.current[activeTab];
    if (btn && railRef.current) {
      setPill({ opacity: 1, y: btn.offsetTop, height: btn.offsetHeight });
    }
  }, [profileOpen, activeTab]);

  if (!user) return null;
  const isAdmin = user.systemRole === 'admin';
  const roleLabel = isAdmin ? 'Admin' : 'User';
  const initials = getInitials(user.name || user.code);

  const handleLogoutClick = () => {
    setOpen(false);
    setProfileOpen(false);
    if (onLogout) onLogout();
  };

  const profileRows = [
    { label: 'Họ và tên', value: user.name || '—', icon: User },
    { label: 'Mã nhân sự', value: user.code || '—', icon: ShieldCheck, mono: true },
    { label: 'Email', value: user.email || '—', icon: Mail },
    { label: 'Phòng ban', value: user.department || '—', icon: Building2 },
    { label: 'Vai trò hệ thống', value: roleLabel, icon: isAdmin ? ShieldCheck : Eye },
  ];

  const permissionRows = isAdmin
    ? [
        { label: 'Xem văn bản pháp luật & chính sách', allowed: true },
        { label: 'Thêm, sửa, ẩn mềm & khôi phục', allowed: true },
        { label: 'Xem lịch sử phiên bản & so sánh', allowed: true },
        { label: 'Quản lý tài liệu lỗi & nhân sự', allowed: true },
      ]
    : [
        { label: 'Xem văn bản pháp luật & chính sách', allowed: true },
        { label: 'Xem đồ thị quan hệ văn bản', allowed: true },
        { label: 'Chỉnh sửa, ẩn mềm hoặc khôi phục', allowed: false },
        { label: 'Quản lý tài liệu lỗi & nhân sự', allowed: false },
      ];

  const activeMeta = MODAL_TABS.find((t) => t.id === activeTab) || MODAL_TABS[0];

  return (
    <>
      <div className="relative w-full" ref={menuRef}>
        <button
          type="button"
          onMouseMove={handleSpotlight}
          onClick={() => setOpen((prev) => !prev)}
          className="spotlight-item flex w-full items-center justify-between gap-2 rounded-lg border border-slate-300 bg-white/75 px-2.5 py-2 text-left text-slate-800 shadow-xs backdrop-blur-sm hover:border-teal-500/60 hover:bg-white/90"
        >
          <span className="flex min-w-0 items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-teal-600 text-xs font-bold text-white shadow-xs ring-1 ring-teal-700/20">
              {initials}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-xs font-semibold text-slate-900">
                {user.name || user.code}
              </span>
              <span className="block text-[11px] text-slate-500">{roleLabel}</span>
            </span>
          </span>
          <ChevronUp
            className={`h-4 w-4 shrink-0 text-slate-400 transition-transform duration-200 motion-reduce:transition-none ${
              open ? 'rotate-180' : ''
            }`}
          />
        </button>

        {open && (
          <div className="animate-fade-rise absolute bottom-full left-0 z-50 mb-2 w-full min-w-[220px] rounded-xl border border-slate-300 bg-white/95 py-1.5 text-slate-700 shadow-lg backdrop-blur-xl">
            <div className="border-b border-slate-300/80 px-3.5 py-2.5">
              <p className="truncate text-[11px] text-slate-500">{user.email || '—'}</p>
              <span
                className={`mt-1.5 inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                  isAdmin
                    ? 'border-teal-200 bg-teal-50 text-teal-700'
                    : 'border-slate-200 bg-slate-100 text-slate-700'
                }`}
              >
                {isAdmin ? <ShieldCheck className="h-3 w-3" /> : <Eye className="h-3 w-3" />}
                {roleLabel} · {user.code}
              </span>
            </div>

            <div className="py-1">
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  setActiveTab('profile');
                  setProfileOpen(true);
                }}
                className="flex w-full items-center gap-2.5 px-3.5 py-2 text-xs font-medium text-slate-700 hover:bg-slate-100/80 hover:text-slate-900"
              >
                <User className="h-4 w-4 text-teal-600" />
                Thông tin tài khoản
              </button>
              <button
                type="button"
                onClick={handleLogoutClick}
                className="flex w-full items-center gap-2.5 px-3.5 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50"
              >
                <LogOut className="h-4 w-4 text-rose-500" />
                Đăng xuất
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Light Liquid Glass 2-column Account Modal (preserves 100% interactions & animations) */}
      {profileOpen && createPortal(
        <div
          className="fixed inset-0 z-[100] flex items-center justify-center bg-slate-900/35 p-4 backdrop-blur-sm"
          onClick={() => setProfileOpen(false)}
        >
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Thông tin tài khoản"
            onClick={(e) => e.stopPropagation()}
            style={{
              backgroundImage:
                'radial-gradient(ellipse 65% 45% at 92% 4%, rgba(56,189,248,0.16) 0%, transparent 62%), radial-gradient(ellipse 55% 40% at 62% 0%, rgba(216,180,254,0.12) 0%, transparent 60%)',
            }}
            className="animate-modal-pop flex max-h-[86vh] min-h-[440px] w-full max-w-3xl flex-col overflow-hidden rounded-2xl border border-white/90 bg-white/90 text-slate-900 shadow-2xl ring-1 ring-slate-300 backdrop-blur-xl md:flex-row"
          >
            {/* Left rail */}
            <aside className="flex shrink-0 flex-col border-b border-slate-300/85 bg-slate-50/70 p-4 md:w-56 md:border-r md:border-b-0">
              <div className="mb-4 flex items-center gap-3">
                <div className="flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-teal-600 text-xs font-bold text-white shadow-xs ring-1 ring-teal-700/20">
                  {initials}
                </div>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-slate-900">{user.name || user.code}</p>
                  <p className="truncate text-[11px] text-slate-500 tabular-nums">
                    {user.code} · {roleLabel}
                  </p>
                </div>
              </div>

              <div ref={railRef} className="relative flex flex-row gap-1 md:flex-col">
                <span
                  aria-hidden="true"
                  className="pointer-events-none absolute right-0 left-0 top-0 hidden rounded-lg border border-teal-500/65 bg-white/95 shadow-sm transition-transform duration-150 ease-out will-change-transform motion-reduce:transition-none md:block"
                  style={{
                    opacity: pill.opacity,
                    height: `${pill.height}px`,
                    transform: `translateY(${pill.y}px)`,
                  }}
                />
                {MODAL_TABS.map((tab) => {
                  const Icon = tab.icon;
                  const active = activeTab === tab.id;
                  return (
                    <button
                      key={tab.id}
                      ref={(el) => {
                        if (el) tabBtnRefs.current[tab.id] = el;
                      }}
                      type="button"
                      onMouseMove={handleSpotlight}
                      onClick={() => setActiveTab(tab.id)}
                      className={`spotlight-item relative z-10 flex items-center gap-2.5 rounded-lg border px-3 py-2 text-left text-sm ${
                        active
                          ? 'border-teal-500/45 bg-white/90 font-bold text-slate-900 md:border-transparent md:bg-transparent md:hover:border-transparent md:hover:bg-transparent'
                          : 'border-transparent font-semibold text-slate-700 hover:border-teal-500/35 hover:bg-white/70 hover:text-slate-950'
                      }`}
                    >
                      <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-teal-600' : 'text-slate-600'}`} />
                      <span className="whitespace-nowrap">{tab.label}</span>
                    </button>
                  );
                })}
              </div>
            </aside>

            {/* Right panel */}
            <div className="flex min-w-0 flex-1 flex-col">
              <div className="flex items-center justify-between border-b border-slate-300/85 px-5 py-4">
                <h2 className="text-base font-bold text-slate-900">{activeMeta.label}</h2>
                <button
                  type="button"
                  onClick={() => setProfileOpen(false)}
                  className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                  aria-label="Đóng"
                >
                  <X className="h-4 w-4" />
                </button>
              </div>

              <div className="flex-1 space-y-2.5 overflow-y-auto p-5">
                {activeTab === 'profile' && (
                  <div key="profile" className="animate-tab-swap space-y-2.5">
                    <p className="px-1 text-xs font-bold text-slate-700">Thông tin cơ bản</p>
                    {profileRows.map((row) => {
                      const Icon = row.icon;
                      return (
                        <div
                          key={row.label}
                          onMouseMove={handleSpotlight}
                          className="spotlight-item flex items-center justify-between gap-3 rounded-xl border border-slate-300/85 bg-white/80 px-4 py-3 text-xs hover:border-teal-500/60 hover:bg-white"
                        >
                          <span className="flex items-center gap-2 font-semibold text-slate-700">
                            <Icon className="h-3.5 w-3.5 text-teal-600" />
                            {row.label}
                          </span>
                          <span className={`truncate font-semibold text-slate-900 ${row.mono ? 'tabular-nums' : ''}`}>
                            {row.value}
                          </span>
                        </div>
                      );
                    })}
                  </div>
                )}

                {activeTab === 'permissions' && (
                  <div key="permissions" className="animate-tab-swap space-y-2.5">
                    <p className="px-1 text-xs font-bold text-slate-700">Phạm vi truy cập</p>
                    <div
                      onMouseMove={handleSpotlight}
                      className="spotlight-item flex items-center justify-between gap-3 rounded-xl border border-slate-300/85 bg-white/80 px-4 py-3 text-xs hover:border-teal-500/60 hover:bg-white"
                    >
                      <span className="font-semibold text-slate-700">Vai trò hiện tại</span>
                      <span className="rounded-full border border-teal-200 bg-teal-50 px-2.5 py-0.5 font-semibold text-teal-700">
                        {roleLabel}
                      </span>
                    </div>
                    {permissionRows.map((p) => (
                      <div
                        key={p.label}
                        onMouseMove={handleSpotlight}
                        className="spotlight-item flex items-center justify-between gap-3 rounded-xl border border-slate-300/85 bg-white/80 px-4 py-3 text-xs hover:border-teal-500/60 hover:bg-white"
                      >
                        <span className="font-medium text-slate-800">{p.label}</span>
                        {p.allowed ? (
                          <span className="inline-flex items-center gap-1 font-medium text-emerald-700">
                            <CheckCircle2 className="h-3.5 w-3.5" />
                            Cho phép
                          </span>
                        ) : (
                          <span className="inline-flex items-center gap-1 text-slate-500">
                            <Lock className="h-3.5 w-3.5" />
                            Bị giới hạn
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                )}

                {activeTab === 'session' && (
                  <div key="session" className="animate-tab-swap space-y-2.5">
                    <p className="px-1 text-xs font-bold text-slate-700">Trạng thái kết nối</p>
                    <div
                      onMouseMove={handleSpotlight}
                      className="spotlight-item flex items-center justify-between gap-3 rounded-xl border border-slate-300/85 bg-white/80 px-4 py-3 text-xs hover:border-teal-500/60 hover:bg-white"
                    >
                      <span className="font-semibold text-slate-700">Trạng thái đăng nhập</span>
                      <span className="inline-flex items-center gap-1.5 font-semibold text-emerald-700">
                        <span className="h-2 w-2 rounded-full bg-emerald-500" />
                        Đang hoạt động
                      </span>
                    </div>
                    <div
                      onMouseMove={handleSpotlight}
                      className="spotlight-item flex items-center justify-between gap-3 rounded-xl border border-slate-300/85 bg-white/80 px-4 py-3 text-xs hover:border-teal-500/60 hover:bg-white"
                    >
                      <span className="font-semibold text-slate-700">Nguồn xác thực</span>
                      <span className="font-semibold text-slate-900">Phiên máy chủ trực tiếp</span>
                    </div>
                    <button
                      type="button"
                      onMouseMove={handleSpotlight}
                      onClick={handleLogoutClick}
                      className="spotlight-item mt-2 flex w-full items-center justify-center gap-2 rounded-xl border border-rose-200 bg-rose-50 px-4 py-2.5 text-xs font-semibold text-rose-700 hover:border-rose-300 hover:bg-rose-100"
                    >
                      <LogOut className="h-4 w-4" />
                      Đăng xuất khỏi phiên này
                    </button>
                  </div>
                )}
              </div>
            </div>
          </div>
        </div>,
        document.body
      )}
    </>
  );
}
