const { app, BrowserWindow, ipcMain, screen, globalShortcut, session } = require('electron');
const path = require('path');
const fs = require('fs');
const http = require('http');
const { spawn, execSync } = require('child_process');

let mainWindow = null;
let backendProcess = null;
let currentOverlayState = false;
let savedDashboardBounds = { width: 1380, height: 860, x: undefined, y: undefined };
let savedOverlayPos = null;
let lastOverlayPointerTs = 0;

// Evitar múltiples instancias abiertas al mismo tiempo
const gotTheLock = app.requestSingleInstanceLock();
if (!gotTheLock) {
  app.quit();
} else {
  app.on('second-instance', () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });
}

function checkBackendHealth() {
  return new Promise((resolve) => {
    const req = http.get('http://127.0.0.1:8765/api/health', { timeout: 800 }, (res) => {
      if (res.statusCode !== 200) {
        res.resume();
        resolve({ ok: false, uiMounted: false });
        return;
      }
      let raw = '';
      res.on('data', (chunk) => {
        raw += chunk;
      });
      res.on('end', () => {
        try {
          const parsed = JSON.parse(raw);
          resolve({
            ok: true,
            uiMounted: Boolean(parsed.ui_mounted),
            version: String(parsed.version || ''),
          });
        } catch {
          resolve({ ok: true, uiMounted: false, version: '' });
        }
      });
    });
    req.on('error', () => resolve({ ok: false, uiMounted: false }));
    req.on('timeout', () => {
      req.destroy();
      resolve({ ok: false, uiMounted: false });
    });
  });
}

async function waitForBackendReady(maxWaitMs = 15000) {
  const start = Date.now();
  while (Date.now() - start < maxWaitMs) {
    // eslint-disable-next-line no-await-in-loop
    const status = await checkBackendHealth();
    if (status.ok) return status;
    // eslint-disable-next-line no-await-in-loop
    await new Promise((r) => setTimeout(r, 220));
  }
  return { ok: false, uiMounted: false };
}

async function ensureBackendRunning() {
  const initial = await checkBackendHealth();
  if (initial.ok) {
    // Si quedó un proceso viejo de una versión anterior cuando estamos en .exe empaquetado, reiniciarlo con la versión nueva
    const expectedVersion = app.getVersion();
    if (app.isPackaged && (!initial.uiMounted || initial.version !== expectedVersion) && process.platform === 'win32') {
      try {
        execSync('taskkill /IM setuponks-backend.exe /T /F', { stdio: 'ignore', windowsHide: true });
        await new Promise((r) => setTimeout(r, 400));
      } catch {
        // ignore
      }
    } else {
      return initial;
    }
  }

  const staticDist = app.isPackaged
    ? path.join(process.resourcesPath, 'web')
    : path.join(__dirname, '..', 'dist');
  const env = { ...process.env, SETUPONKS_STATIC_DIR: staticDist };

  if (app.isPackaged) {
    const exePath = path.join(process.resourcesPath, 'backend', 'setuponks-backend.exe');
    if (fs.existsSync(exePath)) {
      backendProcess = spawn(exePath, [], {
        cwd: path.dirname(exePath),
        env,
        windowsHide: true,
        stdio: 'ignore',
      });
    }
  } else {
    const venvPy = path.join(__dirname, '..', '..', 'backend', '.venv', 'Scripts', 'python.exe');
    const mainPy = path.join(__dirname, '..', '..', 'backend', 'main.py');
    if (fs.existsSync(venvPy) && fs.existsSync(mainPy)) {
      backendProcess = spawn(venvPy, [mainPy], {
        cwd: path.dirname(mainPy),
        env,
        windowsHide: true,
        stdio: 'ignore',
      });
    }
  }

  return waitForBackendReady(15000);
}

function stopBackendProcess() {
  if (!backendProcess || !backendProcess.pid) return;
  try {
    if (process.platform === 'win32') {
      execSync(`taskkill /pid ${backendProcess.pid} /T /F`, { stdio: 'ignore', windowsHide: true });
    } else {
      backendProcess.kill('SIGTERM');
    }
  } catch {
    // ignore if already exited
  }
  backendProcess = null;
}

function postWindowModeToBackend(payload) {
  const body = JSON.stringify(payload);
  const req = http.request({
    hostname: '127.0.0.1',
    port: 8765,
    path: '/api/window-mode',
    method: 'POST',
    headers: {
      'Content-Type': 'application/json',
      'Content-Length': Buffer.byteLength(body),
    },
  });
  req.on('error', () => {});
  req.write(body);
  req.end();
}

