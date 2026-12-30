// The desktop program: a window around standalone/ParametricHouse.html with a File menu.
// The page has no access to Node, files or the internet. This file reads and writes the files that you pick in a
// dialog, and asks the page only for text (see project.js).
const { app, BrowserWindow, Menu, dialog, session, shell } = require('electron'), path = require('path'), fs = require('fs');
const page = app.isPackaged ? path.join(process.resourcesPath, 'ParametricHouse.html') : path.join(__dirname, '..', 'standalone', 'ParametricHouse.html');
const NAME = 'Parametric House', memory = path.join(app.getPath('userData'), 'window.json');
let kept = {}; try { kept = JSON.parse(fs.readFileSync(memory, 'utf8')) } catch { }
const keep = o => { kept = { ...kept, ...o }; try { fs.writeFileSync(memory, JSON.stringify(kept)) } catch { } };
let win = null, file = null, saved = null, closing = false, ready = false, waiting = null;

const ask = (what, ...args) => win.webContents.executeJavaScript(`HOUSE.${what}(${args.map(a => JSON.stringify(a)).join(',')})`);
const problem = (title, detail) => dialog.showMessageBox(win, { type: 'warning', title: NAME, message: title, detail: String(detail || '') });
const title = () => win.setTitle(file ? `${path.basename(file)} - ${NAME}` : NAME);
const shortName = () => file ? path.basename(file, path.extname(file)) : '';
const known = f => { file = f; keep({ recent: [f, ...(kept.recent || []).filter(x => x !== f)].slice(0, 6), folder: path.dirname(f) }); title(); menu() };
const start = name => path.join(kept.folder && fs.existsSync(kept.folder) ? kept.folder : app.getPath('documents'), name);

// a file that is half written because of a crash or a full disk must not replace a good one
function write(f, data) { const t = f + '.part'; try { fs.writeFileSync(t, data); fs.renameSync(t, f) } catch (e) { try { fs.unlinkSync(t) } catch { } throw e } }

async function save(as) {
  let f = file; const text = await ask('project');
  if (as || !f) { const r = await dialog.showSaveDialog(win, { title: 'Save the project', defaultPath: f || start(await ask('fileName', 'project', 'json')), filters: [{ name: 'House project', extensions: ['json'] }] }); if (r.canceled || !r.filePath) return false; f = r.filePath }
  try { write(f, text) } catch (e) { await problem('The project could not be saved.', e.message); return false }
  saved = text; known(f); return true;
}
// true when it is fine to go on: nothing to lose, saved, or you chose not to save
async function settled() {
  if (!file || !ready || await ask('project') === saved) return true;
  const { response } = await dialog.showMessageBox(win, { type: 'question', title: NAME, message: `Save the changes in ${path.basename(file)}?`, buttons: ['Save', 'Do not save', 'Cancel'], defaultId: 0, cancelId: 2, noLink: true });
  return response === 0 ? save() : response === 1;
}
async function open(f) {
  if (!await settled()) return;
  if (!f) { const r = await dialog.showOpenDialog(win, { title: 'Open a project', defaultPath: start(''), properties: ['openFile'], filters: [{ name: 'House project', extensions: ['json'] }] }); if (r.canceled || !r.filePaths[0]) return; f = r.filePaths[0] }
  let text; try { if (fs.statSync(f).size > 1e6) throw Error('This file is too large to be a project.'); text = fs.readFileSync(f, 'utf8') } catch (e) { keep({ recent: (kept.recent || []).filter(x => x !== f) }); menu(); return problem('The file could not be opened.', e.message) }
  const bad = await ask('open', text); if (bad) return problem(path.basename(f) + ' could not be opened.', bad);
  await win.webContents.executeJavaScript('new Promise(r => requestAnimationFrame(() => setTimeout(r, 50)))');      // let it calculate, then remember this as the saved state
  known(f); saved = await ask('project');
}
async function fresh() { if (!await settled()) return; await win.webContents.executeJavaScript("document.getElementById('reset').click()"); file = saved = null; title() }
async function list(what, label) {
  const r = await dialog.showSaveDialog(win, { title: label, defaultPath: start(await ask('fileName', what, 'csv')), filters: [{ name: 'Table for Excel (CSV)', extensions: ['csv'] }] }); if (r.canceled || !r.filePath) return;
  try { write(r.filePath, await ask(what)); keep({ folder: path.dirname(r.filePath) }); shell.showItemInFolder(r.filePath) } catch (e) { problem('The list could not be saved.', e.message) }
}
async function pdf() {
  const html = await ask('report', shortName()), tmp = path.join(app.getPath('temp'), `parametric-house-${process.pid}.html`), w = new BrowserWindow({ show: false, webPreferences: { sandbox: true, contextIsolation: true, javascript: false } });
  try { fs.writeFileSync(tmp, html); await w.loadFile(tmp); return await w.webContents.printToPDF({ preferCSSPageSize: true, printBackground: true, displayHeaderFooter: true, headerTemplate: '<span></span>', footerTemplate: '<div style="font:8px Arial;width:100%;text-align:center;color:#5b6066">Concept stage only, not a structural design. Page <span class="pageNumber"></span> of <span class="totalPages"></span></div>' }) }
  finally { w.destroy(); fs.rmSync(tmp, { force: true }) }
}
async function report() {
  const r = await dialog.showSaveDialog(win, { title: 'Report as PDF', defaultPath: start(await ask('fileName', 'report', 'pdf')), filters: [{ name: 'PDF', extensions: ['pdf'] }] }); if (r.canceled || !r.filePath) return;
  try { write(r.filePath, await pdf()); keep({ folder: path.dirname(r.filePath) }); const bad = await shell.openPath(r.filePath); if (bad) shell.showItemInFolder(r.filePath) } catch (e) { problem('The report could not be made.', e.message) }
}
const safe = f => () => { if (win && ready) Promise.resolve(f()).catch(e => problem('That did not work.', e.message)) };

