import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ZoomIn, ZoomOut, Maximize2 } from 'lucide-react';
import { ZONE_DEFINITIONS } from '../utils/graphData';

function buildSystemTreeLayout(
  snapshot,
  selectedShelfId,
  selectedDoc,
  selectedProvision,
  docTree,
  zoomScale,
) {
  const { counts, parentShelves, regularShelves, searchableProvisions } = snapshot;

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
      const nx =
        b.x + (ratio - 0.5) * spread + (bIdx === 1 ? 0 : bIdx === 0 ? -25 : 25);
      const arch = Math.sin(ratio * Math.PI) * 55;
      const ny = baseY - arch - (item._isParent ? 28 : 0);
      canopyNodes.push({
        id: item.cluster_id,
        kind: item._isParent ? 'overflow_parent' : 'shelf',
        zoneId: b.zone.id,
        color: b.zone.color,
        parentBranchId: `branch::${b.zone.id}`,
        parentBranchX: b.x,
        parentBranchY: b.y,
        x: nx,
        y: ny,
        radius: item._isParent
          ? 18
          : Math.max(10, Math.min(15, 8 + Math.sqrt(item.member_count || 1) * 0.55)),
        label: item.topic_name,
        memberCount: item.member_count || 0,
        childCount: (item.child_cluster_ids || []).length,
        cluster: item,
        phase: (idx * 0.9 + bIdx * 1.3) % 6.28,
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

  // Determine active shelf for progressive reveal
  let activeShelfNode = canopyNodes.find((n) => n.id === selectedShelfId) || null;
  if (!activeShelfNode && selectedDoc) {
    activeShelfNode =
      canopyNodes.find((n) => n.zoneId === selectedDoc.domain_label) || canopyNodes[0];
  }

  // Progressive Level 1: Document twigs around activeShelfNode
  const docTwigs = [];
  const relationArcs = [];
  if (activeShelfNode) {
    const zoneDocs = snapshot.documents
      .filter((d) => d.domain_label === activeShelfNode.zoneId)
      .slice(0, 8);
    if (
      selectedDoc &&
      !zoneDocs.some((d) => String(d.vbpl_id) === String(selectedDoc.vbpl_id))
    ) {
      zoneDocs[0] = selectedDoc;
    }

    zoneDocs.forEach((doc, idx) => {
      const spreadAngle = -Math.PI * 0.85 + (idx / Math.max(1, zoneDocs.length - 1)) * Math.PI * 0.7;
      const dist = 95;
      const tx = activeShelfNode.x + Math.cos(spreadAngle) * dist;
      const ty = activeShelfNode.y + Math.sin(spreadAngle) * dist - 20;
      docTwigs.push({
        id: `doc::${doc.vbpl_id}`,
        kind: 'document',
        vbplId: String(doc.vbpl_id),
        doc,
        parentId: activeShelfNode.id,
        parentX: activeShelfNode.x,
        parentY: activeShelfNode.y,
        x: tx,
        y: ty,
        radius: 8,
        color: activeShelfNode.color,
        label: doc.so_ky_hieu,
        phase: idx * 0.7,
      });
    });
  }

  // Progressive Level 2: Article leaves when selectedDoc is active
  const articleLeaves = [];
  const clauseLeaves = [];
  const activeDocTwig = selectedDoc
    ? docTwigs.find((t) => t.vbplId === String(selectedDoc.vbpl_id))
    : null;

  if (activeDocTwig && selectedDoc) {
    const articles = [];
    for (const node of docTree || []) {
      if (node.kind === 'article') articles.push(node);
      for (const ch of node.children || []) {
        if (ch.kind === 'article') articles.push(ch);
        for (const ch2 of ch.children || []) {
          if (ch2.kind === 'article') articles.push(ch2);
        }
      }
      if (articles.length >= 12) break;
    }

    articles.slice(0, 12).forEach((art, idx) => {
      const aAngle = -Math.PI * 0.9 + (idx / Math.max(1, Math.min(12, articles.length) - 1)) * Math.PI * 0.8;
      const aDist = 64;
      const ax = activeDocTwig.x + Math.cos(aAngle) * aDist;
      const ay = activeDocTwig.y + Math.sin(aAngle) * aDist - 10;
      articleLeaves.push({
        id: `art::${art.id}`,
        kind: 'article',
        provision: art,
        parentId: activeDocTwig.id,
        parentX: activeDocTwig.x,
        parentY: activeDocTwig.y,
        x: ax,
        y: ay,
        radius: 5.5,
        color: activeDocTwig.color,
        label: art.label,
        phase: idx * 0.55,
      });
    });

    // Progressive Level 3: Clause leaves only when zoomed in (>= 1.15) or provision selected
    if (zoomScale >= 1.15 || selectedProvision) {
      const targetArt =
        articleLeaves.find((a) => selectedProvision && a.provision.id === selectedProvision.id) ||
        articleLeaves[0];
      if (targetArt && targetArt.provision?.children?.length > 0) {
        targetArt.provision.children.slice(0, 6).forEach((cls, cIdx) => {
          const cAngle = -Math.PI * 0.8 + (cIdx / 5) * Math.PI * 0.6;
          clauseLeaves.push({
            id: `cls::${cls.id}`,
            kind: 'clause',
            provision: cls,
            parentId: targetArt.id,
            parentX: targetArt.x,
            parentY: targetArt.y,
            x: targetArt.x + Math.cos(cAngle) * 38,
            y: targetArt.y + Math.sin(cAngle) * 38,
            radius: 3.8,
            color: targetArt.color,
            label: cls.label,
            phase: cIdx * 0.8,
          });
        });
      }
    }

    // Secondary relation arcs ONLY when a document is selected
    const relatedShelves = canopyNodes
      .filter((n) => n.zoneId !== selectedDoc.domain_label)
      .slice(0, 3);
    relatedShelves.forEach((rel, rIdx) => {
      relationArcs.push({
        id: `rel::${activeDocTwig.id}->${rel.id}`,
        fromX: activeDocTwig.x,
        fromY: activeDocTwig.y,
        toX: rel.x,
        toY: rel.y,
        label: rIdx === 0 ? 'viện dẫn' : rIdx === 1 ? 'hướng dẫn' : 'liên quan',
      });
    });
  }

  // Active lineage set for path highlighting
  const activePathIds = new Set();
  let focusNode = null;
  if (selectedDoc && activeDocTwig) {
    activePathIds.add(root.id);
    activePathIds.add(trunkTop.id);
    activePathIds.add(activeShelfNode.parentBranchId);
    activePathIds.add(activeShelfNode.id);
    activePathIds.add(activeDocTwig.id);
    focusNode = activeDocTwig;

    if (selectedProvision) {
      const artMatch = articleLeaves.find((a) => a.provision.id === selectedProvision.id);
      if (artMatch) {
        activePathIds.add(artMatch.id);
        focusNode = artMatch;
      }
    }
  } else if (activeShelfNode) {
    activePathIds.add(root.id);
    activePathIds.add(trunkTop.id);
    activePathIds.add(activeShelfNode.parentBranchId);
    activePathIds.add(activeShelfNode.id);
    focusNode = activeShelfNode;
  }

  return {
    root,
    trunkTop,
    zoneBranches,
    canopyNodes,
    docTwigs,
    articleLeaves,
    clauseLeaves,
    relationArcs,
    activePathIds,
    focusNode,
  };
}

export default function SystemTreeCanvas({
  snapshot,
  isMotionPaused,
  selectedShelfId,
  selectedDoc,
  selectedProvision,
  docTree,
  onSelectShelf,
  onSelectDocById,
  onSelectProvision,
}) {
  const containerRef = useRef(null);
  const canvasRef = useRef(null);
  const cameraRef = useRef({ x: 0, y: 20, scale: 0.78 });
  const cameraAnimRef = useRef(null);
  const dragRef = useRef({ active: false, startX: 0, startY: 0, camX: 0, camY: 0, moved: false });
  const hoveredIdRef = useRef(null);
  const animTimeRef = useRef(0);
  const lastFrameRef = useRef(performance.now());
  const dampRef = useRef(1);
  const [zoomScale, setZoomScale] = useState(0.78);
  const [hoveredNode, setHoveredNode] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });

  const layout = useMemo(
    () =>
      buildSystemTreeLayout(
        snapshot,
        selectedShelfId,
        selectedDoc,
        selectedProvision,
        docTree,
        zoomScale,
      ),
    [snapshot, selectedShelfId, selectedDoc, selectedProvision, docTree, zoomScale],
  );

  const fitView = useCallback(() => {
    const container = containerRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    const scale = Math.min(1.08, Math.max(0.32, Math.min((rect.width * 0.9) / 1120, (rect.height * 0.88) / 680)));
    cameraRef.current = { x: 0, y: 10, scale };
    setZoomScale(scale);
  }, []);

  useEffect(() => {
    fitView();
  }, [fitView]);

  // Smooth camera fly-to when selectedDoc / selectedProvision changes
  useEffect(() => {
    if (!layout.focusNode) return;
    cameraAnimRef.current = {
      startX: cameraRef.current.x,
      startY: cameraRef.current.y,
      startScale: cameraRef.current.scale,
      endX: -layout.focusNode.x,
      endY: -layout.focusNode.y,
      endScale: selectedDoc ? Math.max(cameraRef.current.scale, 1.15) : Math.max(cameraRef.current.scale, 0.95),
      progress: 0,
    };
  }, [selectedDoc?.vbpl_id, selectedProvision?.id]);

  useEffect(() => {
    window.__KB_TREE_METRICS__ = {
      visible: true,
      counts: snapshot.counts,
      canopyNodes: layout.canopyNodes.length,
      isMotionPaused,
      highlightedPathLen: layout.activePathIds.size,
      activeDocId: selectedDoc ? String(selectedDoc.vbpl_id) : null,
    };
  }, [snapshot.counts, layout.canopyNodes.length, layout.activePathIds.size, isMotionPaused, selectedDoc]);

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
      const all = [
        ...layout.canopyNodes,
        ...layout.docTwigs,
        ...layout.articleLeaves,
        ...layout.clauseLeaves,
      ];
      for (let i = all.length - 1; i >= 0; i -= 1) {
        const n = all[i];
        const dx = wx - n.x;
        const dy = wy - n.y;
        if (dx * dx + dy * dy <= (n.radius + 7) * (n.radius + 7)) return n;
      }
      return null;
    },
    [layout],
  );

  useEffect(() => {
    let rafId = 0;
    const render = (now) => {
      const dt = Math.min(0.05, (now - lastFrameRef.current) / 1000);
      lastFrameRef.current = now;

      const interacting = dragRef.current.active || Boolean(hoveredIdRef.current);
      const targetDamp = interacting ? 0.25 : 1.0;
      dampRef.current += (targetDamp - dampRef.current) * Math.min(1, dt * 6);

      if (!isMotionPaused) {
        animTimeRef.current += dt;
      }

      if (cameraAnimRef.current) {
        const anim = cameraAnimRef.current;
        anim.progress = Math.min(1, anim.progress + dt * 2.5);
        const ease = 1 - Math.pow(1 - anim.progress, 3);
        cameraRef.current = {
          x: anim.startX + (anim.endX - anim.startX) * ease,
          y: anim.startY + (anim.endY - anim.startY) * ease,
          scale: anim.startScale + (anim.endScale - anim.startScale) * ease,
        };
        if (anim.progress >= 1) {
          setZoomScale(cameraRef.current.scale);
          cameraAnimRef.current = null;
        }
      }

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

        const {
          root,
          trunkTop,
          zoneBranches,
          canopyNodes,
          docTwigs,
          articleLeaves,
          clauseLeaves,
          relationArcs,
          activePathIds,
        } = layout;
        const hasPath = activePathIds.size > 0;
        const t = animTimeRef.current;
        const swayAmp = dampRef.current;

        // 1. Roots
        ctx.save();
        ctx.strokeStyle = 'rgba(79, 70, 229, 0.25)';
        ctx.lineWidth = 3;
        ctx.globalAlpha = hasPath ? 0.55 : 1;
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
        ctx.lineWidth = hasPath ? 11 : 10;
        ctx.lineCap = 'round';
        ctx.stroke();
        ctx.restore();

        // 3. Three main zone branches
        for (const b of zoneBranches) {
          const inPath = !hasPath || activePathIds.has(b.id);
          ctx.save();
          ctx.globalAlpha = inPath ? 1 : 0.22;
          ctx.beginPath();
          ctx.moveTo(trunkTop.x, trunkTop.y);
          ctx.bezierCurveTo(trunkTop.x, trunkTop.y - 65, b.x * 0.65, b.y + 65, b.x, b.y);
          ctx.strokeStyle = b.zone.color;
          ctx.lineWidth = inPath && hasPath ? 7 : 6;
          ctx.lineCap = 'round';
          ctx.stroke();
          ctx.restore();
        }

        // 4. Secondary relation arcs (only when a document is selected)
        for (const arc of relationArcs) {
          ctx.save();
          ctx.setLineDash([5, 5]);
          ctx.beginPath();
          ctx.moveTo(arc.fromX, arc.fromY);
          ctx.quadraticCurveTo((arc.fromX + arc.toX) / 2, Math.min(arc.fromY, arc.toY) - 65, arc.toX, arc.toY);
          ctx.strokeStyle = 'rgba(99, 102, 241, 0.55)';
          ctx.lineWidth = 1.6;
          ctx.stroke();
          ctx.restore();
        }

        // 5. Sub-branches & canopy nodes with gentle sway
        for (const n of canopyNodes) {
          const inPath = !hasPath || activePathIds.has(n.id);
          const swayX = Math.sin(t * 1.1 + n.phase) * 3.5 * swayAmp;
          const swayY = Math.cos(t * 0.9 + n.phase) * 2.5 * swayAmp;
          const nx = n.x + swayX;
          const ny = n.y + swayY;

          ctx.save();
          ctx.globalAlpha = inPath ? 1 : 0.22;
          ctx.beginPath();
          ctx.moveTo(n.parentBranchX, n.parentBranchY);
          ctx.quadraticCurveTo((n.parentBranchX + nx) / 2, n.parentBranchY - 45, nx, ny);
          ctx.strokeStyle = n.color;
          ctx.lineWidth = inPath && hasPath ? 3 : 1.6;
          ctx.stroke();

          ctx.beginPath();
          ctx.arc(nx, ny, n.radius, 0, Math.PI * 2);
          ctx.fillStyle = n.color;
          ctx.fill();
          ctx.lineWidth = inPath && hasPath ? 3 : 2;
          ctx.strokeStyle = '#FFFFFF';
          ctx.stroke();

          if (inPath) {
            const short = n.label.length > 22 ? `${n.label.slice(0, 20)}…` : n.label;
            const labelText = `${short} (${n.memberCount})`;
            ctx.font = '600 10.5px Inter, sans-serif';
            const lw = ctx.measureText(labelText).width;
            const ly = ny - n.radius - 13;
            ctx.fillStyle = 'rgba(255,255,255,0.93)';
            ctx.beginPath();
            ctx.roundRect(nx - lw / 2 - 6, ly - 9, lw + 12, 18, 5);
            ctx.fill();
            ctx.fillStyle = '#0F172A';
            ctx.textAlign = 'center';
            ctx.textBaseline = 'middle';
            ctx.fillText(labelText, nx, ly);
          }
          ctx.restore();
        }

        // 6. Document twigs + Article & Clause leaves
        const drawLeaves = (arr, showLabels) => {
          for (const item of arr) {
            const inPath = !hasPath || activePathIds.has(item.id);
            const sx = item.x + Math.sin(t * 1.4 + item.phase) * 2.2 * swayAmp;
            const sy = item.y + Math.cos(t * 1.2 + item.phase) * 1.8 * swayAmp;
            ctx.save();
            ctx.globalAlpha = inPath ? 1 : 0.35;
            ctx.beginPath();
            ctx.moveTo(item.parentX, item.parentY);
            ctx.lineTo(sx, sy);
            ctx.strokeStyle = item.color;
            ctx.lineWidth = inPath ? 2.2 : 1.2;
            ctx.stroke();

            ctx.beginPath();
            ctx.arc(sx, sy, item.radius, 0, Math.PI * 2);
            ctx.fillStyle = item.kind === 'document' ? '#FFFFFF' : item.color;
            ctx.fill();
            ctx.lineWidth = 2;
            ctx.strokeStyle = item.kind === 'document' ? item.color : '#FFFFFF';
            ctx.stroke();

            if (showLabels && (inPath || cam.scale >= 1.0)) {
              const txt = item.label.length > 20 ? `${item.label.slice(0, 18)}…` : item.label;
              ctx.font = '600 9.5px Inter, sans-serif';
              ctx.fillStyle = '#0F172A';
              ctx.textAlign = 'center';
              ctx.fillText(txt, sx, sy - item.radius - 6);
            }
            ctx.restore();
          }
        };

        drawLeaves(docTwigs, true);
        drawLeaves(articleLeaves, true);
        drawLeaves(clauseLeaves, cam.scale >= 1.2);

        // 7. Zone Branch Badges & Root Card
        for (const b of zoneBranches) {
          const inPath = !hasPath || activePathIds.has(b.id);
          ctx.save();
          ctx.globalAlpha = inPath ? 1 : 0.28;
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
  }, [layout, isMotionPaused]);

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
      if (hit) {
        if (hit.kind === 'shelf' || hit.kind === 'overflow_parent') {
          onSelectShelf?.(hit.id);
        } else if (hit.kind === 'document') {
          onSelectDocById?.(hit.vbplId);
        } else if (hit.kind === 'article' || hit.kind === 'clause') {
          onSelectProvision?.(hit.provision);
        }
      }
    }
    dragRef.current.active = false;
  };

  const handleWheel = (e) => {
    e.preventDefault();
    const factor = e.deltaY < 0 ? 1.1 : 0.9;
    const next = Math.min(2.4, Math.max(0.28, cameraRef.current.scale * factor));
    cameraRef.current.scale = next;
    setZoomScale(next);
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
            {hoveredNode.kind === 'overflow_parent'
              ? 'Kệ cha'
              : hoveredNode.kind === 'document'
                ? 'Văn bản'
                : hoveredNode.kind === 'article'
                  ? 'Điều'
                  : hoveredNode.kind === 'clause'
                    ? 'Khoản'
                    : 'Kệ chủ đề'}
          </span>
          <p className="mt-1 text-xs font-semibold text-slate-900">{hoveredNode.label}</p>
        </div>
      )}

      <div className="absolute right-4 bottom-4 z-10 flex items-center gap-1.5 rounded-xl border border-slate-200 bg-white/95 p-1.5 shadow-xs backdrop-blur-xs">
        <button
          type="button"
          onClick={() => {
            const next = Math.min(2.4, cameraRef.current.scale * 1.18);
            cameraRef.current.scale = next;
            setZoomScale(next);
          }}
          className="rounded-lg p-2 text-slate-600 hover:bg-slate-100 hover:text-slate-900"
          aria-label="Phóng to cây"
        >
          <ZoomIn className="h-4 w-4" />
        </button>
        <button
          type="button"
          onClick={() => {
            const next = Math.max(0.28, cameraRef.current.scale * 0.84);
            cameraRef.current.scale = next;
            setZoomScale(next);
          }}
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
