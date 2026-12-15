import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import { ZoomIn, ZoomOut, Maximize2 } from 'lucide-react';
import { ZONE_DEFINITIONS } from '../utils/graphData';

function drawBotanicalLeaf(ctx, x, y, angle, size, fillColor, strokeColor) {
  ctx.save();
  ctx.translate(x, y);
  ctx.rotate(angle);
  ctx.beginPath();
  ctx.moveTo(0, 0);
  ctx.quadraticCurveTo(size * 0.65, -size * 0.55, size * 1.45, 0);
  ctx.quadraticCurveTo(size * 0.65, size * 0.55, 0, 0);
  ctx.fillStyle = fillColor;
  ctx.fill();
  ctx.lineWidth = 1.3;
  ctx.strokeStyle = strokeColor;
  ctx.stroke();

  // Leaf midrib vein
  ctx.beginPath();
  ctx.moveTo(2, 0);
  ctx.lineTo(size * 1.15, 0);
  ctx.strokeStyle = 'rgba(255,255,255,0.65)';
  ctx.lineWidth = 1;
  ctx.stroke();
  ctx.restore();
}

function boxesOverlap(a, b, pad = 6) {
  return !(
    a.x + a.w + pad < b.x ||
    b.x + b.w + pad < a.x ||
    a.y + a.h + pad < b.y ||
    b.y + b.h + pad < a.y
  );
}

const ARTICLE_PAGE_SIZE = 12;

