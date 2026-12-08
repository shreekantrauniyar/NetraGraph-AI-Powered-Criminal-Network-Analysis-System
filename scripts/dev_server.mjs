import http from 'node:http';
import net from 'node:net';
import { spawn } from 'node:child_process';

const LISTEN_HOST = process.env.HOST || '0.0.0.0';
const LISTEN_PORT = Number(process.env.PORT || 3000);
const STREAMLIT_PORT = LISTEN_PORT + 1;
const STREAMLIT_HOST = '127.0.0.1';

let backendReady = false;
let shuttingDown = false;

const streamlitArgs = [
  'run',
  'app.py',
  `--server.port=${STREAMLIT_PORT}`,
  `--server.address=${STREAMLIT_HOST}`,
  '--server.headless=true',
  '--server.enableCORS=false',
  '--server.enableXsrfProtection=false',
  '--server.enableWebsocketCompression=false',
  '--server.websocketPingInterval=20',
  '--server.fileWatcherType=none',
];

const child = spawn('.venv/bin/streamlit', streamlitArgs, {
  stdio: 'inherit',
  env: { ...process.env },
});

function probeHealth() {
  return new Promise((resolve) => {
    const req = http.get(
      { host: STREAMLIT_HOST, port: STREAMLIT_PORT, path: '/_stcore/health', timeout: 800 },
      (res) => {
        res.resume();
        resolve(res.statusCode === 200);
      },
    );
    req.on('error', () => resolve(false));
    req.on('timeout', () => {
      req.destroy();
      resolve(false);
    });
  });
}

async function waitForBackend(timeoutMs = 15000) {
  if (backendReady) {
    return true;
  }
  const deadline = Date.now() + timeoutMs;
  while (Date.now() < deadline && !shuttingDown) {
    if (await probeHealth()) {
      backendReady = true;
      return true;
    }
    await new Promise((r) => setTimeout(r, 100));
  }
  return false;
}

const server = http.createServer(async (req, res) => {
  const ready = await waitForBackend(15000);
  if (!ready) {
    res.writeHead(503, { 'Content-Type': 'text/plain' });
    res.end('Server starting');
    return;
  }

  const stcoreIdx = (req.url || '').indexOf('/_stcore/');
  const targetPath = stcoreIdx > 0 ? req.url.slice(stcoreIdx) : req.url;

  const proxyReq = http.request(
    {
      host: STREAMLIT_HOST,
      port: STREAMLIT_PORT,
      path: targetPath,
      method: req.method,
      headers: req.headers,
    },
    (proxyRes) => {
      res.writeHead(proxyRes.statusCode || 502, proxyRes.headers);
      proxyRes.pipe(res, { end: true });
    },
  );

  proxyReq.on('error', () => {
    backendReady = false;
    if (!res.headersSent) {
      res.writeHead(502, { 'Content-Type': 'text/plain' });
    }
    res.end('Bad Gateway');
  });

  req.pipe(proxyReq, { end: true });
});

server.on('upgrade', async (req, socket, head) => {
  socket.on('error', () => {});

  const ready = await waitForBackend(15000);
  if (!ready) {
    socket.destroy();
    return;
  }

  const stcoreIdx = (req.url || '').indexOf('/_stcore/');
  const upgradePath = stcoreIdx > 0 ? req.url.slice(stcoreIdx) : req.url;

  const upstream = net.connect(STREAMLIT_PORT, STREAMLIT_HOST, () => {
    let rawReq = `${req.method} ${upgradePath} HTTP/${req.httpVersion}\r\n`;
    for (let i = 0; i < req.rawHeaders.length; i += 2) {
      rawReq += `${req.rawHeaders[i]}: ${req.rawHeaders[i + 1]}\r\n`;
    }
    rawReq += '\r\n';
    upstream.write(rawReq);
    if (head && head.length > 0) {
      upstream.write(head);
    }
    upstream.pipe(socket);
    socket.pipe(upstream);
  });

  upstream.on('error', () => {
    backendReady = false;
    socket.destroy();
  });
  socket.on('close', () => upstream.destroy());
  upstream.on('close', () => socket.destroy());
});

server.listen(LISTEN_PORT, LISTEN_HOST, () => {
  waitForBackend(20000);
});

function shutdown(signal) {
  if (shuttingDown) return;
  shuttingDown = true;
  server.close();
  if (!child.killed) {
    child.kill(signal);
  }
}

process.on('SIGINT', () => shutdown('SIGINT'));
process.on('SIGTERM', () => shutdown('SIGTERM'));
child.on('exit', (code) => {
  shuttingDown = true;
  server.close();
  process.exit(code ?? 0);
});
