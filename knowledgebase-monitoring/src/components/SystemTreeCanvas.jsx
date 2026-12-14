import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ZoomIn, ZoomOut, Maximize2 } from 'lucide-react';
import { ZONE_DEFINITIONS } from '../utils/graphData';

function buildSystemTreeLayout(snapshot) {
  const { counts, parentShelves, regularShelves } = snapshot;

  const root = {
    id: 'root::211',
    kind: 'root',
    label: `Kho tri thức ${counts.totalDocs} văn bản`,
    sublabel: `${counts.shelfCount} kệ thường · ${counts.compartmentCount} ngăn con · ${counts.parentCount} kệ cha`,
    x: 0,
    y: 260,
    color: '#312E81',
  };

  const trunkTop = {
    id: 'trunk::fork',
    kind: 'trunk',
    x: 0,
    y: 95,
    color: '#4338CA',
  };

  const branches = [
    { zone: ZONE_DEFINITIONS[0], x: -390, y: -45, docCount: counts.zone1Docs },
    { zone: ZONE_DEFINITIONS[1], x: 0, y: -115, docCount: counts.zone2Docs },
    { zone: ZONE_DEFINITIONS[2], x: 390, y: -45, docCount: counts.zone3Docs },
  ];

  const canopyNodes = [];
  const zoneBranches = branches.map((b, bIdx) => {
    const zParents = parentShelves.filter((p) => p.primary_zone === b.zone.id);
    const zShelves = regularShelves
      .filter((s) => s.primary_zone === b.zone.id)
      .sort((a, b2) => (b2.member_count || 0) - (a.member_count || 0))
      .slice(0, 6);

    const items = [
      ...zParents.map((p) => ({ ...p, _isParent: true })),
      ...zShelves.map((s) => ({ ...s, _isParent: false })),
    ];

    const spread = 290;
    const baseY = b.y - 135;
    items.forEach((item, idx) => {
      const ratio = items.length === 1 ? 0.5 : idx / (items.length - 1);
      const nx = b.x + (ratio - 0.5) * spread + (bIdx === 1 ? 0 : bIdx === 0 ? -25 : 25);
      const arch = Math.sin(ratio * Math.PI) * 55;
      const ny = baseY - arch - (item._isParent ? 28 : 0);
      canopyNodes.push({
        id: item.cluster_id,
        kind: item._isParent ? 'overflow_parent' : 'shelf',
        zoneId: b.zone.id,
        color: b.zone.color,
        parentBranchX: b.x,
        parentBranchY: b.y,
        x: nx,
        y: ny,
        radius: item._isParent ? 18 : Math.max(10, Math.min(15, 8 + Math.sqrt(item.member_count || 1) * 0.55)),
        label: item.topic_name,
        memberCount: item.member_count || 0,
        childCount: (item.child_cluster_ids || []).length,
        cluster: item,
      });
    });

    return {
      id: `branch::${b.zone.id}`,
      zone: b.zone,
      x: b.x,
      y: b.y,
      docCount: b.docCount,
    };
  });

  return { root, trunkTop, zoneBranches, canopyNodes };
}

