import { useState, useMemo, useEffect, useCallback } from 'react';
import { Plus, Search, Pencil, Trash2, Users, UserCheck, Shield } from 'lucide-react';
import Modal from './Modal';
import { TableSkeleton } from './Skeletons';
import {
  createEmployee,
  updateEmployee,
  deactivateEmployee,
  updateEmployeePermissions,
  fetchRoleAudit,
} from '../services/adminApi';

const EMP_STATUS_STYLE = {
  Active: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  Inactive: 'bg-rose-50 text-rose-700 border-rose-200',
};

const ACCESS_STYLE = {
  Admin: 'bg-slate-100 text-slate-900 border-slate-300',
  Editor: 'bg-blue-50 text-blue-700 border-blue-200',
  Viewer: 'bg-slate-100 text-slate-700 border-slate-200',
};

const EMPTY_FORM = {
  empCode: '',
  name: '',
  email: '',
  department: 'Legal',
  role: '',
  accessLevel: 'Viewer',
  status: 'Active',
};

function getInitials(name) {
  const parts = name.trim().split(/\s+/);
  if (parts.length === 1) return parts[0].slice(0, 2).toUpperCase();
  return (parts[0][0] + parts[parts.length - 1][0]).toUpperCase();
}

export default function EmployeesPage({ employees, setEmployees, onNotify }) {
  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');

  const [modalMode, setModalMode] = useState(null);
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);
  const [auditLogs, setAuditLogs] = useState([]);
  const [auditLoading, setAuditLoading] = useState(true);
  const [auditError, setAuditError] = useState('');
  const [permForm, setPermForm] = useState({ system_role: 'user', is_authorised: true, is_active: true });

  const loadAudit = useCallback(async () => {
    setAuditLoading(true);
    setAuditError('');
    try {
      const res = await fetchRoleAudit();
      setAuditLogs(res.items || []);
    } catch (err) {
      setAuditLogs([]);
      setAuditError(err.message || 'Không tải được nhật ký cấp quyền.');
    } finally {
      setAuditLoading(false);
    }
  }, []);

  useEffect(() => {
    loadAudit();
  }, [loadAudit]);

  const openPermissions = (item) => {
    setSelected(item);
    setPermForm({
      system_role: item.systemRole || 'user',
      is_authorised: Boolean(item.isAuthorised),
      is_active: item.status !== 'Inactive',
    });
    setModalMode('permissions');
  };

  const handleSavePermissions = async (e) => {
    e.preventDefault();
    if (!selected) return;
    try {
      const res = await updateEmployeePermissions(selected.empCode || selected.id, permForm);
      const u = res?.employee;
      if (u) {
        setEmployees((prev) =>
          prev.map((item) =>
            item.id === selected.id
              ? {
                  ...item,
                  systemRole: u.system_role,
                  isAuthorised: Boolean(u.is_authorised),
                  isActive: Boolean(u.is_active),
                  status: u.is_active ? 'Active' : 'Inactive',
                }
              : item
          )
        );
      }
      onNotify(`Đã cập nhật quyền hệ thống cho ${selected.name}`);
      loadAudit();
      closeModal();
    } catch (err) {
      onNotify(err.message || 'Không thể cập nhật quyền hệ thống.', 'error');
    }
  };

  const departments = useMemo(
    () => Array.from(new Set(employees.map((e) => e.department))),
    [employees]
  );

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return employees.filter((item) => {
      const matchSearch =
        !q ||
        item.empCode.toLowerCase().includes(q) ||
        item.name.toLowerCase().includes(q) ||
        item.email.toLowerCase().includes(q) ||
        item.role.toLowerCase().includes(q);
      const matchDept = deptFilter === 'ALL' || item.department === deptFilter;
      const matchStatus = statusFilter === 'ALL' || item.status === statusFilter;
      return matchSearch && matchDept && matchStatus;
    });
  }, [employees, search, deptFilter, statusFilter]);

  const activeCount = employees.filter((e) => e.status === 'Active').length;
  const adminCount = employees.filter((e) => e.accessLevel === 'Admin').length;

  const openAdd = () => {
    setForm({
      ...EMPTY_FORM,
      empCode: `NV-${String(employees.length + 1).padStart(3, '0')}`,
    });
    setSelected(null);
    setModalMode('add');
  };

  const openEdit = (item) => {
    setSelected(item);
    setForm({ ...item });
    setModalMode('edit');
  };

  const openDelete = (item) => {
    setSelected(item);
    setModalMode('delete');
  };

  const closeModal = () => {
    setModalMode(null);
    setSelected(null);
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (!form.empCode.trim() || !form.name.trim() || !form.email.trim()) return;

    try {
      if (modalMode === 'add') {
        const res = await createEmployee(form);
        const created = res?.employee || { ...form, id: form.empCode };
        setEmployees((prev) => [created, ...prev]);
        onNotify(`Đã thêm nhân viên ${created.name}`);
      } else if (modalMode === 'edit' && selected) {
        const res = await updateEmployee(selected.empCode || selected.id, form);
        const updated = res?.employee || { ...form, id: selected.id };
        setEmployees((prev) =>
          prev.map((item) => (item.id === selected.id ? updated : item))
        );
        onNotify(`Đã cập nhật nhân viên ${updated.name}`);
      }
      closeModal();
    } catch (err) {
      onNotify(`Lưu nhân viên thất bại: ${err.message}`, 'error');
    }
  };

  const handleDelete = async () => {
    if (!selected) return;
    try {
      const res = await deactivateEmployee(selected.empCode || selected.id);
      const updated = res?.employee || { ...selected, status: 'Inactive', isActive: false };
      setEmployees((prev) => prev.map((item) => (item.id === selected.id ? updated : item)));
      onNotify(`Đã ngưng hoạt động nhân viên ${selected.name}`);
      closeModal();
    } catch (err) {
      onNotify(`Không thể ngưng hoạt động: ${err.message}`, 'error');
    }
  };

  return (
    <div className="space-y-4">
      {/* Mini Summary (synced with OverviewPage KPI card style) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="card-hover-lift flex flex-col items-center rounded-xl border border-slate-200/90 bg-white p-4 text-center shadow-xs">
          <span className="inline-flex items-center rounded-md border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-800">
            Tổng nhân sự
          </span>
          <p className="mt-3 text-[30px] font-bold leading-none tracking-tight text-slate-900 tabular-nums">
            {employees.length}
          </p>
        </div>
        <div className="card-hover-lift flex flex-col items-center rounded-xl border border-slate-200/90 bg-white p-4 text-center shadow-xs">
          <span className="inline-flex items-center rounded-md border border-emerald-200 bg-emerald-50 px-2.5 py-0.5 text-xs font-semibold text-emerald-800">
            Đang hoạt động
          </span>
          <p className="mt-3 text-[30px] font-bold leading-none tracking-tight text-slate-900 tabular-nums">
            {activeCount}
          </p>
        </div>
        <div className="card-hover-lift flex flex-col items-center rounded-xl border border-slate-200/90 bg-white p-4 text-center shadow-xs">
          <span className="inline-flex items-center rounded-md border border-teal-200 bg-teal-50 px-2.5 py-0.5 text-xs font-semibold text-teal-800">
            Quản trị viên (Admin)
          </span>
          <p className="mt-3 text-[30px] font-bold leading-none tracking-tight text-slate-900 tabular-nums">
            {adminCount}
          </p>
        </div>
      </div>

      {/* Pill Toolbar (synced with SearchFilterBar) */}
      <div className="sticky top-14 z-20 flex flex-col gap-2.5 rounded-full border border-slate-200 bg-white/95 px-3 py-2 shadow-xs backdrop-blur-xs sm:flex-row sm:items-center sm:justify-between lg:top-2">
        <div className="flex flex-1 flex-wrap items-center gap-2">
          <div className="relative min-w-[220px] flex-1 sm:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 left-3.5 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Tìm mã NV, tên, email..."
              className="w-full rounded-full border border-transparent bg-slate-50 py-1.5 pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-300 focus:bg-white focus:outline-none"
            />
          </div>

          <select
            value={deptFilter}
            onChange={(e) => setDeptFilter(e.target.value)}
            className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-700 focus:border-slate-400 focus:outline-none"
          >
            <option value="ALL">Tất cả phòng ban</option>
            {departments.map((dept) => (
              <option key={dept} value={dept}>
                {dept}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-700 focus:border-slate-400 focus:outline-none"
          >
            <option value="ALL">Tất cả trạng thái</option>
            <option value="Active">Active</option>
            <option value="Inactive">Inactive</option>
          </select>
        </div>

        <button
          type="button"
          onClick={openAdd}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-slate-800"
        >
          <Plus className="h-4 w-4" />
          Thêm nhân viên
        </button>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <tr>
                <th className="px-4 py-3">Mã NV</th>
                <th className="px-4 py-3">Nhân viên</th>
                <th className="px-4 py-3">Phòng ban</th>
                <th className="px-4 py-3">Vai trò</th>
                <th className="px-4 py-3">Quyền truy cập</th>
                <th className="px-4 py-3">Trạng thái</th>
                <th className="px-4 py-3 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-500">
                    Không tìm thấy nhân viên nào phù hợp.
                  </td>
                </tr>
              ) : (
                filtered.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-semibold whitespace-nowrap text-slate-700 tabular-nums">
                      {item.empCode}
                    </td>
                    <td className="px-4 py-3">
                      <div className="flex items-center gap-3">
                        <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-slate-200 text-xs font-bold text-slate-800">
                          {getInitials(item.name)}
                        </div>
                        <div>
                          <p className="font-medium text-slate-900">{item.name}</p>
                          <p className="text-xs text-slate-500">{item.email}</p>
                        </div>
                      </div>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-600">
                      {item.department}
                    </td>
                    <td className="px-4 py-3 text-slate-600">{item.role}</td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                          ACCESS_STYLE[item.accessLevel] || ACCESS_STYLE.Viewer
                        }`}
                      >
                        {item.accessLevel}
                      </span>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                          EMP_STATUS_STYLE[item.status] || EMP_STATUS_STYLE.Inactive
                        }`}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => openPermissions(item)}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                          title="Cấp quyền hệ thống"
                        >
                          <Shield className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => openEdit(item)}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-slate-900"
                          title="Chỉnh sửa"
                        >
                          <Pencil className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => openDelete(item)}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-rose-50 hover:text-rose-600"
                          title="Xóa"
                        >
                          <Trash2 className="h-4 w-4" />
                        </button>
                      </div>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Add / Edit Modal */}
      <Modal
        open={modalMode === 'add' || modalMode === 'edit'}
        title={modalMode === 'add' ? 'Thêm nhân viên mới' : 'Chỉnh sửa nhân viên'}
        onClose={closeModal}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Mã nhân viên *
              </label>
              <input
                type="text"
                required
                value={form.empCode}
                onChange={(e) => setForm({ ...form, empCode: e.target.value })}
                placeholder="VD: NV-009"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-slate-600 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Họ và tên *
              </label>
              <input
                type="text"
                required
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Nguyễn Văn A"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-slate-600 focus:outline-none"
              />
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Email công ty *
            </label>
            <input
              type="email"
              required
              value={form.email}
              onChange={(e) => setForm({ ...form, email: e.target.value })}
              placeholder="ten@katalon.com"
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-slate-600 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Phòng ban
              </label>
              <select
                value={form.department}
                onChange={(e) => setForm({ ...form, department: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-slate-600 focus:outline-none"
              >
                <option value="Legal">Legal</option>
                <option value="Engineering">Engineering</option>
                <option value="HR">HR</option>
                <option value="Compliance">Compliance</option>
                <option value="IT Security">IT Security</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Vai trò / Chức danh
              </label>
              <input
                type="text"
                value={form.role}
                onChange={(e) => setForm({ ...form, role: e.target.value })}
                placeholder="VD: Legal Counsel"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-slate-600 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Quyền truy cập
              </label>
              <select
                value={form.accessLevel}
                onChange={(e) => setForm({ ...form, accessLevel: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-slate-600 focus:outline-none"
              >
                <option value="Admin">Admin</option>
                <option value="Editor">Editor</option>
                <option value="Viewer">Viewer</option>
              </select>
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Trạng thái
              </label>
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-slate-600 focus:outline-none"
              >
                <option value="Active">Active</option>
                <option value="Inactive">Inactive</option>
              </select>
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-100 pt-4">
            <button
              type="button"
              onClick={closeModal}
              className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
            >
              Hủy
            </button>
            <button
              type="submit"
              className="rounded-lg bg-slate-900 px-4 py-2 text-sm font-semibold text-white hover:bg-slate-800"
            >
              {modalMode === 'add' ? 'Thêm mới' : 'Lưu thay đổi'}
            </button>
          </div>
        </form>
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={modalMode === 'delete' && !!selected}
        title="Xác nhận xóa nhân viên"
        onClose={closeModal}
        maxWidth="max-w-md"
      >
        {selected && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">
              Bạn có chắc chắn muốn xóa nhân viên{' '}
              <span className="font-semibold text-slate-900">{selected.name}</span> (
              {selected.empCode})?
            </p>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={closeModal}
                className="rounded-lg border border-slate-200 px-4 py-2 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                Hủy
              </button>
              <button
                type="button"
                onClick={handleDelete}
                className="rounded-lg bg-rose-600 px-4 py-2 text-sm font-semibold text-white hover:bg-rose-700"
              >
                Xóa nhân viên
              </button>
            </div>
          </div>
        )}
      </Modal>

      {/* Permission Update Modal */}
      <Modal
        open={modalMode === 'permissions' && Boolean(selected)}
        onClose={closeModal}
        title={selected ? `Cấp quyền hệ thống: ${selected.name}` : 'Cấp quyền hệ thống'}
      >
        {selected && (
          <form onSubmit={handleSavePermissions} className="space-y-4 text-sm">
            <div>
              <label className="mb-1 block text-xs font-medium text-slate-700">Vai trò hệ thống</label>
              <select
                value={permForm.system_role}
                onChange={(e) => setPermForm((p) => ({ ...p, system_role: e.target.value }))}
                className="w-full rounded-lg border border-slate-300 px-3 py-2 text-sm"
              >
                <option value="user">User</option>
                <option value="admin">Admin</option>
              </select>
            </div>
            <div className="space-y-2 rounded-lg border border-slate-200 bg-slate-50 p-3">
              <p className="text-xs font-semibold text-slate-700">Các quyền được cấp</p>
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={permForm.is_authorised}
                  onChange={(e) => setPermForm((p) => ({ ...p, is_authorised: e.target.checked }))}
                />
                Được phép đăng nhập
              </label>
              <label className="flex items-center gap-2 text-xs text-slate-700">
                <input
                  type="checkbox"
                  checked={permForm.is_active}
                  onChange={(e) => setPermForm((p) => ({ ...p, is_active: e.target.checked }))}
                />
                Đang hoạt động
              </label>
            </div>
            <div className="flex justify-end gap-2">
              <button type="button" onClick={closeModal} className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700">
                Hủy
              </button>
              <button type="submit" className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800">
                Lưu phân quyền
              </button>
            </div>
          </form>
        )}
      </Modal>

      {/* Role Audit Log */}
      <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-xs">
        <h3 className="mb-2 text-sm font-semibold text-slate-900">Nhật ký cấp quyền</h3>
        {auditLoading ? (
          <TableSkeleton rows={3} cols={5} />
        ) : auditError ? (
          <div className="flex flex-wrap items-center justify-between gap-2 rounded-lg border border-rose-200 bg-rose-50 px-3 py-2 text-xs text-rose-800">
            <span>{auditError}</span>
            <button
              type="button"
              onClick={loadAudit}
              className="rounded-lg border border-rose-300 bg-white px-2.5 py-1 font-semibold text-rose-700 hover:bg-rose-100"
            >
              Thử lại
            </button>
          </div>
        ) : auditLogs.length === 0 ? (
          <p className="text-xs text-slate-500">Chưa có thay đổi quyền nào.</p>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs text-slate-600">
              <thead className="border-b border-slate-200 text-slate-500">
                <tr>
                  <th className="py-1.5 pr-3">Người thực hiện (ID)</th>
                  <th className="py-1.5 pr-3">Nhân viên (ID)</th>
                  <th className="py-1.5 pr-3">Quyền cũ → mới</th>
                  <th className="py-1.5 pr-3">Cho phép cũ → mới</th>
                  <th className="py-1.5">Thời gian</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {auditLogs.map((a) => (
                  <tr key={a.id}>
                    <td className="py-1.5 pr-3 font-mono">{a.actor_employee_id}</td>
                    <td className="py-1.5 pr-3 font-mono">{a.target_employee_id}</td>
                    <td className="py-1.5 pr-3">{a.old_system_role} → <strong>{a.new_system_role}</strong></td>
                    <td className="py-1.5 pr-3">{String(a.old_is_authorised)} → <strong>{String(a.new_is_authorised)}</strong></td>
                    <td className="py-1.5 text-slate-400">{a.created_at}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>
    </div>
  );
}
