import { useCallback, useEffect, useMemo, useState } from 'react';
import {
  ShieldCheck,
  Pause,
  Play,
  Clock,
  Layers,
  Loader2,
  AlertCircle,
  FolderTree,
  RefreshCw,
} from 'lucide-react';
import {
  ZONE_DEFINITIONS,
  loadKnowledgeSnapshot,
  buildGraphModel,
} from './utils/graphData';
import KnowledgeGraphCanvas from './components/KnowledgeGraphCanvas';
import ShelfInspector from './components/ShelfInspector';
import BacklogDrawer from './components/BacklogDrawer';
import SearchAutocomplete from './components/SearchAutocomplete';
import SystemTreeView from './components/SystemTreeView';
import InternalSourceModal from './components/InternalSourceModal';

export default function App() {
  const [snapshot, setSnapshot] = useState(null);
  const [reloading, setReloading] = useState(false);
  const [error, setError] = useState('');
  const [viewMode, setViewMode] = useState('overview'); // 'overview' | 'all'
  const [activeZone, setActiveZone] = useState('all');
  const [searchQuery, setSearchQuery] = useState('');
  const [isMotionPaused, setIsMotionPaused] = useState(() =>
    typeof window !== 'undefined' &&
    window.matchMedia?.('(prefers-reduced-motion: reduce)').matches,
  );
  const [expandedParentIds, setExpandedParentIds] = useState(() => new Set());
  const [selectedNode, setSelectedNode] = useState(null);
  const [focusTarget, setFocusTarget] = useState(null);
  const [backlogOpen, setBacklogOpen] = useState(false);
  const [activeView, setActiveView] = useState('graph'); // 'graph' | 'tree'
  const [selectedDoc, setSelectedDoc] = useState(null);
  const [sourceCitation, setSourceCitation] = useState(null);

  const fetchSnapshot = useCallback((bustCache = false) => {
    if (bustCache) setReloading(true);
    return loadKnowledgeSnapshot({ bustCache })
      .then((data) => {
        setSnapshot(data);
        setSelectedDoc((prev) => prev || data.documents?.[0] || null);
        setReloading(false);
      })
      .catch((err) => {
        setError(err.message || 'Không thể tải dữ liệu kho tri thức');
        setReloading(false);
      });
  }, []);

  useEffect(() => {
    fetchSnapshot(false);
  }, [fetchSnapshot]);

  const graph = useMemo(() => {
    if (!snapshot) return null;
    return buildGraphModel(snapshot, {
      mode: viewMode,
      activeZone,
      expandedParentIds,
    });
  }, [snapshot, viewMode, activeZone, expandedParentIds]);

  const handleToggleParentExpand = (parentId) => {
    setExpandedParentIds((prev) => {
      const next = new Set(prev);
      if (next.has(parentId)) {
        next.delete(parentId);
      } else {
        next.add(parentId);
      }
      return next;
    });
  };

  const focusClusterOnGraph = useCallback(
    (cluster) => {
      if (!cluster || !snapshot) return;
      // Ensure the node is visible in the graph
      if (cluster.level === 'compartment' && cluster.parent_cluster_id) {
        setExpandedParentIds((prev) => {
          const next = new Set(prev);
          next.add(cluster.parent_cluster_id);
          return next;
        });
      } else if (
        cluster.level === 'shelf' &&
        !graph?.nodeById?.has(cluster.cluster_id)
      ) {
        setViewMode('all');
      }
      setActiveZone('all');
      setSelectedNode({
        id: cluster.cluster_id,
        kind: cluster.level,
        zoneId: cluster.primary_zone,
        label: cluster.topic_name,
        cluster,
      });
      setFocusTarget({ nodeId: cluster.cluster_id, ts: Date.now() });
    },
    [snapshot, graph],
  );

  const handleSelectSearchDocument = useCallback(
    (doc) => {
      setSelectedDoc(doc);
      setActiveView('tree');
      setFocusTarget({ nodeId: `zone::${doc.domain_label}`, ts: Date.now() });
    },
    [],
  );

  const handleSelectSearchProvision = useCallback(
    (prov) => {
      const cluster = snapshot?.clusterById?.[prov.cluster_id];
      if (cluster) {
        focusClusterOnGraph(cluster);
      }
      setSourceCitation({
        vbpl_id: prov.vbpl_id,
        so_ky_hieu: prov.so_ky_hieu,
        start: prov.start,
        end: prov.end,
        label: prov.label,
      });
    },
    [snapshot, focusClusterOnGraph],
  );

  const handleOpenDocTreeById = useCallback(
    (vbplId) => {
      const doc = snapshot?.docById?.[String(vbplId)];
      if (doc) {
        setSelectedDoc(doc);
        setActiveView('tree');
      }
    },
    [snapshot],
  );

  if (error) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
        <div className="max-w-md rounded-2xl border border-rose-200 bg-white p-6 text-center shadow-sm">
          <AlertCircle className="mx-auto h-8 w-8 text-rose-600" />
          <h1 className="mt-3 text-base font-bold text-slate-900">
            Lỗi tải dữ liệu kho tri thức
          </h1>
          <p className="mt-1.5 text-sm text-slate-600">{error}</p>
        </div>
      </div>
    );
  }

  if (!snapshot || !graph) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-slate-50 p-6">
        <div className="flex items-center gap-3 rounded-2xl border border-slate-200 bg-white px-5 py-4 shadow-sm">
          <Loader2 className="h-5 w-5 animate-spin text-indigo-700" />
          <span className="text-sm font-medium text-slate-700">
            Đang nạp bản chụp kho tri thức 211 văn bản...
          </span>
        </div>
      </div>
    );
  }

  const { counts } = snapshot;
  const formattedSnapshotTime = snapshot.snapshotAt
    ? new Date(snapshot.snapshotAt).toLocaleString('vi-VN')
    : 'N/A';

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-50 text-slate-900">
      <header className="z-20 border-b border-slate-200 bg-white/95 px-4 py-2.5 backdrop-blur-xs sm:px-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-lg bg-indigo-900 text-white shadow-xs">
              <ShieldCheck className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-sm font-bold tracking-tight text-slate-900 sm:text-base">
                VN Legal AI — Kho Tri Thức GraphRAG
              </h1>
              <p className="text-[11px] font-medium text-slate-500">
                <span className="font-semibold text-indigo-700">
                  {counts.totalDocs} văn bản
                </span>{' '}
                · {counts.shelfCount} kệ thường · {counts.compartmentCount} ngăn
                con · {counts.parentCount} kệ cha
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-1.5 sm:gap-2">
            <button
              type="button"
              onClick={() => setActiveZone('all')}
              className={`rounded-full border px-2.5 py-1 text-xs font-semibold transition ${
                activeZone === 'all'
                  ? 'border-indigo-600 bg-indigo-600 text-white'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100'
              }`}
            >
              Tất cả: {counts.totalDocs}
            </button>
            {ZONE_DEFINITIONS.map((z) => {
              const docCount =
                z.id === '1. Bản quyền / SHTT / phần mềm'
                  ? counts.zone1Docs
                  : z.id === '2. Hợp đồng / dân sự / thương mại / tranh chấp'
                    ? counts.zone2Docs
                    : counts.zone3Docs;
              const isActive = activeZone === z.id;
              return (
                <button
                  key={z.id}
                  type="button"
                  onClick={() => setActiveZone(isActive ? 'all' : z.id)}
                  className={`inline-flex items-center gap-1.5 rounded-full border px-2.5 py-1 text-xs font-semibold transition ${
                    isActive
                      ? 'border-slate-900 bg-slate-900 text-white'
                      : `${z.badgeBg} hover:opacity-90`
                  }`}
                >
                  <span
                    className={`h-2 w-2 rounded-full ${
                      isActive ? 'bg-white' : z.dotClass
                    }`}
                  />
                  <span className="hidden md:inline">{z.shortLabel}:</span>
                  <span>{docCount}</span>
                </button>
              );
            })}

            <button
              id="open-backlog-btn"
              type="button"
              onClick={() => setBacklogOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 hover:bg-amber-100"
            >
              <Clock className="h-3.5 w-3.5" />
              <span>Khu chờ riêng: {counts.backlogCount}</span>
            </button>
          </div>
        </div>

        {/* Toolbar */}
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5">
          <SearchAutocomplete
            snapshot={snapshot}
            query={searchQuery}
            onQueryChange={setSearchQuery}
            onSelectShelf={focusClusterOnGraph}
            onSelectDocument={handleSelectSearchDocument}
            onSelectProvision={handleSelectSearchProvision}
          />

          <div className="flex flex-wrap items-center gap-2">
            <button
              id="open-doc-tree-btn"
              type="button"
              onClick={() =>
                setActiveView((v) => (v === 'tree' ? 'graph' : 'tree'))
              }
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${
                activeView === 'tree'
                  ? 'border-indigo-600 bg-indigo-600 text-white'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100'
              }`}
            >
              <FolderTree className="h-3.5 w-3.5" />
              <span>Cây điều khoản (211)</span>
            </button>

            <div className="inline-flex rounded-lg border border-slate-200 bg-slate-100 p-0.5 text-xs">
              <button
                type="button"
                onClick={() => setViewMode('overview')}
                className={`inline-flex items-center gap-1.5 rounded-md px-2.5 py-1 font-medium transition ${
                  viewMode === 'overview'
                    ? 'bg-white text-slate-900 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                <Layers className="h-3.5 w-3.5" />
                <span>Mức tổng quan</span>
              </button>
              <button
                type="button"
                onClick={() => setViewMode('all')}
                className={`rounded-md px-2.5 py-1 font-medium transition ${
                  viewMode === 'all'
                    ? 'bg-white text-slate-900 shadow-xs'
                    : 'text-slate-600 hover:text-slate-900'
                }`}
              >
                Tất cả {counts.shelfCount} kệ
              </button>
            </div>

            <button
              type="button"
              id="toggle-motion-btn"
              aria-pressed={isMotionPaused}
              onClick={() => setIsMotionPaused((p) => !p)}
              className={`inline-flex items-center gap-1.5 rounded-lg border px-2.5 py-1.5 text-xs font-semibold transition ${
                isMotionPaused
                  ? 'border-indigo-300 bg-indigo-50 text-indigo-800 hover:bg-indigo-100'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100'
              }`}
            >
              {isMotionPaused ? (
                <>
                  <Play className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Tiếp tục</span>
                </>
              ) : (
                <>
                  <Pause className="h-3.5 w-3.5" />
                  <span className="hidden sm:inline">Tạm dừng</span>
                </>
              )}
            </button>

            <button
              id="reload-snapshot-btn"
              type="button"
              onClick={() => fetchSnapshot(true)}
              disabled={reloading}
              className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-50"
              title="Nạp lại dữ liệu mới nhất từ bản chụp kho tri thức"
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${reloading ? 'animate-spin' : ''}`}
              />
              <span className="hidden sm:inline">Tải lại từ kho chung</span>
            </button>
          </div>
        </div>

        {/* Snapshot & Smoke-Check Status Strip */}
        <div className="mt-2 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-500">
          <span className="inline-flex flex-wrap items-center gap-2">
            <span
              className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                snapshot.dataSource === 'supabase'
                  ? 'bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200'
                  : 'bg-amber-50 text-amber-800 ring-1 ring-amber-200'
              }`}
            >
              {snapshot.dataSource === 'supabase'
                ? 'Đọc trực tiếp từ kho chung Supabase'
                : 'Đang xem dữ liệu dự phòng (bản chụp)'}
            </span>
            <span>
              Cập nhật: <strong className="text-slate-700">{formattedSnapshotTime}</strong>
            </span>
          </span>
          <span>
            Tìm kiếm & thiếu căn cứ: kiểm tra khói · 12 kệ lớn nhất chờ nhóm
            duyệt
          </span>
        </div>
      </header>

      <main className="relative flex min-h-0 flex-1 overflow-hidden">
        {activeView === 'tree' ? (
          <SystemTreeView
            snapshot={snapshot}
            selectedDoc={selectedDoc}
            onSelectDoc={setSelectedDoc}
            onOpenSource={setSourceCitation}
            onBackToGraph={() => setActiveView('graph')}
          />
        ) : (
          <>
            <div className="min-w-0 flex-1">
              <KnowledgeGraphCanvas
                graph={graph}
                isMotionPaused={isMotionPaused}
                selectedNodeId={selectedNode?.id || null}
                expandedParentIds={expandedParentIds}
                searchQuery={searchQuery}
                onSelectNode={setSelectedNode}
                onToggleParentExpand={handleToggleParentExpand}
                focusTarget={focusTarget}
                loadMs={snapshot.loadMs}
                counts={counts}
                snapshotAt={snapshot.snapshotAt}
              />
            </div>

            {selectedNode && (
              <ShelfInspector
                node={selectedNode}
                snapshot={snapshot}
                expandedParentIds={expandedParentIds}
                onToggleParentExpand={handleToggleParentExpand}
                onOpenSource={setSourceCitation}
                onOpenDocTree={handleOpenDocTreeById}
                onClose={() => setSelectedNode(null)}
              />
            )}
          </>
        )}
      </main>

      <BacklogDrawer
        open={backlogOpen}
        onClose={() => setBacklogOpen(false)}
        backlogCount={counts.backlogCount}
        backlogOverlap={counts.backlogOverlap}
        items={snapshot.backlogItems}
      />

      <InternalSourceModal
        citation={sourceCitation}
        onClose={() => setSourceCitation(null)}
      />
    </div>
  );
}
