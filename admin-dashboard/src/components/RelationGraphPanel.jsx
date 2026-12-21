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
    const prev = map.get(e.target) || { target: e.target, counts: new Map(), count: 0 };
    const lbl = formatRelVi(e.type);
    prev.counts.set(lbl, (prev.counts.get(lbl) || 0) + 1);
    prev.count += 1;
    map.set(e.target, prev);
  }
  return Array.from(map.values()).map((g) => {
    const entries = Array.from(g.counts.entries());
    const label =
      entries.length === 1
        ? g.count > 1
          ? `${entries[0][0]}: ${g.count} chi tiết`
          : entries[0][0]
        : entries.map(([k, v]) => `${k}: ${v}`).join(' · ');
    return { target: g.target, label, count: g.count };
  });
}

export default function RelationGraphPanel({ selectedDoc, hoveredId, onSelectDoc }) {
  const [graph, setGraph] = useState(null);
  const [loading, setLoading] = useState(false);
  const [relQuery, setRelQuery] = useState('');
  const [expandedGroups, setExpandedGroups] = useState({});
  const [relPage, setRelPage] = useState(1);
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
            const grouped = groupEdgesByTarget(graph.edges);
            return (
            <div className="space-y-3">
              <svg viewBox="0 0 420 260" className="w-full rounded-lg border border-slate-100 bg-slate-50" aria-label="Sơ đồ nhánh quan hệ 1 bước">
                {grouped.slice(0, 8).map((edge, idx, arr) => {
                  const angle = (2 * Math.PI * idx) / arr.length - Math.PI / 2;
                  const rx = 210 + Math.cos(angle) * 140;
                  const ry = 124 + Math.sin(angle) * 86;
                  const cx = (210 + rx) / 2 - Math.sin(angle) * 20;
                  const cy = (124 + ry) / 2 + Math.cos(angle) * 20;
                  const lx = (210 + 2 * cx + rx) / 4;
                  const ly = (124 + 2 * cy + ry) / 4;
                  const target = (graph.nodes || []).find((n) => n.id === edge.target) || {};
                  const isHl = hoveredId && hoveredId === edge.target;
                  const label = edge.label;
                  return (
                    <g key={`svg-${edge.target}-${idx}`}>
                      <path
                        d={`M 210 124 Q ${cx} ${cy} ${rx} ${ry}`}
                        fill="none"
                        stroke={isHl ? '#4338ca' : '#94a3b8'}
                        strokeWidth={isHl ? 2.5 : 1.5}
                      />
                      <text
                        x={lx}
                        y={ly}
                        textAnchor="middle"
                        fill="#334155"
                        fontSize="7.5"
                        fontWeight="600"
                        paintOrder="stroke"
                        stroke="#f8fafc"
                        strokeWidth="4"
                        strokeLinejoin="round"
                      >
                        {label}
                      </text>
                      <g
                        className="cursor-pointer"
                        onClick={() => {
                          if ((graph.edges || []).length > 8) {
                            setExpandedGroups((prev) => ({ ...prev, [edge.target]: true }));
                          } else {
                            onSelectDoc?.({ id: edge.target, docNo: target.docNo || edge.target, title: target.title || '', type: target.type || '' });
                          }
                        }}
                      >
                        <title>{target.docNo || edge.target}{target.title ? ` — ${target.title}` : ''} ({label})</title>
                        <circle cx={rx} cy={ry} r="10" fill={isHl ? '#4f46e5' : '#ffffff'} stroke="#6366f1" strokeWidth="2" />
                        <text
                          x={rx}
                          y={ry + 22}
                          textAnchor="middle"
                          fill="#1e1b4b"
                          fontSize="8"
                          fontWeight="600"
                          paintOrder="stroke"
                          stroke="#f8fafc"
                          strokeWidth="3"
                        >
                          {target.docNo || edge.target}
                        </text>
                      </g>
                    </g>
                  );
                })}
                <circle cx="210" cy="124" r="14" fill="#312e81">
                  <title>{selectedDoc.docNo}{selectedDoc.title ? ` — ${selectedDoc.title}` : ''}</title>
                </circle>
                <text
                  x="210"
                  y="150"
                  textAnchor="middle"
                  fill="#1e1b4b"
                  fontSize="8.5"
                  fontWeight="700"
                  paintOrder="stroke"
                  stroke="#f8fafc"
                  strokeWidth="3"
                >
                  {selectedDoc.docNo || ''}
                </text>
              </svg>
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
