import { normalizeVi } from './textUtils';

export const ZONE_DEFINITIONS = [
  {
    id: '1. Bản quyền / SHTT / phần mềm',
    shortLabel: 'Bản quyền & SHTT',
    code: 'Vùng 1',
    color: '#2563EB',
    colorDark: '#1D4ED8',
    fillSoft: 'rgba(37, 99, 235, 0.08)',
    borderSoft: 'rgba(37, 99, 235, 0.28)',
    glow: 'rgba(37, 99, 235, 0.32)',
    badgeBg: 'bg-blue-50 text-blue-700 border-blue-200',
    dotClass: 'bg-blue-600',
    center: { x: -520, y: -220 },
  },
  {
    id: '2. Hợp đồng / dân sự / thương mại / tranh chấp',
    shortLabel: 'Hợp đồng & Thương mại',
    code: 'Vùng 2',
    color: '#059669',
    colorDark: '#047857',
    fillSoft: 'rgba(5, 150, 105, 0.08)',
    borderSoft: 'rgba(5, 150, 105, 0.28)',
    glow: 'rgba(5, 150, 105, 0.32)',
    badgeBg: 'bg-emerald-50 text-emerald-700 border-emerald-200',
    dotClass: 'bg-emerald-600',
    center: { x: 520, y: -220 },
  },
  {
    id: '3. Công nghệ / giao dịch điện tử / dữ liệu',
    shortLabel: 'Công nghệ & Dữ liệu',
    code: 'Vùng 3',
    color: '#D97706',
    colorDark: '#B45309',
    fillSoft: 'rgba(217, 119, 6, 0.09)',
    borderSoft: 'rgba(217, 119, 6, 0.30)',
    glow: 'rgba(217, 119, 6, 0.32)',
    badgeBg: 'bg-amber-50 text-amber-800 border-amber-200',
    dotClass: 'bg-amber-600',
    center: { x: 0, y: 390 },
  },
];

export const ZONE_BY_ID = Object.fromEntries(
  ZONE_DEFINITIONS.map((z) => [z.id, z]),
);

