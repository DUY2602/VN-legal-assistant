import fs from 'node:fs';
import path from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const REPO_ROOT = path.resolve(__dirname, '..');
const VIEWER_DIR = path.resolve(REPO_ROOT, 'reports/official211_graph_viewer');
const SNAPSHOT_INDEX = path.join(VIEWER_DIR, 'index.json');
const SEARCH_INDEX = path.join(VIEWER_DIR, 'search_index.json');
const CLUSTERS_DIR = path.join(VIEWER_DIR, 'clusters');
const STAGE4_REPORT = path.resolve(
  REPO_ROOT,
  'reports/stage4_official211_report.json',
);
const MASTER_CSV = path.resolve(REPO_ROOT, 'data/metadata/vbpl_master.csv');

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
  if (!fs.existsSync(MASTER_CSV)) {
    return { total: 0, items: [] };
  }
  const raw = fs.readFileSync(MASTER_CSV, 'utf8').replace(/^\uFEFF/, '');
  const lines = raw.split(/\r?\n/).filter((l) => l.trim().length > 0);
  if (lines.length < 2) return { total: 0, items: [] };

  const headers = parseCsvLine(lines[0]);
  const col = (name) => headers.indexOf(name);
  const idxId = col('ID');
  const idxSo = col('Số ký hiệu');
  const idxTitle = col('Tên văn bản');
  const idxLoai = col('Loại văn bản');
  const idxScope = col('scope_status');
  const idxReview = col('review_status');
  const idxCrawl = col('crawl_status');

  const items = [];
  for (let i = 1; i < lines.length; i += 1) {
    const row = parseCsvLine(lines[i]);
    const scopeStatus = row[idxScope] || '';
    const reviewStatus = row[idxReview] || '';
    if (scopeStatus === 'in_scope' && reviewStatus !== 'verified') {
      const crawlStatus = row[idxCrawl] || '';
      let group = 'ocr';
      if (reviewStatus === 'quarantined') {
        group = 'quarantined';
      } else if (crawlStatus === 'empty_source') {
        group = 'empty';
      }
      items.push({
        id: row[idxId] || '',
        so_ky_hieu: row[idxSo] || '',
        title: row[idxTitle] || '',
        loai_van_ban: row[idxLoai] || '',
        crawl_status: crawlStatus,
        review_status: reviewStatus,
        group,
      });
    }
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
  const handleSnapshotRequest = (req, res, next) => {
    const rawUrl = req.url || '';
    const [urlPath, queryString] = rawUrl.split('?');

    if (urlPath === '/data/index.json') {
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      fs.createReadStream(SNAPSHOT_INDEX).pipe(res);
      return;
    }
    if (urlPath === '/data/stage4_report.json') {
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      fs.createReadStream(STAGE4_REPORT).pipe(res);
      return;
    }
    if (urlPath === '/data/search_index.json') {
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      fs.createReadStream(SEARCH_INDEX).pipe(res);
      return;
    }
    if (urlPath === '/data/backlog.json') {
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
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
      const target = path.join(CLUSTERS_DIR, fileName);
      if (!fs.existsSync(target)) {
        res.statusCode = 404;
        res.end(JSON.stringify({ error: 'Cluster not found' }));
        return;
      }
      res.setHeader('Content-Type', 'application/json; charset=utf-8');
      fs.createReadStream(target).pipe(res);
      return;
    }
    if (urlPath === '/data/doc-text') {
      const params = new URLSearchParams(queryString || '');
      const vbplId = params.get('vbpl_id') || '';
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
      if (fs.existsSync(SEARCH_INDEX)) {
        fs.copyFileSync(
          SEARCH_INDEX,
          path.join(distDataDir, 'search_index.json'),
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
