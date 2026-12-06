import { useState, useRef, useEffect } from 'react';
import { User, Settings, LogOut, ChevronDown, ShieldCheck } from 'lucide-react';
import Modal from './Modal';

const CURRENT_ADMIN = {
  empCode: 'NV-001',
  name: 'Nguyễn Minh Anh',
  initials: 'MA',
  email: 'minhanh.nguyen@katalon.com',
  department: 'Legal',
  role: 'Head of Legal & Compliance',
  accessLevel: 'Admin',
};

export default function AdminProfileMenu({ onNotify }) {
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
            {CURRENT_ADMIN.initials}
          </div>
          <div className="hidden sm:block">
            <p className="text-xs font-semibold text-slate-900">
              {CURRENT_ADMIN.name}
            </p>
            <p className="text-[11px] text-slate-500">{CURRENT_ADMIN.accessLevel}</p>
          </div>
          <ChevronDown
            className={`h-4 w-4 text-slate-400 transition-transform ${
              open ? 'rotate-180' : ''
            }`}
          />
        </button>

        {open && (
          <div className="absolute right-0 z-30 mt-2 w-60 rounded-xl border border-slate-200 bg-white py-1.5 shadow-lg">
            <div className="border-b border-slate-100 px-4 py-2.5">
              <p className="text-xs font-semibold text-slate-900">
                {CURRENT_ADMIN.name}
              </p>
              <p className="truncate text-[11px] text-slate-500">
                {CURRENT_ADMIN.email}
              </p>
              <span className="mt-1.5 inline-flex items-center gap-1 rounded-full border border-indigo-200 bg-indigo-50 px-2 py-0.5 text-[10px] font-semibold text-indigo-800">
                <ShieldCheck className="h-3 w-3" />
                {CURRENT_ADMIN.accessLevel}
              </span>
            </div>

            <div className="py-1">
              <button
                type="button"
                onClick={() => {
                  setOpen(false);
                  setModalType('profile');
                }}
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
        title="Thông tin tài khoản Admin"
        onClose={() => setModalType(null)}
        maxWidth="max-w-md"
      >
        <div className="space-y-3 text-sm">
          <div className="flex items-center gap-3 border-b border-slate-100 pb-3">
            <div className="flex h-11 w-11 items-center justify-center rounded-full bg-indigo-900 text-sm font-bold text-white">
              {CURRENT_ADMIN.initials}
            </div>
            <div>
              <p className="font-semibold text-slate-900">{CURRENT_ADMIN.name}</p>
              <p className="text-xs text-slate-500">{CURRENT_ADMIN.email}</p>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3 text-xs">
            <div>
              <p className="text-slate-500">Mã nhân viên</p>
              <p className="mt-0.5 font-semibold text-slate-900 tabular-nums">
                {CURRENT_ADMIN.empCode}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Phòng ban</p>
              <p className="mt-0.5 font-semibold text-slate-900">
                {CURRENT_ADMIN.department}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Chức danh</p>
              <p className="mt-0.5 font-semibold text-slate-900">
                {CURRENT_ADMIN.role}
              </p>
            </div>
            <div>
              <p className="text-slate-500">Quyền hạn</p>
              <p className="mt-0.5 font-semibold text-indigo-700">
                {CURRENT_ADMIN.accessLevel}
              </p>
            </div>
          </div>
          <div className="rounded-lg border border-slate-200 bg-slate-50 p-3 text-xs text-slate-600">
            Trạng thái phiên: <strong className="text-slate-800">Mock Session</strong> — Sẵn sàng tích hợp xác thực Login/SSO ở giai đoạn tiếp theo.
          </div>
        </div>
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
