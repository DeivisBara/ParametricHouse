"""The whole house as a 3D model: bars for timber and steel, membranes with their own nails for every sheet, piles on springs. fem.js solves it.
x along the house, y from the entrance side to the back, z up from the floor. Units kN and m."""
import math
from . import variants
from .fasteners import SHEET
from . import truss
from .structure import CAT, FLOOR_LIVE, G, PART_BRACE, Q

STEEL = 210e6


def rect(name, kind, b, h, ly=0, lz=0, n=1, grade="C24", f=True, strap=False):
    """b x h in mm, depth h is the strong direction. n pieces side by side act as one."""
    m = CAT["timber"][grade]
    B, H = b / 1000, h / 1000
    return dict(name=name, kind=kind, b=b * n, h=h, E=m["E"] * 1e3, G=m["E"] * 1e3 / 16, A=n * B * H, Iy=n * B * H ** 3 / 12, Iz=n * H * B ** 3 / 12, J=n * max(H * B ** 3, B * H ** 3) / 3 * .3 + 1e-9, Wy=n * B * H * H / 6, Wz=n * H * B * B / 6, ly=ly, lz=lz, strap=strap,
                f=dict(fm=m["fm"], fc=m["fc0"], ft=m["ft0"], fv=m["fv"], E05=m["E05"], gM=m["gM"]) if f else None)


def strap(name, kind, b, t, n=1):
    A = n * b * t / 1e6
    I = 1e-10
    return dict(name=name, kind=kind, b=b, h=t, E=STEEL, G=8e7, A=A / 2, Iy=I, Iz=I, J=I, Wy=1e-9, Wz=1e-9, ly=0, lz=0, strap=True, f=dict(steel=1, Nrd=n * min(b * t * 250 / 1000, .9 * (b - 13.5) * t * 330 / 1250)))


# in-plane stiffness (N/mm2) and design strength (N/mm2 at kmod 0.9) of the sheets, mean values: OSB/3 of EN 12369-1, 1 = along the house or wall, 2 = upright or across
OSB = dict(E1=3.0e6, E2=3.8e6, G=1.08e6, nu=.2, f=dict(t=5.3, c=9.5, v=5.1))
GYPSUM = dict(E1=2.5e6, E2=2.5e6, G=.9e6, nu=.3, f=dict(t=.6, c=2.2, v=.8))
class Model:
    def __init__(self):
        self.nodes, self.at, self.bars, self.secs, self.boards, self.types, self.links, self.springs, self.sid, self.tid = [], {}, [], [], [], [], [], [], {}, {}
        self.ups = [(0, 0, 1), (0, 1, 0), (1, 0, 0)]

    def node(self, x, y, z, tag=""):
        k = (round(x, 3), round(y, 3), round(z, 3), tag)
        if k not in self.at:
            self.at[k] = len(self.nodes); self.nodes.append(k[:3])
        return self.at[k]

    def sec(self, s):
        k = repr(sorted(s.items(), key=str))
        if k not in self.sid:
            self.sid[k] = len(self.secs); self.secs.append(s)
        return self.sid[k]

    def bar(self, a, b, s, up=0, rel=0, group=""):
        if a != b:
            self.bars.append([a, b, self.sec(s), up, rel, group])
            return len(self.bars) - 1

    def type(self, name, kind, mm, slip, cap, nail, **more):
        """A sheet material with its nails: slip in N/mm for one nail, cap in kN/m, nail strength in kN."""
        t = dict(name=name, t=mm / 1000, k=slip, cap=round(cap, 2), nail=round(nail, 3), **kind, **more)
        k = repr(t)
        if k not in self.tid:
            self.tid[k] = len(self.types); self.types.append(t)
        return self.tid[k]

    def board(self, t, group, n, c, hu, hv, h):
        if any(any(q) for q in c):
            self.boards.append(dict(t=t, g=group, n=n, c=c, hu=hu, hv=hv, h=h))

    def carpet(self, t, group, us, vs, node, wide, tall, s, lines, h):
        """Whole boards laid over a grid of joints. lines: every inner grid line that has timber behind it, u or v."""
        cu, cv = cuts(us, wide), cuts(vs, tall)
        for a, b in zip(cu, cu[1:]):
            for c, d in zip(cv, cv[1:]):
                U, V = us[a:b + 1], vs[c:d + 1]
                n = [[node(x, y) for y in V] for x in U]
                hu = [[s if j in (0, len(V) - 1) else 2 * s if "u" in lines else 0 for j in range(len(V))] for _ in U[1:]]
                hv = [[s if i in (0, len(U) - 1) else 2 * s if "v" in lines else 0 for _ in V[1:]] for i in range(len(U))]
                self.board(t, group, n, [[1] * (len(V) - 1) for _ in U[1:]], hu, hv, h)

    def finish(self, sets):
        """Number the joints along the house, so the equations stay narrow."""
        order = sorted(range(len(self.nodes)), key=lambda i: (self.nodes[i][0], self.nodes[i][1], self.nodes[i][2]))
        new = {o: n for n, o in enumerate(order)}
        r3 = lambda v: [round(x, 4) for x in v]
        return dict(nodes=[self.nodes[i] for i in order], ups=self.ups, secs=self.secs, types=self.types, bars=[[new[b[0]], new[b[1]], *b[2:]] for b in self.bars], boards=[dict(b, n=[[new[i] if i >= 0 else -1 for i in q] for q in b["n"]]) for b in self.boards],
                    links=[[new[l[0]], new[l[1]], *l[2:]] for l in self.links], springs=[[new[q[0]], *q[1:]] for q in self.springs],
                    sets={k: dict(nodes=[[new[n], *r3(v)] for n, v in q["nodes"].items()], bars=[[b, *r3(v)] for b, v in q["bars"].items()]) for k, q in sets.items()})


