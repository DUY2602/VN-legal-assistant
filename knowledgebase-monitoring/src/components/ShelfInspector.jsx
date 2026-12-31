import { useEffect, useState } from 'react';
import {
  X,
  Layers,
  FolderTree,
  Sparkles,
  ChevronRight,
  FileText,
  BookOpen,
  Loader2,
  GitBranch,
  AlertCircle,
} from 'lucide-react';
import { fetchClusterDetail, ZONE_BY_ID } from '../utils/graphData';

export default function ShelfInspector({
  node,
  snapshot,
  expandedParentIds,
  onToggleParentExpand,
  onOpenSource,
  onOpenDocTree,
  onClose,
}) {
  const [detail, setDetail] = useState(null);
  const [loadingDetail, setLoadingDetail] = useState(false);

  const cluster = node?.cluster;

  useEffect(() => {
    if (!cluster?.cluster_id) {
      setDetail(null);
      return;
    }
    let cancelled = false;
    setLoadingDetail(true);
    fetchClusterDetail(cluster.cluster_id)
      .then((data) => {
        if (!cancelled) {
          setDetail(data);
          setLoadingDetail(false);
        }
      })
      .catch(() => {
        if (!cancelled) setLoadingDetail(false);
      });
    return () => {
      cancelled = true;
    };
  }, [cluster?.cluster_id]);

  if (!node || !cluster) return null;

  const zone = ZONE_BY_ID[cluster.primary_zone];
  const isParent = cluster.level === 'overflow_parent';
  const isTop12 = snapshot.top12ShelfIds?.has(cluster.cluster_id);
  const isExpanded = expandedParentIds.has(cluster.cluster_id);
  const childClusters = isParent
    ? (cluster.child_cluster_ids || [])
        .map((id) => snapshot.clusterById[id])
        .filter(Boolean)
    : [];

  const summaryPoints = detail?.summary_points || [];
  const memberArticles = detail?.member_articles || [];

  return (
    <aside
      id="shelf-inspector"
      className="fixed inset-x-0 bottom-0 z-30 flex max-h-[72vh] flex-col rounded-t-2xl border-t border-slate-200 bg-white shadow-2xl lg:static lg:inset-auto lg:max-h-none lg:w-[400px] lg:rounded-none lg:border-t-0 lg:border-l lg:shadow-none"
      aria-label="Chi tiết kệ tri thức"
    >
      <div className="flex items-start justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-1.5">
            <span
              className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-semibold ${
                zone?.badgeBg || 'bg-slate-100 text-slate-700 border-slate-200'
              }`}
            >
              <Layers className="h-3 w-3" />
              {zone?.shortLabel || cluster.primary_zone}
            </span>
            <span className="rounded-full bg-slate-100 px-2.5 py-0.5 text-[11px] font-semibold text-slate-700">
              {isParent
                ? 'Kệ cha'
                : cluster.level === 'compartment'
                  ? 'Ngăn con'
                  : 'Kệ thường'}
            </span>
            {isTop12 && (
              <span className="inline-flex items-center gap-1 rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800 ring-1 ring-amber-200">
                <AlertCircle className="h-3 w-3" />
                Top 12 chờ duyệt
              </span>
            )}
          </div>
          <h2 className="mt-2 text-sm font-bold leading-snug text-slate-900">
            {cluster.topic_name}
          </h2>
          <p className="mt-1 text-xs text-slate-500">
            Mã: <span className="font-mono">{cluster.cluster_id}</span> ·{' '}
            <span className="font-semibold text-slate-700">
              {cluster.member_count}
            </span>{' '}
            điều khoản thành viên
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700"
          aria-label="Đóng chi tiết kệ"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      <div className="flex-1 space-y-4 overflow-y-auto px-5 py-4">
        {isParent && (
          <div className="rounded-xl border border-indigo-200 bg-indigo-50/70 p-3.5">
            <div className="flex items-center justify-between gap-2">
              <div className="flex items-center gap-2 text-xs font-semibold text-indigo-900">
                <FolderTree className="h-4 w-4 text-indigo-600" />
                <span>{childClusters.length} ngăn con trực thuộc</span>
              </div>
              <button
                type="button"
                onClick={() => onToggleParentExpand(cluster.cluster_id)}
                className="rounded-lg bg-indigo-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-indigo-700"
              >
                {isExpanded ? 'Thu gọn' : 'Mở trên đồ thị'}
              </button>
            </div>
            <div className="mt-2.5 max-h-40 space-y-1 overflow-y-auto pr-1">
              {childClusters.slice(0, 25).map((c) => (
                <div
                  key={c.cluster_id}
                  className="flex items-center justify-between rounded-lg bg-white/90 px-2.5 py-1.5 text-xs text-slate-700"
                >
                  <span className="flex min-w-0 items-center gap-1.5 truncate">
                    <ChevronRight className="h-3.5 w-3.5 shrink-0 text-indigo-500" />
                    <span className="truncate">{c.topic_name}</span>
                  </span>
                  <span className="ml-2 shrink-0 font-semibold text-slate-500">
                    {c.member_count}
                  </span>
                </div>
              ))}
            </div>
          </div>
        )}

        {/* Quan hệ liên vùng */}
        {cluster.related_zones?.length > 0 && (
          <div>
            <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">
              <GitBranch className="h-3.5 w-3.5 text-indigo-500" />
              Quan hệ liên vùng
            </h3>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {cluster.related_zones.map((rz) => {
                const zDef = ZONE_BY_ID[rz];
                return (
                  <span
                    key={rz}
                    className={`rounded-md border px-2 py-0.5 text-[11px] font-medium ${
                      zDef?.badgeBg || 'bg-slate-50 text-slate-700 border-slate-200'
                    }`}
                  >
                    {zDef?.shortLabel || rz}
                  </span>
                );
              })}
            </div>
          </div>
        )}

        {cluster.key_entities?.length > 0 && (
          <div>
            <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">
              <Sparkles className="h-3.5 w-3.5 text-amber-500" />
              Thực thể trọng tâm
            </h3>
            <div className="mt-1.5 flex flex-wrap gap-1.5">
              {cluster.key_entities.slice(0, 8).map((ent, idx) => (
                <span
                  key={`${ent.entity_id || ent.canonical_name}-${idx}`}
                  className="rounded-lg border border-slate-200 bg-slate-50 px-2 py-1 text-xs font-medium text-slate-700"
                >
                  {ent.canonical_name}
                </span>
              ))}
            </div>
          </div>
        )}

        {/* Trích dẫn nguyên văn & mở văn bản gốc nội bộ */}
        <div>
          <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">
            <BookOpen className="h-3.5 w-3.5 text-emerald-600" />
            Trích dẫn & chứng cứ nguyên văn
          </h3>
          {loadingDetail ? (
            <div className="mt-2 flex items-center gap-2 text-xs text-slate-500">
              <Loader2 className="h-3.5 w-3.5 animate-spin" />
              <span>Đang tải chứng cứ từ bản chụp...</span>
            </div>
          ) : summaryPoints.length > 0 ? (
            <div className="mt-2 space-y-2">
              {summaryPoints.slice(0, 6).map((sp, idx) => (
                <div
                  key={`${sp.chunk_id || sp.node_id}-${idx}`}
                  className="rounded-xl border border-slate-200 bg-slate-50/80 p-3 text-xs"
                >
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-semibold text-slate-900">
                      {sp.so_ky_hieu} · {sp.node_label}
                    </span>
                    <button
                      type="button"
                      onClick={() =>
                        onOpenSource({
                          vbpl_id: sp.vbpl_id,
                          so_ky_hieu: sp.so_ky_hieu,
                          start: sp.evidence_start,
                          end: sp.evidence_end,
                          label: sp.node_label,
                        })
                      }
                      className="shrink-0 rounded-md bg-indigo-600 px-2 py-1 text-[11px] font-semibold text-white hover:bg-indigo-700"
                    >
                      Mở văn bản gốc nội bộ
                    </button>
                  </div>
                  {sp.evidence_text && (
                    <p className="mt-1.5 rounded bg-amber-100/70 px-2 py-1 text-[11px] italic text-slate-800">
                      “{sp.evidence_text}”
                    </p>
                  )}
                </div>
              ))}
            </div>
          ) : (
            <p className="mt-1.5 text-xs text-slate-500">
              {cluster.summary_preview || 'Chưa có điểm trích dẫn chi tiết.'}
            </p>
          )}
        </div>

        {/* Điều khoản thành viên */}
        {memberArticles.length > 0 && (
          <div>
            <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">
              <FileText className="h-3.5 w-3.5 text-slate-500" />
              Điều khoản thành viên ({memberArticles.length})
            </h3>
            <div className="mt-2 max-h-56 space-y-1.5 overflow-y-auto pr-1">
              {memberArticles.slice(0, 20).map((art, idx) => (
                <div
                  key={`${art.node_id}-${idx}`}
                  className="flex items-center justify-between gap-2 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs"
                >
                  <button
                    type="button"
                    onClick={() => onOpenDocTree(art.vbpl_id)}
                    className="min-w-0 flex-1 truncate text-left font-medium text-slate-800 hover:text-indigo-700"
                    title="Mở cây điều khoản văn bản này"
                  >
                    {art.so_ky_hieu} — {art.label}
                  </button>
                  <button
                    type="button"
                    onClick={() =>
                      onOpenSource({
                        vbpl_id: art.vbpl_id,
                        so_ky_hieu: art.so_ky_hieu,
                        start: art.span_start_char,
                        end: art.span_end_char,
                        label: art.label,
                      })
                    }
                    className="shrink-0 rounded px-2 py-0.5 text-[11px] font-semibold text-indigo-700 hover:bg-indigo-50"
                  >
                    Xem gốc
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}
      </div>
    </aside>
  );
}
