import { useState, useMemo } from 'react';
import {
  Search,
  AlertTriangle,
  FileWarning,
  ShieldAlert,
  Eye,
  CheckCircle2,
} from 'lucide-react';
import Modal from './Modal';

const ERROR_BADGE = {
  'Lỗi tải / Rate-limit': 'bg-rose-50 text-rose-700 border-rose-200',
  'Thiếu tệp đính kèm': 'bg-amber-50 text-amber-700 border-amber-200',
  'File rỗng / Placeholder': 'bg-rose-50 text-rose-700 border-rose-200',
  'Lỗi Metadata hiệu lực': 'bg-amber-50 text-amber-700 border-amber-200',
  'Chính sách chưa duyệt': 'bg-slate-100 text-slate-700 border-slate-200',
};

export default function ErrorDocsPage({
  errorFiles,
  setErrorFiles,
  laws,
  policies,
  onNotify,
}) {
  const [search, setSearch] = useState('');
  const [typeFilter, setTypeFilter] = useState('ALL');
  const [selected, setSelected] = useState(null);

  const combinedErrors = useMemo(() => {
    const fileItems = errorFiles.map((f) => ({
      ...f,
      category: 'file',
    }));

    const lawItems = laws
      .filter((l) => l.status !== 'Còn hiệu lực')
      .map((l) => ({
        id: `meta-${l.id}`,
        docNo: l.docNo,
        title: l.title,
        errorType: 'Lỗi Metadata hiệu lực',
        reason: `Văn bản đang có trạng thái "${l.status}", chưa xác nhận hiệu lực pháp lý hiện hành.`,
        violation:
          'Vi phạm chuẩn Metadata Hiệu lực (Legal Currency Rule) — có nguy cơ trả lời sai dựa trên văn bản hết hiệu lực.',
        remediation:
          'Tra cứu lại trên CSDLQG về Pháp luật (vbpl.vn) và cập nhật trạng thái sang "Còn hiệu lực" hoặc "Hết hiệu lực" trong mục Văn bản Pháp luật.',
        sourceFile: 'data/metadata/target_195_documents.csv',
        rawExcerpt: `Số ký hiệu: ${l.docNo}\nLoại văn bản: ${l.type}\nCơ quan ban hành: ${l.agency}\nNgày ban hành: ${l.issueDate}\nTình trạng hiệu lực: ${l.status}\nChủ đề: ${l.topic}`,
        resolved: false,
        category: 'metadata',
      }));

    const policyItems = policies
      .filter((p) => p.status !== 'Approved')
      .map((p) => ({
        id: `polerr-${p.id}`,
        docNo: p.code,
        title: p.title,
        errorType: 'Chính sách chưa duyệt',
        reason: `Chính sách đang ở trạng thái "${p.status}", chưa được phê duyệt chính thức.`,
        violation:
          'Vi phạm quy định Ban hành Chính sách (Approval Gate) — chưa đủ điều kiện áp dụng cho nhân viên.',
        remediation:
          'Trình bộ phận Pháp chế / HR rà soát, ký duyệt và cập nhật trạng thái sang "Approved" trong mục Chính sách Nội bộ.',
        sourceFile: 'data/policies/policies_metadata.json',
        rawExcerpt: `id: ${p.code}\ncategory: ${p.category}\nversion: ${p.version}\neffective_date: ${p.effectiveDate}\njurisdiction: ${p.jurisdiction}\napproval_status: ${p.status}\nfile_name: ${p.fileName || '(none)'}`,
        resolved: false,
        category: 'policy',
      }));

    return [...fileItems, ...lawItems, ...policyItems];
  }, [errorFiles, laws, policies]);

  const unresolvedFiles = errorFiles.filter((f) => !f.resolved);
  const rateLimitCount = unresolvedFiles.filter(
    (f) => f.errorType === 'Lỗi tải / Rate-limit' || f.errorType === 'File rỗng / Placeholder'
  ).length;
  const noAttachCount = unresolvedFiles.filter(
    (f) => f.errorType === 'Thiếu tệp đính kèm'
  ).length;
  const metaIssueCount = combinedErrors.filter(
    (e) => e.category !== 'file'
  ).length;

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase();
    return combinedErrors.filter((item) => {
      const matchSearch =
        !q ||
        item.docNo.toLowerCase().includes(q) ||
        item.title.toLowerCase().includes(q) ||
        item.reason.toLowerCase().includes(q);
      const matchType = typeFilter === 'ALL' || item.errorType === typeFilter;
      return matchSearch && matchType;
    });
  }, [combinedErrors, search, typeFilter]);

  const toggleResolveFile = (id) => {
    setErrorFiles((prev) =>
      prev.map((f) => (f.id === id ? { ...f, resolved: !f.resolved } : f))
    );
    if (selected && selected.id === id) {
      setSelected((prev) => ({ ...prev, resolved: !prev.resolved }));
    }
    onNotify('Đã cập nhật trạng thái xử lý tài liệu lỗi');
  };

  return (
    <div className="space-y-5">
      {/* 3 Summary Cards (synced with OverviewPage KPI card style) */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="card-hover-lift flex flex-col items-center rounded-xl border border-slate-200/90 bg-white p-4 text-center shadow-xs">
          <span className="inline-flex items-center rounded-md border border-rose-200 bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-800">
            Lỗi tải / Rate-limit / Rỗng
          </span>
          <p className="mt-3 text-[30px] font-bold leading-none tracking-tight text-slate-900 tabular-nums">
            {rateLimitCount}
          </p>
        </div>

        <div className="card-hover-lift flex flex-col items-center rounded-xl border border-slate-200/90 bg-white p-4 text-center shadow-xs">
          <span className="inline-flex items-center rounded-md border border-amber-200 bg-amber-50 px-2.5 py-0.5 text-xs font-semibold text-amber-800">
            Thiếu tệp đính kèm nguồn
          </span>
          <p className="mt-3 text-[30px] font-bold leading-none tracking-tight text-slate-900 tabular-nums">
            {noAttachCount}
          </p>
        </div>

        <div className="card-hover-lift flex flex-col items-center rounded-xl border border-slate-200/90 bg-white p-4 text-center shadow-xs">
          <span className="inline-flex items-center rounded-md border border-blue-200 bg-blue-50 px-2.5 py-0.5 text-xs font-semibold text-blue-800">
            Lỗi Metadata / Chờ duyệt
          </span>
          <p className="mt-3 text-[30px] font-bold leading-none tracking-tight text-slate-900 tabular-nums">
            {metaIssueCount}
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
              placeholder="Tìm số hiệu, lý do lỗi..."
              className="w-full rounded-full border border-transparent bg-slate-50 py-1.5 pr-3 pl-9 text-sm text-slate-900 placeholder:text-slate-400 focus:border-slate-300 focus:bg-white focus:outline-none"
            />
          </div>

          <select
            value={typeFilter}
            onChange={(e) => setTypeFilter(e.target.value)}
            className="rounded-full border border-slate-200 bg-white px-3 py-1.5 text-sm text-slate-700 focus:border-slate-400 focus:outline-none"
          >
            <option value="ALL">Tất cả loại lỗi</option>
            <option value="Lỗi tải / Rate-limit">Lỗi tải / Rate-limit</option>
            <option value="Thiếu tệp đính kèm">Thiếu tệp đính kèm</option>
            <option value="File rỗng / Placeholder">File rỗng / Placeholder</option>
            <option value="Lỗi Metadata hiệu lực">Lỗi Metadata hiệu lực</option>
            <option value="Chính sách chưa duyệt">Chính sách chưa duyệt</option>
          </select>
        </div>

        <span className="shrink-0 rounded-full bg-slate-100 px-3 py-1 text-xs font-medium text-slate-700 tabular-nums">
          Tổng: <strong className="text-slate-900">{filtered.length}</strong> mục
        </span>
      </div>

      {/* Diagnostic Table */}
      <div className="overflow-hidden rounded-xl border border-slate-200 bg-white shadow-xs">
        <div className="overflow-x-auto">
          <table className="w-full text-left text-sm">
            <thead className="border-b border-slate-200 bg-slate-50 text-xs font-semibold text-slate-600">
              <tr>
                <th className="px-4 py-3">Mã / Số hiệu</th>
                <th className="px-4 py-3">Loại lỗi</th>
                <th className="px-4 py-3">Lý do bị tính lỗi</th>
                <th className="px-4 py-3">Quy định vi phạm</th>
                <th className="px-4 py-3">Cách sửa để hợp quy định</th>
                <th className="px-4 py-3 text-right">Báo cáo</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100 text-xs">
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={6} className="px-4 py-10 text-center text-sm text-slate-500">
                    Không có tài liệu lỗi nào phù hợp.
                  </td>
                </tr>
              ) : (
                filtered.map((item) => (
                  <tr
                    key={item.id}
                    className={`hover:bg-slate-50/70 ${item.resolved ? 'opacity-55' : ''}`}
                  >
                    <td className="px-4 py-3 align-top whitespace-nowrap">
                      <p className="font-semibold text-slate-900 tabular-nums">
                        {item.docNo}
                      </p>
                      {item.resolved && (
                        <span className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-emerald-700">
                          <CheckCircle2 className="h-3 w-3" /> Đã xử lý
                        </span>
                      )}
                    </td>
                    <td className="px-4 py-3 align-top whitespace-nowrap">
                      <span
                        className={`inline-flex rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                          ERROR_BADGE[item.errorType] || ERROR_BADGE['Chính sách chưa duyệt']
                        }`}
                      >
                        {item.errorType}
                      </span>
                    </td>
                    <td className="max-w-xs px-4 py-3 align-top text-slate-700">
                      <p className="line-clamp-2">{item.reason}</p>
                    </td>
                    <td className="max-w-xs px-4 py-3 align-top text-rose-800">
                      <p className="line-clamp-2 font-medium">{item.violation}</p>
                    </td>
                    <td className="max-w-xs px-4 py-3 align-top text-slate-600">
                      <p className="line-clamp-2">{item.remediation}</p>
                    </td>
                    <td className="px-4 py-3 text-right align-top whitespace-nowrap">
                      <button
                        type="button"
                        onClick={() => setSelected(item)}
                        className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-medium text-slate-700 hover:bg-slate-50 hover:text-slate-900"
                      >
                        <Eye className="h-3.5 w-3.5" />
                        Chi tiết
                      </button>
                    </td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>

      {/* Diagnostic Detail Modal */}
      <Modal
        open={!!selected}
        title={selected ? `Báo cáo chẩn đoán: ${selected.docNo}` : ''}
        onClose={() => setSelected(null)}
        maxWidth="max-w-xl"
      >
        {selected && (
          <div className="space-y-4 text-sm">
            <div>
              <p className="text-xs font-medium text-slate-500">Tài liệu</p>
              <p className="mt-0.5 font-semibold text-slate-900">{selected.title}</p>
            </div>

            <div className="rounded-lg border border-rose-200 bg-rose-50 p-3.5">
              <p className="text-xs font-semibold text-rose-900">
                1. Lý do bị tính là lỗi ({selected.errorType})
              </p>
              <p className="mt-1 text-xs leading-relaxed text-rose-800">
                {selected.reason}
              </p>
            </div>

            <div className="rounded-lg border border-amber-200 bg-amber-50 p-3.5">
              <p className="text-xs font-semibold text-amber-900">
                2. Quy định / Chuẩn dữ liệu bị vi phạm
              </p>
              <p className="mt-1 text-xs leading-relaxed text-amber-800">
                {selected.violation}
              </p>
            </div>

            <div className="rounded-lg border border-emerald-200 bg-emerald-50 p-3.5">
              <p className="text-xs font-semibold text-emerald-900">
                3. Cách sửa để hợp quy định chung
              </p>
              <p className="mt-1 text-xs leading-relaxed text-emerald-800">
                {selected.remediation}
              </p>
            </div>

            {selected.rawExcerpt && (
              <div>
                <div className="mb-1.5 flex items-center justify-between">
                  <p className="text-xs font-semibold text-slate-700">
                    4. Trích xuất thực tế từ file nguồn
                  </p>
                  <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-[10px] text-slate-600">
                    {selected.sourceFile}
                  </span>
                </div>
                <pre className="overflow-x-auto rounded-lg bg-slate-900 p-3.5 font-mono text-[11px] leading-relaxed text-slate-100">
                  {selected.rawExcerpt}
                </pre>
                {selected.sourceUrl && (
                  <a
                    href={selected.sourceUrl}
                    target="_blank"
                    rel="noreferrer"
                    className="mt-2 inline-block text-xs font-medium text-slate-900 hover:underline"
                  >
                    Mở trang nguồn VBPL →
                  </a>
                )}
              </div>
            )}

            <div className="flex justify-end gap-2 border-t border-slate-100 pt-3">
              {selected.category === 'file' && (
                <button
                  type="button"
                  onClick={() => toggleResolveFile(selected.id)}
                  className="rounded-lg bg-slate-900 px-4 py-2 text-xs font-semibold text-white hover:bg-slate-800"
                >
                  {selected.resolved ? 'Đánh dấu chưa xử lý' : 'Đánh dấu đã xử lý'}
                </button>
              )}
              <button
                type="button"
                onClick={() => setSelected(null)}
                className="rounded-lg border border-slate-200 px-4 py-2 text-xs font-medium text-slate-700 hover:bg-slate-50"
              >
                Đóng
              </button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
