import fs from 'node:fs';
import path from 'node:path';
import { execFile } from 'node:child_process';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const REPO_ROOT = path.resolve(__dirname, '..');
const ENV_FILE = path.resolve(REPO_ROOT, '.env');
const VIEWER_DIR = path.resolve(REPO_ROOT, 'reports/official211_graph_viewer');
const SNAPSHOT_INDEX = path.join(VIEWER_DIR, 'index.json');
const STAGE4_REPORT = path.resolve(
  REPO_ROOT,
  'reports/stage4_official211_report.json',
);
const BACKLOG_CSV = path.resolve(REPO_ROOT, 'reports/official_index_backlog.csv');

function loadServerSupabaseConfig() {
  const env = {};
  if (fs.existsSync(ENV_FILE)) {
    for (const rawLine of fs.readFileSync(ENV_FILE, 'utf8').split(/\r?\n/)) {
      const line = rawLine.trim();
      if (!line || line.startsWith('#') || !line.includes('=')) continue;
      const idx = line.indexOf('=');
      const k = line.slice(0, idx).trim();
      const v = line.slice(idx + 1).trim().replace(/^["']|["']$/g, '');
      env[k] = v;
    }
  }
  const url = (process.env.SUPABASE_URL || env.SUPABASE_URL || '').replace(/\/+$/, '');
  const key =
    process.env.SUPABASE_SERVICE_ROLE_KEY || env.SUPABASE_SERVICE_ROLE_KEY || '';
  return url && key ? { url, key } : null;
}

async function fetchSupabaseAll(cfg, restPath) {
  if (!cfg) return null;
  try {
    const all = [];
    const pageSize = 1000;
    for (let offset = 0; offset < 20000; offset += pageSize) {
      const res = await fetch(`${cfg.url}/rest/v1/${restPath}`, {
        headers: {
          apikey: cfg.key,
          Authorization: `Bearer ${cfg.key}`,
          Range: `${offset}-${offset + pageSize - 1}`,
        },
      });
      if (!res.ok) return null;
      const chunk = await res.json();
      if (!Array.isArray(chunk)) return null;
      all.push(...chunk);
      if (chunk.length < pageSize) break;
    }
    return all.length > 0 ? all : null;
  } catch {
    return null;
  }
}

function parseCsvLine(line) {
  const out = [];
  let cur = '';
  let inQuotes = false;
  for (let i = 0; i < line.length; i += 1) {
    const ch = line[i];
    if (ch === '"') {
      if (inQuotes && line[i + 1] === '"') {
        cur += '"';
        i += 1;
      } else {
        inQuotes = !inQuotes;
      }
    } else if (ch === ',' && !inQuotes) {
      out.push(cur);
      cur = '';
    } else {
      cur += ch;
    }
  }
  out.push(cur);
  return out;
}

function buildBacklogPayload() {
  if (!fs.existsSync(BACKLOG_CSV)) {
    return { total: 0, items: [] };
  }
  const raw = fs.readFileSync(BACKLOG_CSV, 'utf8').replace(/^\uFEFF/, '');
  const lines = raw.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length < 2) return { total: 0, items: [] };

  const headers = parseCsvLine(lines[0]);
  const col = (name) => headers.indexOf(name);
  const idxId = col('ID');
  const idxSo = col('so_ky_hieu');
  const idxCrawl = col('crawl_status');
  const idxReview = col('review_status');
  const idxReason = col('reason');

  const items = [];
  for (let i = 1; i < lines.length; i += 1) {
    const row = parseCsvLine(lines[i]);
    const crawlStatus = row[idxCrawl] || '';
    const reviewStatus = row[idxReview] || '';
    let group = 'ocr';
    if (reviewStatus === 'quarantined') {
      group = 'quarantined';
    } else if (crawlStatus === 'empty_source') {
      group = 'empty';
    }
    items.push({
      id: row[idxId] || '',
      so_ky_hieu: row[idxSo] || '',
      title: row[idxReason] || '',
      loai_van_ban: '',
      crawl_status: crawlStatus,
      review_status: reviewStatus,
      group,
    });
  }
  return { total: items.length, items };
}

let cachedDocMap = null;
function getOfficialDocMap() {
  if (cachedDocMap) return cachedDocMap;
  if (!fs.existsSync(SNAPSHOT_INDEX)) return new Map();
  const idx = JSON.parse(fs.readFileSync(SNAPSHOT_INDEX, 'utf8'));
  const map = new Map();
  for (const doc of idx.documents || []) {
    map.set(String(doc.vbpl_id), doc);
  }
  cachedDocMap = map;
  return map;
}

function serveRealSnapshotData() {
  const sbCfg = loadServerSupabaseConfig();

  const handleSnapshotRequest = async (req, res, next) => {
    const rawUrl = req.url || '';
    const [urlPath, queryString] = rawUrl.split('?');

    if (urlPath === '/data/index.json') {
      const [docs, clusters] = await Promise.all([
        fetchSupabaseAll(
          sbCfg,
          'vbpl_documents?select=vbpl_id,so_ky_hieu,title,domain_label',
        ),
        fetchSupabaseAll(
          sbCfg,
          'vbpl_knowledge_clusters?select=cluster_id,level,topic_name,primary_zone,related_zones,member_count,key_entities,child_cluster_ids,summary_preview,snapshot_at',
        ),
      ]);
      if (docs && clusters) {
        const zoneCounts = {};
        for (const d of docs) {
          zoneCounts[d.domain_label] = (zoneCounts[d.domain_label] || 0) + 1;
        }
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.setHeader('X-KB-Data-Source', 'supabase');
        res.end(
          JSON.stringify({
            snapshot_at: clusters[0]?.snapshot_at || new Date().toISOString(),
            documents: docs,
            clusters,
            summary: { total_docs: docs.length, zone_counts: zoneCounts },
          }),
        );
        return;
      }
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      res.setHeader('X-KB-Data-Source', 'snapshot-fallback');
      fs.createReadStream(SNAPSHOT_INDEX).pipe(res);
      return;
    }

    if (urlPath === '/data/stage4_report.json') {
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      res.setHeader('X-KB-Data-Source', 'snapshot-fallback');
      fs.createReadStream(STAGE4_REPORT).pipe(res);
      return;
    }

    if (urlPath === '/data/search_index.json') {
      const rows = await fetchSupabaseAll(
        sbCfg,
        'vbpl_search_provisions?select=node_id,vbpl_id,so_ky_hieu,title,zone,label,excerpt,start_char,end_char,cluster_id,topic_name',
      );
      if (rows) {
        const mapped = rows.map((r) => ({
          ...r,
          start: r.start_char,
          end: r.end_char,
        }));
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.setHeader('X-KB-Data-Source', 'supabase');
        res.end(JSON.stringify(mapped));
        return;
      }
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      res.setHeader('X-KB-Data-Source', 'snapshot-fallback');
      res.end('[]');
      return;
    }

    if (urlPath === '/data/relations.json') {
      const rows = await fetchSupabaseAll(
        sbCfg,
        'vbpl_graph_relations?select=relation_id,source_vbpl_id,target_vbpl_id,relation_type,evidence_text,evidence_start,evidence_end',
      );
      if (rows) {
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.setHeader('X-KB-Data-Source', 'supabase');
        res.end(JSON.stringify(rows));
        return;
      }
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      res.setHeader('X-KB-Data-Source', 'snapshot-fallback');
      res.end('[]');
      return;
    }

    if (urlPath === '/data/backlog.json') {
      const rows = await fetchSupabaseAll(
        sbCfg,
        'vbpl_backlog_queue?select=vbpl_id,so_ky_hieu,crawl_status,review_status,reason,backlog_group',
      );
      if (rows) {
        const items = rows.map((r) => ({
          id: r.vbpl_id,
          so_ky_hieu: r.so_ky_hieu,
          title: r.reason || '',
          loai_van_ban: '',
          crawl_status: r.crawl_status,
          review_status: r.review_status,
          group: r.backlog_group,
        }));
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.setHeader('X-KB-Data-Source', 'supabase');
        res.end(JSON.stringify({ total: items.length, items }));
        return;
      }
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      res.setHeader('X-KB-Data-Source', 'snapshot-fallback');
      res.end(JSON.stringify(buildBacklogPayload()));
      return;
    }

    if (urlPath.startsWith('/data/clusters/')) {
      const fileName = urlPath.slice('/data/clusters/'.length);
      if (!/^[a-zA-Z0-9_-]+\.json$/.test(fileName)) {
        res.statusCode = 400;
        res.end(JSON.stringify({ error: 'Invalid cluster id' }));
        return;
      }
      const clusterId = fileName.replace(/\.json$/, '');
      const rows = await fetchSupabaseAll(
        sbCfg,
        `vbpl_knowledge_clusters?cluster_id=eq.${encodeURIComponent(clusterId)}&select=*&limit=1`,
      );
      if (rows && rows[0]) {
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.setHeader('X-KB-Data-Source', 'supabase');
        res.end(JSON.stringify(rows[0]));
        return;
      }
      res.statusCode = 404;
      res.setHeader('X-KB-Data-Source', 'snapshot-fallback');
      res.end(JSON.stringify({ error: 'Cluster unavailable in minimal fallback' }));
      return;
    }

    if (urlPath === '/data/doc-text') {
      const params = new URLSearchParams(queryString || '');
      const vbplId = params.get('vbpl_id') || '';
      const rows = await fetchSupabaseAll(
        sbCfg,
        `vbpl_document_fulltexts?vbpl_id=eq.${encodeURIComponent(vbplId)}&select=vbpl_id,so_ky_hieu,title,domain_label,normalized_sha256,normalized_text&limit=1`,
      );
      if (rows && rows[0]) {
        const r = rows[0];
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.setHeader('X-KB-Data-Source', 'supabase');
        res.end(
          JSON.stringify({
            vbpl_id: r.vbpl_id,
            so_ky_hieu: r.so_ky_hieu,
            title: r.title,
            domain_label: r.domain_label,
            normalized_sha256: r.normalized_sha256,
            text: r.normalized_text,
          }),
        );
        return;
      }
      const doc = getOfficialDocMap().get(vbplId);
      if (!doc || !doc.normalized_path) {
        res.statusCode = 404;
        res.end(JSON.stringify({ error: 'Official document not found' }));
        return;
      }
      const textPath = path.resolve(REPO_ROOT, doc.normalized_path);
      if (!fs.existsSync(textPath)) {
        res.statusCode = 404;
        res.end(JSON.stringify({ error: 'Normalized text file missing' }));
        return;
      }
      const text = fs.readFileSync(textPath, 'utf8');
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      res.setHeader('X-KB-Data-Source', 'snapshot-fallback');
      res.end(
        JSON.stringify({
          vbpl_id: doc.vbpl_id,
          so_ky_hieu: doc.so_ky_hieu,
          title: doc.title,
          domain_label: doc.domain_label,
          normalized_sha256: doc.normalized_sha256,
          text,
        }),
      );
      return;
    }

    if (urlPath === '/api/search') {
      const params = new URLSearchParams(queryString || '');
      const q = (params.get('q') || '').trim();
      if (!q) {
        res.statusCode = 400;
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        res.end(JSON.stringify({ error: 'Missing query parameter q' }));
        return;
      }
      const scriptPath = path.resolve(REPO_ROOT, 'scripts/live_search_api.py');
      const args = [scriptPath, '--query', q, '--top-k', '12'];
      execFile('python', args, { cwd: REPO_ROOT, timeout: 45000, maxBuffer: 4 * 1024 * 1024 }, (err, stdout, stderr) => {
        res.setHeader('Content-Type', 'application/json; charset=utf-8');
        if (err) {
          res.statusCode = 502;
          res.end(JSON.stringify({ error: 'Live search failed', detail: String(stderr || err.message).slice(0, 300) }));
          return;
        }
        res.end(stdout);
      });
      return;
    }

    return next();
  };

  return {
    name: 'serve-real-snapshot-data',
    configureServer(server) {
      server.middlewares.use(handleSnapshotRequest);
    },
    configurePreviewServer(server) {
      server.middlewares.use(handleSnapshotRequest);
    },
    closeBundle() {
      const distDataDir = path.resolve(__dirname, 'dist/data');
      fs.mkdirSync(distDataDir, { recursive: true });
      if (fs.existsSync(SNAPSHOT_INDEX)) {
        fs.copyFileSync(SNAPSHOT_INDEX, path.join(distDataDir, 'index.json'));
      }
      if (fs.existsSync(STAGE4_REPORT)) {
        fs.copyFileSync(
          STAGE4_REPORT,
          path.join(distDataDir, 'stage4_report.json'),
        );
      }
      fs.writeFileSync(
        path.join(distDataDir, 'backlog.json'),
        JSON.stringify(buildBacklogPayload()),
        'utf8',
      );
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), serveRealSnapshotData()],
});
