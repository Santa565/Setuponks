const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('setuponksDesktop', {
  isElectron: true,
  setOverlayMode: (isOverlay) => ipcRenderer.send('setuponks:set-overlay-mode', Boolean(isOverlay)),
  notifyOverlayClick: () => ipcRenderer.send('setuponks:overlay-click'),
  minimize: () => ipcRenderer.send('setuponks:win-minimize'),
  toggleMaximize: () => ipcRenderer.send('setuponks:win-maximize'),
  closeApp: () => ipcRenderer.send('setuponks:win-close'),
});
