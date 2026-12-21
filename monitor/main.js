const { app, BrowserWindow, ipcMain, session, shell } = require('electron');
const path = require('path');
const fs = require('fs');

app.setName('TUA Monitor');

// The API hides its monitor endpoints behind UAP_MONITOR_KEY (wrong key =>
// 404). Resolve the key the same way the backend does: env var first, then
// the project .env, so both sides always agree regardless of launch method.
function loadMonitorConfig() {
  let key = process.env.UAP_MONITOR_KEY || '';
  if (!key) {
    try {
      const env = fs.readFileSync(path.join(__dirname, '..', '.env'), 'utf8');
      const match = env.match(/^UAP_MONITOR_KEY=(.+)$/m);
      if (match) key = match[1].trim();
    } catch {
      /* .env missing — fall through to default */
    }
  }
  return {
    apiUrl: process.env.UAP_MONITOR_API || 'http://localhost:47143/api/monitor',
    key: key || 'tua-monitor-2026',
  };
}

const MONITOR_CONFIG = loadMonitorConfig();

ipcMain.on('get-monitor-config', (event) => {
  event.returnValue = MONITOR_CONFIG;
});

let win;

function createWindow() {
  win = new BrowserWindow({
    width: 1400,
    height: 900,
    minWidth: 900,
    minHeight: 600,
    title: 'TUA Security Monitor',
    backgroundColor: '#0a0b0e',
    frame: false,
    transparent: true,
    webPreferences: {
      nodeIntegration: false,
      contextIsolation: true,
      webSecurity: true,
      sandbox: true,
      allowRunningInsecureContent: false,
      preload: path.join(__dirname, 'preload.js'),
    },
  });

  // Block navigation to external URLs
  win.webContents.on('will-navigate', (event, url) => {
    if (!url.startsWith('file://')) {
      event.preventDefault();
    }
  });

  // Block new window creation (no popups)
  win.webContents.setWindowOpenHandler(() => ({ action: 'deny' }));

  // Deny all permission requests (camera, mic, geolocation, etc.)
  session.defaultSession.setPermissionRequestHandler((_wc, _perm, callback) => {
    callback(false);
  });

  win.loadFile(path.join(__dirname, 'index.html'));

  ipcMain.on('open-external', (_event, url) => {
    if (typeof url === 'string' && url.startsWith('https://')) {
      shell.openExternal(url);
    }
  });

  ipcMain.on('win-close', () => win.close());
  ipcMain.on('win-minimize', () => win.minimize());
  ipcMain.on('win-maximize', () => {
    if (win.isMaximized()) {
      win.unmaximize();
    } else {
      win.maximize();
    }
  });

  win.on('maximize', () => win.webContents.send('maximized-change', true));
  win.on('unmaximize', () => win.webContents.send('maximized-change', false));
}

app.on('ready', createWindow);
app.on('window-all-closed', () => app.quit());