export default function SystemTreeCanvas({ snapshot, onSelectShelf }) {
  const containerRef = useRef(null);
  const canvasRef = useRef(null);
  const cameraRef = useRef({ x: 0, y: 20, scale: 0.78 });
  const dragRef = useRef({ active: false, startX: 0, startY: 0, camX: 0, camY: 0, moved: false });
  const hoveredIdRef = useRef(null);

  const [hoveredNode, setHoveredNode] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });

  const layout = useMemo(() => buildSystemTreeLayout(snapshot), [snapshot]);

  const fitView = useCallback(() => {
    const container = containerRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    const treeW = 1120;
    const treeH = 680;
    const scale = Math.min(1.08, Math.max(0.32, Math.min((rect.width * 0.9) / treeW, (rect.height * 0.88) / treeH)));
    cameraRef.current = { x: 0, y: 10, scale };
  }, []);

  useEffect(() => {
    fitView();
    window.__KB_TREE_METRICS__ = {
      visible: true,
      counts: snapshot.counts,
      canopyNodes: layout.canopyNodes.length,
    };
  }, [fitView, snapshot.counts, layout.canopyNodes.length]);

  const screenToWorld = useCallback((clientX, clientY) => {
    const canvas = canvasRef.current;
    if (!canvas) return { x: 0, y: 0 };
    const rect = canvas.getBoundingClientRect();
    const cx = clientX - rect.left - rect.width / 2;
    const cy = clientY - rect.top - rect.height / 2;
    const cam = cameraRef.current;
    return { x: cx / cam.scale - cam.x, y: cy / cam.scale - cam.y };
  }, []);

  const findNodeAt = useCallback(
    (wx, wy) => {
      for (let i = layout.canopyNodes.length - 1; i >= 0; i -= 1) {
        const n = layout.canopyNodes[i];
        const dx = wx - n.x;
        const dy = wy - n.y;
        if (dx * dx + dy * dy <= (n.radius + 8) * (n.radius + 8)) return n;
      }
      return null;
    },
    [layout.canopyNodes],
  );

  useEffect(() => {
    let rafId = 0;
    const render = () => {
      const canvas = canvasRef.current;
      const container = containerRef.current;
      if (canvas && container) {
        const rect = container.getBoundingClientRect();
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const tw = Math.floor(rect.width * dpr);
        const th = Math.floor(rect.height * dpr);
        if (canvas.width !== tw || canvas.height !== th) {
          canvas.width = tw;
          canvas.height = th;
        }
        const ctx = canvas.getContext('2d');
        ctx.save();
        ctx.scale(dpr, dpr);
        ctx.clearRect(0, 0, rect.width, rect.height);

        const cam = cameraRef.current;
        ctx.translate(rect.width / 2, rect.height / 2);
        ctx.scale(cam.scale, cam.scale);
        ctx.translate(cam.x, cam.y);

        const { root, trunkTop, zoneBranches, canopyNodes } = layout;

        // 1. Roots below base
        ctx.save();
        ctx.strokeStyle = 'rgba(79, 70, 229, 0.25)';
        ctx.lineWidth = 3;
        [-140, -70, 70, 140].forEach((rx) => {
          ctx.beginPath();
          ctx.moveTo(root.x, root.y + 18);
          ctx.quadraticCurveTo(rx * 0.5, root.y + 42, rx, root.y + 62);
          ctx.stroke();
        });
        ctx.restore();

        // 2. Main Trunk
        ctx.save();
        ctx.beginPath();
        ctx.moveTo(root.x, root.y);
        ctx.lineTo(trunkTop.x, trunkTop.y);
        ctx.strokeStyle = '#312E81';
        ctx.lineWidth = 10;
        ctx.lineCap = 'round';
        ctx.stroke();
        ctx.restore();

        // 3. Three main zone branches
        for (const b of zoneBranches) {
          ctx.save();
          ctx.beginPath();
          ctx.moveTo(trunkTop.x, trunkTop.y);
          ctx.bezierCurveTo(
            trunkTop.x,
            trunkTop.y - 65,
            b.x * 0.65,
            b.y + 65,
            b.x,
            b.y,
          );
          ctx.strokeStyle = b.zone.color;
          ctx.lineWidth = 6;
          ctx.lineCap = 'round';
          ctx.stroke();
          ctx.restore();
        }

        // 4. Sub-branches to parent & major shelves
        for (const n of canopyNodes) {
          const isHov = hoveredIdRef.current === n.id;
          ctx.save();
          ctx.beginPath();
          ctx.moveTo(n.parentBranchX, n.parentBranchY);
          ctx.quadraticCurveTo(
            (n.parentBranchX + n.x) / 2,
            n.parentBranchY - 45,
            n.x,
            n.y,
          );
          ctx.strokeStyle = n.color;
          ctx.globalAlpha = isHov ? 0.95 : 0.45;
          ctx.lineWidth = isHov ? 3 : n.kind === 'overflow_parent' ? 2.5 : 1.6;
          ctx.stroke();
          ctx.restore();
        }

        // 5. Canopy nodes (kệ cha + kệ lớn)
        for (const n of canopyNodes) {
          const isHov = hoveredIdRef.current === n.id;
          ctx.save();
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);
          ctx.fillStyle = n.color;
          ctx.fill();
          ctx.lineWidth = isHov ? 3 : 2;
          ctx.strokeStyle = '#FFFFFF';
          ctx.stroke();

          if (n.kind === 'overflow_parent') {
            ctx.beginPath();
            ctx.arc(n.x, n.y, n.radius - 4, 0, Math.PI * 2);
            ctx.strokeStyle = 'rgba(255,255,255,0.75)';
            ctx.lineWidth = 1.5;
            ctx.stroke();
          }

          const short = n.label.length > 22 ? `${n.label.slice(0, 20)}…` : n.label;
          const labelText = `${short} (${n.memberCount})`;
          ctx.font = n.kind === 'overflow_parent' ? '600 11px Inter, sans-serif' : '500 10px Inter, sans-serif';
          const lw = ctx.measureText(labelText).width;
          const ly = n.y - n.radius - 13;
          ctx.fillStyle = 'rgba(255,255,255,0.93)';
          ctx.beginPath();
          ctx.roundRect(n.x - lw / 2 - 6, ly - 9, lw + 12, 18, 5);
          ctx.fill();
          ctx.strokeStyle = 'rgba(203,213,225,0.9)';
          ctx.lineWidth = 1;
          ctx.stroke();
          ctx.fillStyle = '#0F172A';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(labelText, n.x, ly);
          ctx.restore();
        }

        // 6. Zone Branch Badges
        for (const b of zoneBranches) {
          ctx.save();
          const title = `${b.zone.code}: ${b.zone.shortLabel} (${b.docCount})`;
          ctx.font = '700 12.5px Inter, sans-serif';
          const bw = ctx.measureText(title).width + 20;
          ctx.fillStyle = '#FFFFFF';
          ctx.beginPath();
          ctx.roundRect(b.x - bw / 2, b.y - 16, bw, 32, 16);
          ctx.fill();
          ctx.lineWidth = 2.5;
          ctx.strokeStyle = b.zone.color;
          ctx.stroke();
          ctx.fillStyle = b.zone.colorDark;
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(title, b.x, b.y);
          ctx.restore();
        }

        // 7. Root Card (Kho tri thức 211 văn bản)
        ctx.save();
        ctx.fillStyle = '#312E81';
        ctx.beginPath();
        ctx.roundRect(root.x - 165, root.y - 24, 330, 52, 14);
        ctx.fill();
        ctx.font = '700 14px Inter, sans-serif';
        ctx.fillStyle = '#FFFFFF';
        ctx.textAlign = 'center';
        ctx.fillText(root.label, root.x, root.y - 4);
        ctx.font = '500 11px Inter, sans-serif';
        ctx.fillStyle = '#C7D2FE';
        ctx.fillText(root.sublabel, root.x, root.y + 15);
        ctx.restore();

        ctx.restore();
      }
      rafId = requestAnimationFrame(render);
    };
    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [layout]);

  const handlePointerDown = (e) => {
    const cam = cameraRef.current;
    dragRef.current = {
      active: true,
      startX: e.clientX,
      startY: e.clientY,
      camX: cam.x,
      camY: cam.y,
      moved: false,
    };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e) => {
    const d = dragRef.current;
    if (d.active) {
      const dx = e.clientX - d.startX;
      const dy = e.clientY - d.startY;
      if (Math.hypot(dx, dy) > 4) d.moved = true;
      cameraRef.current.x = d.camX + dx / cameraRef.current.scale;
      cameraRef.current.y = d.camY + dy / cameraRef.current.scale;
      return;
    }
    const world = screenToWorld(e.clientX, e.clientY);
    const hit = findNodeAt(world.x, world.y);
    hoveredIdRef.current = hit ? hit.id : null;
    setHoveredNode(hit || null);
    if (hit && containerRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      setTooltipPos({
        x: Math.min(rect.width - 260, Math.max(12, e.clientX - rect.left + 12)),
        y: Math.min(rect.height - 90, Math.max(12, e.clientY - rect.top + 12)),
      });
    }
  };

  const handlePointerUp = (e) => {
    const d = dragRef.current;
    if (d.active && !d.moved) {
      const world = screenToWorld(e.clientX, e.clientY);
      const hit = findNodeAt(world.x, world.y);
      if (hit && onSelectShelf) {
        onSelectShelf(hit.cluster);
      }
    }
    dragRef.current.active = false;
  };

  const handleWheel = (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    cameraRef.current.scale = Math.min(2.4, Math.max(0.28, cameraRef.current.scale * factor));
  };

  return (
    <div ref={containerRef} className="relative h-full w-full overflow-hidden bg-slate-50 select-none">
      <canvas
        ref={canvasRef}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onWheel={handleWheel}
        className="block h-full w-full cursor-grab active:cursor-grabbing"
        aria-label="Cây cấu trúc toàn hệ thống 211 văn bản"
      />

      {hoveredNode && (
        <div
          className="pointer-events-none absolute z-20 w-64 rounded-xl border border-slate-200 bg-white/95 p-3 shadow-lg backdrop-blur-xs"
          style={{ left: tooltipPos.x, top: tooltipPos.y }}
        >
          <span className="inline-block rounded bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-700">
            {hoveredNode.kind === 'overflow_parent' ? 'Kệ cha' : 'Kệ chủ đề'} · {hoveredNode.memberCount} điều khoản
          </span>
          <p className="mt-1 text-xs font-semibold text-slate-900">{hoveredNode.label}</p>
        </div>
      )}

      <div className="absolute right-4 bottom-4 z-10 flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white/95 p-1.5 shadow-xs backdrop-blur-xs">
        <button
          type="button"
          onClick={() => (cameraRef.current.scale = Math.min(2.4, cameraRef.current.scale * 1.18))}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          aria-label="Phóng to cây"
        >
          <ZoomIn className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => (cameraRef.current.scale = Math.max(0.28, cameraRef.current.scale * 0.84))}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          aria-label="Thu nhỏ cây"
        >
          <ZoomOut className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={fitView}
          className="inline-flex items-center gap-1.5 rounded-lg bg-indigo-50 px-2.5 py-1.5 text-xs font-semibold text-indigo-800 hover:bg-indigo-100"
        >
          <Maximize2 className="h-3.5 w-3.5" />
          <span>Về khung toàn hệ thống</span>
        </button>
      </div>
    </div>
  );
}