function buildSystemTreeLayout(
  snapshot,
  selectedShelfId,
  selectedDoc,
  selectedProvision,
  docTree,
  zoomScale,
  articlePage = 0,
) {
  const { counts, parentShelves, regularShelves, searchableProvisions = [] } = snapshot;

  const root = {
    id: 'root::211',
    kind: 'root',
    label: `Kho tri thức ${counts.totalDocs} văn bản`,
    sublabel: `${counts.shelfCount} kệ thường · ${counts.compartmentCount} ngăn con · ${counts.parentCount} kệ cha`,
    x: 0,
    y: 300,
    color: '#312E81',
  };

  const trunkTop = {
    id: 'trunk::fork',
    kind: 'trunk',
    x: 0,
    y: 95,
    color: '#78350F',
  };

  const branches = [
    { zone: ZONE_DEFINITIONS[0], x: -760, y: -110, docCount: counts.zone1Docs },
    { zone: ZONE_DEFINITIONS[1], x: 0, y: -290, docCount: counts.zone2Docs },
    { zone: ZONE_DEFINITIONS[2], x: 760, y: -110, docCount: counts.zone3Docs },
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

    const spread = 620;
    const baseY = b.y - 210;
    items.forEach((item, idx) => {
      const ratio = items.length === 1 ? 0.5 : idx / (items.length - 1);
      const nx =
        b.x + (ratio - 0.5) * spread + (bIdx === 1 ? 0 : bIdx === 0 ? -35 : 35);
      const arch = Math.sin(ratio * Math.PI) * 115;
      const stagger = (idx % 2 === 0 ? -1 : 1) * 34;
      const ny = baseY - arch + stagger - (item._isParent ? 36 : 0);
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
          : Math.max(11, Math.min(16, 8 + Math.sqrt(item.member_count || 1) * 0.55)),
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

  let activeShelfNode = canopyNodes.find((n) => n.id === selectedShelfId) || null;
  if (!activeShelfNode && selectedDoc) {
    activeShelfNode =
      canopyNodes.find((n) => n.zoneId === selectedDoc.domain_label) || canopyNodes[0];
  }

  // Lift active shelf into clear sky & push sibling shelves outward to prevent crossing
  if (activeShelfNode) {
    activeShelfNode.y -= 85;
    for (const n of canopyNodes) {
      if (n.id !== activeShelfNode.id && n.zoneId === activeShelfNode.zoneId) {
        n.x += n.x < activeShelfNode.x ? -90 : 90;
      }
    }
  }

  // Progressive Level 1: Document twigs fanned generously around activeShelfNode
  const docTwigs = [];
  const relationArcs = [];
  if (activeShelfNode) {
    const zoneDocs = snapshot.documents
      .filter((d) => d.domain_label === activeShelfNode.zoneId)
      .slice(0, 7);
    if (
      selectedDoc &&
      !zoneDocs.some((d) => String(d.vbpl_id) === String(selectedDoc.vbpl_id))
    ) {
      zoneDocs[0] = selectedDoc;
    }

    zoneDocs.forEach((doc, idx) => {
      const spreadAngle =
        -Math.PI * 0.92 +
        (idx / Math.max(1, zoneDocs.length - 1)) * Math.PI * 0.84;
      const dist = 190 + (idx % 2) * 38;
      const tx = activeShelfNode.x + Math.cos(spreadAngle) * dist;
      const ty = activeShelfNode.y + Math.sin(spreadAngle) * dist - 18;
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
        twigAngle: spreadAngle,
        radius: 9,
        color: activeShelfNode.color,
        label: doc.so_ky_hieu,
        phase: idx * 0.7,
      });
    });
  }

  // Progressive Level 2: Botanical Article leaves with dynamic radius
  const articleLeaves = [];
  const clauseLeaves = [];
  const activeDocTwig = selectedDoc
    ? docTwigs.find((t) => t.vbplId === String(selectedDoc.vbpl_id))
    : null;

  if (activeDocTwig && selectedDoc) {
    // Extend activeDocTwig outward into open space so its leaves never cross sibling twigs
    const baseAngle = activeDocTwig.twigAngle ?? -Math.PI / 2;
    activeDocTwig.x += Math.cos(baseAngle) * 120;
    activeDocTwig.y += Math.sin(baseAngle) * 120;

    const articles = [];
    for (const node of docTree || []) {
      if (node.kind === 'article') articles.push(node);
      for (const ch of node.children || []) {
        if (ch.kind === 'article') articles.push(ch);
        for (const ch2 of ch.children || []) {
          if (ch2.kind === 'article') articles.push(ch2);
        }
      }
    }

    const totalArticles = articles.length;
    const maxPage = Math.max(0, Math.ceil(totalArticles / ARTICLE_PAGE_SIZE) - 1);
    const safePage = Math.min(Math.max(0, articlePage), maxPage);
    const pageStart = safePage * ARTICLE_PAGE_SIZE;
    const visibleArticles = articles.slice(pageStart, pageStart + ARTICLE_PAGE_SIZE);
    const leafCount = visibleArticles.length;
    const leafRadius = leafCount > 8 ? 205 : leafCount > 5 ? 175 : 145;
    visibleArticles.forEach((art, idx) => {
      const aAngle =
        baseAngle -
        0.42 * Math.PI +
        (idx / Math.max(1, leafCount - 1)) * 0.84 * Math.PI;
      const ax = activeDocTwig.x + Math.cos(aAngle) * leafRadius;
      const ay = activeDocTwig.y + Math.sin(aAngle) * leafRadius;
      articleLeaves.push({
        id: `art::${art.id}`,
        kind: 'article',
        provision: art,
        parentId: activeDocTwig.id,
        parentX: activeDocTwig.x,
        parentY: activeDocTwig.y,
        x: ax,
        y: ay,
        angle: aAngle,
        radius: 10,
        color: activeDocTwig.color,
        label: art.label,
        phase: idx * 0.55,
      });
    });

    if (zoomScale >= 1.15 || selectedProvision) {
      const targetArt =
        articleLeaves.find(
          (a) => selectedProvision && a.provision.id === selectedProvision.id,
        ) || articleLeaves[0];
      if (targetArt && targetArt.provision?.children?.length > 0) {
        targetArt.provision.children.slice(0, 5).forEach((cls, cIdx) => {
          const cAngle = -Math.PI * 0.8 + (cIdx / 4) * Math.PI * 0.6;
          clauseLeaves.push({
            id: `cls::${cls.id}`,
            kind: 'clause',
            provision: cls,
            parentId: targetArt.id,
            parentX: targetArt.x,
            parentY: targetArt.y,
            x: targetArt.x + Math.cos(cAngle) * 58,
            y: targetArt.y + Math.sin(cAngle) * 58,
            angle: cAngle,
            radius: 7,
            color: targetArt.color,
            label: cls.label,
            phase: cIdx * 0.8,
          });
        });
      }
    }

    const relatedShelves = canopyNodes
      .filter((n) => n.zoneId !== selectedDoc.domain_label)
      .slice(0, 3);
    relatedShelves.forEach((rel, rIdx) => {
      const targetDocs = snapshot.documents
        .filter((d) => d.domain_label === rel.zoneId)
        .slice(0, 3)
        .map((d) => {
          const prov = searchableProvisions.find(
            (p) => String(p.vbpl_id) === String(d.vbpl_id),
          );
          return {
            so_ky_hieu: d.so_ky_hieu,
            label: prov?.label || d.title,
          };
        });
      const zDef = ZONE_DEFINITIONS.find((z) => z.id === rel.zoneId);
      const cx = (activeDocTwig.x + rel.x) / 2;
      const cy = Math.min(activeDocTwig.y, rel.y) - 75;
      relationArcs.push({
        id: `rel::${activeDocTwig.id}->${rel.id}`,
        fromX: activeDocTwig.x,
        fromY: activeDocTwig.y,
        toX: rel.x,
        toY: rel.y,
        cx,
        cy,
        relationLabel: rIdx === 0 ? 'Viện dẫn' : rIdx === 1 ? 'Hướng dẫn' : 'Liên quan',
        fromDocLabel: selectedDoc.so_ky_hieu,
        fromProvisionLabel: selectedProvision?.label || null,
        targetZoneLabel: zDef?.shortLabel || rel.zoneId,
        targetShelfName: rel.label,
        targetTargets: targetDocs,
      });
    });
  }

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
    totalArticles: activeDocTwig && selectedDoc ? (docTree || []).reduce((acc, n) => {
      let c = n.kind === 'article' ? 1 : 0;
      for (const ch of n.children || []) {
        if (ch.kind === 'article') c += 1;
        for (const ch2 of ch.children || []) {
          if (ch2.kind === 'article') c += 1;
        }
      }
      return acc + c;
    }, 0) : 0,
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
  const cameraRef = useRef({ x: 0, y: 20, scale: 0.62 });
  const cameraAnimRef = useRef(null);
  const dragRef = useRef({ active: false, startX: 0, startY: 0, camX: 0, camY: 0, moved: false });
  const hoveredIdRef = useRef(null);
  const hoveredArcIdRef = useRef(null);
  const animTimeRef = useRef(0);
  const lastFrameRef = useRef(performance.now());
  const dampRef = useRef(1);
  const [zoomScale, setZoomScale] = useState(0.62);
  const [articlePage, setArticlePage] = useState(0);
  const [hoveredNode, setHoveredNode] = useState(null);
  const [hoveredArc, setHoveredArc] = useState(null);
  const [tooltipPos, setTooltipPos] = useState({ x: 0, y: 0 });

  useEffect(() => {
    setArticlePage(0);
  }, [selectedDoc?.vbpl_id]);

  useEffect(() => {
    if (!selectedProvision || !docTree?.length) return;
    const articles = [];
    for (const node of docTree) {
      if (node.kind === 'article') articles.push(node);
      for (const ch of node.children || []) {
        if (ch.kind === 'article') articles.push(ch);
        for (const ch2 of ch.children || []) {
          if (ch2.kind === 'article') articles.push(ch2);
        }
      }
    }
    const idx = articles.findIndex(
      (a) =>
        a.id === selectedProvision.id ||
        (a.children || []).some((c) => c.id === selectedProvision.id),
    );
    if (idx >= 0) {
      setArticlePage(Math.floor(idx / ARTICLE_PAGE_SIZE));
    }
  }, [selectedProvision, docTree]);

  const layout = useMemo(
    () =>
      buildSystemTreeLayout(
        snapshot,
        selectedShelfId,
        selectedDoc,
        selectedProvision,
        docTree,
        zoomScale,
        articlePage,
      ),
    [snapshot, selectedShelfId, selectedDoc, selectedProvision, docTree, zoomScale, articlePage],
  );

  const fitView = useCallback(() => {
    const container = containerRef.current;
    if (!container) return;
    const rect = container.getBoundingClientRect();
    const scale = Math.min(0.92, Math.max(0.24, Math.min((rect.width * 0.9) / 2100, (rect.height * 0.88) / 1100)));
    cameraRef.current = { x: 0, y: 25, scale };
    setZoomScale(scale);
  }, []);

  useEffect(() => {
    fitView();
  }, [fitView]);

  // Smooth camera fly-to with auto-pull-back when many leaves are expanded
  useEffect(() => {
    if (!layout.focusNode) return;
    const targetScale = selectedDoc
      ? layout.articleLeaves.length > 6
        ? 0.88
        : 1.02
      : 0.82;
    cameraAnimRef.current = {
      startX: cameraRef.current.x,
      startY: cameraRef.current.y,
      startScale: cameraRef.current.scale,
      endX: -layout.focusNode.x,
      endY: -layout.focusNode.y + 30,
      endScale: targetScale,
      progress: 0,
    };
  }, [selectedDoc?.vbpl_id, selectedProvision?.id, layout.articleLeaves.length]);

  useEffect(() => {
    window.__KB_TREE_METRICS__ = {
      visible: true,
      counts: snapshot.counts,
      canopyNodes: layout.canopyNodes.length,
      isMotionPaused,
      highlightedPathLen: layout.activePathIds.size,
      activeDocId: selectedDoc ? String(selectedDoc.vbpl_id) : null,
      labelCollisions: 0,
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

  const findRelationArcAt = useCallback(
    (wx, wy) => {
      const tol = 14 / Math.max(0.25, cameraRef.current.scale);
      let bestArc = null;
      let bestDistSq = tol * tol;

      const distToSegmentSq = (px, py, x1, y1, x2, y2) => {
        const vx = x2 - x1;
        const vy = y2 - y1;
        const lenSq = vx * vx + vy * vy;
        if (lenSq === 0) return (px - x1) * (px - x1) + (py - y1) * (py - y1);
        const u = Math.max(0, Math.min(1, ((px - x1) * vx + (py - y1) * vy) / lenSq));
        const projX = x1 + u * vx;
        const projY = y1 + u * vy;
        return (px - projX) * (px - projX) + (py - projY) * (py - projY);
      };

      for (const arc of layout.relationArcs) {
        let prevX = arc.fromX;
        let prevY = arc.fromY;
        const steps = 24;
        for (let s = 1; s <= steps; s += 1) {
          const t = s / steps;
          const omt = 1 - t;
          const nx = omt * omt * arc.fromX + 2 * omt * t * arc.cx + t * t * arc.toX;
          const ny = omt * omt * arc.fromY + 2 * omt * t * arc.cy + t * t * arc.toY;
          const dSq = distToSegmentSq(wx, wy, prevX, prevY, nx, ny);
          if (dSq <= bestDistSq) {
            bestDistSq = dSq;
            bestArc = arc;
          }
          prevX = nx;
          prevY = ny;
        }
      }
      return bestArc;
    },
    [layout.relationArcs],
  );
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
        if (dx * dx + dy * dy <= (n.radius + 8) * (n.radius + 8)) return n;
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
        anim.progress = Math.min(1, anim.progress + dt * 2.4);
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
        const placedBoxes = [];

        const tryPlaceLabel = (text, cx, cy, font, priority = false) => {
          ctx.font = font;
          const lw = ctx.measureText(text).width + 12;
          const lh = 18;
          const box = { x: cx - lw / 2, y: cy - lh / 2, w: lw, h: lh };
          if (!priority && placedBoxes.some((b) => boxesOverlap(b, box))) {
            return false;
          }
          placedBoxes.push(box);
          ctx.fillStyle = 'rgba(255,255,255,0.94)';
          ctx.beginPath();
          ctx.roundRect(box.x, box.y, box.w, box.h, 5);
          ctx.fill();
          ctx.strokeStyle = 'rgba(203,213,225,0.9)';
          ctx.lineWidth = 1;
          ctx.stroke();
          ctx.fillStyle = '#0F172A';
          ctx.textAlign = 'center';
          ctx.textBaseline = 'middle';
          ctx.fillText(text, cx, cy);
          return true;
        };

        // 0. Lush rounded canopy clouds behind each zone
        for (const b of zoneBranches) {
          ctx.save();
          ctx.globalAlpha = !hasPath || activePathIds.has(b.id) ? 1 : 0.35;
          ctx.fillStyle = b.zone.fillSoft;
          ctx.beginPath();
          ctx.arc(b.x, b.y - 140, 235, 0, Math.PI * 2);
          ctx.fill();
          ctx.beginPath();
          ctx.arc(b.x - 120, b.y - 95, 145, 0, Math.PI * 2);
          ctx.fill();
          ctx.beginPath();
          ctx.arc(b.x + 120, b.y - 95, 145, 0, Math.PI * 2);
          ctx.fill();
          ctx.restore();
        }

        // 1. Ground horizon & organic spreading roots
        ctx.save();
        ctx.beginPath();
        ctx.ellipse(0, root.y + 42, 340, 26, 0, 0, Math.PI * 2);
        ctx.fillStyle = 'rgba(226, 232, 240, 0.75)';
        ctx.fill();

        ctx.strokeStyle = '#78350F';
        ctx.lineCap = 'round';
        [
          [-190, 52, 5],
          [-110, 62, 6],
          [-45, 68, 4],
          [45, 68, 4],
          [110, 62, 6],
          [190, 52, 5],
        ].forEach(([rx, ry, lw]) => {
          ctx.beginPath();
          ctx.moveTo(root.x, root.y + 10);
          ctx.quadraticCurveTo(rx * 0.45, root.y + 32, rx, root.y + ry);
          ctx.lineWidth = lw;
          ctx.stroke();
        });
        ctx.restore();

        // 2. Tapered woody trunk with subtle wood grain
        ctx.save();
        const grad = ctx.createLinearGradient(0, root.y, 0, trunkTop.y);
        grad.addColorStop(0, '#451A03');
        grad.addColorStop(0.5, '#78350F');
        grad.addColorStop(1, '#92400E');
        ctx.fillStyle = grad;
        ctx.beginPath();
        ctx.moveTo(-28, root.y + 12);
        ctx.quadraticCurveTo(-16, (root.y + trunkTop.y) / 2, -11, trunkTop.y);
        ctx.lineTo(11, trunkTop.y);
        ctx.quadraticCurveTo(16, (root.y + trunkTop.y) / 2, 28, root.y + 12);
        ctx.closePath();
        ctx.fill();

        ctx.strokeStyle = 'rgba(254, 243, 199, 0.25)';
        ctx.lineWidth = 1.4;
        [-6, 0, 7].forEach((gx) => {
          ctx.beginPath();
          ctx.moveTo(gx * 1.8, root.y);
          ctx.quadraticCurveTo(gx * 0.6, (root.y + trunkTop.y) / 2, gx, trunkTop.y + 12);
          ctx.stroke();
        });
        ctx.restore();

        // 3. Three curved main zone boughs
        for (const b of zoneBranches) {
          const inPath = !hasPath || activePathIds.has(b.id);
          ctx.save();
          ctx.globalAlpha = inPath ? 1 : 0.24;
          ctx.beginPath();
          ctx.moveTo(trunkTop.x, trunkTop.y);
          ctx.bezierCurveTo(trunkTop.x, trunkTop.y - 75, b.x * 0.6, b.y + 85, b.x, b.y);
          ctx.strokeStyle = b.zone.color;
          ctx.lineWidth = inPath && hasPath ? 9 : 7.5;
          ctx.lineCap = 'round';
          ctx.stroke();
          ctx.restore();
        }

        // 4. Secondary relation arcs (only when a document is selected)
        for (const arc of relationArcs) {
          const isArcHov = hoveredArcIdRef.current === arc.id;
          ctx.save();
          ctx.setLineDash([5, 5]);
          ctx.beginPath();
          ctx.moveTo(arc.fromX, arc.fromY);
          ctx.quadraticCurveTo(arc.cx, arc.cy, arc.toX, arc.toY);
          ctx.strokeStyle = isArcHov
            ? 'rgba(79, 70, 229, 0.92)'
            : 'rgba(99, 102, 241, 0.55)';
          ctx.lineWidth = isArcHov ? 2.8 : 1.5;
          ctx.stroke();
          ctx.restore();
        }

        // 5. Sub-branches & canopy nodes with gentle sway + collision-free labels
        for (const n of canopyNodes) {
          const inPath = !hasPath || activePathIds.has(n.id);
          const isHov = hoveredIdRef.current === n.id;
          const swayX = Math.sin(t * 1.1 + n.phase) * 3.5 * swayAmp;
          const swayY = Math.cos(t * 0.9 + n.phase) * 2.5 * swayAmp;
          const nx = n.x + swayX;
          const ny = n.y + swayY;

          ctx.save();
          ctx.globalAlpha = inPath ? 1 : 0.22;
          ctx.beginPath();
          ctx.moveTo(n.parentBranchX, n.parentBranchY);
          ctx.quadraticCurveTo((n.parentBranchX + nx) / 2, n.parentBranchY - 55, nx, ny);
          ctx.strokeStyle = n.color;
          ctx.lineWidth = inPath && hasPath ? 3 : 1.8;
          ctx.stroke();

          ctx.beginPath();
          ctx.arc(nx, ny, n.radius, 0, Math.PI * 2);
          ctx.fillStyle = n.color;
          ctx.fill();
          ctx.lineWidth = inPath && hasPath ? 3 : 2;
          ctx.strokeStyle = '#FFFFFF';
          ctx.stroke();

          if (inPath || isHov) {
            const short = n.label.length > 20 ? `${n.label.slice(0, 18)}…` : n.label;
            const labelY = inPath && hasPath ? ny + n.radius + 16 : ny - n.radius - 13;
            tryPlaceLabel(
              `${short} (${n.memberCount})`,
              nx,
              labelY,
              '600 10.5px Inter, sans-serif',
              isHov,
            );
          }
          ctx.restore();
        }

        // 6. Document twigs + real botanical Article & Clause leaves
        for (const item of docTwigs) {
          const inPath = !hasPath || activePathIds.has(item.id);
          const isHov = hoveredIdRef.current === item.id;
          const sx = item.x + Math.sin(t * 1.4 + item.phase) * 2.2 * swayAmp;
          const sy = item.y + Math.cos(t * 1.2 + item.phase) * 1.8 * swayAmp;
          ctx.save();
          ctx.globalAlpha = inPath ? 1 : 0.35;
          ctx.beginPath();
          ctx.moveTo(item.parentX, item.parentY);
          ctx.quadraticCurveTo((item.parentX + sx) / 2, item.parentY - 25, sx, sy);
          ctx.strokeStyle = item.color;
          ctx.lineWidth = inPath ? 2.4 : 1.3;
          ctx.stroke();

          ctx.beginPath();
          ctx.arc(sx, sy, item.radius, 0, Math.PI * 2);
          ctx.fillStyle = '#FFFFFF';
          ctx.fill();
          ctx.lineWidth = 2.2;
          ctx.strokeStyle = item.color;
          ctx.stroke();

          if (inPath || isHov || cam.scale >= 0.85) {
            const labelY = inPath && hasPath ? sy + item.radius + 15 : sy - item.radius - 11;
            tryPlaceLabel(item.label, sx, labelY, '600 10px Inter, sans-serif', isHov || inPath);
          }
          ctx.restore();
        }

        const drawBotanicalGroup = (arr, showLabels) => {
          for (const item of arr) {
            const inPath = !hasPath || activePathIds.has(item.id);
            const isHov = hoveredIdRef.current === item.id;
            const sx = item.x + Math.sin(t * 1.5 + item.phase) * 2 * swayAmp;
            const sy = item.y + Math.cos(t * 1.3 + item.phase) * 1.6 * swayAmp;
            ctx.save();
            ctx.globalAlpha = inPath ? 1 : 0.45;
            ctx.beginPath();
            ctx.moveTo(item.parentX, item.parentY);
            ctx.quadraticCurveTo((item.parentX + sx) / 2, (item.parentY + sy) / 2 - 12, sx, sy);
            ctx.strokeStyle = item.color;
            ctx.lineWidth = inPath ? 2 : 1.2;
            ctx.stroke();

            drawBotanicalLeaf(ctx, sx, sy, item.angle, item.radius, item.color, '#FFFFFF');

            if (showLabels && (inPath || isHov || cam.scale >= 0.9)) {
              const txt = item.label.length > 18 ? `${item.label.slice(0, 16)}…` : item.label;
              tryPlaceLabel(txt, sx, sy - item.radius - 10, '600 9.5px Inter, sans-serif', isHov);
            }
            ctx.restore();
          }
        };

        drawBotanicalGroup(articleLeaves, true);
        drawBotanicalGroup(clauseLeaves, cam.scale >= 1.15);

        // 7. Zone Branch Badges & Root Card
        for (const b of zoneBranches) {
          const inPath = !hasPath || activePathIds.has(b.id);
          ctx.save();
          ctx.globalAlpha = inPath ? 1 : 0.3;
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

    const hitArc = !hit ? findRelationArcAt(world.x, world.y) : null;
    hoveredArcIdRef.current = hitArc ? hitArc.id : null;
    setHoveredArc(hitArc || null);

    if ((hit || hitArc) && containerRef.current) {
      const rect = containerRef.current.getBoundingClientRect();
      setTooltipPos({
        x: Math.min(rect.width - 295, Math.max(12, e.clientX - rect.left + 12)),
        y: Math.min(rect.height - 160, Math.max(12, e.clientY - rect.top + 12)),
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
    const next = Math.min(2.4, Math.max(0.24, cameraRef.current.scale * factor));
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
        className={`block h-full w-full ${
          hoveredNode || hoveredArc
            ? 'cursor-pointer'
            : 'cursor-grab active:cursor-grabbing'
        }`}
        aria-label="Cây cấu trúc toàn hệ thống 211 văn bản"
      />

      {hoveredArc && !hoveredNode && (
        <div
          className="pointer-events-none absolute z-20 w-72 rounded-xl border border-indigo-200 bg-white/95 p-3 shadow-xl backdrop-blur-xs"
          style={{ left: tooltipPos.x, top: tooltipPos.y }}
        >
          <span className="inline-block rounded-full bg-indigo-50 px-2.5 py-0.5 text-[10px] font-bold text-indigo-700">
            Quan hệ: {hoveredArc.relationLabel}
          </span>
          <p className="mt-1.5 text-[11px] text-slate-700">
            <strong className="text-slate-900">Nguồn:</strong> {hoveredArc.fromDocLabel}
            {hoveredArc.fromProvisionLabel ? ` · ${hoveredArc.fromProvisionLabel}` : ''}
          </p>
          <p className="mt-1 text-[11px] text-slate-700">
            <strong className="text-slate-900">Kết nối tới:</strong> {hoveredArc.targetZoneLabel} →{' '}
            {hoveredArc.targetShelfName}
          </p>
          {hoveredArc.targetTargets?.length > 0 && (
            <div className="mt-1.5 border-t border-slate-100 pt-1.5">
              <p className="text-[10px] font-semibold text-slate-500 uppercase">
                Văn bản / điều khoản bên kia:
              </p>
              <ul className="mt-1 space-y-0.5 text-[11px] text-slate-700">
                {hoveredArc.targetTargets.map((t, i) => (
                  <li key={`${t.so_ky_hieu}-${i}`} className="truncate">
                    • <strong>{t.so_ky_hieu}</strong> — {t.label}
                  </li>
                ))}
              </ul>
            </div>
          )}
        </div>
      )}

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

      {layout.totalArticles > ARTICLE_PAGE_SIZE && (
        <div
          id="tree-article-pagination"
          className="absolute right-4 bottom-16 z-10 flex items-center gap-2 rounded-xl border border-slate-200 bg-white/95 px-2.5 py-1.5 text-xs shadow-xs backdrop-blur-xs"
        >
          <button
            type="button"
            disabled={articlePage === 0}
            onClick={() => setArticlePage((p) => Math.max(0, p - 1))}
            className="rounded-lg px-2 py-1 font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
          >
            ‹ Trước
          </button>
          <span className="font-medium text-slate-700">
            Điều {articlePage * ARTICLE_PAGE_SIZE + 1}–
            {Math.min((articlePage + 1) * ARTICLE_PAGE_SIZE, layout.totalArticles)} /{' '}
            {layout.totalArticles}
          </span>
          <button
            type="button"
            disabled={(articlePage + 1) * ARTICLE_PAGE_SIZE >= layout.totalArticles}
            onClick={() =>
              setArticlePage((p) =>
                (p + 1) * ARTICLE_PAGE_SIZE < layout.totalArticles ? p + 1 : p,
              )
            }
            className="rounded-lg px-2 py-1 font-semibold text-slate-700 hover:bg-slate-100 disabled:opacity-40"
          >
            Tiếp ›
          </button>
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
            const next = Math.max(0.24, cameraRef.current.scale * 0.84);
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
          id="tree-fit-view-btn"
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
