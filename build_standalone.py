"""Packs the whole program into one file: standalone/ParametricHouse.html. It opens with a double click and needs no internet, no Python and no server.

Run after any change:  python build_start.py && python build_standalone.py
"""
import base64, gzip, json, pathlib, re

root = pathlib.Path(__file__).parent
text = lambda p: (root / p).read_text(encoding="utf-8")
b64 = lambda raw: base64.b64encode(raw).decode()
safe = lambda js: re.sub(r"</(script)", r"<\\/\1", js, flags=re.I)

page = text("index.html")
app = text("app.js")
files = ["engine/" + f for f in re.search(r"const FILES = \[(.*?)\]", app, re.S).group(1).replace("'", "").replace(" ", "").split(",") if f]
missing = {p.name for p in (root / "engine").iterdir() if p.suffix in (".py", ".json")} - {f[7:] for f in files}
assert not missing, "FILES in app.js does not name " + ", ".join(sorted(missing))
files += ["start.json"] + ["pyodide/" + f for f in ("pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json")]
pack = {f: b64(gzip.compress((root / f).read_bytes(), 9, mtime=0)) for f in files}

# fonts go into the style sheet
css = re.sub(r"url\((barlow[^)]+)\)", lambda m: "url(data:font/woff2;base64," + b64((root / "lib/barlow" / m[1]).read_bytes()) + ")", text("lib/barlow/barlow.css"))
page, n = re.subn(r'<link rel="stylesheet" href="lib/barlow/barlow.css">', lambda m: "<style>" + css + "</style>", page)
assert n == 1

# everything that the page would fetch comes out of the pack instead
unpack = """
self.PACKED = JSON.parse(document.getElementById('packed').textContent);
{ const kept = {}, TYPE = { wasm: 'application/wasm', mjs: 'text/javascript', json: 'application/json' }, name = u => (String(u?.url || u).match(/(?:pyodide|engine)\\/[\\w.-]+$|start\\.json$/) || [])[0];
  const open = f => kept[f] ||= (async () => { const s = atob(PACKED[f]), a = new Uint8Array(s.length); for (let i = 0; i < s.length; i++) a[i] = s.charCodeAt(i); return new Response(new Blob([a]).stream().pipeThrough(new DecompressionStream('gzip'))).arrayBuffer() })();
  const far = self.fetch.bind(self); self.fetch = async (u, o) => { const f = name(u); return f && PACKED[f] ? new Response(await open(f), { headers: { 'Content-Type': TYPE[f.split('.').pop()] || 'application/octet-stream' } }) : far(u, o) };
  self.PACKED_MODULE = async u => { const f = name(u); return f && PACKED[f] ? URL.createObjectURL(new Blob([await open(f)], { type: 'text/javascript' })) : u } }
"""
loader = text("pyodide/pyodide.js")
loader, n = re.subn(r"async e=>await import\(/\* webpackIgnore \*/e\)", "async e=>await import(/* webpackIgnore */await self.PACKED_MODULE(e))", loader)
assert n == 1, "pyodide.js has changed"
loader = re.sub(r"//# sourceMappingURL=.*", "", loader)

def inline(m):
    return "<script>" + safe(text(m[1])) + "</script>"

head = '<script type="application/json" id="packed">' + json.dumps(pack) + "</script>\n<script>" + unpack + "</script>\n<script>" + safe(loader) + "</script>\n"
first = page.index('<script src="draw.js">')
page = page[:first] + head + page[first:]
page, n = re.subn(r'<script src="([^"]+)"></script>', inline, page)
assert n >= 10 and not re.search(r'(?:src|href)="(?!https?:|#|data:|mailto:)[^"]', page), "something is still outside the file"
page = page.replace("<head>", "<head>\n<!-- Built by build_standalone.py from the files of this repository. Change those, not this. -->", 1) if "<head>" in page else page
out = root / "standalone" / "ParametricHouse.html"
out.parent.mkdir(exist_ok=True)
out.write_text(page, encoding="utf-8")
print("{} files packed, {:.1f} MB: {}".format(len(pack), out.stat().st_size / 1e6, out))
