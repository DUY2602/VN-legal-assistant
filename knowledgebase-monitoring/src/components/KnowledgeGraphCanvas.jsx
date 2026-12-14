import { useEffect, useRef, useState, useCallback } from 'react';
import { ZoomIn, ZoomOut, Maximize2, RotateCcw } from 'lucide-react';
import { ZONE_BY_ID } from '../utils/graphData';

function drawCurvedEdge(ctx, a, b, curve, color, alpha, lineWidth, dashed) {
  const dx = b.x - a.x;
  const dy = b.y - a.y;
  const mx = (a.x + b.x) / 2 - dy * curve;
  const my = (a.y + b.y) / 2 + dx * curve;

  ctx.save();
  ctx.beginPath();
  if (dashed) {
    ctx.setLineDash([5, 5]);
  }
  ctx.moveTo(a.x, a.y);
  ctx.quadraticCurveTo(mx, my, b.x, b.y);
  ctx.strokeStyle = color;
  ctx.globalAlpha = alpha;
  ctx.lineWidth = lineWidth;
  ctx.stroke();
  ctx.restore();
}

export default function KnowledgeGraphCanvas({
  graph,
  isMotionPaused,
  selectedNodeId,
  expandedParentIds,
  searchQuery,
  onSelectNode,
  onToggleParentExpand,
  focusTarget,
  loadMs,
  counts,
  snapshotAt,
}) {
  const containerRef = useRef(null);
  const canvasRef = useRef(null);

  const cameraRef = useRef({ x: 0, y: 20, scale: 0.72 });
  const dragRef = useRef({
    active: false,
    mode: null, // 'pan' | 'node'
    nodeId: null,
    startX: 0,
    startY: 0,
    camStartX: 0,
    camStartY: 0,
    moved: false,
  });
  const hoveredIdRef = useRef(null);
  const animTimeRef = useRef(0);
  const lastFrameRef = useRef(performance.now());
  const fpsSamplesRef = useRef([]);
  const nodeOffsetsRef = useRef(new Map());
  const expandProgressRef = useRef(new Map());
  const cameraAnimRef = useRef(null);

  const [hoveredNode, setHoveredNode] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });
  const [fpsDisplay, setFpsDisplay] = useState(60);

  // Fit view to current graph bounds
  const fitView = useCallback(() => {
    const container = containerRef.current;
    if (!container || !graph?.nodes?.length) return;
    const rect = container.getBoundingClientRect();
    let minX = Infinity;
    let maxX = -Infinity;
    let minY = Infinity;
    let maxY = -Infinity;
    for (const n of graph.nodes) {
      minX = Math.min(minX, n.baseX - n.radius - 60);
      maxX = Math.max(maxX, n.baseX + n.radius + 60);
      minY = Math.min(minY, n.baseY - n.radius - 60);
      maxY = Math.max(maxY, n.baseY + n.radius + 60);
    }
    const w = Math.max(200, maxX - minX);
    const h = Math.max(200, maxY - minY);
    const scale = Math.min(
      1.15,
      Math.max(0.28, Math.min((rect.width * 0.88) / w, (rect.height * 0.86) / h)),
    );
    cameraRef.current = {
      x: -(minX + maxX) / 2,
      y: -(minY + maxY) / 2,
      scale,
    };
  }, [graph]);

  useEffect(() => {
    fitView();
  }, [fitView]);

  // Smooth camera pan & zoom when a search result or node is focused
  useEffect(() => {
    if (!focusTarget?.nodeId || !graph?.nodeById) return;
    const targetNode = graph.nodeById.get(focusTarget.nodeId);
    if (!targetNode) return;
    cameraAnimRef.current = {
      startX: cameraRef.current.x,
      startY: cameraRef.current.y,
      startScale: cameraRef.current.scale,
      endX: -targetNode.x,
      endY: -targetNode.y,
      endScale: Math.max(cameraRef.current.scale, 1.05),
      progress: 0,
    };
  }, [focusTarget, graph]);

  const screenToWorld = useCallback((clientX, clientY) => {
    const canvas = canvasRef.current;
    if (!canvas) return { x: 0, y: 0 };
    const rect = canvas.getBoundingClientRect();
    const cx = clientX - rect.left - rect.width / 2;
    const cy = clientY - rect.top - rect.height / 2;
    const cam = cameraRef.current;
    return {
      x: cx / cam.scale - cam.x,
      y: cy / cam.scale - cam.y,
    };
  }, []);

  const findNodeAt = useCallback(
    (worldX, worldY) => {
      if (!graph?.nodes) return null;
      for (let i = graph.nodes.length - 1; i >= 0; i -= 1) {
        const n = graph.nodes[i];
        const dx = worldX - n.x;
        const dy = worldY - n.y;
        const hitR = n.radius + 7;
        if (dx * dx + dy * dy <= hitR * hitR) {
          return n;
        }
      }
      return null;
    },
    [graph],
  );

  // Main animation & render loop
  useEffect(() => {
    let rafId = 0;

    const render = (now) => {
      const dt = Math.min(0.05, (now - lastFrameRef.current) / 1000);
      lastFrameRef.current = now;

      if (dt > 0) {
        const instFps = 1 / dt;
        fpsSamplesRef.current.push(instFps);
        if (fpsSamplesRef.current.length > 30) {
          fpsSamplesRef.current.shift();
        }
        if (fpsSamplesRef.current.length % 10 === 0) {
          const avg = Math.round(
            fpsSamplesRef.current.reduce((a, b) => a + b, 0) /
              fpsSamplesRef.current.length,
          );
          setFpsDisplay(avg);
          window.__KB_METRICS__ = {
            loadMs,
            fps: avg,
            counts,
            snapshotAt,
            searchReady: true,
            isMotionPaused,
            nodeCount: graph?.nodes?.length || 0,
            edgeCount: graph?.edges?.length || 0,
          };
        }
      }

      if (!isMotionPaused) {
        animTimeRef.current += dt;
      }

      if (cameraAnimRef.current) {
        const anim = cameraAnimRef.current;
        anim.progress = Math.min(1, anim.progress + dt * 2.6);
        const ease = 1 - Math.pow(1 - anim.progress, 3);
        cameraRef.current = {
          x: anim.startX + (anim.endX - anim.startX) * ease,
          y: anim.startY + (anim.endY - anim.startY) * ease,
          scale: anim.startScale + (anim.endScale - anim.startScale) * ease,
        };
        if (anim.progress >= 1) {
          cameraAnimRef.current = null;
        }
      }

      const canvas = canvasRef.current;
      const container = containerRef.current;
      if (canvas && container && graph) {
        const rect = container.getBoundingClientRect();
        const dpr = Math.min(window.devicePixelRatio || 1, 2);
        const targetW = Math.floor(rect.width * dpr);
        const targetH = Math.floor(rect.height * dpr);
        if (canvas.width !== targetW || canvas.height !== targetH) {
          canvas.width = targetW;
          canvas.height = targetH;
        }

        const ctx = canvas.getContext('2d');
        ctx.save();
        ctx.scale(dpr, dpr);
        ctx.clearRect(0, 0, rect.width, rect.height);

        // Subtle dot grid background
        const cam = cameraRef.current;
        ctx.translate(rect.width / 2, rect.height / 2);
        ctx.scale(cam.scale, cam.scale);
        ctx.translate(cam.x, cam.y);

        // Draw 3 zone halos
        for (const zone of graph.zonesToRender) {
          ctx.save();
          ctx.beginPath();
          ctx.arc(zone.center.x, zone.center.y, 300, 0, Math.PI * 2);
          ctx.fillStyle = zone.fillSoft;
          ctx.fill();
          ctx.lineWidth = 2;
          ctx.setLineDash([8, 6]);
          ctx.strokeStyle = zone.borderSoft;
          ctx.stroke();

          // Zone header pill
          ctx.setLineDash([]);
          ctx.font = '600 14px Inter, system-ui, sans-serif';
          ctx.fillStyle = zone.colorDark;
          ctx.textAlign = 'center';
          ctx.fillText(
            `${zone.code}: ${zone.shortLabel}`,
            zone.center.x,
            zone.center.y - 314,
          );
          ctx.restore();
        }

        const t = animTimeRef.current;
        const q = (searchQuery || '').trim().toLowerCase();

        // Update node floating positions + smooth compartment expansion
        for (const n of graph.nodes) {
          const manual = nodeOffsetsRef.current.get(n.id) || { dx: 0, dy: 0 };
          const floatY = Math.sin(t * n.speed + n.phase) * n.amp;
          let targetX = n.baseX + manual.dx;
          let targetY = n.baseY + manual.dy + floatY;

          if (n.kind === 'compartment' && n.parentId) {
            const prevP = expandProgressRef.current.get(n.id) ?? 0.05;
            const nextP = Math.min(1, prevP + dt * 4.5);
            expandProgressRef.current.set(n.id, nextP);
            const eased = 1 - Math.pow(1 - nextP, 3);
            const parentNode = graph.nodeById.get(n.parentId);
            if (parentNode) {
              targetX = parentNode.x + (targetX - parentNode.x) * eased;
              targetY = parentNode.y + (targetY - parentNode.y) * eased;
            }
          }

          n.x = targetX;
          n.y = targetY;
        }

        const activeId = hoveredIdRef.current || selectedNodeId;

        // Draw curved edges
        for (const e of graph.edges) {
          const a = graph.nodeById.get(e.source);
          const b = graph.nodeById.get(e.target);
          if (!a || !b) continue;

          const isConnected = activeId && (a.id === activeId || b.id === activeId);
          let alpha = e.kind === 'cross_zone' ? 0.16 : 0.28;
          let width = e.kind === 'cross_zone' ? 1.1 : 1.5;

          if (activeId) {
            alpha = isConnected ? 0.85 : 0.07;
            width = isConnected ? 2.4 : 1;
          }

          drawCurvedEdge(
            ctx,
            a,
            b,
            e.curve,
            e.color,
            alpha,
            width,
            e.kind === 'cross_zone',
          );
        }

        // Draw nodes
        for (const n of graph.nodes) {
          const isHovered = hoveredIdRef.current === n.id;
          const isSelected = selectedNodeId === n.id;
          const isExpanded = expandedParentIds.has(n.id);
          const matchesSearch =
            q.length > 0 && n.label.toLowerCase().includes(q);
          const dimmed = q.length > 0 && !matchesSearch && n.kind !== 'zone';

          ctx.save();
          ctx.globalAlpha = dimmed ? 0.22 : 1;

          // Glow halo for hover / selection / search match / expanded parent
          if (isHovered || isSelected || matchesSearch || isExpanded) {
            const zDef = ZONE_BY_ID[n.zoneId];
            ctx.beginPath();
            ctx.arc(n.x, n.y, n.radius + 7, 0, Math.PI * 2);
            ctx.fillStyle = zDef ? zDef.glow : 'rgba(79,70,229,0.28)';
            ctx.fill();
          }

          // Node body
          ctx.beginPath();
          ctx.arc(n.x, n.y, n.radius, 0, Math.PI * 2);

          if (n.kind === 'zone') {
            ctx.fillStyle = '#FFFFFF';
            ctx.fill();
            ctx.lineWidth = 3.5;
            ctx.strokeStyle = n.color;
            ctx.stroke();

            ctx.font = '700 15px Inter, system-ui, sans-serif';
            ctx.fillStyle = n.color;
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(`${n.docCount}`, n.x, n.y - 5);
            ctx.font = '500 10px Inter, system-ui, sans-serif';
            ctx.fillStyle = '#475569';
            ctx.fillText('văn bản', n.x, n.y + 11);
          } else if (n.kind === 'overflow_parent') {
            ctx.fillStyle = n.color;
            ctx.fill();
            ctx.lineWidth = isSelected || isHovered ? 3 : 2;
            ctx.strokeStyle = '#FFFFFF';
            ctx.stroke();

            // Inner ring indicator for parent shelf
            ctx.beginPath();
            ctx.arc(n.x, n.y, n.radius - 5, 0, Math.PI * 2);
            ctx.strokeStyle = 'rgba(255,255,255,0.65)';
            ctx.lineWidth = 1.5;
            ctx.stroke();
          } else if (n.kind === 'compartment') {
            ctx.fillStyle = '#FFFFFF';
            ctx.fill();
            ctx.lineWidth = 2;
            ctx.strokeStyle = n.color;
            ctx.stroke();
          } else {
            ctx.fillStyle = n.color;
            ctx.fill();
            ctx.lineWidth = isSelected || isHovered ? 2.5 : 1.5;
            ctx.strokeStyle = '#FFFFFF';
            ctx.stroke();
          }

          // Crisp labels for parent shelves, hovered/selected/searched nodes, or big shelves in overview
          const showLabel =
            n.kind === 'overflow_parent' ||
            isHovered ||
            isSelected ||
            matchesSearch ||
            (n.kind === 'shelf' && n.radius >= 16 && cam.scale >= 0.58);

          if (showLabel && n.kind !== 'zone') {
            const shortText =
              n.label.length > 34 ? `${n.label.slice(0, 32)}…` : n.label;
            ctx.font =
              n.kind === 'overflow_parent'
                ? '600 11.5px Inter, system-ui, sans-serif'
                : '500 10.5px Inter, system-ui, sans-serif';
            const tw = ctx.measureText(shortText).width;
            const lx = n.x;
            const ly = n.y + n.radius + 13;

            ctx.fillStyle = 'rgba(255, 255, 255, 0.92)';
            ctx.beginPath();
            ctx.roundRect(lx - tw / 2 - 6, ly - 9, tw + 12, 18, 5);
            ctx.fill();
            ctx.strokeStyle = 'rgba(203, 213, 225, 0.9)';
            ctx.lineWidth = 1;
            ctx.stroke();

            ctx.fillStyle = '#0F172A';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(shortText, lx, ly);
          }

          ctx.restore();
        }

        ctx.restore();
      }

      rafId = requestAnimationFrame(render);
    };

    rafId = requestAnimationFrame(render);
    return () => cancelAnimationFrame(rafId);
  }, [
    graph,
    isMotionPaused,
    selectedNodeId,
    expandedParentIds,
    searchQuery,
    loadMs,
    counts,
  ]);

  const handlePointerDown = (e) => {
    const world = screenToWorld(e.clientX, e.clientY);
    const hit = findNodeAt(world.x, world.y);
    const cam = cameraRef.current;

    dragRef.current = {
      active: true,
      mode: hit && hit.kind !== 'zone' ? 'node' : 'pan',
      nodeId: hit ? hit.id : null,
      startX: e.clientX,
      startY: e.clientY,
      camStartX: cam.x,
      camStartY: cam.y,
      nodeStartOffset: hit
        ? { ...(nodeOffsetsRef.current.get(hit.id) || { dx: 0, dy: 0 }) }
        : { dx: 0, dy: 0 },
      moved: false,
    };
    e.currentTarget.setPointerCapture(e.pointerId);
  };

  const handlePointerMove = (e) => {
    const d = dragRef.current;
    if (d.active) {
      const dxScreen = e.clientX - d.startX;
      const dyScreen = e.clientY - d.startY;
      if (Math.hypot(dxScreen, dyScreen) > 4) {
        d.moved = true;
      }
      const cam = cameraRef.current;
      if (d.mode === 'pan') {
        cam.x = d.camStartX + dxScreen / cam.scale;
        cam.y = d.camStartY + dyScreen / cam.scale;
      } else if (d.mode === 'node' && d.nodeId) {
        nodeOffsetsRef.current.set(d.nodeId, {
          dx: d.nodeStartOffset.dx + dxScreen / cam.scale,
          dy: d.nodeStartOffset.dy + dyScreen / cam.scale,
        });
      }
      return;
    }

    const world = screenToWorld(e.clientX, e.clientY);
    const hit = findNodeAt(world.x, world.y);
    hoveredIdRef.current = hit ? hit.id : null;
    setHoveredNode(hit || null);
    if (hit) {
      const rect = containerRef.current.getBoundingClientRect();
      setTooltipPos({
        x: Math.min(rect.width - 260, Math.max(12, e.clientX - rect.left + 14)),
        y: Math.min(rect.height - 100, Math.max(12, e.clientY - rect.top + 14)),
      });
    }
  };

  const handlePointerUp = (e) => {
    const d = dragRef.current;
    if (d.active && !d.moved) {
      const world = screenToWorld(e.clientX, e.clientY);
      const hit = findNodeAt(world.x, world.y);
      if (hit) {
        if (hit.kind === 'overflow_parent') {
          onToggleParentExpand(hit.id);
          onSelectNode(hit);
        } else if (hit.kind !== 'zone') {
          onSelectNode(hit);
        }
      } else {
        onSelectNode(null);
      }
    }
    dragRef.current.active = false;
  };

  const handleWheel = (e) => {
    e.preventDefault();
    const cam = cameraRef.current;
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    cam.scale = Math.min(2.6, Math.max(0.22, cam.scale * factor));
  };

  const zoomBy = (factor) => {
    const cam = cameraRef.current;
    cam.scale = Math.min(2.6, Math.max(0.22, cam.scale * factor));
  };

  const resetLayout = () => {
    nodeOffsetsRef.current.clear();
    fitView();
  };

  return (
    <div
      ref={containerRef}
      className="relative h-full w-full overflow-hidden bg-slate-50 select-none"
    >
      <canvas
        ref={canvasRef}
        onPointerDown={handlePointerDown}
        onPointerMove={handlePointerMove}
        onPointerUp={handlePointerUp}
        onWheel={handleWheel}
        className="block h-full w-full cursor-grab active:cursor-grabbing"
        aria-label="Không gian đồ thị tri thức 3 khu vực"
      />

      {/* Hover Tooltip */}
      {hoveredNode && hoveredNode.kind !== 'zone' && (
        <div
          className="pointer-events-none absolute z-20 w-64 rounded-xl border border-slate-200 bg-white/95 p-3 shadow-lg backdrop-blur-xs"
          style={{ left: tooltipPos.x, top: tooltipPos.y }}
        >
          <div className="flex items-center justify-between gap-2">
            <span className="inline-flex items-center rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-semibold text-slate-700">
              {hoveredNode.kind === 'overflow_parent'
                ? 'Kệ cha (bấm để mở ngăn con)'
                : hoveredNode.kind === 'compartment'
                  ? 'Ngăn con'
                  : 'Kệ thường'}
            </span>
            <span className="text-xs font-semibold text-slate-600">
              {hoveredNode.memberCount} điều khoản
            </span>
          </div>
          <p className="mt-1.5 text-xs font-semibold leading-snug text-slate-900">
            {hoveredNode.label}
          </p>
        </div>
      )}

      {/* Bottom-left Legend & Live Telemetry */}
      <div className="pointer-events-none absolute bottom-4 left-4 z-10 flex flex-wrap items-center gap-2">
        <div className="pointer-events-auto flex items-center gap-3 rounded-xl border border-slate-200 bg-white/95 px-3 py-2 text-xs text-slate-700 shadow-xs backdrop-blur-xs">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="h-3 w-3 rounded-full bg-indigo-600 ring-2 ring-indigo-200" />
            Kệ cha ({counts.parentCount})
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="h-2.5 w-2.5 rounded-full bg-slate-600" />
            Kệ thường ({counts.shelfCount})
          </span>
          <span className="inline-flex items-center gap-1.5 font-medium">
            <span className="h-2.5 w-2.5 rounded-full border-2 border-slate-600 bg-white" />
            Ngăn con ({counts.compartmentCount})
          </span>
          <span className="hidden border-l border-slate-200 pl-3 text-[11px] text-slate-500 sm:inline">
            {fpsDisplay} FPS · {loadMs} ms
          </span>
        </div>
      </div>

      {/* Bottom-right Zoom Controls */}
      <div className="absolute right-4 bottom-4 z-10 flex flex-col gap-1.5 rounded-xl border border-slate-200 bg-white/95 p-1.5 shadow-xs backdrop-blur-xs">
        <button
          type="button"
          onClick={() => zoomBy(1.18)}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          aria-label="Phóng to"
          title="Phóng to"
        >
          <ZoomIn className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => zoomBy(0.84)}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          aria-label="Thu nhỏ"
          title="Thu nhỏ"
        >
          <ZoomOut className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={fitView}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          aria-label="Vừa khung hình"
          title="Vừa khung hình"
        >
          <Maximize2 className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={resetLayout}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          aria-label="Đặt lại vị trí"
          title="Đặt lại vị trí"
        >
          <RotateCcw className="h-4 w-4" />
        </button>
      </div>
    </div>
  );
}