def grid(size, must=()):
    """600 mm grid that also passes through the given places."""
    g = [round(i * 0.6, 3) for i in range(int(size / .6 + .5) + 1)]
    g[-1] = size
    for m in must:
        i = min(range(len(g)), key=lambda i: abs(g[i] - m))
        if abs(g[i] - m) < 1e-3:
            continue
        if 0 < i < len(g) - 1 and all(abs(g[i] - q) > 1e-3 for q in must):
            g[i] = m
        else:
            g.append(m); g.sort()
    return [round(v, 4) for v in g]


def cuts(g, size):
    """Board joints: the grid line that lies furthest within one board width of the last joint."""
    out = [0]
    while out[-1] < len(g) - 1:
        a = out[-1]
        b = max([i for i in range(a + 1, len(g)) if g[i] <= g[a] + size + .02] or [a + 1])
        if len(g) - 1 - b and g[-1] - g[b] < .25:                       # no slivers at the end
            b = max(a + 1, b - 1)
        out.append(b)
    return out


def build(p, s, plan):
    M = Model()
    L, W, sp, D, mono, slab = p["length"], p["width"], s["roof_spacing"], p["stud"], s["mono"], p["foundation"] == "slab"
    H = s["wall_h"]
    lines = [l["y"] for l in s["lines"]] or [0, W]
    tr = sorted({round(min(L, i * sp), 3) for i in range(s["roof_count"])})
    if not mono:
        P, B, tops, bots = truss.geometry(p["truss"], W, max(.4, s["rise"]))
    ys = grid(W, sorted({round(v, 4) for v in [*lines[1:-1], *([P[i][0] for i in bots] if not mono else [W / 2])]}))
    xs = grid(L)
    xt = sorted(set(xs) | set(tr))
    top = lambda y: H + (s["high"] - H) * y / W if mono else H
    span = lambda g, i: ((g[i + 1] if i + 1 < len(g) else g[i]) - (g[i - 1] if i else g[i])) / 2
    sets = {k: dict(nodes={}, bars={}) for k in ("G", "S1", "S2", "Q", "front", "back", "left", "right", "twist", "liftfront", "liftleft")}

    def on_bar(name, b, x=0, y=0, z=0):
        o = sets[name]["bars"].setdefault(b, [0, 0, 0]); o[0] += x; o[1] += y; o[2] += z

    def on_node(name, n, x=0, y=0, z=0):
        o = sets[name]["nodes"].setdefault(n, [0, 0, 0]); o[0] += x; o[1] += y; o[2] += z

    # ---- floor, beams and piles
    floor = {}
    if not slab:
        jb, jh = s["joist"]
        bb, bh = s["beam"]
        J, Bm, seat = rect("Floor joist {}×{}".format(jb, jh), "joist", jb, jh, js(lines), .6), rect("Ground beam {}×{}".format(bb, bh), "ground beam", bb, bh, 0, .6, grade="GL24h"), rect("Blocking and angles", "seat", 90, bb, f=False)
        J2 = rect("End joist, double 45×{}".format(jh) if jb == 45 else "End joist, double", "joist", jb, jh, js(lines), .3, 2)
        gap = 0 if s["flush"] else (jh + bh) / 2000
        for x in xs:
            for y in ys:
                floor[x, y] = M.node(x, y, 0)
        for x in xs:
            for a, b in zip(ys, ys[1:]):
                rel = (1 if a in lines else 0) + (2 if b in lines else 0)
                i = M.bar(floor[x, a], floor[x, b], J if 0 < x < L else J2, 0, rel, "floor")
                w = .6 if 0 < x < L else .3
                on_bar("G", i, z=-(s["floor_load"] - FLOOR_LIVE) * w); on_bar("Q", i, z=-FLOOR_LIVE * w)
        strip = rect("Glued joint of the floor boards", "skin", 200, 22, f=False)
        for a, b in zip(xs, xs[1:]):
            for y in ys:
                M.bar(floor[a, y], floor[b, y], strip, 1, 0, "floor")
        M.carpet(M.type("Floor board 22 mm", OSB, 22, 700, 4.0, .6), "floor", xs, ys, lambda x, y: floor[x, y], 1.2, 2.4, 150, "v", .3)
        rim = rect("Rim joist 45×{}".format(jh), "rim joist", 45, jh, f=False)
        foot_ = {y: sorted({round(v, 4) for o in plan["openings"][k] for v in (o[0] - o[1] / 2, o[0] + o[1] / 2)} | ({round(e, 4) for q in s["brace"][k]["parts"] for e in q} if p["bracing"] in ("corner", "strap") else set())) for y, k in ((0, "S"), (W, "N"))}
        foot_ = {y: [round(v, 3) for v in q] for y, q in foot_.items()}
        for y in (0, W):
            row_ = sorted(set(xs) | set(foot_[y]))
            for a, b in zip(row_, row_[1:]):
                M.bar(M.node(a, y, 0), M.node(b, y, 0), rim, 0, 0, "floor")
        base = s["base"]
        kv = 1.0 / max(.0004, base["settle"] / 1000) * s["raw"]["pile"]["load"] / 1.4 if base["settle"] else 2e4
        if base["kind"] == "pile":
            d, t = base["tube"] / 1000, base["wall"] / 1000
            di = d - 2 * t
            A, I = math.pi / 4 * (d * d - di * di), math.pi / 64 * (d ** 4 - di ** 4)
            tube = dict(name="Pile tube {:g}".format(base["tube"]), kind="pile", b=base["tube"], h=base["tube"], E=STEEL, G=8e7, A=A, Iy=I, Iz=I, J=2 * I, Wy=I / d * 2, Wz=I / d * 2, ly=0, lz=0, strap=False, f=dict(steel=1, Nrd=base["Nrd"], Mrd=base["Mrd"]))
            arm = base["arm"]
        else:
            tube, arm = dict(name="Pad column", kind="pile", b=300, h=300, E=3e7, G=1.2e7, A=.09, Iy=6.75e-4, Iz=6.75e-4, J=1e-3, Wy=4.5e-3, Wz=4.5e-3, ly=0, lz=0, strap=False, f=None), .6
        for y in lines:
            here = [x for x, v in s["supports"] if abs(v - y) < .01]
            line = sorted(set(xs) | {round(x, 3) for x in here} | set(foot_.get(y, [])))
            nd = {x: M.node(x, y, 0) if s["flush"] else M.node(x, y, -gap, "beam") for x in line}
            for a, b in zip(line, line[1:]):
                i = M.bar(nd[a], nd[b], Bm, 0, 0, "beam"); on_bar("G", i, z=-.15)
            if gap:
                for x in sorted(set(xs) | set(foot_.get(y, []))):
                    M.bar(nd[x], M.node(x, y, 0), seat, 1, 0, "seat")
            for x in here:
                f = M.node(x, y, -gap - bh / 2000 - arm, "ground")
                M.bar(f, nd[round(x, 3)], tube, 2, 0, "pile")
                M.springs.append([f, 1e6, 1e6, kv, 1e5, 1e5, 1e5])

    # ---- outside walls
    lv = sorted({0.0, 2.1} | {round(2.1 - o[2], 2) for k in "SNEW" for o in plan["openings"][k] if o[2] < 2})
    z = max(lv)
    if len(lv) == 2:
        lv = [0.0, 1.05, 2.1]
    while mono and s["high"] - z > 1.3:
        z = round(z + (s["high"] - z) / math.ceil((s["high"] - z) / 1.2), 3); lv.append(z)
    per = .6 / (p["stud_spacing"] / 1000)
    held = .15 if p["bracing"] in ("osb_in", "osb_out") else .6
    walls, tops_, stub = {}, {}, []
    for k in "SNWE":
        long, len_ = k in "SN", L if k in "SN" else W
        g_all, br = xt if long else ys, s["brace"][k]
        th = (lambda t: s["high"] if k == "N" else H) if long else top
        at = (lambda t, z, k=k: M.node(t, 0 if k == "S" else W, z)) if long else (lambda t, z, k=k: M.node(0 if k == "W" else L, t, z))
        ups = 1 if long else 2
        ops = [(round(c - w / 2, 3), round(c + w / 2, 3), round(2.1 - h, 2) if h < 2 else 0.0) for c, w, h, _ in plan["openings"][k]]
        edges = {0.0, len_} | {e for a, b, _ in ops for e in (a, b)}
        parts, nail = br["parts"], br["nail"] or 150
        if p["bracing"] in ("corner", "strap"):
            edges |= {round(e, 3) for q in parts for e in q}
        verts = sorted(edges | {x for x in (xs if long else ys) if all(abs(x - e) > .13 for e in edges)})
        inside = lambda x, z1: any(a + .01 < x < b - .01 and sill - .01 <= z1 < 2.1 - .01 for a, b, sill in ops)
        cols = {x: [z for z in lv if z < th(x) - .2] + [th(x)] for x in verts}
        full = {}
        stud = lambda n: rect("Wall stud 45×{}".format(D), "stud", 45, D, th(0), held, n)
        for x in verts:
            c = cols[x]
            nmid = 2 if x in (0.0, len_) or any(x in (a, b) for a, b, _ in ops) else per
            for a, b in zip(c, c[1:]):
                if inside(x, a):
                    continue
                rel = (1 if a == 0 or inside(x, a - .1) or (abs(a - 2.1) < .01 and any(q < x < r for q, r, _ in ops)) else 0) + (2 if b == c[-1] or inside(x, b + .01) else 0)
                full[x, a] = M.bar(at(x, a), at(x, b), stud(nmid), ups, rel, k)
        # plates, lintels, sills
        low = sorted(set(verts) | set(xs if long else ys))
        plate1, plate2 = rect("Bottom plate", "plate", D, 45, 0, 0), rect("Top plate, double", "plate", D, 90, 0, 0)
        for a, b in zip(low, low[1:]):
            M.bar(at(a, 0.0), at(b, 0.0), plate1, 0, 0, k)
        up = sorted(set(verts) | set(g_all))
        for a, b in zip(up, up[1:]):
            M.bar(at(a, th(a)), at(b, th(b)), plate2, 0, 0, k)
        for a, b, sill in ops:
            mid = [x for x in verts if a <= x <= b]
            for u, v in zip(mid, mid[1:]):
                M.bar(at(u, 2.1), at(v, 2.1), rect("Lintel {}×{}".format(*s["lintel"]), "lintel", *s["lintel"], 0, .6), 0, (1 if u == a else 0) + (2 if v == b else 0), k)
                if sill:
                    M.bar(at(u, sill), at(v, sill), rect("Sill", "sill", D, 45, f=False), 0, (1 if u == a else 0) + (2 if v == b else 0), k)
        if slab:
            for x in low:
                M.springs.append([at(x, 0.0), 1e6, 1e6, 2e5, 0, 0, 0])
        # one board after another, windows cut out, nailed to every stud, plate, lintel and sill behind it
        if p["bracing"] != "strap":
            q_ = SHEET[variants.way("sheet_edge", p, s)[0]]
            t = M.type("OSB 12 mm, {} every {} mm".format(q_["name"], nail), OSB, 12, q_["k"], br["nail_rd"] / nail * 1000, br["nail_rd"])
            for lo, hi in ([(0.0, len_)] if p["bracing"] in ("osb_in", "osb_out") else [(round(a, 3), round(b, 3)) for a, b in parts]):
                vs_ = [v for v in verts if lo - .01 <= v <= hi + .01]
                cu = cuts(vs_, 1.2)
                for a, b in zip(cu, cu[1:]):
                    U = vs_[a:b + 1]
                    n = min(len(cols[u]) for u in U)
                    V = lambda u: cols[u][:n - 1] + [th(u)]                 # sloping top: the last row reaches the top plate everywhere
                    zs = V(U[0])
                    c = [[0 if inside((u + v) / 2, zs[j]) else 1 for j in range(n - 1)] for u, v in zip(U, U[1:])]
                    have = lambda i, j: 0 <= i < len(c) and 0 <= j < n - 1 and c[i][j]
                    ids = [[at(u, z) if any(have(i - x, j - y) for x in (0, 1) for y in (0, 1)) else -1 for j, z in enumerate(V(u))] for i, u in enumerate(U)]
                    rail = lambda i, j: nail if j in (0, n - 1) or have(i, j) != have(i, j - 1) else 0
                    hu = [[rail(i, j) if have(i, j) or have(i, j - 1) else 0 for j in range(n)] for i in range(len(c))]
                    hv = [[0 if not (have(i, j) or have(i - 1, j)) else nail if i in (0, len(U) - 1) or have(i, j) != have(i - 1, j) else 2 * nail for j in range(n - 1)] for i in range(len(U))]
                    M.board(t, k, ids, c, hu, hv, .13)
        if p["bracing"] == "strap":
            st = strap("Wall strap {}×{}".format(*br["size"]) + (", one on each face" if br["straps"] > 1 else ""), "wall strap", *br["size"][:2], br["straps"])
            for a, b in parts:
                a, b = round(a, 3), round(b, 3)
                M.bar(at(a, 0.0), at(b, th(b)), st, ups, 3, k); M.bar(at(a, th(a)), at(b, 0.0), st, ups, 3, k)
        walls[k] = (verts, cols, full, inside, at, th, ops)

    # ---- roof
    row = {}
    pitch = math.radians(p["pitch"])
    snow, dead = s["snow"], s["roof_dead"] - (0 if mono else s["ceiling_dead"])
    eave = p["overhang"]
    if mono:
        rb, rh = s["rafter"]
        R = rect("Rafter {}×{}".format(rb, rh), "rafter", rb, rh, W / math.cos(pitch), .35)
        if s["light"]:
            from .structure import i_rafter
            q = i_rafter(rh)
            R.update(E=13e6, A=.00468, Iy=q["EI"] / 13e6, Iz=1.4e-6, Wy=q["Mk"] / 24 / 1e3, Wz=4.7e-5, f=dict(R["f"], fc=24, ft=24, fv=1.5 * q["Vk"] * 1e3 / (.67 * 4680)))
        for x in tr:
            for y in ys:
                row[x, y] = M.node(x, y, top(y))
            for i, (a, b) in enumerate(zip(ys, ys[1:])):
                n = M.bar(row[x, a], row[x, b], R, 0, (1 if i == 0 else 0) + (2 if i == len(ys) - 2 else 0), "roof")
                w = span(tr, tr.index(x))
                on_bar("G", n, z=-dead * w * math.cos(pitch)); on_bar("S1" if (a + b) / 2 < W / 2 else "S2", n, z=-snow * w * math.cos(pitch))
                roof_bar = (n, x, (a + b) / 2, 1, w); stub.append(roof_bar)
            if s["ridge_line"]:
                y = min(ys, key=lambda v: abs(v - W / 2)); M.springs.append([row[x, y], 0, 0, 1e4, 0, 0, 0])
        rows, half = ys, [ys]
        ceil_at = lambda x, y: row[x, y]
    else:
        cb, ch = s["chord"]
        bay = s["raw"]["truss"]["bay"]
        C, T, Wb = rect("Rafter chord {}×{}".format(cb, ch), "rafter chord", cb, ch, bay, .35), rect("Ceiling tie {}×{}".format(cb, ch), "ceiling tie", cb, ch, W / 3, .4), {}
        fr = [0.0] + [P[i][0] for i in tops] + [W]
        rows = sorted({round(v, 4) for a, b in zip(fr, fr[1:]) for n in [max(1, math.ceil((b - a) / math.cos(pitch) / 1.0))] for v in [a + (b - a) * i / n for i in range(n + 1)]})
        zt = lambda y: H + max(.4, s["rise"]) * (1 - abs(2 * y / W - 1))
        ridge = min(rows, key=lambda v: abs(v - W / 2))
        for x in tr:
            w = span(tr, tr.index(x))
            for y in rows:
                row[x, y] = M.node(x, y, zt(y))
            for a, b in zip(rows, rows[1:]):
                n = M.bar(row[x, a], row[x, b], C, 0, (1 if a in (0, ridge) else 0) + (2 if b in (ridge, W) else 0), "roof")
                on_bar("G", n, z=-dead * w * math.cos(pitch)); on_bar("S1" if (a + b) / 2 < W / 2 else "S2", n, z=-snow * w * math.cos(pitch))
                stub.append((n, x, (a + b) / 2, 1 if (a + b) / 2 < W / 2 else -1, w))
            for a, b in zip(ys, ys[1:]):
                n = M.bar(M.node(x, a, H), M.node(x, b, H), T, 0, (1 if a == 0 else 0) + (2 if b == W else 0), "ties"); on_bar("G", n, z=-s["ceiling_dead"] * w)
            for a, b, kind in B:
                if kind != "web":
                    continue
                q, r = P[a], P[b]
                l = math.dist(q, r)
                yq, yr = min(rows, key=lambda v: abs(v - q[0])), min(ys, key=lambda v: abs(v - r[0]))
                m = M.node(x, (yq + yr) / 2, (zt(yq) + H) / 2, "web")
                w_ = rect("Web 45×95", "web", 45, 95, l, l)
                M.bar(row[x, yq], m, w_, 1 if abs(yq - yr) < .01 else 0, 1, "webs"); M.bar(m, M.node(x, yr, H), w_, 1 if abs(yq - yr) < .01 else 0, 2, "webs")
        half = [[y for y in rows if y <= ridge], [y for y in reversed(rows) if y >= ridge]]
        ceil_at = lambda x, y: M.node(x, y, H)
    for a in tr:                                                         # eaves beyond the walls
        w = span(tr, tr.index(a))
        for y in (0, W):
            f = eave * w
            n = row[a, y if y in (0,) else (ys if mono else rows)[-1]]
            on_node("G", n, z=-dead * f); on_node("S1" if y == 0 else "S2", n, z=-snow * f)
    # battens, straps or boards in the roof plane
    for i, y in enumerate(rows):
        trib = span(rows, i) / math.cos(pitch)
        q = max(1, trib / .35)
        for a, b in zip(tr, tr[1:]):
            M.bar(row[a, y], row[b, y], rect("Roof battens 45×45", "batten", 45, 45, 0, 0, round(q, 1), f=False), 0, 3, "battens")
    if s["deck"]:
        t = M.type("Roof boards, OSB 12 mm", OSB, 12, SHEET["screw" if s["stay"]["way"] == "screws" else "std"]["k"], s["stay"]["flow_cap"], s["stay"]["flow_cap"] * .15)
        for side in half:
            M.carpet(t, "deck", tr, sorted(side), lambda x, y: row[x, y], 1.2, 2.4 * math.cos(pitch), 150, "v", .3)
    else:
        st = strap("Roof strap {}×{}".format(*s["stay"]["size"]), "roof strap", *s["stay"]["size"][:2])
        for side in half:
            n = len(side) - 1
            step = max(1, round(s["stay"]["run"] / sp / n))
            for q in range(s["stay"]["pairs"]):
                for flip in (0, 1):
                    for first in (0, len(tr) - 1):
                        for j in range(n):
                            i0, i1 = [first + (1 if first == 0 else -1) * step * (v if not flip else n - v) for v in (j, j + 1)]
                            if 0 <= min(i0, i1) and max(i0, i1) < len(tr):
                                M.bar(row[tr[i0], side[j]], row[tr[i1], side[j + 1]], st, 0, 3, "roof straps")
    # ceiling sheet
    bt = rect("Ceiling battens", "batten", 45, 22, n=1.5, f=False)
    for a, b in zip(tr, tr[1:]):
        for y in ys[1:-1]:
            M.bar(ceil_at(a, y), ceil_at(b, y), bt, 0, 3, "skin")
    gyp = p["ceil_sheet"] == "gypsum"
    M.carpet(M.type("Ceiling gypsum 12.5 mm, screws every 200 mm", GYPSUM, 12.5, 250, s["ceil"]["cap"], s["ceil"]["cap"] * .2) if gyp else M.type("Ceiling OSB 12 mm", OSB, 12, 300, s["ceil"]["cap"], s["ceil"]["cap"] * .15), "ceiling", tr, ys, ceil_at, 1.2, 2.4, 200 if gyp else 150, "u" if gyp else "v", .3)

    # ---- interior walls that help
    cap = PART_BRACE[p["partition"]] if p["int_brace"] == "yes" else 0
    if cap:
        t = plan["offset"]
        kind = rect("Interior stud 45×70", "interior stud", 45, 70, H, .3)
        near = lambda g, v: min(g, key=lambda q: abs(q - v))
        for n, (x1, y1, x2, y2) in enumerate(plan["partitions"]):
            vert = abs(x1 - x2) < 1e-6
            c = near(xs, x1 + t) if vert else near(ys[1:-1], y1 + t)
            g, lo, hi = (ys, y1 + t, y2 + t) if vert else (xs, x1 + t, x2 + t)
            line = [v for v in g if lo - .31 <= v <= hi + .31]
            if len(line) < 2 or (vert and c in (0, L)):
                continue
            spot = lambda v, z, tag: M.node(c, v, z, tag) if vert else M.node(v, c, z, tag)
            foot = lambda v: spot(v, 0.03, "foot")
            gone = [(y + t if vert else x + t, w) for x, y, v, w in plan["doors"] if v == vert and abs((x if vert else y) - (x1 if vert else y1)) < .02]
            name = "inner{}".format(n + 1)
            made, runs = set(), []
            for a, b in zip(line, line[1:]):
                if any(min(b, q + w / 2) - max(a, q - w / 2) > .25 for q, w in gone):
                    continue
                if runs and runs[-1][-1] == a:
                    runs[-1].append(b)
                else:
                    runs.append([a, b])
                hh = [top(v if vert else c) - .03 for v in (a, b)]
                ids = [foot(a), foot(b), spot(b, hh[1], "in"), spot(a, hh[0], "in")]
                M.bar(ids[3], ids[2], kind, 0, 0, name); M.bar(ids[0], ids[1], kind, 0, 0, name)
                for v, lo_, up_ in ((a, ids[0], ids[3]), (b, ids[1], ids[2])):
                    if v not in made:
                        made.add(v)
                        M.bar(lo_, up_, kind, 2 if vert else 1, 3, name)
                        x, y = (near(tr, c), v) if vert else (near(tr, v), c)
                        M.links.append([up_, ceil_at(x, y), 3000, 3000, 0])
                        if slab:
                            M.springs.append([lo_, 1e6, 1e6, 2e5, 0, 0, 0])
                        else:                                              # screws slip: the wall follows a sagging floor instead of carrying it
                            M.links.append([lo_, floor[(c, v) if vert else (v, c)], 4000, 4000, 250])

            t_ = M.type("Interior wall boards, both sides", GYPSUM, 25, 500 if cap >= 1.5 else 300, cap, cap * .25)
            for q in runs:
                M.carpet(t_, name, q, [0, 1], lambda v, e: spot(v, top(v if vert else c) - .03, "in") if e else foot(v), 1.2, 5, 250, "v", .2)

    # ---- wall weight and wind
    qp, zn = s["qp"], s["zones"]

    def bands(k):
        """Every stud piece with the wall width it looks after."""
        verts, cols, full, inside, at, th, ops = walls[k]
        for lo in sorted({a for _, a in full}):
            here = sorted(x for x, a in full if a == lo)
            for i, x in enumerate(here):
                yield full[x, lo], x, span(here, i)
    for k in "SNWE":
        for b, x, w in bands(k):
            on_bar("G", b, z=-s["wall_dead"] * w)

    def wind(name, way, inner, lift=False, twist=False):
        """way: the direction the air moves. Pressure on the front, suction behind, beside and on the roof, all at once."""
        dx, dy = dict(front=(0, 1), back=(0, -1), left=(1, 0), right=(-1, 0))[way]
        across, along = (L, W) if dy else (W, L)
        e = min(across, 2 * (H + s["rise"]))
        out = dict(S=(0, -1), N=(0, 1), W=(-1, 0), E=(1, 0))
        half_ = lambda x: 0.5 if twist and x > L / 2 else 1.0

        def face(k, t):
            nx, ny = out[k]
            f = nx * dx + ny * dy
            if f < 0:
                return zn["D"] * .85
            if f > 0:
                return zn["E"] * .85
            d = t if (dx + dy) > 0 else (L if k in "SN" else W) - t           # distance behind the windward corner
            return zn["A"] if d < e / 5 else zn["B"] if d < e else zn["C"]
        for k in "SNWE":
            nx, ny = out[k]
            for b, t, w in bands(k):
                f = -(face(k, t) - inner) * qp * w * half_(t if k in "SN" else (0 if k == "W" else L))
                on_bar(name, b, x=f * nx, y=f * ny)

        def roof(x, y, side):
            if dy:
                wind_side = mono and dy > 0 or not mono and side * dy > 0
                d = y if dy > 0 else W - y
                if mono and dy < 0:
                    return -0.9 if lift else -0.6
                if wind_side:
                    return zn["Hp"] if not lift else zn["G"] if d < e / 10 else zn["H"]
                return zn["J"] if abs(y - W / 2) < e / 10 and lift else zn["I"] if not lift else (zn["J"] + zn["I"]) / 2
            d = x if dx > 0 else L - x
            return (zn["F90"] + zn["G90"]) / 2 if d < e / 10 else zn["H90"] if d < e / 2 else zn["I90"]
        for b, x, y, side, w in stub:
            f = -(roof(x, y, side) - inner) * qp * w * half_(x)
            n = (0, -math.sin(pitch) * side, math.cos(pitch))
            on_bar(name, b, y=f * n[1], z=f * n[2])
        for x in tr:                                                       # wind under the eaves
            w = span(tr, tr.index(x)) * eave * qp * half_(x)
            for y, k in ((0, "S"), (W, "N")):
                on_node(name, row[x, y if y == 0 else (ys if mono else rows)[-1]], z=(face(k, x) + (.9 if lift else .2)) * w)
        if not mono:                                                       # gable triangles hang on the end trusses
            for k, x in (("W", 0.0), ("E", L)):
                nx = out[k][0]
                for g, up_ in ((rows, True), (ys, False)):
                    for i, y in enumerate(g):
                        f = -(face(k, y) - 0) * qp * span(g, i) * (zt(y) - H) / 2 * half_(x) * nx
                        n = row[x, y] if up_ else M.node(x, y, H)
                        if f:
                            on_node(name, n, x=f)
    for k in ("front", "back", "left", "right"):
        wind(k, k, -.3)
    wind("twist", "front", -.3, twist=True)
    wind("liftfront", "front", .2, lift=True)
    wind("liftleft", "left", .2, lift=True)

    snowy = dict(S1=Q * .5, S2=Q * .5, Q=Q * .7)
    cases = [dict(key="use", name="Everyday use", note="All weights with full snow, people and furniture, without safety factors. Use it to judge movement.", mix=dict(G=1, S1=1, S2=1, Q=1), kmod=.8, plain=True),
             dict(key="snow", name="Full snow", note="1.35 × weight + 1.5 × snow + 1.05 × people. Usually the heaviest case downwards.", mix=dict(G=G, S1=Q, S2=Q, Q=Q * .7), kmod=.8),
             dict(key="drift", name="Snow on one side", note="Full snow on the back slope and half on the front one, after wind has moved it. The house is loaded unevenly.", mix=dict(G=G, S1=Q * .5, S2=Q, Q=Q * .7), kmod=.8)]
    names = dict(front="Wind on the entrance side", back="Wind on the back", left="Wind on the left end", right="Wind on the right end")
    for k, v in names.items():
        cases.append(dict(key=k, name=v, note="1.35 × weight + 1.5 × wind + 0.75 × snow + 1.05 × people. The wind pushes this side, sucks on the other three and works on the roof, all at the same time.", mix=dict(G=G, **{k: Q}, **snowy), kmod=.9))
    cases += [dict(key="twist", name="Uneven gust", note="Wind on the entrance side, with half the pressure on the right half. It tries to twist the house, so both ends and both directions work.", mix=dict(G=G, twist=Q, **snowy), kmod=.9),
              dict(key="liftfront", name="Storm uplift, side wind", note="0.9 × weight + 1.5 × wind, no snow or people, with overpressure inside. This decides the tie-downs.", mix=dict(G=.9, liftfront=Q), kmod=.9),
              dict(key="liftleft", name="Storm uplift, end wind", note="The same with wind along the ridge. Suction is strongest over the first metres of roof.", mix=dict(G=.9, liftleft=Q), kmod=.9)]
    out = M.finish(sets)
    out.update(cases=cases, size=[L, W, H, s["rise"]], trusses=tr, inner=[g for g in dict.fromkeys(q[5] for q in out["bars"]) if g.startswith("inner")], mode=p["bracing"])
    return out


def js(lines):
    return max(b - a for a, b in zip(lines, lines[1:]))
