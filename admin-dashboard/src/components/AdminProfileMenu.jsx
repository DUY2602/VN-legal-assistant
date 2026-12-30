import { useState, useRef, useEffect } from 'react';
import { LogOut, ChevronUp, ShieldCheck, Mail, User, Building2, Eye } from 'lucide-react';
import Modal from './Modal';

function getInitials(name) {
  const parts = String(name || 'U').trim().split(/\s+/).filter(Boolean);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function AdminProfileMenu({ user, onLogout }) {
  const [open, setOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const menuRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) setOpen(false);
    };
    const handleEscape = (e) => {
      if (e.key === 'Escape') setOpen(false);
    };
    document.addEventListener('mousedown', handleClickOutside);
    document.addEventListener('keydown', handleEscape);
    return () => {
      document.removeEventListener('mousedown', handleClickOutside);
      document.removeEventListener('keydown', handleEscape);
    };
  }, []);

  if (!user) return null;
  const isAdmin = user.systemRole === 'admin';
  const roleLabel = isAdmin ? 'Admin' : 'User';
  const initials = getInitials(user.name || user.code);

  const handleLogoutClick = () => {
    setOpen(false);
    if (onLogout) onLogout();
  };

  return (
    <>
      <div className="relative w-full" ref={menuRef}>
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          className="flex w-full items-center justify-between gap-2 rounded-lg border border-white/10 bg-white/5 px-2.5 py-2 text-left text-slate-100 transition-colors hover:bg-white/10 motion-reduce:transition-none"
        >
          <span className="flex min-w-0 items-center gap-2.5">
            <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-sky-400/20 text-xs font-bold text-sky-200 ring-1 ring-sky-300/30">
              {initials}
            </span>
            <span className="min-w-0">
              <span className="block truncate text-xs font-semibold text-slate-50">
                {user.name || user.code}
              </span>
              <span className="block text-[11px] text-slate-400">{roleLabel}</span>
            </span>
          </span>
          <ChevronUp
            className={`h-4 w-4 shrink-0 text-slate-400 transition-transform duration-200 motion-reduce:transition-none ${
              open ? 'rotate-180' : ''
            }`}
          />
        </button>

        {open && (
          <div className="animate-fade-rise absolute bottom-full left-0 z-50 mb-2 w-full min-w-[220px] rounded-xl border border-white/10 bg-[#263244] py-1.5 text-slate-100 shadow-2xl">
            <div className="border-b border-white/10 px-3.5 py-2.5">
              <p className="truncate text-[11px] text-slate-300">{user.email || '—'}</p>
              <span
                className={`mt-1.5 inline-flex items-center gap-1 rounded-full border px-2 py-0.5 text-[10px] font-semibold ${
                  isAdmin
                    ? 'border-sky-300/30 bg-sky-400/15 text-sky-200'
                    : 'border-white/15 bg-white/10 text-slate-200'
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
                  setProfileOpen(true);
                }}
                className="flex w-full items-center gap-2.5 px-3.5 py-2 text-xs text-slate-100 hover:bg-white/10"
              >
                <User className="h-4 w-4 text-sky-300" />
                Thông tin tài khoản
              </button>
              <button
                type="button"
                onClick={handleLogoutClick}
                className="flex w-full items-center gap-2.5 px-3.5 py-2 text-xs text-rose-300 hover:bg-rose-500/15"
              >
                <LogOut className="h-4 w-4 text-rose-400" />
                Đăng xuất
              </button>
            </div>
          </div>
        )}
      </div>

      <Modal open={profileOpen} onClose={() => setProfileOpen(false)} title="Thông tin tài khoản">
        <div className="space-y-3 text-sm">
          <div className="flex items-center gap-3">
            <div className="flex h-12 w-12 items-center justify-center rounded-full bg-slate-900 text-sm font-bold text-white">
              {initials}
            </div>
            <div>
              <p className="font-semibold text-slate-900">{user.name}</p>
              <p className="text-xs text-slate-500">
                {user.code} · {roleLabel}
              </p>
            </div>
          </div>
          <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-700">
            <p className="flex items-center gap-2">
              <Mail className="h-3.5 w-3.5 text-slate-400" />
              {user.email || '—'}
            </p>
            <p className="flex items-center gap-2">
              <Building2 className="h-3.5 w-3.5 text-slate-400" />
              Phòng ban: {user.department || '—'}
            </p>
            <p className="flex items-center gap-2">
              <ShieldCheck className="h-3.5 w-3.5 text-slate-400" />
              Vai trò hệ thống: <strong>{roleLabel}</strong>
            </p>
          </div>
        </div>
      </Modal>
    </>
  );
}
