import { useEffect, useMemo, useState } from 'react';
import {
  X,
  ChevronRight,
  ChevronDown,
  FileText,
  FolderTree,
  ExternalLink,
  Loader2,
  Search,
} from 'lucide-react';
import { fetchDocumentText, ZONE_BY_ID } from '../utils/graphData';
import { normalizeVi, parseProvisionTree } from '../utils/textUtils';

function TreeBranch({ node, depth, onOpenSpan }) {
  const [expanded, setExpanded] = useState(depth === 0);
  const hasChildren = node.children && node.children.length > 0;

  return (
    <div className="select-none">
      <div
        className="flex items-center justify-between gap-2 rounded-lg px-2 py-1.5 text-xs hover:bg-slate-100"
        style={{ paddingLeft: `${depth * 14 + 8}px` }}
      >
        <button
          type="button"
          onClick={() => (hasChildren ? setExpanded((e) => !e) : onOpenSpan(node))}
          className="flex min-w-0 flex-1 items-center gap-1.5 text-left"
        >
          {hasChildren ? (
            expanded ? (
              <ChevronDown className="h-3.5 w-3.5 shrink-0 text-slate-400" />
            ) : (
              <ChevronRight className="h-3.5 w-3.5 shrink-0 text-slate-400" />
            )
          ) : (
            <span className="h-1.5 w-1.5 shrink-0 rounded-full bg-indigo-500" />
          )}
          <span
            className={`truncate ${
              node.kind === 'chapter' || node.kind === 'appendix'
                ? 'font-bold text-slate-900'
                : node.kind === 'article'
                  ? 'font-semibold text-slate-800'
                  : 'text-slate-600'
            }`}
          >
            {node.label}
          </span>
        </button>

        <button
          type="button"
          onClick={() => onOpenSpan(node)}
          className="shrink-0 rounded px-1.5 py-0.5 text-[11px] font-medium text-indigo-700 hover:bg-indigo-50"
          title="Mở văn bản gốc nội bộ tại vị trí này"
        >
          Xem gốc
        </button>
      </div>

      {hasChildren && (
        <div
          className={`grid transition-all duration-200 ease-out ${
            expanded ? 'grid-rows-[1fr] opacity-100' : 'grid-rows-[0fr] opacity-0'
          }`}
        >
          <div className="overflow-hidden">
            {node.children.map((child) => (
              <TreeBranch
                key={child.id}
                node={child}
                depth={depth + 1}
                onOpenSpan={onOpenSpan}
              />
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export default function DocumentTreePanel({
  open,
  snapshot,
  selectedDoc,
  onSelectDoc,
  onOpenSource,
  onClose,
}) {
  const [docQuery, setDocQuery] = useState('');
  const [docData, setDocData] = useState(null);
  const [loading, setLoading] = useState(false);

  const filteredDocs = useMemo(() => {
    const q = normalizeVi(docQuery);
    if (!q) return snapshot.documents;
    return snapshot.searchableDocs.filter(
      (d) => d._normSo.includes(q) || d._normTitle.includes(q),
    );
  }, [snapshot, docQuery]);

  useEffect(() => {
    if (!open || !selectedDoc) return;
    let cancelled = false;
    setLoading(true);
    fetchDocumentText(selectedDoc.vbpl_id)
      .then((res) => {
        if (!cancelled) {
          setDocData(res);
          setLoading(false);
        }
      })
      .catch(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [open, selectedDoc]);

  const tree = useMemo(
    () => (docData?.text ? parseProvisionTree(docData.text) : []),
    [docData],
  );

  if (!open) return null;

  return (
    <div
      className="fixed inset-0 z-40 flex bg-slate-900/45 backdrop-blur-xs"
      role="dialog"
      aria-modal="true"
      aria-label="Cây điều khoản 211 văn bản"
    >
      <div className="flex h-full w-full max-w-5xl flex-col bg-white shadow-2xl">
        <div className="flex items-center justify-between border-b border-slate-200 px-5 py-3.5">
          <div className="flex items-center gap-2.5">
            <FolderTree className="h-5 w-5 text-indigo-700" />
            <div>
              <h2 className="text-sm font-bold text-slate-900">
                Cây cấu trúc điều khoản — 211 văn bản chính thức
              </h2>
              <p className="text-[11px] text-slate-500">
                Chương → Mục → Điều → Khoản · Mở thẳng văn bản gốc nội bộ
              </p>
            </div>
          </div>
          <button
            type="button"
            onClick={onClose}
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
            aria-label="Đóng cây văn bản"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="grid min-h-0 flex-1 grid-cols-1 md:grid-cols-12">
          {/* Left: 211 docs list */}
          <div className="flex min-h-0 flex-col border-b border-slate-200 md:col-span-5 md:border-r md:border-b-0">
            <div className="border-b border-slate-100 p-3">
              <div className="relative">
                <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                <input
                  type="search"
                  value={docQuery}
                  onChange={(e) => setDocQuery(e.target.value)}
                  placeholder="Lọc trong 211 văn bản..."
                  className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pr-3 pl-8 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none"
                />
              </div>
            </div>
            <div className="flex-1 overflow-y-auto p-2">
              {filteredDocs.map((d) => {
                const active = selectedDoc?.vbpl_id === d.vbpl_id;
                const z = ZONE_BY_ID[d.domain_label];
                return (
                  <button
                    key={d.vbpl_id}
                    type="button"
                    onClick={() => onSelectDoc(d)}
                    className={`mb-1 flex w-full items-start gap-2 rounded-lg px-2.5 py-2 text-left text-xs transition ${
                      active
                        ? 'bg-indigo-50 text-indigo-950 ring-1 ring-indigo-300'
                        : 'hover:bg-slate-50'
                    }`}
                  >
                    <FileText className="mt-0.5 h-3.5 w-3.5 shrink-0 text-slate-400" />
                    <div className="min-w-0 flex-1">
                      <div className="flex items-center justify-between gap-2">
                        <span className="font-semibold text-slate-900">
                          {d.so_ky_hieu}
                        </span>
                        {z && (
                          <span
                            className={`rounded px-1.5 py-0.5 text-[10px] font-medium ${z.badgeBg}`}
                          >
                            {z.code}
                          </span>
                        )}
                      </div>
                      <p className="mt-0.5 line-clamp-2 text-[11px] text-slate-500">
                        {d.title}
                      </p>
                    </div>
                  </button>
                );
              })}
            </div>
          </div>

          {/* Right: Provision Tree */}
          <div className="flex min-h-0 flex-col md:col-span-7">
            {!selectedDoc ? (
              <div className="flex flex-1 items-center justify-center p-6 text-xs text-slate-500">
                Chọn một văn bản bên trái để xem cây Chương / Mục / Điều / Khoản.
              </div>
            ) : loading ? (
              <div className="flex flex-1 items-center justify-center gap-2 p-6 text-xs text-slate-600">
                <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
                <span>Đang dựng cây điều khoản...</span>
              </div>
            ) : (
              <div className="flex min-h-0 flex-1 flex-col">
                <div className="flex items-center justify-between gap-2 border-b border-slate-100 bg-slate-50/70 px-4 py-2.5">
                  <div className="min-w-0">
                    <p className="truncate text-xs font-bold text-slate-900">
                      {selectedDoc.so_ky_hieu}
                    </p>
                    <p className="truncate text-[11px] text-slate-500">
                      {selectedDoc.title}
                    </p>
                  </div>
                  <button
                    type="button"
                    onClick={() =>
                      onOpenSource({
                        vbpl_id: selectedDoc.vbpl_id,
                        start: 0,
                        end: 200,
                        label: selectedDoc.so_ky_hieu,
                      })
                    }
                    className="inline-flex shrink-0 items-center gap-1 rounded-lg bg-indigo-600 px-2.5 py-1.5 text-xs font-semibold text-white hover:bg-indigo-700"
                  >
                    <ExternalLink className="h-3.5 w-3.5" />
                    <span>Mở toàn văn</span>
                  </button>
                </div>
                <div className="flex-1 overflow-y-auto p-3">
                  {tree.map((node) => (
                    <TreeBranch
                      key={node.id}
                      node={node}
                      depth={0}
                      onOpenSpan={(n) =>
                        onOpenSource({
                          vbpl_id: selectedDoc.vbpl_id,
                          start: n.start,
                          end: n.end,
                          label: n.label,
                        })
                      }
                    />
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
