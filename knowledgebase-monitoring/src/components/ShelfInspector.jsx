import { X, Layers, FolderTree, Sparkles, ChevronRight } from 'lucide-react';
import { ZONE_BY_ID } from '../utils/graphData';

export default function ShelfInspector({
  node,
  snapshot,
  expandedParentIds,
  onToggleParentExpand,
  onClose,
}) {
  if (!node || !node.cluster) return null;

  const { cluster } = node;
  const zone = ZONE_BY_ID[cluster.primary_zone];
  const isParent = cluster.level === 'overflow_parent';
  const isExpanded = expandedParentIds.has(cluster.cluster_id);
  const childClusters = isParent
    ? (cluster.child_cluster_ids || [])
        .map((id) => snapshot.clusterById[id])
        .filter(Boolean)
    : [];

  return (
    <aside
      className="fixed inset-x-0 bottom-0 z-30 flex max-h-[68vh] flex-col rounded-t-2xl border-t border-slate-200 bg-white shadow-2xl lg:static lg:inset-auto lg:max-h-none lg:w-96 lg:rounded-none lg:border-t-0 lg:border-l lg:shadow-none"
      aria-label="Chi tiết kệ tri thức"
    >
      <div className="flex items-start justify-between gap-3 border-b border-slate-200 px-5 py-4">
        <div className="min-w-0">
          <div className="flex flex-wrap items-center gap-2">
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
                {isExpanded ? 'Thu gọn trên đồ thị' : 'Mở ngăn con trên đồ thị'}
              </button>
            </div>
            <div className="mt-2.5 max-h-48 space-y-1 overflow-y-auto pr-1">
              {childClusters.slice(0, 30).map((c) => (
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
              {childClusters.length > 30 && (
                <p className="pt-1 text-center text-[11px] text-indigo-700">
                  + {childClusters.length - 30} ngăn con khác trong bản chụp
                </p>
              )}
            </div>
          </div>
        )}

        {cluster.key_entities?.length > 0 && (
          <div>
            <h3 className="flex items-center gap-1.5 text-xs font-semibold tracking-wide text-slate-500 uppercase">
              <Sparkles className="h-3.5 w-3.5 text-amber-500" />
              Thực thể trọng tâm
            </h3>
            <div className="mt-2 flex flex-wrap gap-1.5">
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

        {cluster.summary_preview && (
          <div>
            <h3 className="text-xs font-semibold tracking-wide text-slate-500 uppercase">
              Tóm tắt nội dung kệ
            </h3>
            <p className="mt-1.5 text-xs leading-relaxed text-slate-700">
              {cluster.summary_preview}
            </p>
          </div>
        )}
      </div>
    </aside>
  );
}
