import { useEffect, useMemo, useState } from 'react';
import { GitFork, AlertCircle, Loader2, ChevronDown, ChevronRight, Search } from 'lucide-react';
import { fetchDocumentGraph } from '../services/adminApi';

const REL_LABEL_VI = {
  guides: 'Hướng dẫn',
  huong_dan: 'Hướng dẫn',
  amends: 'Sửa đổi',
  sua_doi: 'Sửa đổi',
  modifies: 'Sửa đổi',
  supersedes: 'Thay thế',
  thay_the: 'Thay thế',
  replaces: 'Thay thế',
  references: 'Tham chiếu',
  refers_to: 'Tham chiếu',
  'refers to': 'Tham chiếu',
  'refer to': 'Tham chiếu',
  tham_chieu: 'Tham chiếu',
  dan_chieu: 'Dẫn chiếu',
  cites: 'Tham chiếu',
  implements: 'Triển khai',
  repeals: 'Bãi bỏ',
  abolishes: 'Bãi bỏ',
  bai_bo: 'Bãi bỏ',
  relates_to: 'Liên quan',
  lien_quan: 'Liên quan',
};

function formatRelVi(raw) {
  const key = String(raw || '').trim().toLowerCase();
  return REL_LABEL_VI[key] || String(raw || 'Liên quan').replace(/_/g, ' ');
}

function groupEdgesByTarget(edges = []) {
  const map = new Map();
  for (const e of edges) {
    if (!e?.target) continue;
    const lbl = formatRelVi(e.type);
    const key = `${e.target}::${lbl}`;
    const prev = map.get(key) || { key, target: e.target, label: lbl, count: 0 };
    prev.count += 1;
    map.set(key, prev);
  }
  return Array.from(map.values());
}

