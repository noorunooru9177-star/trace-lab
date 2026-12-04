import { spawn, spawnSync, type ChildProcess } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import express, { type Request, type Response } from 'express';
import { createServer as createViteServer } from 'vite';

const PORT = Number(process.env.PORT || 3000);
const FASTAPI_HOST = '127.0.0.1';
const FASTAPI_PORT = Number(process.env.FASTAPI_PORT || 8001);
const isProduction = process.env.NODE_ENV === 'production';

let backendProcess: ChildProcess | null = null;

function resolvePythonExecutable(): string | null {
  const venvPython = path.resolve(process.cwd(), '.venv', 'bin', 'python');
  if (fs.existsSync(venvPython)) {
    const check = spawnSync(venvPython, ['-c', 'import fastapi, uvicorn, google.genai, reportlab, sqlalchemy'], {
      stdio: 'ignore',
    });
    if (check.status === 0) {
      return venvPython;
    }
  }

  const systemCheck = spawnSync('python3', ['-c', 'import fastapi, uvicorn, google.genai, reportlab, sqlalchemy'], {
    stdio: 'ignore',
  });
  if (systemCheck.status === 0) {
    return 'python3';
  }

  return null;
}

function ensurePythonEnvironment(): string {
  const existing = resolvePythonExecutable();
  if (existing) {
    return existing;
  }

  console.log('[server] Python dependencies not found; provisioning .venv from requirements.txt...');
  const installCmd = [
    'export PATH="$HOME/.local/bin:$PATH"',
    'if ! command -v uv >/dev/null 2>&1; then curl -LsSf https://astral.sh/uv/install.sh | sh; fi',
    'export PATH="$HOME/.local/bin:$PATH"',
    'uv venv .venv',
    'uv pip install -r requirements.txt --python .venv/bin/python',
  ].join(' && ');

  const res = spawnSync('bash', ['-lc', installCmd], {
    cwd: process.cwd(),
    stdio: 'inherit',
  });

  if (res.status !== 0) {
    throw new Error(`Failed to provision Python environment (exit=${res.status}).`);
  }

  const provisioned = resolvePythonExecutable();
  if (!provisioned) {
    throw new Error('Python environment provisioned, but required modules could not be imported.');
  }
  return provisioned;
}

function startFastApiBackend(pythonBin: string): ChildProcess {
  const child = spawn(
    pythonBin,
    ['-m', 'uvicorn', 'app.main:app', '--host', FASTAPI_HOST, '--port', String(FASTAPI_PORT)],
    {
      cwd: process.cwd(),
      env: { ...process.env, PORT: String(FASTAPI_PORT) },
      stdio: ['ignore', 'pipe', 'pipe'],
    },
  );

  child.stdout?.on('data', (chunk: Buffer) => {
    process.stdout.write(`[fastapi] ${chunk.toString()}`);
  });
  child.stderr?.on('data', (chunk: Buffer) => {
    process.stderr.write(`[fastapi] ${chunk.toString()}`);
  });
  child.on('exit', (code, signal) => {
    console.error(`[fastapi] exited with code=${code} signal=${signal}`);
  });

  return child;
}

async function waitForBackend(timeoutMs = 20000): Promise<void> {
  const started = Date.now();
  while (Date.now() - started < timeoutMs) {
    try {
      const ok = await new Promise<boolean>((resolve) => {
        const req = http.get(
          { host: FASTAPI_HOST, port: FASTAPI_PORT, path: '/health', timeout: 1000 },
          (res) => {
            let body = '';
            res.on('data', (d) => {
              body += d.toString();
            });
            res.on('end', () => {
              try {
                const parsed = JSON.parse(body);
                resolve(res.statusCode === 200 && parsed?.service === 'TraceLab');
              } catch {
                resolve(false);
              }
            });
          },
        );
        req.on('error', () => resolve(false));
        req.on('timeout', () => {
          req.destroy();
          resolve(false);
        });
      });
      if (ok) return;
    } catch {
      // retry
    }
    await new Promise((r) => setTimeout(r, 250));
  }
  console.warn('[server] FastAPI backend did not respond before startup timeout; proxy will retry on demand.');
}

function proxyToFastApi(req: Request, res: Response): void {
  const headers: Record<string, string | string[]> = {};
  for (const [k, v] of Object.entries(req.headers)) {
    if (v !== undefined && k.toLowerCase() !== 'host') {
      headers[k] = v;
    }
  }
  headers.host = `${FASTAPI_HOST}:${FASTAPI_PORT}`;

  const proxyReq = http.request(
    {
      hostname: FASTAPI_HOST,
      port: FASTAPI_PORT,
      path: req.originalUrl,
      method: req.method,
      headers,
    },
    (proxyRes) => {
      res.status(proxyRes.statusCode || 502);
      for (const [k, v] of Object.entries(proxyRes.headers)) {
        if (v !== undefined) {
          res.setHeader(k, v);
        }
      }
      proxyRes.pipe(res);
    },
  );

  proxyReq.on('error', (err) => {
    if (!res.headersSent) {
      res.status(502).json({
        error: 'BACKEND_UNAVAILABLE',
        detail: `TraceLab Python backend is unavailable: ${err.message}`,
      });
    }
  });

  req.pipe(proxyReq);
}

async function bootstrap(): Promise<void> {
  const pythonBin = ensurePythonEnvironment();
  backendProcess = startFastApiBackend(pythonBin);
  await waitForBackend();

  const app = express();

  app.use('/api', proxyToFastApi);
  app.use('/health', proxyToFastApi);
  app.use('/docs', proxyToFastApi);
  app.use('/openapi.json', proxyToFastApi);
  app.use('/redoc', proxyToFastApi);

  if (isProduction) {
    const distDir = path.resolve(process.cwd(), 'dist');
    app.use(express.static(distDir));
    app.get('*', (_req, res) => {
      res.sendFile(path.join(distDir, 'index.html'));
    });
  } else {
    const vite = await createViteServer({
      server: { middlewareMode: true },
      appType: 'spa',
    });
    app.use(vite.middlewares);
  }

  const server = app.listen(PORT, '0.0.0.0', () => {
    console.log(`TraceLab listening on http://0.0.0.0:${PORT} (FastAPI on ${FASTAPI_HOST}:${FASTAPI_PORT})`);
  });

  const shutdown = () => {
    server.close();
    if (backendProcess && !backendProcess.killed) {
      backendProcess.kill('SIGTERM');
    }
    process.exit(0);
  };
  process.on('SIGINT', shutdown);
  process.on('SIGTERM', shutdown);
}

bootstrap().catch((err) => {
  console.error('Failed to start TraceLab server:', err);
  process.exit(1);
});