function menu() {
  const mac = process.platform === 'darwin', recent = (kept.recent || []).map(f => ({ label: path.basename(f), sublabel: path.dirname(f), click: safe(() => open(f)) }));
  Menu.setApplicationMenu(Menu.buildFromTemplate([...(mac ? [{ role: 'appMenu' }] : []),
    { label: 'File', submenu: [{ label: 'New', accelerator: 'CmdOrCtrl+N', click: safe(fresh) }, { label: 'Open…', accelerator: 'CmdOrCtrl+O', click: safe(() => open()) }, { label: 'Open recent', enabled: recent.length > 0, submenu: recent }, { type: 'separator' },
      { label: 'Save', accelerator: 'CmdOrCtrl+S', click: safe(() => save()) }, { label: 'Save as…', accelerator: 'CmdOrCtrl+Shift+S', click: safe(() => save(true)) }, { type: 'separator' },
      { label: 'Report as PDF…', accelerator: 'CmdOrCtrl+P', click: safe(report) }, { label: 'Materials list (CSV)…', click: safe(() => list('materials', 'Materials list')) }, { label: 'Fixings list (CSV)…', click: safe(() => list('fixings', 'Fixings list')) }, { type: 'separator' }, mac ? { role: 'close' } : { role: 'quit' }] },
    { role: 'editMenu' }, { label: 'View', submenu: [{ role: 'zoomIn' }, { role: 'zoomOut' }, { role: 'resetZoom' }, { role: 'togglefullscreen' }, { type: 'separator' }, { role: 'reload' }] },
    { label: 'Help', submenu: [{ label: 'Source code and notes on GitHub', click: () => shell.openExternal('https://github.com/DeivisBara/ParametricHouse') }, { label: 'About', click: () => dialog.showMessageBox(win, { title: NAME, message: `${NAME} ${app.getVersion()}`, detail: 'Concept calculator for a single-storey timber house. Not a structural design. Works without internet; nothing leaves this computer.' }) }] }]));
}

function window() {
  const { screen } = require('electron'), b = kept.bounds, seen = b && screen.getAllDisplays().some(({ workArea: a }) => b.x < a.x + a.width - 100 && b.x + b.width > a.x + 100 && b.y >= a.y - 10 && b.y < a.y + a.height - 100);     // a second screen may be gone
  win = new BrowserWindow({ width: 1400, height: 950, minWidth: 420, minHeight: 500, ...(seen ? b : {}), title: NAME, show: false, backgroundColor: '#ffffff', webPreferences: { contextIsolation: true, sandbox: true, nodeIntegration: false, spellcheck: false } });
  if (kept.wide) win.maximize(); win.once('ready-to-show', () => win.show()); ready = false;
  win.on('page-title-updated', e => e.preventDefault());
  win.webContents.setWindowOpenHandler(({ url }) => { if (/^https:/.test(url)) shell.openExternal(url); return { action: 'deny' } }); win.webContents.on('will-navigate', e => e.preventDefault());
  win.webContents.on('did-start-loading', () => { ready = false });
  win.webContents.on('did-finish-load', async () => {
    try { await ask('desktop'); await win.webContents.executeJavaScript("new Promise(r => { const t = setInterval(() => { if (HOUSE.ready() || /did not start/.test(document.getElementById('status').textContent)) { clearInterval(t); r() } }, 100) })"); ready = await ask('ready') } catch { return }
    if (waiting) { const f = waiting; waiting = null; open(f).catch(e => problem('The file could not be opened.', e.message)) }
  });
  win.on('close', e => {
    keep({ bounds: win.getNormalBounds(), wide: win.isMaximized() }); if (closing) return;
    e.preventDefault(); settled().then(ok => { if (ok) { closing = true; win.close() } }, () => { closing = true; win.close() });
  });
  win.on('closed', () => { win = null; closing = false; file = saved = null }); win.loadFile(page); title();
}
const given = argv => argv.slice(1).find(a => /\.json$/i.test(a) && fs.existsSync(a));

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.on('second-instance', (_, argv, cwd) => { const f = argv.slice(1).filter(a => /\.json$/i.test(a)).map(a => path.resolve(cwd, a)).find(f => fs.existsSync(f)); if (win) { if (win.isMinimized()) win.restore(); win.focus(); if (f) ready ? safe(() => open(f))() : waiting = f } });
  app.on('open-file', (e, f) => { e.preventDefault(); ready ? safe(() => open(f))() : waiting = f });
  app.whenReady().then(() => {
    session.defaultSession.webRequest.onBeforeRequest({ urls: ['http://*/*', 'https://*/*', 'ws://*/*', 'wss://*/*'] }, (q, done) => done({ cancel: true }));
    session.defaultSession.setPermissionRequestHandler((_, what, done) => done(['clipboard-sanitized-write', 'fullscreen'].includes(what)));
    waiting ||= given(process.argv); menu(); window(); app.on('activate', () => win || window());
  });
  app.on('window-all-closed', () => process.platform === 'darwin' || app.quit());
}
