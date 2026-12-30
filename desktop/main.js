// A window around standalone/ParametricHouse.html. The page has no access to Node, files or the internet.
const { app, BrowserWindow, Menu, session, shell } = require('electron'), path = require('path');
const page = app.isPackaged ? path.join(process.resourcesPath, 'ParametricHouse.html') : path.join(__dirname, '..', 'standalone', 'ParametricHouse.html');
app.whenReady().then(() => {
  session.defaultSession.webRequest.onBeforeRequest({ urls: ['http://*/*', 'https://*/*', 'ws://*/*', 'wss://*/*'] }, (q, done) => done({ cancel: true }));
  const open = () => { const w = new BrowserWindow({ width: 1400, height: 950, title: 'Parametric House', webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false } }); w.webContents.setWindowOpenHandler(({ url }) => { if (/^https:/.test(url)) shell.openExternal(url); return { action: 'deny' } }); w.webContents.on('will-navigate', e => e.preventDefault()); w.loadFile(page) };
  if (process.platform !== 'darwin') Menu.setApplicationMenu(Menu.buildFromTemplate([{ label: 'View', submenu: [{ role: 'reload' }, { role: 'zoomIn' }, { role: 'zoomOut' }, { role: 'resetZoom' }, { role: 'togglefullscreen' }] }]));
  open(); app.on('activate', () => BrowserWindow.getAllWindows().length || open());
});
app.on('window-all-closed', () => process.platform === 'darwin' || app.quit());