function applyWindowMorph(enableOverlay) {
  if (!mainWindow || mainWindow.isDestroyed()) return;
  if (enableOverlay === currentOverlayState) return;

  const display = screen.getPrimaryDisplay();
  const workArea = display.workArea;

  if (enableOverlay) {
    if (!mainWindow.isMaximized()) {
      savedDashboardBounds = mainWindow.getBounds();
    } else {
      mainWindow.unmaximize();
    }

    currentOverlayState = true;
    const width = 420;
    const height = 640;
    const targetX = savedOverlayPos ? savedOverlayPos.x : workArea.x + workArea.width - width - 20;
    const targetY = savedOverlayPos ? savedOverlayPos.y : workArea.y + 24;

    mainWindow.setMinimumSize(360, 420);
    mainWindow.setBounds({ x: targetX, y: targetY, width, height });
    mainWindow.setAlwaysOnTop(true, 'screen-saver');
    mainWindow.setVisibleOnAllWorkspaces(true, { visibleOnFullScreen: true });
  } else {
    const ob = mainWindow.getBounds();
    savedOverlayPos = { x: ob.x, y: ob.y };

    currentOverlayState = false;
    mainWindow.setAlwaysOnTop(false);
    mainWindow.setVisibleOnAllWorkspaces(false);
    mainWindow.setMinimumSize(960, 640);

    const w = savedDashboardBounds.width || 1380;
    const h = savedDashboardBounds.height || 860;
    const x =
      typeof savedDashboardBounds.x === 'number'
        ? savedDashboardBounds.x
        : Math.round(workArea.x + (workArea.width - w) / 2);
    const y =
      typeof savedDashboardBounds.y === 'number'
        ? savedDashboardBounds.y
        : Math.round(workArea.y + (workArea.height - h) / 2);

    mainWindow.setBounds({ x, y, width: w, height: h });
  }
}

async function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1380,
    height: 860,
    minWidth: 960,
    minHeight: 640,
    frame: false,
    backgroundColor: '#101215',
    title: 'Setuponks',
    webPreferences: {
      preload: path.join(__dirname, 'preload.cjs'),
      contextIsolation: true,
      nodeIntegration: false,
    },
  });

  const splashHtml = `data:text/html;charset=utf-8,${encodeURIComponent(`
    <!doctype html>
    <html>
      <body style="margin:0;background:#101215;color:#e6e8ec;font-family:system-ui,sans-serif;display:grid;place-items:center;height:100vh;">
        <div style="text-align:center;">
          <div style="font-size:20px;font-weight:700;letter-spacing:0.05em;margin-bottom:8px;">
            SETUPONKS
          </div>
          <div style="font-size:13px;color:#9ba1ad;">Iniciando servicio local de telemetria...</div>
        </div>
      </body>
    </html>
  `)}`;
  mainWindow.loadURL(splashHtml);

  const health = await ensureBackendRunning();

  // Evitar que se muestre una interfaz vieja en cache tras actualizar
  try {
    await session.defaultSession.clearCache();
  } catch {
    // ignore
  }

  const devUrl = process.env.SETUPONKS_DEV_URL || 'http://localhost:5173';
  const prodWebIndex = app.isPackaged
    ? path.join(process.resourcesPath, 'web', 'index.html')
    : path.join(__dirname, '..', 'dist', 'index.html');

  if (app.isPackaged || process.env.SETUPONKS_PROD) {
    if (health && health.uiMounted) {
      mainWindow.loadURL(`http://127.0.0.1:8765/?v=${app.getVersion()}`);
    } else if (fs.existsSync(prodWebIndex)) {
      mainWindow.loadFile(prodWebIndex);
    } else {
      mainWindow.loadURL('http://127.0.0.1:8765');
    }
  } else {
    mainWindow.loadURL(devUrl);
  }

  mainWindow.on('focus', () => {
    const msSinceOverlayClick = Date.now() - lastOverlayPointerTs;
    if (currentOverlayState && msSinceOverlayClick > 500) {
      postWindowModeToBackend({ simulated_iracing_focus: false });
    }
  });
}

app.whenReady().then(async () => {
  await createWindow();

  globalShortcut.register('F8', () => {
    const nextOverlay = !currentOverlayState;
    postWindowModeToBackend({
      preference: nextOverlay ? 'overlay' : 'auto',
      simulated_iracing_focus: nextOverlay,
    });
  });

  ipcMain.on('setuponks:set-overlay-mode', (_event, isOverlay) => {
    applyWindowMorph(Boolean(isOverlay));
  });

  ipcMain.on('setuponks:overlay-click', () => {
    lastOverlayPointerTs = Date.now();
  });

  ipcMain.on('setuponks:win-minimize', () => {
    if (mainWindow) mainWindow.minimize();
  });

  ipcMain.on('setuponks:win-maximize', () => {
    if (!mainWindow) return;
    if (mainWindow.isMaximized()) {
      mainWindow.unmaximize();
    } else {
      mainWindow.maximize();
    }
  });

  ipcMain.on('setuponks:win-close', () => {
    if (mainWindow) mainWindow.close();
  });
});

app.on('before-quit', () => {
  stopBackendProcess();
});

app.on('will-quit', () => {
  globalShortcut.unregisterAll();
  stopBackendProcess();
});

app.on('window-all-closed', () => {
  stopBackendProcess();
  app.quit();
});
