const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('controls', {
  close: () => ipcRenderer.send('win-close'),
  minimize: () => ipcRenderer.send('win-minimize'),
  maximize: () => ipcRenderer.send('win-maximize'),
  onMaximizeChange: (cb) => ipcRenderer.on('maximized-change', (_, val) => cb(val)),
});

// Sandboxed preload: no fs access. Main process resolves the API key from
// the project .env and hands it over via synchronous IPC at load time.
contextBridge.exposeInMainWorld(
  'monitorConfig',
  ipcRenderer.sendSync('get-monitor-config'),
);

contextBridge.exposeInMainWorld('shell', {
  openExternal: (url) => ipcRenderer.send('open-external', url),
});
