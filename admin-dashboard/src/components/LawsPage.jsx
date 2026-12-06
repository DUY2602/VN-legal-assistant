import { useState, useMemo, useEffect } from 'react';
import { Plus, Search, Eye, Pencil, Trash2, ChevronLeft, ChevronRight } from 'lucide-react';
import Modal from './Modal';

const PAGE_SIZE = 15;

const LAW_STATUS_STYLE = {
  'Còn hiệu lực': 'bg-emerald-50 text-emerald-700 border-emerald-200',
  'Chưa xác định': 'bg-amber-50 text-amber-700 border-amber-200',
  'Hết hiệu lực': 'bg-rose-50 text-rose-700 border-rose-200',
};

const EMPTY_FORM = {
  docNo: '',
  title: '',
  type: 'Nghị định',
  agency: 'Chính phủ',
  issueDate: '2026-01-01',
  topic: 'An ninh mạng & Dữ liệu',
  status: 'Còn hiệu lực',
};

export default function LawsPage({ laws, setLaws, onNotify }) {
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');
  const [statusFilter, setStatusFilter] = useState('ALL');
  const [page, setPage] = useState(1);

  const [modalMode, setModalMode] = useState(null); // 'add' | 'edit' | 'view' | 'delete'
  const [selected, setSelected] = useState(null);
  const [form, setForm] = useState(EMPTY_FORM);

  const docTypes = useMemo(
    () => Array.from(new Set(laws.map((l) => l.type))).sort(),
    [laws]
  );

  useEffect(() => {
    setPage(1);
  }, [search, typeFilter, statusFilter]);

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return laws.filter((item) => {
      const matchSearch =
        !q ||
        item.docNo.toLowerCase().includes(q) ||
        item.title.toLowerCase().includes(q) ||
        item.agency.toLowerCase().includes(q);
      const matchType = typeFilter === 'ALL' || item.type === typeFilter;
      const matchStatus = statusFilter === 'ALL' || item.status === statusFilter;
      return matchSearch && matchType && matchStatus;
    });
  }, [laws, search, typeFilter, statusFilter]);

  const totalPages = Math.max(1, Math.ceil(filtered.length / PAGE_SIZE));
  const safePage = Math.min(page, totalPages);
  const paginated = useMemo(() => {
    const start = (safePage - 1) * PAGE_SIZE;
    return filtered.slice(start, start + PAGE_SIZE);
  }, [filtered, safePage]);

  const openAdd = () => {
    setForm(EMPTY_FORM);
    setSelected(null);
    setModalMode('add');
  };

  const openEdit = (item) => {
    setSelected(item);
    setForm({ ...item });
    setModalMode('edit');
  };

  const openView = (item) => {
    setSelected(item);
    setModalMode('view');
  };

  const openDelete = (item) => {
    setSelected(item);
    setModalMode('delete');
  };

  const closeModal = () => {
    setModalMode(null);
    setSelected(null);
  };

  const handleSubmit = (e) => {
    e.preventDefault();
    if (!form.docNo.trim() || !form.title.trim()) return;

    if (modalMode === 'add') {
      const newItem = { ...form, id: `law-${Date.now()}` };
      setLaws((prev) => [newItem, ...prev]);
      onNotify(`Đã thêm văn bản ${form.docNo}`);
    } else if (modalMode === 'edit' && selected) {
      setLaws((prev) =>
        prev.map((item) => (item.id === selected.id ? { ...form, id: selected.id } : item))
      );
      onNotify(`Đã cập nhật văn bản ${form.docNo}`);
    }
    closeModal();
  };

  const handleDelete = () => {
    if (!selected) return;
    setLaws((prev) => prev.filter((item) => item.id !== selected.id));
    onNotify(`Đã xóa văn bản ${selected.docNo}`);
    closeModal();
  };

  return (
    <div className="space-y-4">
      {/* Toolbar */}
      <div className="flex flex-col gap-3 rounded-xl border border-slate-200 bg-white p-4 shadow-xs sm:flex-row sm:items-center sm:justify-between">
        <div className="flex flex-1 flex-wrap items-center gap-3">
          <div className="relative min-w-[220px] flex-1 sm:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="text"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Tìm số ký hiệu, tên văn bản..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-2 pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
            />
          </div>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="ALL">Tất cả loại</option>
            {docTypes.map((t) => (
              <option key={t} value={t}>
                {t}
              </option>
            ))}
          </select>

          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-200 bg-white px-3 py-2 text-sm text-slate-700 focus:border-indigo-500 focus:outline-none"
          >
            <option value="ALL">Tất cả hiệu lực</option>
            <option value="Còn hiệu lực">Còn hiệu lực</option>
            <option value="Chưa xác định">Chưa xác định</option>
            <option value="Hết hiệu lực">Hết hiệu lực</option>
          </select>
        </div>

        <button
          type="button"
          onClick={openAdd}
          className="inline-flex items-center justify-center gap-2 rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white shadow-xs transition-colors hover:bg-indigo-800"
        >
          <Plus className="h-4 w-4" />
          Thêm văn bản
        </button>
      </div>

      {/* Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <tr>
                <th className="px-4 py-3">Số ký hiệu</th>
                <th className="px-4 py-3">Tên văn bản</th>
                <th className="px-4 py-3">Loại</th>
                <th className="px-4 py-3">Cơ quan ban hành</th>
                <th className="px-4 py-3">Ngày ban hành</th>
                <th className="px-4 py-3">Hiệu lực</th>
                <th className="px-4 py-3 text-right">Thao tác</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {paginated.length === 0 ? (
                <tr>
                  <td colSpan={7} className="px-4 py-10 text-center text-sm text-slate-500">
                    Không tìm thấy văn bản pháp luật nào phù hợp.
                  </td>
                </tr>
              ) : (
                paginated.map((item) => (
                  <tr key={item.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-semibold whitespace-nowrap text-indigo-900 tabular-nums">
                      {item.docNo}
                    </td>
                    <td className="max-w-md px-4 py-3">
                      <p className="line-clamp-2 font-medium text-slate-900">
                        {item.title}
                      </p>
                      <p className="mt-0.5 text-xs text-slate-500">{item.topic}</p>
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-600">
                      {item.type}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-600">
                      {item.agency}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap text-slate-600 tabular-nums">
                      {item.issueDate}
                    </td>
                    <td className="px-4 py-3 whitespace-nowrap">
                      <span
                        className={`inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium ${
                          LAW_STATUS_STYLE[item.status] || LAW_STATUS_STYLE['Chưa xác định']
                        }`}
                      >
                        {item.status}
                      </span>
                    </td>
                    <td className="px-4 py-3 text-right whitespace-nowrap">
                      <div className="inline-flex items-center gap-1">
                        <button
                          type="button"
                          onClick={() => openView(item)}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-indigo-700"
                          title="Xem chi tiết"
                        >
                          <Eye className="h-4 w-4" />
                        </button>
                        <button
                          type="button"
                          onClick={() => openEdit(item)}
                          className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-100 hover:text-indigo-700"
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

        {/* Pagination */}
        <div className="flex items-center justify-between border-t border-slate-200 bg-slate-50/60 px-4 py-3 text-xs text-slate-600">
          <span className="tabular-nums">
            Hiển thị {filtered.length === 0 ? 0 : (safePage - 1) * PAGE_SIZE + 1}–
            {Math.min(safePage * PAGE_SIZE, filtered.length)} trên tổng{' '}
            <strong className="text-slate-900">{filtered.length}</strong> văn bản
          </span>
          <div className="flex items-center gap-1.5">
            <button
              type="button"
              disabled={safePage <= 1}
              onClick={() => setPage((p) => Math.max(1, p - 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              <ChevronLeft className="h-3.5 w-3.5" />
              Trước
            </button>
            <span className="px-2 font-semibold text-slate-800 tabular-nums">
              {safePage} / {totalPages}
            </span>
            <button
              type="button"
              disabled={safePage >= totalPages}
              onClick={() => setPage((p) => Math.min(totalPages, p + 1))}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
            >
              Sau
              <ChevronRight className="h-3.5 w-3.5" />
            </button>
          </div>
        </div>
      </div>

      {/* Add / Edit Modal */}
      <Modal
        open={modalMode === 'add' || modalMode === 'edit'}
        title={modalMode === 'add' ? 'Thêm văn bản pháp luật' : 'Chỉnh sửa văn bản'}
        onClose={closeModal}
      >
        <form onSubmit={handleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Số ký hiệu *
              </label>
              <input
                type="text"
                required
                value={form.docNo}
                onChange={(e) => setForm({ ...form, docNo: e.target.value })}
                placeholder="VD: 343/2026/NĐ-CP"
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Loại văn bản
              </label>
              <select
                value={form.type}
                onChange={(e) => setForm({ ...form, type: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              >
                <option value="Nghị định">Nghị định</option>
                <option value="Thông tư">Thông tư</option>
                <option value="Luật">Luật</option>
              </select>
            </div>
          </div>

          <div>
            <label className="mb-1 block text-xs font-semibold text-slate-700">
              Tên văn bản *
            </label>
            <textarea
              required
              rows={3}
              value={form.title}
              onChange={(e) => setForm({ ...form, title: e.target.value })}
              placeholder="Nhập trích yếu tên văn bản..."
              className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
            />
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Cơ quan ban hành
              </label>
              <input
                type="text"
                value={form.agency}
                onChange={(e) => setForm({ ...form, agency: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Ngày ban hành
              </label>
              <input
                type="date"
                value={form.issueDate}
                onChange={(e) => setForm({ ...form, issueDate: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
          </div>

          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Chủ đề
              </label>
              <input
                type="text"
                value={form.topic}
                onChange={(e) => setForm({ ...form, topic: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              />
            </div>
            <div>
              <label className="mb-1 block text-xs font-semibold text-slate-700">
                Tình trạng hiệu lực
              </label>
              <select
                value={form.status}
                onChange={(e) => setForm({ ...form, status: e.target.value })}
                className="w-full rounded-lg border border-slate-200 px-3 py-2 text-sm focus:border-indigo-500 focus:outline-none"
              >
                <option value="Còn hiệu lực">Còn hiệu lực</option>
                <option value="Chưa xác định">Chưa xác định</option>
                <option value="Hết hiệu lực">Hết hiệu lực</option>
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
              className="rounded-lg bg-indigo-700 px-4 py-2 text-sm font-semibold text-white hover:bg-indigo-800"
            >
              {modalMode === 'add' ? 'Thêm mới' : 'Lưu thay đổi'}
            </button>
          </div>
        </form>
      </Modal>

      {/* View Detail Modal */}
      <Modal
        open={modalMode === 'view' && !!selected}
        title={selected ? `Chi tiết: ${selected.docNo}` : ''}
        onClose={closeModal}
      >
        {selected && (
          <div className="space-y-3 text-sm">
            <div>
              <p className="text-xs font-medium text-slate-500">Tên văn bản</p>
              <p className="mt-0.5 font-medium text-slate-900">{selected.title}</p>
            </div>
            <div className="grid grid-cols-2 gap-3 pt-2">
              <div>
                <p className="text-xs font-medium text-slate-500">Loại văn bản</p>
                <p className="mt-0.5 text-slate-800">{selected.type}</p>
              </div>
              <div>
                <p className="text-xs font-medium text-slate-500">Cơ quan ban hành</p>
                <p className="mt-0.5 text-slate-800">{selected.agency}</p>
              </div>
              <div>
                <p className="text-xs font-medium text-slate-500">Ngày ban hành</p>
                <p className="mt-0.5 text-slate-800 tabular-nums">{selected.issueDate}</p>
              </div>
              <div>
                <p className="text-xs font-medium text-slate-500">Hiệu lực</p>
                <p className="mt-0.5 font-medium text-slate-800">{selected.status}</p>
              </div>
            </div>
            <div>
              <p className="text-xs font-medium text-slate-500">Chủ đề</p>
              <p className="mt-0.5 text-slate-800">{selected.topic}</p>
            </div>
          </div>
        )}
      </Modal>

      {/* Delete Confirmation Modal */}
      <Modal
        open={modalMode === 'delete' && !!selected}
        title="Xác nhận xóa văn bản"
        onClose={closeModal}
        maxWidth="max-w-md"
      >
        {selected && (
          <div className="space-y-4">
            <p className="text-sm text-slate-600">
              Bạn có chắc chắn muốn xóa văn bản{' '}
              <span className="font-semibold text-slate-900">{selected.docNo}</span>?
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
                Xóa văn bản
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
