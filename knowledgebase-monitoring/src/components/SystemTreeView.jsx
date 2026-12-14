import { useEffect, useMemo, useState } from 'react';
import {
  ChevronDown,
  ChevronRight,
  FileText,
  FolderTree,
  Loader2,
  Menu,
  Search,
  X,
  ArrowLeft,
} from 'lucide-react';
import { fetchDocumentText, ZONE_BY_ID } from '../utils/graphData';
import { normalizeVi, parseProvisionTree } from '../utils/textUtils';
import SystemTreeCanvas from './SystemTreeCanvas';

function MiniTreeBranch({ node, depth, onOpenSpan }) {
  const [expanded, setExpanded] = useState(depth === 0);
  const hasChildren = node.children && node.children.length > 0;

  return (
    <div className="select-none">
      <div
        className="flex items-center justify-between gap-1.5 rounded-md px-1.5 py-1 text-[11px] hover:bg-slate-100"
        style={{ paddingLeft: `${depth * 11 + 6}px` }}
      >
        <button
          type="button"
          onClick={() => (hasChildren ? setExpanded((e) => !e) : onOpenSpan(node))}
          className="flex min-w-0 flex-1 items-center gap-1 text-left"
        >
          {hasChildren ? (
            expanded ? (
              <ChevronDown className="h-3 w-3 shrink-0 text-slate-400" />
            ) : (
              <ChevronRight className="h-3 w-3 shrink-0 text-slate-400" />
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
          className="shrink-0 rounded px-1 py-0.5 text-[10px] font-semibold text-indigo-700 hover:bg-indigo-50"
        >
          Gốc
        </button>
      </div>
      {hasChildren && expanded && (
        <div>
          {node.children.map((child) => (
            <MiniTreeBranch
              key={child.id}
              node={child}
              depth={depth + 1}
              onOpenSpan={onOpenSpan}
            />
          ))}
        </div>
      )}
    </div>
  );
}

export default function SystemTreeView({
  snapshot,
  selectedDoc,
  onSelectDoc,
  onOpenSource,
  onBackToGraph,
}) {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [docQuery, setDocQuery] = useState('');
  const [docData, setDocData] = useState(null);
  const [loadingDoc, setLoadingDoc] = useState(false);

  const filteredDocs = useMemo(() => {
    const q = normalizeVi(docQuery);
    if (!q) return snapshot.documents;
    return snapshot.searchableDocs.filter(
      (d) => d._normSo.includes(q) || d._normTitle.includes(q),
    );
  }, [snapshot, docQuery]);

  useEffect(() => {
    if (!selectedDoc) return;
    let cancelled = false;
    setLoadingDoc(true);
    fetchDocumentText(selectedDoc.vbpl_id)
      .then((res) => {
        if (!cancelled) {
          setDocData(res);
          setLoadingDoc(false);
        }
      })
      .catch(() => {
        if (!cancelled) setLoadingDoc(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedDoc]);

  const docTree = useMemo(
    () => (docData?.text ? parseProvisionTree(docData.text) : []),
    [docData],
  );

  const { counts } = snapshot;

  const sidebarContent = (
    <div className="flex h-full flex-col bg-white">
      <div className="flex items-center justify-between border-b border-slate-200 px-3 py-2.5">
        <div className="flex items-center gap-1.5 text-xs font-bold text-slate-900">
          <FolderTree className="h-4 w-4 text-indigo-700" />
          <span>211 văn bản chính thức</span>
        </div>
        <button
          type="button"
          onClick={() => setMobileMenuOpen(false)}
          className="rounded p-1 text-slate-400 hover:bg-slate-100 lg:hidden"
          aria-label="Đóng danh sách văn bản"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="border-b border-slate-100 p-2.5">
        <div className="relative">
          <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
          <input
            type="search"
            value={docQuery}
            onChange={(e) => setDocQuery(e.target.value)}
            placeholder="Lọc trong 211 văn bản..."
            className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pr-2.5 pl-8 text-xs focus:border-indigo-500 focus:bg-white focus:outline-none"
          />
        </div>
      </div>

      {/* 211 docs list */}
      <div className="h-48 shrink-0 overflow-y-auto border-b border-slate-200 p-2">
        {filteredDocs.map((d) => {
          const active = selectedDoc?.vbpl_id === d.vbpl_id;
          const z = ZONE_BY_ID[d.domain_label];
          return (
            <button
              key={d.vbpl_id}
              type="button"
              onClick={() => onSelectDoc(d)}
              className={`mb-1 flex w-full items-start gap-1.5 rounded-lg px-2 py-1.5 text-left text-[11px] transition ${
                active
                  ? 'bg-indigo-50 text-indigo-950 ring-1 ring-indigo-300'
                  : 'hover:bg-slate-50'
              }`}
            >
              <FileText className="mt-0.5 h-3 w-3 shrink-0 text-slate-400" />
              <div className="min-w-0 flex-1">
                <div className="flex items-center justify-between gap-1">
                  <span className="truncate font-semibold text-slate-900">
                    {d.so_ky_hieu}
                  </span>
                  {z && (
                    <span className={`shrink-0 rounded px-1 py-0.5 text-[9px] font-semibold ${z.badgeBg}`}>
                      {z.code}
                    </span>
                  )}
                </div>
                <p className="line-clamp-1 text-[10px] text-slate-500">{d.title}</p>
              </div>
            </button>
          );
        })}
      </div>

      {/* Selected document Chương / Mục / Điều / Khoản tree */}
      <div className="flex min-h-0 flex-1 flex-col">
        <div className="border-b border-slate-100 bg-slate-50/70 px-3 py-2 text-[11px] font-semibold text-slate-700">
          {selectedDoc ? `Cây điều khoản: ${selectedDoc.so_ky_hieu}` : 'Chọn văn bản'}
        </div>
        <div className="flex-1 overflow-y-auto p-2">
          {loadingDoc ? (
            <div className="flex items-center gap-2 p-3 text-xs text-slate-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin text-indigo-600" />
              <span>Đang nạp cây điều khoản...</span>
            </div>
          ) : (
            docTree.map((node) => (
              <MiniTreeBranch
                key={node.id}
                node={node}
                depth={0}
                onOpenSpan={(n) =>
                  onOpenSource({
                    vbpl_id: selectedDoc.vbpl_id,
                    so_ky_hieu: selectedDoc.so_ky_hieu,
                    start: n.start,
                    end: n.end,
                    label: n.label,
                  })
                }
              />
            ))
          )}
        </div>
      </div>
    </div>
  );

  return (
    <div id="system-tree-view" className="relative flex h-full w-full overflow-hidden bg-slate-50">
      {/* Desktop left sidebar */}
      <aside className="hidden w-80 shrink-0 border-r border-slate-200 lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile slide-over sidebar */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div className="w-80 max-w-[85vw] shadow-2xl">{sidebarContent}</div>
          <div
            className="flex-1 bg-slate-900/40 backdrop-blur-xs"
            onClick={() => setMobileMenuOpen(false)}
          />
        </div>
      )}

      {/* Right main System Tree */}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-200 bg-white px-4 py-2 text-xs">
          <div className="flex items-center gap-2">
            <button
              id="mobile-tree-menu-btn"
              type="button"
              onClick={() => setMobileMenuOpen(true)}
              className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-slate-50 px-2.5 py-1 font-semibold text-slate-700 lg:hidden"
            >
              <Menu className="h-3.5 w-3.5" />
              <span>211 văn bản</span>
            </button>
            <span className="font-bold text-slate-900">
              Cây toàn hệ thống: {counts.totalDocs} văn bản ({counts.zone1Docs}/
              {counts.zone2Docs}/{counts.zone3Docs})
            </span>
            <span className="hidden text-slate-500 sm:inline">
              · {counts.shelfCount} kệ thường · {counts.compartmentCount} ngăn con ·{' '}
              {counts.parentCount} kệ cha
            </span>
          </div>

          <button
            type="button"
            onClick={onBackToGraph}
            className="inline-flex items-center gap-1 rounded-lg border border-slate-200 bg-white px-2.5 py-1 font-semibold text-slate-700 hover:bg-slate-100"
          >
            <ArrowLeft className="h-3.5 w-3.5" />
            <span>Về đồ thị không gian</span>
          </button>
        </div>

        <div className="min-h-0 flex-1">
          <SystemTreeCanvas snapshot={snapshot} />
        </div>
      </div>
    </div>
  );
}