export default function RelationGraphPanel({ selectedDoc, hoveredId, onSelectDoc }) {
  const [graph, setGraph] = useState(null);
  const [loading, setLoading] = useState(false);
  const [relQuery, setRelQuery] = useState('');
  const [expandedGroups, setExpandedGroups] = useState({});
  const [relPage, setRelPage] = useState(1);
  const [activeTreeNode, setActiveTreeNode] = useState(null);
  const REL_PAGE_SIZE = 10;

  useEffect(() => {
    setRelQuery('');
    setExpandedGroups({});
    setRelPage(1);
  }, [selectedDoc?.id]);

  const filteredEdges = useMemo(() => {
    const edges = graph?.edges || [];
    const q = relQuery.trim().toLowerCase();
    if (!q) return edges;
    return edges.filter((edge) => {
      const target = (graph?.nodes || []).find((n) => n.id === edge.target) || {};
      const hay = `${target.docNo || edge.target} ${target.title || ''} ${formatRelVi(edge.type)}`.toLowerCase();
      return hay.includes(q);
    });
  }, [graph, relQuery]);

  useEffect(() => {
    if (!selectedDoc?.id) {
      setGraph(null);
      return;
    }
    let cancelled = false;
    setLoading(true);
    fetchDocumentGraph(selectedDoc.id)
      .then((res) => {
        if (!cancelled) setGraph(res);
      })
      .catch((err) => {
        if (!cancelled) setGraph({ available: false, nodes: [], edges: [], reason: err.message });
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [selectedDoc?.id]);

  if (!selectedDoc) {
    return (
      <div className="flex flex-col items-center justify-center rounded-xl border border-dashed border-slate-300 bg-white px-6 py-12 text-center">
        <GitFork className="h-8 w-8 text-slate-300" />
        <p className="mt-2 text-sm font-medium text-slate-700">Chọn một văn bản để xem quan hệ 1 bước</p>
        <p className="mt-1 text-xs text-slate-500">Bấm &quot;Xem quan hệ&quot; trên bất kỳ thẻ văn bản nào.</p>
      </div>
    );
  }

  return (
    <div className="rounded-xl border border-slate-200 bg-white p-5 shadow-xs">
      <div className="flex items-center justify-between border-b border-slate-100 pb-3">
        <div>
          <p className="text-xs font-medium text-slate-500">Đồ thị quan hệ 1 bước (Neo4j)</p>
          <h3 className="text-sm font-bold text-indigo-900">{selectedDoc.docNo}</h3>
        </div>
        <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-medium text-slate-600">
          {selectedDoc.type}
        </span>
      </div>

      {loading && (
        <div className="flex items-center gap-2 py-8 text-xs text-slate-500">
          <Loader2 className="h-4 w-4 animate-spin text-indigo-600" />
          Đang tải quan hệ từ Neo4j...
        </div>
      )}

      {!loading && graph && !graph.available && (
        <div className="mt-4 flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-xs text-amber-800">
          <AlertCircle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <span>Không kết nối được đồ thị Neo4j ({graph.reason || 'offline'}). Trang danh sách vẫn hoạt động bình thường.</span>
        </div>
      )}

      {!loading && graph?.available && (
        <div className="mt-4 space-y-2">
          {graph.fallback && (
            <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2 text-[11px] text-amber-800">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
              <span>Đang dùng dữ liệu quan hệ dự phòng từ Supabase (Neo4j tạm lỗi: {graph.reason || 'offline'}).</span>
            </div>
          )}
          {(graph.edges || []).length === 0 ? (
            <div className="flex flex-col items-center py-6">
              <svg viewBox="0 0 260 120" className="h-28 w-full max-w-xs" aria-label="Đồ thị chỉ có một văn bản">
                <circle cx="130" cy="50" r="14" fill="#312e81">
                  <title>{selectedDoc.docNo}{selectedDoc.title ? ` — ${selectedDoc.title}` : ''}</title>
                </circle>
                <text x="130" y="80" textAnchor="middle" fill="#1e1b4b" fontSize="9.5" fontWeight="700">
                  {selectedDoc.docNo || ''}
                </text>
              </svg>
              <p className="text-center text-xs text-slate-500">Chưa có quan hệ 1 bước nào cho văn bản này.</p>
            </div>
          ) : (() => {
            const relTreeMap = new Map();
            for (const e of graph.edges || []) {
              if (!e?.target) continue;
              const lbl = formatRelVi(e.type);
              if (!relTreeMap.has(lbl)) relTreeMap.set(lbl, new Map());
              const docMap = relTreeMap.get(lbl);
              docMap.set(e.target, (docMap.get(e.target) || 0) + 1);
            }
            const relBranches = Array.from(relTreeMap.entries()).map(([label, docMap]) => ({
              label,
              docs: Array.from(docMap.entries()).map(([target, count]) => ({ target, count })),
            }));
            const totalLeaves = relBranches.reduce((s, b) => s + Math.max(1, b.docs.length), 0);
            const svgH = Math.max(200, totalLeaves * 38 + 32);
            let leafCursor = 0;
            const rootY = svgH / 2;
            const placedBranches = relBranches.map((b) => {
              const leaves = b.docs.slice(0, 12).map((d) => {
                const ly = 24 + leafCursor * 38;
                leafCursor += 1;
                return { ...d, y: ly };
              });
              const by = leaves.length
                ? (leaves[0].y + leaves[leaves.length - 1].y) / 2
                : rootY;
              return { label: b.label, y: by, leaves };
            });
            return (
            <div className="space-y-3">
              <div className="overflow-x-auto rounded-lg border border-slate-100 bg-slate-50">
                <svg viewBox={`0 0 460 ${svgH}`} className="w-full min-w-[360px]" aria-label="Cây quan hệ 3 tầng theo loại quan hệ">
                  {placedBranches.map((br) => {
                    const hasActive = Boolean(activeTreeNode);
                    const brActive = activeTreeNode && activeTreeNode.label === br.label;
                    const brDim = hasActive && !brActive;
                    return (
                    <g
                      key={`br-${br.label}`}
                      className="transition-opacity duration-200 motion-reduce:transition-none"
                      style={{ opacity: brDim ? 0.25 : 1 }}
                    >
                      <path
                        d={`M 92 ${rootY} C 145 ${rootY}, 145 ${br.y}, 196 ${br.y}`}
                        fill="none"
                        stroke={brActive ? '#312e81' : '#6366f1'}
                        strokeWidth={brActive ? 2.6 : 1.6}
                        className="transition-all duration-200 motion-reduce:transition-none"
                      />
                      {br.leaves.map((lf) => {
                        const target = (graph.nodes || []).find((n) => n.id === lf.target) || {};
                        const lfActive =
                          (hoveredId && hoveredId === lf.target) ||
                          (activeTreeNode?.kind === 'branch' && activeTreeNode.label === br.label) ||
                          (activeTreeNode?.kind === 'leaf' && activeTreeNode.label === br.label && activeTreeNode.target === lf.target);
                        const lfDim = hasActive && !lfActive;
                        return (
                          <g
                            key={`lf-${br.label}-${lf.target}`}
                            className="transition-opacity duration-200 motion-reduce:transition-none"
                            style={{ opacity: lfDim ? 0.25 : 1 }}
                          >
                            <path
                              d={`M 268 ${br.y} C 304 ${br.y}, 304 ${lf.y}, 334 ${lf.y}`}
                              fill="none"
                              stroke={lfActive ? '#312e81' : '#94a3b8'}
                              strokeWidth={lfActive ? 2.4 : 1.3}
                              className="transition-all duration-200 motion-reduce:transition-none"
                            />
                            <g
                              role="button"
                              tabIndex={0}
                              className="cursor-pointer outline-none"
                              onMouseEnter={() => setActiveTreeNode({ kind: 'leaf', label: br.label, target: lf.target })}
                              onMouseLeave={() => setActiveTreeNode(null)}
                              onFocus={() => setActiveTreeNode({ kind: 'leaf', label: br.label, target: lf.target })}
                              onBlur={() => setActiveTreeNode(null)}
                              onKeyDown={(e) => {
                                if (e.key === 'Enter' || e.key === ' ') {
                                  e.preventDefault();
                                  if ((graph.edges || []).length > 8) {
                                    setExpandedGroups((prev) => ({ ...prev, [lf.target]: true }));
                                  } else {
                                    onSelectDoc?.({ id: lf.target, docNo: target.docNo || lf.target, title: target.title || '', type: target.type || '' });
                                  }
                                }
                              }}
                              onClick={() => {
                                if ((graph.edges || []).length > 8) {
                                  setExpandedGroups((prev) => ({ ...prev, [lf.target]: true }));
                                } else {
                                  onSelectDoc?.({ id: lf.target, docNo: target.docNo || lf.target, title: target.title || '', type: target.type || '' });
                                }
                              }}
                            >
                              <title>{target.docNo || lf.target}{target.title ? ` — ${target.title}` : ''} ({br.label}: {lf.count} chi tiết)</title>
                              <rect
                                x="334"
                                y={lf.y - 11}
                                width="118"
                                height="22"
                                rx="11"
                                fill={lfActive ? '#4f46e5' : '#ffffff'}
                                stroke={lfActive ? '#312e81' : '#6366f1'}
                                strokeWidth={lfActive ? 1.8 : 1.2}
                              />
                              <text
                                x="393"
                                y={lf.y + 3.5}
                                textAnchor="middle"
                                fill={lfActive ? '#ffffff' : '#1e1b4b'}
                                fontSize="8"
                                fontWeight="600"
                              >
                                {(target.docNo || lf.target).slice(0, 18)}
                              </text>
                            </g>
                          </g>
                        );
                      })}
                      <g
                        tabIndex={0}
                        className="cursor-pointer outline-none"
                        onMouseEnter={() => setActiveTreeNode({ kind: 'branch', label: br.label })}
                        onMouseLeave={() => setActiveTreeNode(null)}
                        onFocus={() => setActiveTreeNode({ kind: 'branch', label: br.label })}
                        onBlur={() => setActiveTreeNode(null)}
                      >
                        <rect
                          x="196"
                          y={br.y - 11}
                          width="72"
                          height="22"
                          rx="11"
                          fill={brActive ? '#4f46e5' : '#eef2ff'}
                          stroke={brActive ? '#312e81' : '#6366f1'}
                          strokeWidth={brActive ? 1.8 : 1.2}
                        />
                        <text x="232" y={br.y + 3.5} textAnchor="middle" fill={brActive ? '#ffffff' : '#312e81'} fontSize="8" fontWeight="700">
                          {br.label}
                        </text>
                      </g>
                    </g>
                    );
                  })}
                  <rect x="8" y={rootY - 14} width="84" height="28" rx="14" fill="#312e81">
                    <title>{selectedDoc.docNo}{selectedDoc.title ? ` — ${selectedDoc.title}` : ''}</title>
                  </rect>
                  <text x="50" y={rootY + 3.5} textAnchor="middle" fill="#ffffff" fontSize="8" fontWeight="700">
                    {(selectedDoc.docNo || '').slice(0, 14)}
                  </text>
                </svg>
              </div>
              {(graph.edges || []).length > 8 ? (() => {
                const groupsMap = new Map();
                for (const edge of filteredEdges) {
                  if (!groupsMap.has(edge.target)) {
                    groupsMap.set(edge.target, []);
                  }
                  groupsMap.get(edge.target).push(edge);
                }
                const allGroups = Array.from(groupsMap.entries());
                const totalPages = Math.max(1, Math.ceil(allGroups.length / REL_PAGE_SIZE));
                const safePage = Math.min(relPage, totalPages);
                const pageGroups = allGroups.slice((safePage - 1) * REL_PAGE_SIZE, safePage * REL_PAGE_SIZE);
                return (
                  <div className="space-y-2">
                    <div className="relative">
                      <Search className="pointer-events-none absolute top-1/2 left-2.5 h-3.5 w-3.5 -translate-y-1/2 text-slate-400" />
                      <input
                        type="text"
                        value={relQuery}
                        onChange={(e) => {
                          setRelQuery(e.target.value);
                          setRelPage(1);
                        }}
                        placeholder="Tìm trong danh sách quan hệ..."
                        className="w-full rounded-lg border border-slate-200 bg-white py-1.5 pr-3 pl-8 text-xs text-slate-800 placeholder:text-slate-400 focus:border-indigo-400 focus:outline-none"
                      />
                    </div>
                    <p className="text-[11px] text-slate-500">
                      {filteredEdges.length} chi tiết quan hệ · {allGroups.length} văn bản liên quan (bấm nhóm để mở rộng)
                    </p>
                    {pageGroups.map(([targetId, edges]) => {
                      const target = (graph.nodes || []).find((n) => n.id === targetId) || {};
                      const isOpen = Boolean(expandedGroups[targetId]);
                      const isHighlighted = hoveredId && hoveredId === targetId;
                      return (
                        <div
                          key={targetId}
                          className={`overflow-hidden rounded-lg border text-xs ${
                            isHighlighted ? 'border-indigo-400 ring-1 ring-indigo-300' : 'border-slate-200'
                          }`}
                        >
                          <button
                            type="button"
                            onClick={() => setExpandedGroups((prev) => ({ ...prev, [targetId]: !prev[targetId] }))}
                            className="flex w-full items-center justify-between gap-2 bg-slate-50 px-3 py-2 text-left hover:bg-indigo-50/60"
                          >
                            <div className="flex min-w-0 items-center gap-1.5">
                              {isOpen ? (
                                <ChevronDown className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                              ) : (
                                <ChevronRight className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                              )}
                              <div className="min-w-0">
                                <p className="font-semibold text-indigo-900">{target.docNo || targetId}</p>
                                <p className="truncate text-[11px] text-slate-500">{target.title || ''}</p>
                              </div>
                            </div>
                            <span className="shrink-0 rounded-full bg-indigo-100 px-2 py-0.5 text-[10px] font-semibold text-indigo-800">
                              {edges.length} chi tiết
                            </span>
                          </button>
                          {isOpen && (
                            <div className="divide-y divide-slate-100 bg-white">
                              {edges.map((edge, idx) => (
                                <button
                                  key={`${targetId}-${edge.type}-${idx}`}
                                  type="button"
                                  onClick={() => onSelectDoc?.({ id: targetId, docNo: target.docNo || targetId, title: target.title || '', type: target.type || '' })}
                                  className="flex w-full items-center justify-between gap-2 px-4 py-1.5 text-left text-[11px] hover:bg-indigo-50"
                                >
                                  <div className="min-w-0">
                                    <span className="font-medium text-indigo-800">{formatRelVi(edge.type)}</span>
                                    <p className="mt-0.5 line-clamp-2 text-[10px] text-slate-500">
                                      {edge.evidence || 'Chưa xác định điều khoản'}
                                    </p>
                                  </div>
                                  <span className="shrink-0 font-medium text-indigo-700">Mở văn bản →</span>
                                </button>
                              ))}
                            </div>
                          )}
                        </div>
                      );
                    })}
                    {totalPages > 1 && (
                      <div className="flex items-center justify-between pt-1 text-[11px] text-slate-500">
                        <span>Trang {safePage} / {totalPages}</span>
                        <div className="flex gap-1.5">
                          <button
                            type="button"
                            disabled={safePage <= 1}
                            onClick={() => setRelPage((p) => Math.max(1, p - 1))}
                            className="rounded border border-slate-200 px-2 py-0.5 disabled:opacity-40"
                          >
                            Trước
                          </button>
                          <button
                            type="button"
                            disabled={safePage >= totalPages}
                            onClick={() => setRelPage((p) => Math.min(totalPages, p + 1))}
                            className="rounded border border-slate-200 px-2 py-0.5 disabled:opacity-40"
                          >
                            Sau
                          </button>
                        </div>
                      </div>
                    )}
                  </div>
                );
              })() : (
              <div className="space-y-2">
                {graph.edges.map((edge, idx) => {
                  const target = (graph.nodes || []).find((n) => n.id === edge.target) || {};
                  const isHighlighted = hoveredId && hoveredId === edge.target;
                  const label = formatRelVi(edge.type);
                  return (
                    <button
                      type="button"
                      key={`${edge.target}-${edge.type}-${idx}`}
                      onClick={() => onSelectDoc?.({ id: edge.target, docNo: target.docNo || edge.target, title: target.title || '', type: target.type || '' })}
                      className={`flex w-full items-center justify-between gap-3 rounded-lg border px-3 py-2 text-left text-xs transition-colors hover:border-indigo-300 hover:bg-indigo-50/60 ${
                        isHighlighted
                          ? 'border-indigo-400 bg-indigo-50 ring-1 ring-indigo-300'
                          : 'border-slate-100 bg-slate-50'
                      }`}
                    >
                      <div className="min-w-0">
                        <p className="font-semibold text-indigo-900">{target.docNo || edge.target}</p>
                        <p className="line-clamp-2 text-slate-500">
                          {edge.evidence || target.title || 'Chưa xác định điều khoản'}
                        </p>
                      </div>
                      <span className="shrink-0 rounded bg-white px-2 py-0.5 text-[10px] font-semibold text-indigo-700">
                        {label}
                      </span>
                    </button>
                  );
                })}
              </div>
              )}
            </div>
            );
          })()}
        </div>
      )}
    </div>
  );
}
