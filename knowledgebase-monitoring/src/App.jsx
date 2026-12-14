import { useEffect, useMemo, useState } from 'react';
import {
  ShieldCheck,
  Pause,
  Play,
  Search,
  Clock,
  Layers,
  Loader2,
  AlertCircle,
} from 'lucide-react';
import {
  ZONE_DEFINITIONS,
  loadKnowledgeSnapshot,
  buildGraphModel,
} from './utils/graphData';
import KnowledgeGraphCanvas from './components/KnowledgeGraphCanvas';
import ShelfInspector from './components/ShelfInspector';
import BacklogDrawer from './components/BacklogDrawer';

export default function App() {
  const [snapshot, setSnapshot] = useState(null);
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
  const [backlogOpen, setBacklogOpen] = useState(false);

  useEffect(() => {
    let cancelled = false;
    loadKnowledgeSnapshot()
      .then((data) => {
        if (!cancelled) {
          setSnapshot(data);
        }
      })
      .catch((err) => {
        if (!cancelled) {
          setError(err.message || 'Không thể tải dữ liệu kho tri thức');
        }
      });
    return () => {
      cancelled = true;
    };
  }, []);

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

  return (
    <div className="flex h-screen flex-col overflow-hidden bg-slate-50 text-slate-900">
      {/* Top Header */}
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
                · {counts.shelfCount} kệ thường · {counts.compartmentCount} ngăn con ·{' '}
                {counts.parentCount} kệ cha
              </p>
            </div>
          </div>

          {/* Zone Count Pills (58 / 55 / 98) + 24 Backlog Button */}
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
              type="button"
              onClick={() => setBacklogOpen(true)}
              className="inline-flex items-center gap-1.5 rounded-full border border-amber-300 bg-amber-50 px-2.5 py-1 text-xs font-semibold text-amber-800 hover:bg-amber-100"
            >
              <Clock className="h-3.5 w-3.5" />
              <span>Khu chờ riêng: {counts.backlogCount}</span>
            </button>
          </div>
        </div>

        {/* Graph Controls Toolbar */}
        <div className="mt-2.5 flex flex-wrap items-center justify-between gap-2 border-t border-slate-100 pt-2.5">
          <div className="relative min-w-[200px] flex-1 sm:max-w-xs">
            <Search className="pointer-events-none absolute top-1/2 left-3 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <input
              type="search"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Tìm tên kệ tri thức..."
              className="w-full rounded-lg border border-slate-200 bg-slate-50 py-1.5 pr-3 pl-9 text-xs text-slate-900 placeholder:text-slate-400 focus:border-indigo-500 focus:bg-white focus:outline-none"
              aria-label="Tìm tên kệ tri thức"
            />
          </div>

          <div className="flex flex-wrap items-center gap-2">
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
              className={`inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 text-xs font-semibold transition ${
                isMotionPaused
                  ? 'border-indigo-300 bg-indigo-50 text-indigo-800 hover:bg-indigo-100'
                  : 'border-slate-200 bg-white text-slate-700 hover:bg-slate-100'
              }`}
            >
              {isMotionPaused ? (
                <>
                  <Play className="h-3.5 w-3.5" />
                  <span>Tiếp tục chuyển động</span>
                </>
              ) : (
                <>
                  <Pause className="h-3.5 w-3.5" />
                  <span>Tạm dừng chuyển động</span>
                </>
              )}
            </button>
          </div>
        </div>
      </header>

      {/* Main Spatial Graph + Optional Inspector */}
      <main className="relative flex min-h-0 flex-1 overflow-hidden">
        <div className="min-w-0 flex-1">
          <KnowledgeGraphCanvas
            graph={graph}
            isMotionPaused={isMotionPaused}
            selectedNodeId={selectedNode?.id || null}
            expandedParentIds={expandedParentIds}
            searchQuery={searchQuery}
            onSelectNode={setSelectedNode}
            onToggleParentExpand={handleToggleParentExpand}
            loadMs={snapshot.loadMs}
            counts={counts}
          />
        </div>

        {selectedNode && (
          <ShelfInspector
            node={selectedNode}
            snapshot={snapshot}
            expandedParentIds={expandedParentIds}
            onToggleParentExpand={handleToggleParentExpand}
            onClose={() => setSelectedNode(null)}
          />
        )}
      </main>

      <BacklogDrawer
        open={backlogOpen}
        onClose={() => setBacklogOpen(false)}
        backlogCount={counts.backlogCount}
        backlogOverlap={counts.backlogOverlap}
      />
    </div>
  );
}
