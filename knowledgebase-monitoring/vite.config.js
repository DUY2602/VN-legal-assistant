import fs from 'node:fs';
import path from 'node:path';
import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';
import tailwindcss from '@tailwindcss/vite';

const SNAPSHOT_INDEX = path.resolve(
  __dirname,
  '../reports/official211_graph_viewer/index.json',
);
const STAGE4_REPORT = path.resolve(
  __dirname,
  '../reports/stage4_official211_report.json',
);

function serveRealSnapshotData() {
  const handleSnapshotRequest = (req, res, next) => {
    const urlPath = (req.url || '').split('?')[0];
    let targetFile = null;
    if (urlPath === '/data/index.json') {
      targetFile = SNAPSHOT_INDEX;
    } else if (urlPath === '/data/stage4_report.json') {
      targetFile = STAGE4_REPORT;
    }
    if (!targetFile) {
      return next();
    }
    if (!fs.existsSync(targetFile)) {
      res.statusCode = 404;
      res.end(JSON.stringify({ error: 'Snapshot file not found' }));
      return;
    }
    res.setHeader('Content-Type', 'application/json; charset=utf-8');
    fs.createReadStream(targetFile).pipe(res);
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
    },
  };
}

export default defineConfig({
  plugins: [react(), tailwindcss(), serveRealSnapshotData()],
});