function hashString(str) {
  let h = 2166136261;
  for (let i = 0; i < str.length; i += 1) {
    h ^= str.charCodeAt(i);
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

const clusterDetailCache = new Map();
const docTextCache = new Map();

export async function loadKnowledgeSnapshot({ bustCache = false } = {}) {
  const t0 = performance.now();
  const suffix = bustCache ? `?t=${Date.now()}` : '';
  const fetchOpts = bustCache ? { cache: 'no-store' } : {};

  const [indexRes, stage4Res, backlogRes, searchRes] = await Promise.all([
    fetch(`/data/index.json${suffix}`, fetchOpts),
    fetch(`/data/stage4_report.json${suffix}`, fetchOpts),
    fetch(`/data/backlog.json${suffix}`, fetchOpts),
    fetch(`/data/search_index.json${suffix}`, fetchOpts),
  ]);

  if (!indexRes.ok) {
    throw new Error(`Không thể tải /data/index.json (${indexRes.status})`);
  }
  if (!stage4Res.ok) {
    throw new Error(`Không thể tải /data/stage4_report.json (${stage4Res.status})`);
  }

  const [indexData, stage4Data, backlogData, searchIndexRaw] =
    await Promise.all([
      indexRes.json(),
      stage4Res.json(),
      backlogRes.ok ? backlogRes.json() : Promise.resolve({ total: 24, items: [] }),
      searchRes.ok ? searchRes.json() : Promise.resolve([]),
    ]);

  const clusters = Array.isArray(indexData.clusters) ? indexData.clusters : [];
  const documents = Array.isArray(indexData.documents) ? indexData.documents : [];
  const zoneCounts = indexData.summary?.zone_counts || {};

  const parentShelves = clusters.filter((c) => c.level === 'overflow_parent');
  const regularShelves = clusters.filter((c) => c.level === 'shelf');
  const compartments = clusters.filter((c) => c.level === 'compartment');

  const top12ShelfIds = new Set(
    [...regularShelves]
      .sort((a, b) => (b.member_count || 0) - (a.member_count || 0))
      .slice(0, 12)
      .map((s) => s.cluster_id),
  );

  const clusterById = Object.fromEntries(clusters.map((c) => [c.cluster_id, c]));
  const docById = Object.fromEntries(
    documents.map((d) => [String(d.vbpl_id), d]),
  );

  // Pre-normalize searchable fields once for instant có dấu & không dấu search
  const searchableClusters = clusters.map((c) => ({
    ...c,
    _normName: normalizeVi(c.topic_name),
  }));

  const searchableDocs = documents.map((d) => ({
    ...d,
    _normSo: normalizeVi(d.so_ky_hieu),
    _normTitle: normalizeVi(d.title),
  }));

  const searchableProvisions = (Array.isArray(searchIndexRaw) ? searchIndexRaw : []).map(
    (p) => ({
      ...p,
      _normText: normalizeVi(
        `${p.so_ky_hieu || ''} ${p.label || ''} ${p.topic_name || ''} ${p.excerpt || ''}`,
      ),
    }),
  );

  const counts = {
    totalDocs: documents.length,
    zone1Docs: zoneCounts['1. Bản quyền / SHTT / phần mềm'] ?? 0,
    zone2Docs: zoneCounts['2. Hợp đồng / dân sự / thương mại / tranh chấp'] ?? 0,
    zone3Docs: zoneCounts['3. Công nghệ / giao dịch điện tử / dữ liệu'] ?? 0,
    shelfCount: regularShelves.length,
    compartmentCount: compartments.length,
    parentCount: parentShelves.length,
    backlogCount: stage4Data?.scope?.backlog_ids ?? backlogData?.total ?? 24,
    backlogOverlap: stage4Data?.scope?.backlog_overlap ?? 0,
  };

  const dataSource =
    indexRes.headers.get('X-KB-Data-Source') || 'snapshot-fallback';

  return {
    snapshotAt: indexData.snapshot_at,
    dataSource,
    loadedAt: new Date().toISOString(),
    counts,
    documents,
    docById,
    clusters,
    parentShelves,
    regularShelves,
    compartments,
    top12ShelfIds,
    clusterById,
    backlogItems: backlogData?.items || [],
    searchableClusters,
    searchableDocs,
    searchableProvisions,
    loadMs: Math.round(performance.now() - t0),
  };
}

export async function fetchClusterDetail(clusterId) {
  if (!clusterId) return null;
  if (clusterDetailCache.has(clusterId)) {
    return clusterDetailCache.get(clusterId);
  }
  const res = await fetch(`/data/clusters/${encodeURIComponent(clusterId)}.json`);
  if (!res.ok) {
    throw new Error(`Không thể tải chi tiết kệ ${clusterId}`);
  }
  const data = await res.json();
  clusterDetailCache.set(clusterId, data);
  return data;
}

export async function fetchDocumentText(vbplId) {
  const key = String(vbplId);
  if (docTextCache.has(key)) {
    return docTextCache.get(key);
  }
  const res = await fetch(`/data/doc-text?vbpl_id=${encodeURIComponent(key)}`);
  if (!res.ok) {
    throw new Error(`Không thể tải toàn văn văn bản ${key}`);
  }
  const data = await res.json();
  docTextCache.set(key, data);
  return data;
}

export function searchKnowledgeBase(snapshot, query) {
  const qNorm = normalizeVi(query);
  if (!qNorm || qNorm.length < 2 || !snapshot) {
    return { shelves: [], documents: [], provisions: [], total: 0 };
  }

  const shelves = [];
  for (const c of snapshot.searchableClusters) {
    if (c._normName.includes(qNorm)) {
      shelves.push(c);
      if (shelves.length >= 6) break;
    }
  }

  const documents = [];
  for (const d of snapshot.searchableDocs) {
    if (d._normSo.includes(qNorm) || d._normTitle.includes(qNorm)) {
      documents.push(d);
      if (documents.length >= 6) break;
    }
  }

  const explicitArts = new Set();
  for (const m of qNorm.matchAll(/(?:dieu|article)\s+(\d+[a-z]?)/g)) {
    explicitArts.add(`dieu ${m[1]}`);
  }
  const keepIntro = explicitArts.has('dieu 1') || ['pham vi', 'dieu chinh', 'doi tuong ap dung', 'giai thich tu ngu'].some((c) => qNorm.includes(c));

  const kws = qNorm.split(/\s+/).filter((t) => t.length >= 2);
  const matchedProvs = [];
  for (const p of snapshot.searchableProvisions) {
    if (p._normText.includes(qNorm)) {
      const m = p._normText.match(/dieu\s+\d+[a-z]?/);
      const art = m ? m[0] : '';
      let rankScore = 1.0;
      if (art === 'dieu 1' && !keepIntro) rankScore *= 0.70;
      if (art && explicitArts.has(art)) rankScore += 2.0;
      if (kws.length > 0) {
        const hitRatio = kws.filter((kw) => p._normText.includes(kw)).length / kws.length;
        rankScore += 0.004 * hitRatio;
      }
      matchedProvs.push({ p, rankScore });
    }
  }
  matchedProvs.sort((a, b) => b.rankScore - a.rankScore);
  const provisions = matchedProvs.slice(0, 8).map((x) => x.p);

  return {
    shelves,
    documents,
    provisions,
    total: shelves.length + documents.length + provisions.length,
  };
}

export async function searchKnowledgeBaseLive(query) {
  const q = String(query || '').trim();
  if (!q) return null;
  const res = await fetch(`/api/search?q=${encodeURIComponent(q)}`);
  if (!res.ok) {
    throw new Error(`Tìm kiếm trực tiếp thất bại (${res.status})`);
  }
  return res.json();
}

export function buildGraphModel(
  snapshot,
  { mode = 'overview', activeZone = 'all', expandedParentIds = new Set() },
) {
  const { parentShelves, regularShelves, clusterById } = snapshot;

  const nodes = [];
  const edges = [];
  const nodeById = new Map();

  const zonesToRender =
    activeZone === 'all'
      ? ZONE_DEFINITIONS
      : ZONE_DEFINITIONS.filter((z) => z.id === activeZone);

  for (const zone of zonesToRender) {
    const zNode = {
      id: `zone::${zone.id}`,
      kind: 'zone',
      zoneId: zone.id,
      label: zone.shortLabel,
      code: zone.code,
      color: zone.color,
      baseX: zone.center.x,
      baseY: zone.center.y,
      x: zone.center.x,
      y: zone.center.y,
      radius: 42,
      phase: (hashString(zone.id) % 628) / 100,
      amp: 2.5,
      speed: 0.75,
      docCount:
        zone.id === '1. Bản quyền / SHTT / phần mềm'
          ? snapshot.counts.zone1Docs
          : zone.id === '2. Hợp đồng / dân sự / thương mại / tranh chấp'
            ? snapshot.counts.zone2Docs
            : snapshot.counts.zone3Docs,
    };
    nodes.push(zNode);
    nodeById.set(zNode.id, zNode);
  }

  for (const zone of zonesToRender) {
    const zoneParents = parentShelves.filter((p) => p.primary_zone === zone.id);
    const zoneShelvesAll = regularShelves
      .filter((s) => s.primary_zone === zone.id)
      .sort((a, b) => (b.member_count || 0) - (a.member_count || 0));

    const zoneShelves =
      mode === 'overview' ? zoneShelvesAll.slice(0, 10) : zoneShelvesAll;

    zoneParents.forEach((p, idx) => {
      const angle = -Math.PI / 2 + idx * Math.PI * 0.65;
      const dist = 135;
      const bx = zone.center.x + Math.cos(angle) * dist;
      const by = zone.center.y + Math.sin(angle) * dist;
      const h = hashString(p.cluster_id);
      const pNode = {
        id: p.cluster_id,
        kind: 'overflow_parent',
        zoneId: zone.id,
        label: p.topic_name,
        color: zone.color,
        baseX: bx,
        baseY: by,
        x: bx,
        y: by,
        radius: 26,
        memberCount: p.member_count || 0,
        childCount: (p.child_cluster_ids || []).length,
        cluster: p,
        phase: (h % 628) / 100,
        amp: 4.5,
        speed: 1.05 + (h % 35) / 100,
      };
      nodes.push(pNode);
      nodeById.set(pNode.id, pNode);

      edges.push({
        id: `edge::${zone.id}->${p.cluster_id}`,
        source: `zone::${zone.id}`,
        target: p.cluster_id,
        kind: 'hierarchy',
        color: zone.color,
        curve: 0.16,
      });

      if (expandedParentIds.has(p.cluster_id)) {
        const childIds = (p.child_cluster_ids || []).slice(0, 18);
        const orbitR = 112;
        childIds.forEach((cid, cIdx) => {
          const comp = clusterById[cid];
          if (!comp) return;
          const cAngle = (cIdx / childIds.length) * Math.PI * 2 - Math.PI / 2;
          const cx = bx + Math.cos(cAngle) * orbitR;
          const cy = by + Math.sin(cAngle) * orbitR;
          const ch = hashString(cid);
          const cNode = {
            id: cid,
            kind: 'compartment',
            parentId: p.cluster_id,
            zoneId: zone.id,
            label: comp.topic_name,
            color: zone.color,
            baseX: cx,
            baseY: cy,
            x: cx,
            y: cy,
            radius: Math.max(
              7,
              Math.min(13, 6 + Math.sqrt(comp.member_count || 1) * 0.7),
            ),
            memberCount: comp.member_count || 0,
            cluster: comp,
            phase: (ch % 628) / 100,
            amp: 3.8,
            speed: 1.2 + (ch % 40) / 100,
          };
          nodes.push(cNode);
          nodeById.set(cNode.id, cNode);

          edges.push({
            id: `edge::${p.cluster_id}->${cid}`,
            source: p.cluster_id,
            target: cid,
            kind: 'compartment',
            color: zone.color,
            curve: 0.22,
          });
        });
      }
    });

    const perRing = mode === 'overview' ? 10 : 28;
    zoneShelves.forEach((s, idx) => {
      const ring = Math.floor(idx / perRing);
      const posInRing = idx % perRing;
      const ringTotal = Math.min(perRing, zoneShelves.length - ring * perRing);
      const ringRadius = mode === 'overview' ? 235 : 195 + ring * 78;
      const angleOffset = ring * 0.37 + (zoneParents.length > 0 ? 0.28 : 0);
      const angle = (posInRing / ringTotal) * Math.PI * 2 + angleOffset;
      const bx = zone.center.x + Math.cos(angle) * ringRadius;
      const by = zone.center.y + Math.sin(angle) * ringRadius;
      const h = hashString(s.cluster_id);
      const r =
        mode === 'overview'
          ? Math.max(12, Math.min(22, 9 + Math.sqrt(s.member_count || 1) * 0.85))
          : Math.max(6, Math.min(15, 5 + Math.sqrt(s.member_count || 1) * 0.65));

      const sNode = {
        id: s.cluster_id,
        kind: 'shelf',
        zoneId: zone.id,
        label: s.topic_name,
        color: zone.color,
        baseX: bx,
        baseY: by,
        x: bx,
        y: by,
        radius: r,
        memberCount: s.member_count || 0,
        cluster: s,
        phase: (h % 628) / 100,
        amp: 3.5 + (h % 25) / 10,
        speed: 0.9 + (h % 45) / 100,
      };
      nodes.push(sNode);
      nodeById.set(sNode.id, sNode);

      edges.push({
        id: `edge::${zone.id}->${s.cluster_id}`,
        source: `zone::${zone.id}`,
        target: s.cluster_id,
        kind: 'hierarchy',
        color: zone.color,
        curve: (idx % 2 === 0 ? 1 : -1) * 0.14,
      });
    });
  }

  const visibleShelves = nodes.filter(
    (n) => n.kind === 'shelf' || n.kind === 'overflow_parent',
  );
  const crossAdded = new Set();
  const maxCrossPerNode = mode === 'overview' ? 2 : 1;
  const crossCount = new Map();

  for (let i = 0; i < visibleShelves.length; i += 1) {
    const a = visibleShelves[i];
    if ((crossCount.get(a.id) || 0) >= maxCrossPerNode) continue;
    const aRelated = a.cluster?.related_zones || [];
    if (aRelated.length === 0) continue;

    for (let j = i + 1; j < visibleShelves.length; j += 1) {
      const b = visibleShelves[j];
      if (a.zoneId === b.zoneId) continue;
      if ((crossCount.get(b.id) || 0) >= maxCrossPerNode) continue;
      if (!aRelated.includes(b.zoneId)) continue;

      const pairKey = a.id < b.id ? `${a.id}|${b.id}` : `${b.id}|${a.id}`;
      if (crossAdded.has(pairKey)) continue;

      crossAdded.add(pairKey);
      crossCount.set(a.id, (crossCount.get(a.id) || 0) + 1);
      crossCount.set(b.id, (crossCount.get(b.id) || 0) + 1);

      edges.push({
        id: `cross::${pairKey}`,
        source: a.id,
        target: b.id,
        kind: 'cross_zone',
        color: '#64748B',
        curve: 0.18,
      });

      if ((crossCount.get(a.id) || 0) >= maxCrossPerNode) break;
    }
  }

  return {
    nodes,
    edges,
    nodeById,
    zonesToRender,
  };
}
