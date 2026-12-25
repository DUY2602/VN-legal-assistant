import { useState, useRef, useEffect } from 'react';
import {
  User,
  Settings,
  LogOut,
  ChevronDown,
  ShieldCheck,
  Mail,
  Phone,
  MapPin,
  Clock,
  Lock,
} from 'lucide-react';
import Modal from './Modal';

const INITIAL_ADMIN = {
  empCode: 'NV-001',
  fullName: 'Nguyễn Minh Anh',
  displayName: 'Minh Anh',
  initials: 'MA',
  email: 'minhanh.nguyen@katalon.com',
  phone: '+84 908 123 456',
  department: 'Legal & Compliance',
  role: 'Head of Legal & Compliance',
  accessLevel: 'Super Admin',
  location: 'TP. Hồ Chí Minh, Việt Nam',
  lastLogin: '06/12/2026 · 11:25 (UTC+7)',
  twoFactorEnabled: true,
  scopes: [
    'Văn bản Pháp luật',
    'Chính sách Nội bộ',
    'Tài liệu Lỗi',
    'Nhân sự',
  ],
};

export default function AdminProfileMenu({ onNotify }) {
  const [admin, setAdmin] = useState(INITIAL_ADMIN);
  const [displayNameDraft, setDisplayNameDraft] = useState(
    INITIAL_ADMIN.displayName
  );
  const [open, setOpen] = useState(false);
  const [modalType, setModalType] = useState(null); // 'profile' | 'settings' | null
  const [autoNotifyErrors, setAutoNotifyErrors] = useState(true);
  const menuRef = useRef(null);

  useEffect(() => {
    const handleClickOutside = (e) => {
      if (menuRef.current && !menuRef.current.contains(e.target)) {
        setOpen(false);
      }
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

  const handleOpenProfile = () => {
    setDisplayNameDraft(admin.displayName);
    setOpen(false);
    setModalType('profile');
  };

  const handleSaveDisplayName = (e) => {
    e.preventDefault();
    const trimmed = displayNameDraft.trim();
    if (!trimmed) return;
    setAdmin((prev) => ({ ...prev, displayName: trimmed }));
    setModalType(null);
    onNotify(`Đã cập nhật tên hiển thị thành "${trimmed}"`);
  };

  const handleLogout = () => {
    setOpen(false);
    onNotify('Đã đăng xuất (Mock) — Sẽ kết nối trang Login ở phiên bản sau');
  };

  return (
    <>
      <div className="relative" ref={menuRef}>
        <button
          type="button"
          onClick={() => setOpen((prev) => !prev)}
          className="flex items-center gap-2.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-left transition-colors hover:bg-slate-50"
        >
          <div className="flex h-8 w-8 items-center justify-center rounded-full bg-indigo-900 text-xs font-bold text-white">
            {admin.initials}
          </div>
          <div className="hidden sm:block">
            <p className="text-xs font-semibold text-slate-900">
              {admin.displayName}
            </p>
            <p className="text-[11px] text-slate-500">{admin.accessLevel}</p>
          </div>
          <ChevronDown
            className={`h-4 w-4 text-slate-400 transition-transform ${
              open ? 'rotate-180' : ''
            }`}
          />
        </button>

        {open && (
          <div className="absolute right-0 z-30 mt-2 w-64 rounded-xl border border-slate-200 bg-white py-1.5 shadow-lg">
            <div className="border-b border-slate-100 px-4 py-2.5">
              <p className="text-xs font-semibold text-slate-900">
                {admin.fullName}
              </p>
              <p className="truncate text-[11px] text-slate-500">
                {admin.email}
              </p>
              <span className="mt-1.5 inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-800">
                <ShieldCheck className="h-3 w-3" />
                {admin.accessLevel}
              </span>
            </div>

            <div className="py-1">
              <button
                type="button"
                onClick={handleOpenProfile}
                className="flex w-full items-center gap-2.5 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-indigo-800"
              >
                <User className="h-4 w-4 text-slate-400" />
                Thông tin tài khoản
              </button>
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  setModalType('settings');
                }}
                className="flex w-full items-center gap-2.5 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-indigo-800"
              >
                <Settings className="h-4 w-4 text-slate-400" />
                Cài đặt
              </button>
            </div>

            <div className="border-t border-slate-100 pt-1">
              <button
                type="button"
                onClick={handleLogout}
                className="flex w-full items-center gap-2.5 px-4 py-2 text-xs font-medium text-rose-600 hover:bg-rose-50"
              >
                <LogOut className="h-4 w-4" />
                Đăng xuất
              </button>
            </div>
          </div>
        )}
      </div>

      {/* Profile Modal */}
      <Modal
        open={modalType === 'profile'}
        title="Hồ sơ cá nhân Admin"
        onClose={() => setModalType(null)}
        maxWidth="max-w-2xl"
      >
        <form onSubmit={handleSaveDisplayName} className="space-y-4 text-sm">
          {/* Header */}
          <div className="flex items-center justify-between border-b border-slate-100 pb-3.5">
            <div className="flex items-center gap-3">
              <div className="flex h-12 w-12 items-center justify-center rounded-full bg-indigo-900 text-sm font-bold text-white">
                {admin.initials}
              </div>
              <div>
                <p className="font-semibold text-slate-900">{admin.fullName}</p>
                <p className="text-xs text-slate-500">
                  {admin.role} · {admin.empCode}
                </p>
              </div>
            </div>
            <span className="inline-flex items-center gap-1 rounded-full border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-700">
              Đang hoạt động
            </span>
          </div>

          {/* Editable Display Name */}
          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Tên hiển thị trên hệ thống
            </label>
            <input
              type="text"
              required
              value={displayNameDraft}
              onChange={(e) => setDisplayNameDraft(e.target.value)}
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm text-slate-900 focus:border-indigo-500 focus:outline-none"
            />
          </div>

          {/* Contact & Organization Info */}
          <div className="grid grid-cols-1 gap-3 rounded-lg border border-slate-200 bg-slate-50 p-3.5 text-xs sm:grid-cols-2">
            <div className="flex items-start gap-2">
              <Mail className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
              <div>
                <p className="text-slate-500">Email</p>
                <p className="font-medium text-slate-900">{admin.email}</p>
              </div>
            </div>
            <div className="flex items-start gap-2">
              <Phone className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
              <div>
                <p className="text-slate-500">Số điện thoại</p>
                <p className="font-medium text-slate-900 tabular-nums">
                  {admin.phone}
                </p>
              </div>
            </div>
            <div className="flex items-start gap-2">
              <MapPin className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
              <div>
                <p className="text-slate-500">Văn phòng</p>
                <p className="font-medium text-slate-900">{admin.location}</p>
              </div>
            </div>
            <div className="flex items-start gap-2">
              <Clock className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
              <div>
                <p className="text-slate-500">Đăng nhập gần nhất</p>
                <p className="font-medium text-slate-900 tabular-nums">
                  {admin.lastLogin}
                </p>
              </div>
            </div>
          </div>

          {/* Security & Scopes */}
          <div className="space-y-2.5 text-xs">
            <div className="flex items-center justify-between rounded-lg border border-slate-200 px-3 py-2">
              <span className="inline-flex items-center gap-2 font-medium text-slate-700">
                <Lock className="h-3.5 w-3.5 text-emerald-600" />
                Xác thực 2 lớp (2FA)
              </span>
              <span className="font-semibold text-emerald-700">
                {admin.twoFactorEnabled ? 'Đang bật' : 'Chưa bật'}
              </span>
            </div>

            <div>
              <p className="mb-1.5 font-semibold text-slate-700">
                Phạm vi quyền quản trị
              </p>
              <div className="flex flex-wrap gap-1.5">
                {admin.scopes.map((scope) => (
                  <span
                    key={scope}
                    className="rounded-full border border-indigo-200 bg-indigo-50 px-2.5 py-0.5 text-[11px] font-medium text-indigo-800"
                  >
                    {scope}
                  </span>
                ))}
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-100 pt-3">
            <button
              type="button"
              onClick={() => setModalType(null)}
              className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
            >
              Đóng
            </button>
            <button
              type="submit"
              className="rounded-lg bg-indigo-700 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-800"
            >
              Lưu tên hiển thị
            </button>
          </div>
        </form>
      </Modal>

      {/* Settings Modal */}
      <Modal
        open={modalType === 'settings'}
        title="Cài đặt hệ thống"
        onClose={() => setModalType(null)}
        maxWidth="max-w-md"
      >
        <div className="space-y-4 text-sm">
          <label className="flex items-center justify-between rounded-lg border border-slate-200 p-3">
            <div>
              <p className="text-xs font-semibold text-slate-900">
                Cảnh báo tài liệu lỗi
              </p>
              <p className="text-[11px] text-slate-500">
                Hiển thị badge số lượng tài liệu lỗi trên thanh điều hướng
              </p>
            </div>
            <input
              type="checkbox"
              checked={autoNotifyErrors}
              onChange={(e) => setAutoNotifyErrors(e.target.checked)}
              className="h-4 w-4 accent-indigo-700"
            />
          </label>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
            Cấu hình đăng nhập & phân quyền (Auth/SSO) sẽ được kích hoạt khi kết nối backend.
          </div>
          <div className="flex justify-end">
            <button
              type="button"
              onClick={() => {
                setModalType(null);
                onNotify('Đã lưu cài đặt');
              }}
              className="rounded-lg bg-indigo-700 px-4 py-2 text-xs font-semibold text-white hover:bg-indigo-800"
            >
              Lưu cài đặt
            </button>
          </div>
        </div>
      </Modal>
    </>
  );
}
