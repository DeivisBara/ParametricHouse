// Drives the packed desktop program through its menus. Needs playwright-core and, on Linux without a screen, xvfb-run.
// Run: node tests/desktop.test.js desktop/dist/linux-unpacked/parametric-house
const { _electron } = require(process.env.PLAYWRIGHT || 'playwright-core'), fs = require('fs'), cp = require('child_process');
const home = fs.mkdtempSync(require('os').tmpdir() + '/house-'), exe = process.argv[2], O = home + '/out/', args = ['--no-sandbox', '--use-gl=angle', '--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--user-data-dir=' + home + '/profile'];
fs.mkdirSync(O); const ok = (n, c, x = '') => { console.log(c ? 'ok  ' : 'FAIL', n, x); if (!c) process.exitCode = 1 };
async function up(extra = []) {
  const a = await _electron.launch({ executablePath: exe, args: [...args, ...extra] }), w = await a.firstWindow(); w.on('pageerror', e => ok('no page errors', false, e.message));
  await a.evaluate(({ dialog, shell }) => { global.T = { save: null, open: null, box: 1, seen: [], shown: [] }; dialog.showSaveDialog = async (_, o) => { T.seen.push(['save', o.defaultPath]); return T.save ? { filePath: T.save, canceled: false } : { canceled: true } }; dialog.showOpenDialog = async () => T.open ? { filePaths: [T.open], canceled: false } : { canceled: true, filePaths: [] }; dialog.showMessageBox = async (_, o) => { T.seen.push(['box', o.message, o.detail]); return { response: T.box } }; shell.openPath = async f => { T.shown.push(f); return '' }; shell.showItemInFolder = f => T.shown.push(f); shell.openExternal = async f => T.shown.push(f) });
  await w.waitForFunction("self.HOUSE && HOUSE.ready()", null, { timeout: 90000 }); await w.waitForTimeout(700);
  const T = (o = {}) => a.evaluate((_, o) => { Object.assign(T, o); return JSON.parse(JSON.stringify(T)) }, o), menu = async (...n) => { await a.evaluate(({ Menu }, n) => { let m = Menu.getApplicationMenu(); for (const x of n) { const i = m.items.find(i => i.label === x); if (!i) throw Error('no menu ' + x); m = i.submenu || i } m.click() }, n); await w.waitForTimeout(700) };
  const set = (k, v) => w.evaluate(([k, v]) => { const e = document.getElementById(k); e.value = v; e.dispatchEvent(new Event('input', { bubbles: true })) }, [k, v]).then(() => w.waitForTimeout(250)), state = () => w.evaluate("JSON.stringify(D.settings())"), title = () => a.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].getTitle());
  return { a, w, T, menu, set, state, title };
}
(async () => {
  let { a, w, T, menu, set, state, title } = await up();
  ok('page cannot reach node', await w.evaluate("typeof require + typeof process") === 'undefinedundefined'); ok('File button hidden, menu used instead', await w.evaluate("document.getElementById('file').offsetWidth") === 0);
  ok('internet blocked', await w.evaluate("fetch('https://example.com').then(() => 'open', () => 'blocked')") === 'blocked'); ok('title', await title() === 'Parametric House');
  await set('length', '13.2'); await set('j_stud_plate', 'screws'); const s1 = await state();
  await menu('File', 'Save'); ok('cancelled save leaves nothing', !fs.readdirSync(O).length && await title() === 'Parametric House');
  await T({ save: O + 'Māja (1).json' }); await menu('File', 'Save'); ok('saved', JSON.parse(fs.readFileSync(O + 'Māja (1).json')).settings.length === 13.2, await title()); ok('suggested name', (await T()).seen.at(-1)[1].endsWith('house 13.2x7.2 project.json'), (await T()).seen.at(-1)[1]);
  await set('length', '9'); const n = (await T()).seen.length; await menu('File', 'Save'); ok('second save asks nothing', (await T()).seen.length === n && JSON.parse(fs.readFileSync(O + 'Māja (1).json')).settings.length === 9);
  await set('length', '13.2'); await T({ save: O + 'b.json' }); await menu('File', 'Save as…'); ok('save as', fs.existsSync(O + 'b.json') && /^b\.json/.test(await title()));
  await set('width', '9'); await T({ box: 2 }); await menu('File', 'New'); ok('cancel keeps the work', JSON.parse(await state())[0].width === 9 && /Save the changes in b.json/.test((await T()).seen.at(-1)[1]));
  await T({ box: 1 }); await menu('File', 'New'); ok('new', JSON.parse(await state())[0].length === 12 && await title() === 'Parametric House');
  await T({ open: O + 'b.json' }); await menu('File', 'Open…'); ok('opened again, same house', await state() === s1, await title());
  const q = (await T()).seen.length; await menu('File', 'New'); ok('nothing changed, nothing asked', (await T()).seen.length === q);
  for (const [f, t] of [['bad.json', 'hello'], ['empty.json', ''], ['other.json', '{"a":1}'], ['big.json', ' '.repeat(2e6)]]) { fs.writeFileSync(O + f, t); await T({ open: O + f }); const was = await state(); await menu('File', 'Open…'); const m = (await T()).seen.at(-1); ok('refused ' + f, await state() === was && m[0] === 'box' && await title() === 'Parametric House', m.slice(1).join(' ')) }
  await menu('File', 'Open recent', 'b.json'); ok('open recent', await state() === s1); fs.unlinkSync(O + 'Māja (1).json'); await menu('File', 'Open recent', 'Māja (1).json'); ok('missing recent file', /could not be opened/.test((await T()).seen.at(-1)[1]) && await state() === s1);
  await T({ save: O + 'r.pdf' }); await menu('File', 'Report as PDF…'); await w.waitForTimeout(4000); ok('report', fs.existsSync(O + 'r.pdf') && (await T()).shown.at(-1) === O + 'r.pdf', cp.execSync(`pdfinfo ${O}r.pdf | grep -E "Pages|Title|Page size"`).toString().replace(/\s+/g, ' '));
  for (const [m, f] of [['Materials list (CSV)…', 'm.csv'], ['Fixings list (CSV)…', 'f.csv']]) { await T({ save: O + f }); await menu('File', m); ok(m, fs.readFileSync(O + f, 'utf8').split('\n').length > 12) }
  await T({ save: '/proc/nope/x.json' }); await menu('File', 'Save as…'); ok('folder without access', /could not be saved/.test((await T()).seen.at(-1)[1]) && /^b\.json/.test(await title()));
  ok('no half files left', !fs.readdirSync(O).some(f => f.endsWith('.part')) && !fs.readdirSync('/tmp').some(f => /^parametric-house-\d+\.html/.test(f)));
  await menu('Help', 'Source code and notes on GitHub'); ok('link opens outside', (await T()).shown.at(-1).startsWith('https://github.com/'));
  await a.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].setBounds({ x: 20, y: 20, width: 1100, height: 760 })); await w.waitForTimeout(300); 
  await set('width', '8.4'); await T({ box: 2 }); await a.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].close()); await w.waitForTimeout(500); ok('closing can be cancelled', await a.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows().length) === 1);
  await T({ box: 0 }); const gone = a.waitForEvent('close'); await a.evaluate(({ BrowserWindow }) => { BrowserWindow.getAllWindows()[0].close() }).catch(() => { }); await gone; ok('save on closing', JSON.parse(fs.readFileSync(O + 'b.json')).settings.width === 8.4);
  ({ a, w, T, menu, set, state, title } = await up([O + 'b.json'])); await w.waitForTimeout(800); ok('started with a file', /^b\.json/.test(await title()) && JSON.parse(await state())[0].width === 8.4); const b = await a.evaluate(({ BrowserWindow }) => BrowserWindow.getAllWindows()[0].getBounds()); ok('window size kept', b.width === 1100 && b.height === 760, JSON.stringify(b));
  await w.locator('#tabs button', { hasText: 'Structure' }).click(); await w.locator('#subs button', { hasText: 'Load cases' }).click(); await w.waitForSelector('#m4', { timeout: 60000 }); ok('3D calculation', true); await a.close();
})().catch(e => { console.log('FAIL', e.stack.slice(0, 900)); process.exit(1) });
