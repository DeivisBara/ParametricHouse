"""Typical joints as real 3D parts, with fixings and checks of every component to EN 1995-1-1 and EN 1993-1-8.

Part: name, kind, box (x0, y0, z0, x1, y1, z1) in mm, or a prism: polygon in the y-z plane between x0 and x1, or a cylinder.
Fixing: kind, from point, to point, diameter. tests/ checks that every fixing really joins two parts.
"""
import copy, math, re
from . import fasteners as fx, variants
from types import SimpleNamespace
from .structure import CAT, G, KMOD, Q

FY, FU, GM2 = 235, 360, 1.25


class Joint:
    def __init__(self, id, name, color, unit, spots, what):
        self.d = dict(id=id, name=name, color=color, unit=unit, spots=[tuple(round(v, 3) for v in s) for s in spots], count=len(spots), what=what, parts=[], fix=[], rows=[], build=[], acts=[], kit=[], hours=0, view="iso")

    def box(self, name, kind, *b):
        self.d["parts"].append(dict(name=name, kind=kind, box=[round(v, 1) for v in b])); return self

    def prism(self, name, kind, pts, x0, x1):
        self.d["parts"].append(dict(name=name, kind=kind, poly=[(round(a, 1), round(b, 1)) for a, b in pts], x=[x0, x1])); return self

    def tube(self, name, x, y, r, z0, z1):
        self.d["parts"].append(dict(name=name, kind="steel", tube=[x, y, r, z0, z1])); return self

    def put(self, kind, a, b, d):
        self.d["fix"].append(dict(kind=kind, a=[round(v, 1) for v in a], b=[round(v, 1) for v in b], d=d)); return self

    def row(self, name, clause, demand, limit, use, unit="kN"):
        f = "{:.2f}" if max(abs(demand), abs(limit)) < 10 else "{:.1f}"
        self.d["rows"].append([name, clause, f.format(demand) + " " + unit, f.format(limit) + " " + unit, round(use, 3)]); return self

    def must(self, name, clause, has, need, unit="mm"):
        """A distance that has to be at least a minimum."""
        self.d["rows"].append([name, clause, "{:g} {}".format(round(has, 1), unit), "at least {:g} {}".format(round(need, 1), unit), round(need / has, 3) if has else 9]); return self

    def act(self, case, at, way, v, text, unit="kN", hold=None):
        """A force on the joint: load case, place in mm, direction, size. Cases: weight, wind, back (wind turned round), lift.
        hold: a reaction, what stands against the load. Loads and reactions of a case must add up to nothing, tests/ checks it."""
        if v and abs(v) > .004:
            if hold is None:
                hold = bool(re.search(r"hold|carr|back from|in the soil|pull down", text))
            self.d["acts"].append(dict(case=case, at=[round(a) for a in at], way=way, v=("{:.1f}" if v >= 1 else "{:.2f}").format(v) + " " + unit, n=v, hold=hold, text=text))
        return self

    def rest(self, case, at, text, unit="kN"):
        """The reaction that is still missing in a case, worked out from the balance of forces, one arrow for each direction."""
        t = [-sum(a["n"] * a["way"][i] for a in self.d["acts"] if a["case"] == case) for i in range(3)]
        for i, v in enumerate(t):
            if abs(v) > .02:
                self.act(case, at, tuple((1 if v > 0 else -1) if k == i else 0 for k in range(3)), abs(v), text, unit, True)
        return self

    def turned(self, k, *b, deg=0):
        """A flat box turned round the vertical axis through its middle."""
        self.d["parts"].append(dict(name=k[0], kind=k[1], box=[round(v, 1) for v in b], turn=deg)); return self

    def say(self, *t):
        self.d["build"] += list(t); return self

    def need(self, hours, *things):
        """What one joint takes: (name, number, price of one) and hours of bare work."""
        self.d["hours"] = hours
        self.d["kit"] = [[n, round(q, 2), round(c, 3)] for n, q, c in things]; return self

    def fork(self, keep=(), rows=(), words=(), fix=None, drop=()):
        """The same joint made another way: wood and loads stay, steel, fixings and checks go unless named.
        keep and drop: beginnings of part names; rows: beginnings of checks that stay; words: replacements in the labels of the forces."""
        n = Joint.__new__(Joint)
        n.d = copy.deepcopy(self.d)
        n.d["parts"] = [q for q in n.d["parts"] if (q["kind"] != "steel" or any(q["name"].startswith(k) for k in keep)) and not any(q["name"].startswith(k) for k in drop)]
        n.d["fix"] = [f for f in n.d["fix"] if fix and fix(f)]
        n.d["rows"] = [q for q in n.d["rows"] if any(q[0].startswith(k) for k in rows)]
        n.d["build"], n.d["kit"], n.d["hours"] = [], [], 0
        for a in n.d["acts"]:
            for x, y in words:
                a["text"] = a["text"].replace(x, y)
        return n

    def cylinder(self, name, x, y, r, z0, z1):
        return self.tube(name, x, y, r, z0, z1)

    def done(self):
        for r in self.d["rows"]:                                        # which load case each check belongs to
            n = r[0].lower()
            r.append("" if r[3].startswith("at ") else "lift" if re.search("uplift|pulled from the plate|rod |washer|bracket|open|in the stud|splitting", n) and "suck" not in n else "weight" if re.search("crush|bending under|bending beside|short studs|head plate|weld|hanger|sideways buckling", n) else "wind")
        self.d["each"] = round(sum(q * c for _, q, c in self.d["kit"]), 2)
        self.d["kg"] = round(sum((q["box"][3] - q["box"][0]) * (q["box"][4] - q["box"][1]) * (q["box"][5] - q["box"][2]) for q in self.d["parts"] if q["kind"] == "steel" and "box" in q) * 7.85e-6, 2)
        self.d["use"] = max((r[4] for r in self.d["rows"] if r[4] > 1 or not r[3].startswith("at least")), default=0)
        return self.d


def press(load, b, l, kc90, grade="C24", extra=60):
    """Compression across the grain, 6.1.5: stress and strength. The bearing length may be taken 30 mm longer at each side."""
    return load * 1e3 / (b * (l + extra)), kc90 * 2.5 * KMOD / CAT["timber"][grade]["gM"]


def angle(j, x, y0, y1, z, leg, t, into, side=1, pts_v=(), pts_h=(), length=40, name="Angle bracket"):
    """Steel angle in the corner between a vertical face at x and a horizontal face at z, with 4 mm anchor nails."""
    s = side
    j.box(name, "steel", min(x, x + s * t), y0, z, max(x, x + s * t), y1, z + leg)
    j.box(name, "steel", min(x, x + s * leg), y0, z, max(x, x + s * leg), y1, z + t)
    for y, dz in pts_v:
        j.put("nail", (x + s * (t + 1), y, z + dz), (x + s * (t - length), y, z + dz), 4)
    for y, dx in pts_h:
        j.put("nail", (x + s * dx, y, z + t + 1), (x + s * dx, y, z + t - length), 4)


def build(p, s, segs, openings, t, picks=None):
    """All joints of the house, each made in the chosen way. picks: {joint: way} instead of the settings, to compare."""
    from . import alternatives
    p = {**p, **{variants.KEY[k]: v for k, v in (picks or {}).items()}}

    def close(j, **c):
        id = j.d["id"]
        w = variants.way(id, p, s)
        if w[0] in alternatives.MAKE.get(id, {}):
            j = alternatives.MAKE[id][w[0]](j, SimpleNamespace(p=p, s=s, D=D, H=H, slab=slab, flush=flush, hj=hj, nv=nv, nx=nx, base=base, **c))
        if w[0] != "std" and id not in variants.COUPLED:
            j.d["what"] = w[4]
        j.d.update(way=w[0], way_name=variants.label(id, w, p), apart=w[3], note=w[4])
        out.append(j.done())
    L, W, raw, br, base = p["length"], p["width"], s["raw"], s["brace"], s["base"]
    slab, D, H = p["foundation"] == "slab", p["stud"], s["high"]
    hj = s["joist"][1] if s["joist"] else 195
    zf = s["zf"]                                                                  # top of joists above ground
    flush = s["flush"]
    top = zf + s["wall_h"]
    nv, nx = fx.angle_nail()
    out = []
    push = max(br["S"]["whole"], br["W"]["whole"])

    if not slab:
        bw, bh = s["beam"]
        N, n = raw["pile"]["load"], len(s["supports"])
        side, up = push / n, base["net_up"]
        j = Joint("beam_pile", "Ground beam to " + ("pile" if base["kind"] == "pile" else "pad"), "red", "pcs", [(x, y, 0.35) for x, y in s["supports"]], "The beam sits in a steel cradle. Wood carries the weight by pressing on the plate. Bolts take wind and uplift.")
        r = base["tube"] / 2 if base["kind"] == "pile" else 60
        pl = next((q for q in (150, 200, 250, 300) if press(N, bw, q, 1.75, "GL24h")[0] <= press(N, bw, q, 1.75, "GL24h")[1]), 350)
        c = max(5, pl / 2 - (r if base["kind"] == "pile" else 150))
        tp = next((q for q in (8, 10, 12, 15, 20) if N * 1e3 / (bw * pl) * c * c / 2 <= q * q / 4 * FY), 25)
        j.box("Ground beam {}×{} GL24h".format(bw, bh), "glulam", -420, -bw / 2, 0, 420, bw / 2, bh).box("Head plate {}×150×{}, S235".format(pl, tp), "steel", -pl / 2, -75, -tp, pl / 2, 75, 0)
        for sg in (-1, 1):
            j.box("Side plate 100×110×4", "steel", -50, min(sg * bw / 2, sg * (bw / 2 + 4)), 0, 50, max(sg * bw / 2, sg * (bw / 2 + 4)), 110)
        if base["kind"] == "pile":
            j.tube("Pile tube {:g}×{:g}".format(base["tube"], base["wall"]), 0, 0, r, -360, -tp)
        else:
            j.box("Concrete pad column 300×300", "concrete", -150, -150, -360, 150, 150, -tp)
        for x in (-25, 25):
            j.put("bolt", (x, -bw / 2 - 14, 70), (x, bw / 2 + 14, 70), 12)
        sg_, lim = press(N, bw, pl, 1.75, "GL24h")
        j.row("Beam crushing on the plate", "EC5 6.1.5", sg_, lim, sg_ / lim, "N/mm²")
        m, mr = N * 1e3 / (bw * pl) * c * c / 2, tp * tp / 4 * FY
        j.row("Head plate bending beside the tube", "EC3 6.2.5", m / 1e3, mr / 1e3, m / mr, "kNmm/mm")
        F = max(side, up) / 2
        f90 = fx.bearing(385, 12, True) / (1.35 + 0.015 * 12)
        v, mode = fx.steel_wood_steel(bw, f90, fx.yielding(12, 400), 12)
        vd = fx.design(v) * 2
        j.row("Each M12 bolt, 4.6, " + mode, "EC5 8.12", F, vd, F / vd)
        he = 70
        spl = 14 * bw * math.sqrt(he / (1 - he / bh)) / 1000 * 0.9 / 1.25
        j.row("Beam splitting along the bolts", "EC5 8.1.4", max(side, up) / 2, spl, max(side, up) / 2 / spl)
        fb = 2.5 * FU * 12 * 4 / GM2 / 1000
        j.row("Bolt hole in the side plate", "EC3-1-8 table 3.4", F / 2, fb, F / 2 / fb)
        if base["kind"] == "pile":
            w = N * 1e3 / (math.pi * base["tube"] * 4)
            j.row("4 mm weld between tube and plate", "EC3-1-8 4.5.3.3", w, 207.8, w / 207.8, "N/mm²")
            M = side * base["arm"]
            j.row("Tube squeezed and bent", "EC3 6.3.3", N / base["Nrd"] + M / base["Mrd"], 1, N / base["Nrd"] + M / base["Mrd"], "")
        j.must("Bolt to beam edge", "EC5 table 8.4, 4d", 70, 48).must("Between bolts", "EC5 table 8.4, 4d", 50, 48)
        j.act("weight", (0, 0, bh), (0, 0, -1), N, "from the house").act("weight", (0, 0, -360), (0, 0, 1), N, "back from the " + ("pile" if base["kind"] == "pile" else "pad"))
        for c_, sg in (("wind", 1), ("back", -1)):
            j.act(c_, (0, -sg * bw / 2, bh * .7), (0, sg, 0), side, "wind").act(c_, (0, sg * r, -300), (0, -sg, 0), side, "soil holds back").act(c_, (0, 0, bh), (0, 0, -1), N * .5, "weight meanwhile").rest(c_, (0, 0, -360), "pile carries" if base["kind"] == "pile" else "pad carries")
        j.act("lift", (0, 0, bh), (0, 0, 1), max(up, .1), "storm").act("lift", (0, 0, -360), (0, 0, -1), max(up, .1), "plate in the soil")
        if base["kind"] != "pile":                                        # the head plate of a pad is bolted down into the concrete
            for x in (-pl / 2 + 20, pl / 2 - 20):
                j.put("bolt", (x, 0, 12), (x, 0, -tp - 110), 12)
            Tc = up / 2
            j.row("Each M12 anchor in the pad, uplift (typical anchor)", "EN 1992-4", Tc, 9, Tc / 9)
        j.need(.3, ("Welded cradle, hot-dip galvanised", 1, 14), ("Bolt M12×{:.0f}, nut, 2 washers".format(bw + 40), 2, 1.3), ("Bitumen felt pad", 1, .3), *([] if base["kind"] == "pile" else [("Anchor M12×110", 2, 1.4)]))
        j.say("Weld or screw the cradle to the tube after cutting it to level.", "Bitumen felt between steel and wood.", "Two M12 bolts with washers through both side plates.")
        close(j, bw=bw, bh=bh, N=N, side=side, up=up, r=r, pl=pl, tp=tp, c=c)

        d = raw["joist"]
        R, spots = (G * d["g"] + Q * d["q"]) * d["span"], [(min(L, i * .6), l["y"], 0.35 + bh / 1000) for i in range(s["joists"]) for l in s["lines"]]
        jb, jh = s["joist"]
        h1 = push / len(spots) * 1.5
        if flush:
            j = Joint("joist_beam", "Joist hung on the ground beam", "orange", "pcs", spots, "Joists hang between the beams in steel hangers, tops level. The hanger carries the joist from below, so no wood is squeezed across a tall stack.")
            j.d["count"] = s["joists"] * 2 * (len(s["lines"]) - 1)
            z1 = bh - jh
            j.box("Ground beam {}×{} GL24h".format(bw, bh), "glulam", -380, -bw / 2, 0, 380, bw / 2, bh).box("Joist {}×{} C24".format(jb, jh), "wood", -jb / 2, bw / 2 + 3, z1, jb / 2, 480, bh).box("Joist on the other side", "wood", -jb / 2, -480, z1, jb / 2, -bw / 2 - 3, bh)
            hh = min(jh - 45, 150)
            for sg in (1, -1):
                y0 = sg * bw / 2
                f = lambda a, b: (min(y0 + sg * a, y0 + sg * b), max(y0 + sg * a, y0 + sg * b))
                j.box("Joist hanger, 2 mm", "steel", -jb / 2 - 2, f(0, 78)[0], z1 - 2, jb / 2 + 2, f(0, 78)[1], z1)
                for q in (-1, 1):
                    x0, x1 = sorted((q * jb / 2, q * (jb / 2 + 2)))
                    j.box("Joist hanger, 2 mm", "steel", x0, f(0, 78)[0], z1, x1, f(0, 78)[1], z1 + hh)
                    x0, x1 = sorted((q * (jb / 2 + 2), q * (jb / 2 + 40)))
                    j.box("Joist hanger, 2 mm", "steel", x0, f(0, 2)[0], z1, x1, f(0, 2)[1], z1 + hh)
                    for n in range(4):
                        j.put("nail", (q * (jb / 2 + 22), y0 + sg * 3, z1 + 20 + n * (hh - 35) / 3), (q * (jb / 2 + 22), y0 - sg * 37, z1 + 20 + n * (hh - 35) / 3), 4)
                    for n in range(2):
                        zz = z1 + (35 if q > 0 else 60) + n * 50
                        j.put("nail", (q * (jb / 2 + 3), y0 + sg * 50, zz), (q * (jb / 2 - 37), y0 + sg * 50, zz), 4)
            R1 = R / 2
            vb = fx.angle_nail(kmod=.8, ts=2.0)[0]
            j.row("Hanger, 8 nails 4×40 in the beam", "EC5 8.2.3", R1, 8 * vb, R1 / (8 * vb))
            sg_, lim = press(R1, jb, 76, 1.5, extra=30)
            j.row("Joist crushing on the hanger seat", "EC5 6.1.5", sg_, lim, sg_ / lim, "N/mm²")
            he = z1 + 20 + hh - 35
            spl = 14 * bw * math.sqrt(he / max(.05, 1 - min(.95, he / bh))) / 1000 * .8 / 1.25
            j.row("Hanger pulling the beam apart below the top nail", "EC5 8.1.4", R1, spl, R1 / spl)
            j.row("Joist pulled out by wind, 4 nails", "EC5 8.2.3", h1, 4 * nv, h1 / (4 * nv)).must("Nail to beam edge", "EC5 table 8.2, 7d", min(z1 + 20, bh - he), 20)
            j.act("weight", (0, 300, bh), (0, 0, -1), R1, "floor").act("weight", (0, -300, bh), (0, 0, -1), R1, "floor").act("weight", (250, 0, 0), (0, 0, 1), 2 * R1, "beam carries")
            for c_, sg in (("wind", 1), ("back", -1)):
                j.act(c_, (0, sg * 480, bh - jh / 2), (0, sg, 0), h1, "wind").act(c_, (250, 0, bh / 2), (0, -sg, 0), h1, "beam holds back")
            j.say("One hanger at every joist end: eight 4×40 anchor nails into the beam, two on each side of the joist.", "Cut joists 3 to 5 mm short and set them 5 mm proud of the glulam: sawn wood shrinks more.", "The beam must be at least as deep as the joist.")
        else:
            j = Joint("joist_beam", "Joist to ground beam", "orange", "pcs", spots, "The joist rests on the beam. An angle on each side stops it from sliding and from rolling over.")
            j.box("Ground beam {}×{} GL24h".format(bw, bh), "glulam", -380, -bw / 2, -bh, 380, bw / 2, 0).box("Joist {}×{} C24".format(jb, jh), "wood", -jb / 2, -420, 0, jb / 2, 420, jh).box("Solid blocking 45×{}".format(jh), "wood", -380, -22, 0, -jb / 2 - 95, 22, jh).box("Solid blocking 45×{}".format(jh), "wood", jb / 2 + 95, -22, 0, 380, 22, jh)
            angle(j, jb / 2, -32, 32, 0, 90, 2.5, None, 1, [(-20, 35), (20, 35), (-20, 75), (20, 75)], [(-20, 50), (20, 50), (-20, 80), (20, 80)])
            angle(j, -jb / 2, -32, 32, 0, 90, 2.5, None, -1, [(0, 25), (0, 55), (-10, 85), (10, 65)][:3] + [(12, 85)], [(-20, 50), (20, 50), (-20, 80), (20, 80)])
            sg_, lim = press(R, jb, bw, 1.5)
            j.row("Joist crushing on the beam", "EC5 6.1.5", sg_, lim, sg_ / lim, "N/mm²")
            j.row("Sliding from wind, 8 nails 4×40", "EC5 8.2.3", h1, 8 * nv, h1 / (8 * nv))
            roll = h1 * jh / 1000 / 0.115
            j.row("Rolling over, nails pulled from the beam", "EC5 8.3.2", roll, 4 * nx, roll / (4 * nx))
            j.must("Nail to beam edge", "EC5 table 8.2, 5d", bw / 2 - 20, 20)
            j.act("weight", (0, 0, jh), (0, 0, -1), R, "floor").act("weight", (0, 0, -bh), (0, 0, 1), R, "beam carries")
            for c_, sg in (("wind", 1), ("back", -1)):
                j.act(c_, (0, -sg * 420, jh * .8), (0, sg, 0), h1, "wind").act(c_, (200, sg * bw / 2, -bh / 2), (0, -sg, 0), h1, "beam holds back").act(c_, (-sg * 60, 0, jh), (sg, 0, 0), h1 * .6, "tries to roll the joist").rest(c_, (sg * 200, 0, jh / 2), "blocking and angles hold")
            j.say("Two angles 90×90×65×2.5, eight 4×40 anchor nails in each.", "Solid blocking between joists over every beam and at 2.4 m spacing: without it the joists can roll over.")
        if flush:
            j.need(.16, ("Joist hanger {}×{:.0f}".format(jb, hh), 1, 2.84), ("Anchor nail 4×40", 12, .03))
        else:
            j.need(.2, ("Angle 90×90×65×2.5", 2, .95), ("Anchor nail 4×40", 16, .03), ("Blocking 45×{}".format(jh), 1, 2.5))
        close(j, jb=jb, jh=jh, bw=bw, bh=bh, R=R, h1=h1)

    edge = 0 if p["bracing"] == "strap" else max(b["flow"] * b["height"] for b in br.values()) / (4.6 if p["bracing"] == "corner" else 3)          # at the corner boards the hold-downs take most of it
    # wall to floor
    v = max(b["force"] / max(.1, sum(y - x for x, y in b["parts"])) for b in br.values())
    w = s["suction"] * s["wall_h"] / 2
    res = math.hypot(v, w)
    ring = [(x, y, zf) for i in range(int(L / 1.2) + 1) for x, y in ((i * 1.2, 0), (i * 1.2, W))] + [(x, y, zf) for i in range(1, int(W / 1.2)) for x, y in ((0, i * 1.2), (L, i * 1.2))]
    j = Joint("wall_floor", "Outside wall to " + ("slab" if slab else "floor"), "blue", "m", ring, "The bottom plate is held against sliding along the wall, from bracing, and against wind pulling the wall outwards.")
    j.d["count"] = round(2 * (L + W))
    j.box("Bottom plate 45×{} C24".format(D), "wood", -420, 0, 22 if not slab else 0, 420, D, 67 if not slab else 45)
    z0 = 67 if not slab else 45
    for x in (-300, 300):
        j.box("Stud 45×{}".format(D), "wood", x - 22, 0, z0, x + 22, D, z0 + 330)
    if p["bracing"] == "osb_in":
        j.box("OSB 12 mm, nailed to the plate", "osb", -420, D, z0 - 45, 420, D + 12, z0 + 330)
        for x in range(-400, 401, 100):
            j.put("nail", (x, D + 13, z0 - 22), (x, D - 47, z0 - 22), 2.5)
    if slab:
        j.box("Concrete slab", "concrete", -420, -60, -150, 420, 600, 0)
        cap = fx.design(fx.steel_wood(3, 45, fx.bearing(350, 12, True) / 1.53, fx.yielding(12, 400), 12)[0])
        step = next((q for q in (1200, 900, 600, 400, 300) if res * q / 1000 <= cap), 200)
        for x in (-150, 150):
            j.put("bolt", (x, D / 2, z0 + 12), (x, D / 2, -80), 12)
        j.row("Each M12 anchor, sideways", "EC5 8.2.3", res * step / 1000, cap, res * step / 1000 / cap)
        j.say("M12 anchors every {} mm, 80 mm into the concrete, washers 50×50×4.".format(step), "Damp-proof strip below the plate.")
    else:
        j.box("Floor board 22 mm", "osb", -420, 0, 0, 420, 600, 22).box("Rim joist 45×{} C24".format(hj), "wood", -420, 0, -hj, 420, 45, 0)
        for x in (-300, 300):
            j.box("Joist", "wood", x - 22, 45, -hj, x + 22, 600, 0)
        cap, mode = fx.wood_screw(45, 160, t_gap=22)
        step = next((q for q in (600, 400, 300, 200, 150) if res * q / 1000 <= cap), 100)
        for x in range(-400, 401, max(100, step)):
            if abs(abs(x) - 300) > 30:
                j.put("screw", (x, 22, 68), (x, 22, -92), 6)
        j.row("Each 6×160 screw, " + mode, "EC5 8.2.2, 8.7", res * step / 1000, cap, res * step / 1000 / cap)
        lift1, out1 = edge * step / 1000 / .6, fx.design(fx.screw_pull(6, 90) / 1000)
        if lift1:
            j.row("Uplift at a board edge, each screw pulled", "EC5 8.7.2", lift1, out1, lift1 / out1)
        j.must("Screw in the rim joist", "EC5 8.7.2, 6d", 93, 36).must("Screw to plate edge", "EC5 table 8.2, 3d with pilot hole", 22, 18)
        j.say("6×160 screws every {} mm through plate and floor board into the rim joist, in pilot holes.".format(step), "Tape the vapour barrier to the floor board before the wall lining goes on.")
    j.act("weight", (300, D / 2, z0 + 330), (0, 0, -1), raw["stud"]["axial"], "each stud").act("weight", (300, D / 2, -120), (0, 0, 1), raw["stud"]["axial"], "floor carries")
    for c_, sg in (("wind", 1), ("back", -1)):
        j.act(c_, (-sg * 420, D / 2, z0 + 60), (sg, 0, 0), v, "along the wall, each metre").act(c_, (sg * 420, 45, -100), (-sg, 0, 0), v, "floor holds back", "kN/m")
    j.act("lift", (0, D / 2, z0), (0, -1, 0), w, "suction pulls the wall out, each metre").act("lift", (0, 0, -100), (0, 1, 0), w, "screws hold", "kN/m")
    ax = raw["stud"]["axial"]
    sg_, lim = press(ax, 45, D, 1.25, extra=0)
    lim2 = lim
    j.row("Plate crushed by a stud", "EC5 6.1.5", ax * 1e3 / (D * (45 + 60)), lim2, ax * 1e3 / (D * 105) / lim2, "N/mm²")
    j.d["unit_cost"] = "metre of wall"
    j.need(*((.1 * 1000 / step, ("Anchor M12×140 with washer 50×50", 1000 / step, 1.7), ("Damp-proof strip, m", 1, .4)) if slab else (.02 * 1000 / step, ("Screw 6×160", 1000 / step, .22))))
    close(j, v=v, w=w, res=res, z0=z0, step=step)

    # stud to plate. A board that is pushed over also lifts the stud at its edge: about a third of the shear along that edge, from the 3D model
    studs = [((m[1], 0 if k == "S" else W) if k in "SN" else (0 if k == "W" else L, m[1])) for k, q in s["walls"].items() for m in q if m[0] == "stud"]
    pull = raw["stud"]["wind"] * H / 2
    j = Joint("stud_plate", "Stud to plate", "yellow", "pcs", [(x, y, z) for x, y in studs for z in (zf, top)], "Weight goes straight through by pressing. An angle on each side keeps the stud end in place when wind sucks on the wall or lifts the roof.")
    j.box("Plate 45×{} C24".format(D), "wood", -260, 0, 0, 260, D, 45).box("Stud 45×{} C24".format(D), "wood", -22.5, 0, 45, 22.5, D, 420)
    y, U = D / 2, max(s["uplift_tie"], edge)
    for sg, dz in ((1, 0), (-1, 8)):                                     # one on each side of the stud; the nails are staggered so that they do not meet
        angle(j, sg * 22.5, y - 32, y + 32, 45, 90, 2.5, None, sg, [(y - 20, 28 + dz), (y + 20, 28 + dz), (y - 20, 58 + dz), (y + 20, 58 + dz)], [(y - 20, 30), (y + 20, 30), (y - 20, 65), (y + 20, 65)], name="Angle 90×90×65×2.5")
    ap = fx.angle_nail(ts=2.0)[0]
    j.row("Plate crushed by the stud", "EC5 6.1.5", ax * 1e3 / (D * 105), lim, ax * 1e3 / (D * 105) / lim, "N/mm²")
    j.row("2 × 4 nails 4×40 against suction", "EC5 8.2.3", pull, 8 * ap, pull / (8 * ap))
    net = (65 - 2 * 4.5) * 2.5 * 2
    j.row("Angles, steel at the nail holes", "EC3 6.2.6", pull, net * FY / math.sqrt(3) / 1000, pull / (net * FY / math.sqrt(3) / 1000))
    # uplift: each angle takes half. The flat leg bends up between the corner and its nails (arm 30 mm); its tip then presses on the plate and adds to the pull on the nails
    arm, tip, mp_ = 30, 60, 65 * 2.5 ** 2 / 4 * 250
    pry = max(0, U / 2 * 1e3 * arm - mp_) / tip / 1e3
    j.row("Uplift, 2 × 4 nails into the stud", "EC5 8.2.3", U, 8 * ap, U / (8 * ap))
    j.row("Uplift, 2 × 4 nails pulled from the plate, with prying", "EC5 8.3.2", U + 2 * pry, 8 * nx, (U + 2 * pry) / (8 * nx))
    fo = 2 * 2 * mp_ / arm / 1e3
    j.row("Angle legs bending open under uplift", "EC3 6.2.5", U, fo, U / fo)
    both = math.hypot(pull / (8 * ap), U / (8 * ap))
    j.row("Uplift and suction together", "EC5 8.2.3", both, 1, both, "")
    j.must("Nail in the wood", "EC5 8.3.2, 8d", 38, 32).must("Between nails", "EC5 table 8.2, 0.7 × 5d", 25, 14)
    j.act("weight", (0, D / 2, 420), (0, 0, -1), ax, "roof").act("weight", (0, D / 2, 0), (0, 0, 1), ax, "floor carries")
    j.act("wind", (0, 0, 330), (0, 1, 0), pull * .8, "wind pushes").act("back", (0, D, 330), (0, -1, 0), pull, "wind sucks")
    j.act("lift", (0, D / 2, 420), (0, 0, 1), U, "from the roof and the board edge")
    for sg in (1, -1):
        j.act("wind", (sg * 80, D, 22), (0, -1, 0), pull * .4, "plate holds").act("back", (sg * 80, 0, 22), (0, 1, 0), pull / 2, "plate holds")
        j.act("lift", (sg * 60, D / 2, 0), (0, 0, -1), U / 2, "nails hold", hold=True)
    j.say("Two angles 90×90×65×2.5 at each stud end, one on each side, four 4×40 anchor nails in each leg.", "Both sides matter in a storm: with one angle the pull is off-centre, the free edge of the stud opens like a hinge and pries the angle up. The two angles share the lift evenly and the stud stays square.",
          "Nails into the end grain of the stud do not count (EC5 8.3.1.2), so they are only for assembly.")
    j.need(.12, ("Angle 90×90×65×2.5", 2, .95), ("Anchor nail 4×40", 16, .03))
    close(j, ax=ax, lim=lim, pull=pull, U=U)

    # sheathing edge or strap
    worst = max(br.values(), key=lambda b: b["use"])
    if p["bracing"] == "strap":
        S = worst["strap_force"]
        ends = [((x, 0 if k == "S" else W) if k in "SN" else (0 if k == "W" else L, x)) for k, b in br.items() for q in b["parts"] for x in q]
        j = Joint("strap", "Bracing strap to plate and stud", "purple", "pcs", [(x, y, z) for x, y in ends for z in (zf, top)], "The strap is a tie. It works only when pulled, so there are two that cross.")
        b_, t_, n_ = worst["size"]
        a = math.atan2(s["wall_h"] * 1000, (worst["parts"][0][1] - worst["parts"][0][0]) * 1000)
        # places for the nails: 3 d from every edge of plate and studs, two and one in turn; enough studs side by side to find room for all
        row, places, m_ = 13 if b_ == 40 else 21, [], 1
        while len(places) < n_ and m_ < 6:
            m_ += 1
            places = []
            for i in range(26):
                for e in (0,) if i % 2 else (-row, row):
                    x, z = -32 + (12 + 14 * i) * math.cos(a) + e * math.sin(a), 22 + (12 + 14 * i) * math.sin(a) - e * math.cos(a)
                    if (12 <= z <= 33 and x >= -33) or (z >= 57 and any(12 <= x + 45 - 45 * q_ <= 33 for q_ in range(m_))):
                        places.append((x, z))
        right = m_ * 45 - 45
        j.box("Bottom plate 45×{}".format(D), "wood", -45, 0, 0, max(500, right + 60), D, 45).box("End studs {}×45×{}".format(m_, D), "wood", -45, 0, 45, right, D, 500)
        j.d["parts"].append(dict(name="Steel strap {}×{}, S250".format(b_, t_), kind="steel", strap=[-32, 22, round(math.degrees(a), 1), 520, b_]))
        for x, z in places[:n_]:
            j.put("nail", (x, -3, z), (x, 38, z), 4)
        if len(places) < n_:
            j.row("Room for {} nails".format(n_), "EC5 table 8.2", n_, len(places), n_ / max(1, len(places)), "")
        full, net = b_ * t_ * 250 / 1000, .9 * (b_ - 13.5) * t_ * 330 / 1.25 / 1000
        j.row("Strap, full section", "EC3 6.2.3", S, full, S / full).row("Strap at the nail holes", "EC3 6.2.3", S, net, S / net).row("{} nails 4×40".format(n_), "EC5 8.2.3", S, n_ * ap, S / (n_ * ap))
        if worst["straps"] < 2:                                          # the strap lies on one face, so it bends the end stud
            Me, Wd = S * math.sin(a) * D / 2 / 1000 / 2, 45 * m_ * D ** 2 / 6
            ue = S * math.sin(a) * 1e3 / (45 * m_ * D) / (21 * .9 / 1.3) + Me * 1e6 / Wd / (24 * .9 / 1.3)
            j.row("End studs, squeezed and bent because the strap lies on one face", "EC5 6.2.4", ue, 1, ue, "")
        for c_, sg in (("wind", 1),):
            j.act(c_, (-32 + 520 * math.cos(a), -10, 22 + 520 * math.sin(a)), (round(math.cos(a), 3), 0, round(math.sin(a), 3)), S, "pull in the strap").act(c_, (500, D / 2, 22), (-1, 0, 0), S * math.cos(a), "floor holds back").act(c_, (0, D / 2, 0), (0, 0, -1), S * math.sin(a), "must be tied down")
        j.act("back", (0, D / 2, 500), (0, 0, -1), S * math.sin(a), "wind turned: this strap is slack, the stud is squeezed").rest("back", (0, D / 2, 0), "floor carries").act("weight", (0, D / 2, 500), (0, 0, -1), ax, "roof").rest("weight", (0, D / 2, 0), "floor carries")
        j.say("Tighten each strap with a tensioner.", "{} anchor nails 4×40 at each end into plate and end studs.".format(n_))
        j.need(.12, ("Anchor nail 4×40", n_, .03), ("Tensioner, half", .5, 1.6), *([("End stud, {} more".format(m_ - 2), .5 * (m_ - 2), .045 * D / 1000 * H * 385)] if m_ > 2 else []))
        close(j, S=S, a=a, ap=ap)
    else:
        nail, q = worst["nail"], worst["flow"]
        ends = [((x, 0 if k == "S" else W) if k in "SN" else (0 if k == "W" else L, x)) for k, b in br.items() for a_, b_ in b["parts"] for i in range(int((b_ - a_) / 1.2) + 1) for x in (a_ + i * 1.2,)]
        j = Joint("sheet_edge", "OSB sheet to stud", "purple", "pcs", [(x, y, zf + s["wall_h"] / 2) for x, y in ends], "This is what braces the wall. Every nail along the sheet edge passes on a little of the wind, and the sheet stays square.")
        yi = (D, D + 12) if p["bracing"] != "osb_out" else (-12, 0)
        kind = variants.way("sheet_edge", p, s)[0]
        f_ = fx.SHEET[kind]
        two, at_ = kind == "nail28", 21 if kind == "nail28" else 12 if kind == "screw" else 11 if kind == "staple" else 10
        if two:
            j.box("Stud 45×{} C24".format(D), "wood", -45, 0, 0, 0, D, 600).box("Second stud 45×{} C24".format(D), "wood", 0, 0, 0, 45, D, 600)
        else:
            j.box("Stud 45×{} C24".format(D), "wood", -22.5, 0, 0, 22.5, D, 600)
        j.box("OSB/3 12 mm, left sheet", "osb", -420, yi[0], 0, -1.5, yi[1], 600).box("OSB/3 12 mm, right sheet", "osb", 1.5, yi[0], 0, 420, yi[1], 600)
        for z in range(nail // 2, 600, nail):
            for x in (-at_, at_):
                for e in ((-3.5, 3.5) if kind == "staple" else (0,)):        # the two legs of a staple, set at 45 degrees
                    j.put("screw" if kind == "screw" else "nail", (x + e, yi[1] + 1 if yi[0] > 0 else -13, z + e), (x + e, yi[1] + 1 - f_["length"] if yi[0] > 0 else f_["length"] - 13, z + e), f_["d"])
        load = q * nail / 1000
        j.row("Each " + f_["name"] + ", " + worst["nail_mode"], "EC5 8.2.2, 9.2.4.2", load, worst["nail_rd"], load / worst["nail_rd"])
        tau, tr = q / 12, 6.8 * 0.9 / 1.2
        j.row("Shear in the sheet", "EC5 6.1.7", tau, tr, tau / tr, "N/mm²")
        slim = (p["stud_spacing"] - 45) / 12
        j.d["rows"].append(["Sheet buckling, clear width / thickness", "EC5 9.2.4.2 (11)", "{:.0f}".format(slim), "at most 100", round(slim / 100, 3)])
        e_ = 3.5 if kind == "staple" else 0
        j.must("Fixing to board edge", "EC5 table 8.2, 3d", at_ - e_ - 1.5, 3 * f_["d"]).must("Fixing to stud edge", "EC5 table 8.2, 5d, with a drill tip 3d" if kind == "screw" else "EC5 table 8.2, 5d", (45 if two else 22.5) - at_ - e_, (3 if kind == "screw" else 5) * f_["d"])
        per = 2.9 / nail * 1000                                              # fixings on one square metre: board edges, and the studs between at twice the spacing
        j.d["unit_cost"] = "m² of board"
        j.need(per * f_["hours"], (f_["name"][0].upper() + f_["name"][1:], per, f_["price"]), *([("Second stud 45×{}, m".format(D), .83, .045 * D / 1000 * 385)] if two else []))
        face = yi[1] + 4 if yi[0] > 0 else -16
        for c_, sg in (("wind", 1), ("back", -1)):
            j.act(c_, (-sg * 420, face, 600), (sg, 0, 0), q * .84, "shear along the top of this piece").act(c_, (sg * 420, face, 0), (-sg, 0, 0), q * .84, "nails below hold", hold=True).act(c_, (-420, face, 300), (0, 0, -sg), q * .6, "nails on this edge hold", hold=True).act(c_, (420, face, 300), (0, 0, sg), q * .6, "nails on this edge hold", hold=True)
        j.act("weight", (0, D / 2, 600), (0, 0, -1), ax, "stays in the stud, not in the sheet").rest("weight", (0, D / 2, 0), "stud carries on")
        j.act("lift", (0, D / 2, 600), (0, 0, 1), max(.1, worst["lift"]), "at the ends of a wall piece").rest("lift", (0, D / 2, 0), "hold-down holds")
        j.say("{} every {} mm along all board edges and every {} mm on the studs between.".format(f_["name"][0].upper() + f_["name"][1:], nail, 2 * nail), "Leave 3 mm between sheets.")
        close(j)

    # lintel
    d = raw["lintel"]
    R = (G * d["g"] + Q * d["q"]) * d["span"] / 2
    lb, lh = s["lintel"]
    n = next((k for k in (1, 2, 3) if press(R, lb, 45 * k, 1.5, extra=30)[0] <= press(R, lb, 45, 1.5)[1]), 3)
    lin = [((x, 0 if k == "S" else W) if k in "SN" else (0 if k == "W" else L, x)) + (zf + m[2],) for k, q in s["walls"].items() for m in q if m[0] == "lintel" for x in (m[1], m[3])]
    j = Joint("lintel_stud", "Lintel to studs", "pink", "pcs", lin, "The lintel stands on short studs. A flat plate on the outside and an angle further in tie it to the full stud on both sides of its middle, so wind can neither pull it out nor twist it.")
    j.box("Full stud 45×{}".format(D), "wood", -45, 0, -420, 0, D, lh + 200).box("Lintel {}×{} C24".format(lb, lh), "wood", 0, 0, 0, 560, lb, lh)
    for i in range(n):
        j.box("Short stud 45×{}".format(D), "wood", 45 * i, 0, -420, 45 * (i + 1), D, 0)
        for z in (-380, -230, -80):
            j.put("nail", (45 * (i + 1) + 1, D / 2 + 20 * (i % 2), z + 12 * i), (45 * (i + 1) - 79, D / 2 + 20 * (i % 2), z + 12 * i), 3.1)
    zc = lh / 2
    ya = min(lb - 28, D - 32)
    angle(j, 0, ya - 27, ya + 27, lh, 70, 2, None, 1, [(ya - 15, 35), (ya + 15, 35), (ya, 58)], [(ya - 15, 35), (ya + 15, 35), (ya, 58)], name="Angle 70×70×55×2 on top of the lintel")
    j.box("Flat plate 160×{}×2".format(80), "steel", -42, -2, zc - 40, 118, 0, zc + 40)
    for z in (-25, 0, 25):
        j.put("nail", (-22, -3, zc + z), (-22, 38, zc + z), 4)
        j.put("nail", (55 if z else 75, -3, zc + z), (55 if z else 75, 38, zc + z), 4)
    sg_, lim_ = press(R, lb, 45 * n, 1.5, extra=30)
    j.row("Lintel crushing on the short studs", "EC5 6.1.5", sg_, lim_, sg_ / lim_, "N/mm²")
    from .structure import column_use
    u = column_use(45 * n, D, 2.1, R, 0, KMOD)
    j.row("Short studs squeezed, with buckling", "EC5 6.3.2", R, R / u, u)
    Fw = s["suction"] * d["span"] / 2 * 0.6
    j.row("3 nails 4×40 against suction", "EC5 8.2.3", Fw, 3 * ap, Fw / (3 * ap)).must("Nail to stud edge", "EC5 table 8.2, 5d", 22, 20)
    j.act("weight", (400, lb / 2, lh), (0, 0, -1), 2 * R, "roof on the lintel").act("weight", (45 * n / 2, D / 2, -420), (0, 0, 1), R, "short studs carry").act("weight", (560, lb / 2, 0), (0, 0, 1), R, "studs at the other end carry")
    j.act("wind", (400, 0, lh / 2), (0, 1, 0), Fw, "wind pushes").act("wind", (-22, D, lh / 2), (0, -1, 0), Fw, "full stud holds")
    j.act("back", (400, lb, lh / 2), (0, -1, 0), Fw, "wind sucks").act("back", (-22, 0, lh / 2), (0, 1, 0), Fw, "full stud holds")
    Uw = max(.1, s["uplift_tie"] * max(1, d["span"] / s["roof_spacing"]))
    j.act("lift", (400, lb / 2, lh), (0, 0, 1), Uw, "roof lifts").act("lift", (-22, 0, zc), (0, 0, -1), Uw / 4, "plate holds", hold=True).act("lift", (30, D * .55, lh + 40), (0, 0, -1), Uw / 4, "angle holds", hold=True).act("lift", (560, lb / 2, 0), (0, 0, -1), Uw / 2, "the other end holds", hold=True)
    j.row("Uplift on the outside plate, 3 nails", "EC5 8.2.3", Uw / 4, 3 * ap, Uw / 4 / (3 * ap)).row("Uplift on the inside angle, 3 nails pulled out, with prying", "EC5 8.3.2", Uw / 4 * 2, 3 * nx, Uw / 4 * 2 / (3 * nx))
    j.say("{} short stud{} under each end, nailed to the full stud with 3.1×80 every 300 mm.".format(n, "s" if n > 1 else ""), "Flat plate 160×80×2 on the outside, three 4×40 nails on each side.", "One angle 70×70×55×2 on top of the lintel, near its inner edge.")
    j.need(.16, ("Flat plate 160×80×2", 1, .7), ("Angle 70×70×55×2", 1, .6), ("Anchor nail 4×40", 12, .03), ("Nail 3.1×80", 3 * n, .012))
    close(j, R=R, lb=lb, lh=lh, n=n, zc=zc, ya=ya, Fw=Fw, Uw=Uw, ap=ap)

    # truss or rafter to wall
    hc = (s["rafter"] or s["chord"])[1]
    bc = (s["rafter"] or s["chord"])[0]
    tn = math.tan(math.radians(p["pitch"]))
    oh = min(420, p["overhang"] * 1000)
    up = s["uplift_tie"]
    react = raw["truss"]["reaction"] if "truss" in raw else (G * s["roof_g"] + Q * s["roof_q"]) * s["roof_spacing"]
    tie = [(min(L, i * s["roof_spacing"]), y, top if y == 0 else zf + s["high"]) for i in range(s["roof_count"]) for y in (0, W)]
    j = Joint("truss_wall", ("Rafter" if s["mono"] else "Truss") + " to wall", "green", "pcs", tie, "Snow presses the roof down onto the wall plates. In a storm the roof wants to lift, and the two angles hold it.")
    j.box("Double top plate 2×45×{}".format(D), "wood", -420, 0, -90, 420, D, -45).box("Double top plate 2×45×{}".format(D), "wood", -420, 0, -45, 420, D, 0).box("Stud 45×{}".format(D), "wood", -22.5, 0, -420, 22.5, D, -90)
    x0, x1 = -bc / 2, bc / 2
    up_ = hc / math.cos(math.atan(tn))
    if s["light"]:
        seat, z7 = D, lambda y: y * tn
        j.prism("Bevelled seat plate, nailed to the top plate", "wood", [(0, 0), (D, 0), (D, D * tn)], x0, x1)
        for n_, lo, hi, xa, xb, kd in (("Bottom flange 60×39, veneer lumber", 0, 39, x0, x1, "glulam"), ("Web 8 mm board", 39, hc - 39, -4, 4, "osb"), ("Top flange 60×39, veneer lumber", hc - 39, hc, x0, x1, "glulam")):
            c0, c1 = lo / math.cos(math.atan(tn)), hi / math.cos(math.atan(tn))
            j.prism(n_, kd, [(-oh, -oh * tn + c0), (700, 700 * tn + c0), (700, 700 * tn + c1), (-oh, -oh * tn + c1)], xa, xb)
        for xa, xb in ((x0, -4), (4, x1)):
            j.box("Web filler at the support", "wood", xa, 20, 48 + D * tn, xb, D - 20, 48 + D * tn + min(hc - 90, 200))
        yb, zs = D / 2, None
    elif s["mono"]:
        seat = 60
        low = lambda y: max(0, (y - seat) * tn) if y > 0 else (y - 0) * tn
        j.prism("Rafter {}×{} C24, notched {:.0f} mm deep".format(bc, hc, min(30, seat * tn)), "wood", [(-oh, -oh * tn), (0, 0), (seat, 0), (700, (700 - seat) * tn + seat * tn * 0), (700, 700 * tn + up_), (-oh, -oh * tn + up_)], x0, x1)
        yb, zs = D / 2, None
    else:
        a = 20
        j.prism("Ceiling tie {}×{} C24".format(bc, hc), "wood", [(a, 0), (800, 0), (800, min(hc, (800 - a) * tn)), (min(800, a + hc / tn), hc)], x0, x1)
        j.prism("Rafter chord {}×{} C24".format(bc, hc), "wood", [(-oh, (-oh - a) * tn), (800, (800 - a) * tn), (800, (800 - a) * tn + up_), (-oh, (-oh - a) * tn + up_)], x0, x1)
        cy = a + hc / tn * 0.6
        j.box("Pressed nail plate, by the truss maker", "steel", x1, cy - 70, 5, x1 + 1.2, cy + 70, (cy - a) * tn + up_ - 15).box("Pressed nail plate, by the truss maker", "steel", x0 - 1.2, cy - 70, 5, x0, cy + 70, (cy - a) * tn + up_ - 15)
        yb = 60
    z_ = 48 + yb * tn if s["light"] else 0
    if s["light"]:                                                       # twisted straps from the web filler down to the plate edge
        for sg in (1, -1):
            j.box("Steel strap 40×2, over the rafter side", "steel", min(sg * bc / 2, sg * (bc / 2 + 2)), yb - 20, 0, max(sg * bc / 2, sg * (bc / 2 + 2)), yb + 20, z_ + 120)
            j.box("Blocking 45×70, screwed to the plate", "wood", bc / 2 + 2 if sg > 0 else -bc / 2 - 47, yb - 70, 0, bc / 2 + 47 if sg > 0 else -bc / 2 - 2, yb + 70, 70)
            for n_ in range(4):
                j.put("nail", (sg * (bc / 2 + 3), yb + (-8 if n_ % 2 else 8), z_ + 25 + 25 * n_), (sg * (bc / 2 - 24), yb + (-8 if n_ % 2 else 8), z_ + 25 + 25 * n_), 4)
            for y__, z__ in ((yb - 8, 24), (yb + 8, 38), (yb - 8, 52)):
                j.put("nail", (sg * (bc / 2 - 1), y__, z__), (sg * (bc / 2 + 40), y__, z__), 4)
            for y__ in (yb - 45, yb + 45):
                j.put("screw", (sg * (bc / 2 + 24.5), y__, 71), (sg * (bc / 2 + 24.5), y__, -49), 6)
        bs = 4 * fx.design(fx.screw_pull(6, 43) / 1000)
        j.row("Uplift, 6 nails from the strap into the blocking", "EC5 8.2.3", up, 6 * nv, up / (6 * nv)).row("Uplift, 4 blocking screws 6×120 pulled from the plate", "EC5 8.7.2", up, bs, up / bs)
    else:
      angle(j, x1, yb - 32, yb + 32, 0, 90, 2.5, None, 1, [(yb - 20, 30), (yb + 20, 30), (yb - 20, 62), (yb + 20, 62)], [(yb - 20, 50), (yb + 20, 50), (yb - 20, 80), (yb + 20, 80)])
    if not s["light"]:
      angle(j, x0, yb - 32, yb + 32, 0, 90, 2.5, None, -1, [(yb - 8, 22), (yb + 8, 46), (yb - 8, 70), (yb + 26, 80)], [(yb - 20, 50), (yb + 20, 50), (yb - 20, 80), (yb + 20, 80)])
    bear = min(D - 20, D) if not s["mono"] else 60
    sg_, lim_ = press(react, bc, bear, 1.5, extra=30)
    j.row("Crushing on the top plate", "EC5 6.1.5", sg_, lim_, sg_ / lim_, "N/mm²")
    j.row("Uplift, 8 nails 4×40 into the {}".format("rafter" if s["mono"] else "truss"), "EC5 8.2.3", up, 8 * nv, up / (8 * nv))
    if not s["light"]:
        j.row("Uplift, 8 nails pulled from the plate, with prying", "EC5 8.3.2", 2 * up, 8 * nx, 2 * up / (8 * nx))
    mp = 65 * 2.5 ** 2 / 4 * 250 / 1e6
    fcap = 2 * 2 * 2 * mp / 0.0375 / 1.0
    if not s["light"]:
        j.row("Angles bending open", "EC3 6.2.5", up, fcap, up / fcap)
    ws = raw["stud"]["wind"] / raw["stud"]["spacing"] * s["roof_spacing"] * H / 2
    j.row("Wall top sucked outwards, 8 nails", "EC5 8.2.3", ws, 8 * nv, ws / (8 * nv))
    comb = up / (8 * nv) + ws / (8 * nv) if up else ws / (8 * nv)
    j.row("Uplift and suction together", "EC5 8.28", comb, 1, comb, "")
    j.must("Nail to truss edge", "EC5 table 8.2, 5d", 22, 20)
    zt_ = up_ + 40
    j.act("weight", (0, D / 2, zt_), (0, 0, -1), react, "roof and snow").act("weight", (0, D / 2, -420), (0, 0, 1), react, "stud carries")
    for c_, sg in (("wind", 1), ("back", -1)):
        j.act(c_, (0, (0 if sg > 0 else D), -60), (0, sg, 0), ws, "wind on the wall top").act(c_, (0, (700 if sg < 0 else 420), hc / 2), (0, -sg, 0), ws, "ceiling holds back")
    j.act("lift", (0, D / 2, zt_), (0, 0, 1), up, "storm on the roof").act("lift", (120, D / 2, -90), (0, 0, -1), up, "straps pull down" if s["light"] else "angles pull down")
    j.say("Two angles 90×90×65×2.5, one on each side, four 4×40 anchor nails in every leg." if not s["light"] else "Straps 40×2 on both sides, four nails through the web filler and three into a blocking piece that is screwed to the plate with two 6×120. Never notch the bottom flange.", "At the gables the uplift is {:.1f} kN; elsewhere {:.1f} kN.".format(s["end_lift"], s["mid_lift"]), *(["The rafter never needs a deep notch: keep at least three quarters of its depth."] if s["mono"] and not s["light"] else []))
    j.need(.2, *((("Steel strap 40×2, 250 mm", 2, 1.1), ("Anchor nail 4×40", 14, .03), ("Blocking 45×70, screwed", 2, .5), ("Screw 6×120", 4, .15)) if s["light"] else (("Angle 90×90×65×2.5", 2, .95), ("Anchor nail 4×40", 16, .03))))
    close(j, up=up, ws=ws, react=react, bc=bc, hc=hc, tn=tn)

    # roof plane, drawn flat
    y_ = s["stay"]
    xs_ = [0, s["roof_spacing"] * 1000]
    grid_ = [(min(L, i * s["roof_spacing"]), yy, top + 0.1 + (s["rise"] * (1 - abs(2 * yy / W - 1)) if not s["mono"] else (s["high"] - s["wall_h"]) * yy / W)) for i in range(0, s["roof_count"], 1) for yy in ([W * k_ / 4 for k_ in range(5)])]
    rn = "I-rafter" if s["light"] else "Rafter"
    if s["deck"]:
        j = Joint("roof_brace", "Roof boards to rafter", "teal", "pcs", grid_, "OSB sheets on the rafters turn each roof slope into a stiff plate. They hold every rafter upright along its whole length and take the wind on the gable.")
        j.box("{} {}×{}".format(rn, bc, hc), "wood", -bc / 2, -500, -hc, bc / 2, 500, 0).box("OSB 12 mm, left sheet", "osb", -420, -500, 0, -1.5, 500, 12).box("OSB 12 mm, right sheet", "osb", 1.5, -500, 0, 420, 500, 12)
        f_ = fx.SHEET["screw" if y_["way"] == "screws" else "std"]
        for v_ in range(-450, 451, 150):
            for x in (-12, 12) if y_["way"] == "screws" else (-10, 10):
                j.put("screw" if y_["way"] == "screws" else "nail", (x, v_, 13), (x, v_, 13 - f_["length"]), f_["d"])
        j.d["unit_cost"] = "m² of roof"
        j.need(19 * f_["hours"], (f_["name"][0].upper() + f_["name"][1:], 19, f_["price"]))
        j.row("Each {} along the sheet edge".format(f_["name"]), "EC5 9.2.4.2", y_["flow"] * .15, y_["flow_cap"] * .15, y_["flow"] / y_["flow_cap"])
        j.d["rows"].append(["Rafter sideways buckling, nailed every 150 mm", "EC5 6.3.2", "0.15 m", "factor 1.00", 0.0])
        j.act("weight", (0, 500, -hc / 2), (0, -1, 0), y_["N"], "rafter is squeezed").act("weight", (0, -500, -hc / 2), (0, 1, 0), y_["N"], "lower part holds against it").act("wind", (-420, 300, 6), (1, 0, 0), y_["force"], "wind on the gable").act("back", (420, 300, 6), (-1, 0, 0), y_["force"], "wind on the gable").act("lift", (0, 0, 12), (0, 0, 1), 1.5 * s["qp"] * 1.2 * .15 * s["roof_spacing"], "suction on each fixing").rest("lift", (0, 0, -hc), "it holds in the rafter").rest("wind", (420, -300, 6), "next sheet holds").rest("back", (-420, -300, 6), "next sheet holds")
        j.say("{} every 150 mm on edges, 300 mm between.".format(f_["name"][0].upper() + f_["name"][1:]), "Stagger the sheets like bricks, long side across the rafters.")
    else:
        j = Joint("roof_brace", "Strap and battens on the rafters", "teal", "pcs", grid_, "This is what stops the rafters from buckling sideways. Battens tie them together every 350 mm, and crossed steel straps stop the whole row from leaning. Drawn flat, without the slope.")
        ang, sl_ = math.atan2(y_["length"] ** 2 - y_["run"] ** 2 and math.sqrt(y_["length"] ** 2 - y_["run"] ** 2), y_["run"]), xs_[1]
        for x in xs_:
            j.box("{} {}×{}".format(rn, bc, hc), "wood", x - bc / 2, -450, -hc, x + bc / 2, 450, 0)
        dg = math.degrees(ang)
        lg = 560
        for sg in (1, -1):
            j.turned(("Steel strap {}×2, crossing pair".format(y_["size"][0]), "steel"), sl_ / 2 - lg, -y_["size"][0] / 2, 0 if sg > 0 else 2, sl_ / 2 + lg, y_["size"][0] / 2, 2 if sg > 0 else 4, deg=sg * dg)
            for x in xs_:
                yy = sg * (x - sl_ / 2) * math.tan(ang)
                if abs(yy) < 430:
                    for k_ in (-1, 1):
                        j.put("nail", (x + k_ * 8, yy + k_ * 8 * sg * math.tan(ang), 5), (x + k_ * 8, yy + k_ * 8 * sg * math.tan(ang), -36), 4)
        for v_ in (-350, 0, 350):
            j.box("Roof batten 45×45, every 350 mm", "wood", -200, v_ - 22, 27, sl_ + 200, v_ + 22, 72)
        for x in xs_:
            j.box("Counter batten 22×45, over the underlay", "wood", x - 22, -450, 5, x + 22, 450, 27)
            for v_ in (-350, 0, 350):
                if y_["way"] == "nails":
                    for e in (-8, 8):                                    # two nails, side by side along the batten, set apart along the rafter
                        j.put("nail", (x + e / 4, v_ + e, 73), (x + e / 4, v_ + e, -47), 3.4)
                else:
                    j.put("screw", (x + 4, v_ + 6, 73), (x + 4, v_ + 6, -47), 5)
        j.row("Strap pulled, {} pair{} at each end".format(y_["pairs"], "s" if y_["pairs"] > 1 else ""), "EC3 6.2.3", y_["pull"], y_["strap"], y_["pull"] / y_["strap"]).row(("Two nails 3.4×120 at a crossing, holding the rafter straight" if y_["way"] == "nails" else "Each batten screw 5×120, holding the rafter straight"), "EC5 9.2.5.2", y_["batten"], y_["screw"], y_["batten"] / y_["screw"])
        wu = 1.5 * s["qp"] * (0.2 - min(zones_ for zones_ in (s["zones"]["F"], s["zones"]["G"]))) * .35 * s["roof_spacing"]
        px = 2 * fx.ring_nail(45, 120, 3.4, t_gap=27)[1] if y_["way"] == "nails" else fx.design(fx.screw_pull(5, 40) / 1000)
        j.row("Batten uplift, {} pulled at the roof edge".format("nails" if y_["way"] == "nails" else "screw"), "EC5 8.3.2" if y_["way"] == "nails" else "EC5 8.7.2", wu, px, wu / px)
        per = 1 / .35 / s["roof_spacing"]
        j.d["unit_cost"] = "m² of roof"
        j.need(per * (.006 if y_["way"] == "nails" else .008), ("Ring nail 3.4×120", 2 * per, .05) if y_["way"] == "nails" else ("Screw 5×120", per, .11))
        j.d["rows"].append(["Rafter sideways buckling, slenderness {}".format(y_["slender"]), "EC5 6.3.2", "0.35 m", "factor {:.2f}".format(y_["kz"]), round((1 - y_["kz"]), 3)])
        j.act("weight", (0, 450, -hc / 2), (0, -1, 0), y_["N"], "rafter is squeezed").act("weight", (0, -450, -hc / 2), (0, 1, 0), y_["N"], "lower part holds against it").act("weight", (0, 0, -hc / 2), (1, 0, 0), y_["batten"], "wants to bow sideways").act("weight", (sl_ + 200, 0, 50), (-1, 0, 0), y_["batten"], "batten holds it")
        for c_, sg in (("wind", 1), ("back", -1)):
            j.act(c_, (-200 if sg > 0 else sl_ + 200, -350, 50), (sg, 0, 0), y_["pull"] * math.cos(ang), "wind on the gable, share of this strap").act(c_, (sl_ / 2 - sg * math.cos(ang) * lg, -math.sin(ang) * lg, 2), (round(-sg * math.cos(ang), 3), round(-math.sin(ang), 3), 0), y_["pull"], "this strap holds, the other is slack").rest(c_, (0 if sg > 0 else sl_, -450, -hc / 2), "rafter holds")
        j.act("lift", (sl_ / 2, 0, 72), (0, 0, 1), wu, "suction on each batten crossing").rest("lift", (0, 0, -hc / 2), ("nails hold" if y_["way"] == "nails" else "screw holds"))
        j.say("Straps go first, on top of the rafters, tightened with a tensioner. Two 4×40 nails at every rafter, {} at each end.".format(y_["size"][2]), "Then underlay, counter battens, and battens every 350 mm with {} at every crossing.".format("two 3.4×120 ring nails" if y_["way"] == "nails" else "one 5×120 screw"), "Battens must lap over a rafter, never between two.")
    close(j, y=y_, bc=bc, hc=hc, xs=xs_)

    # corner
    cap6, mode6 = fx.wood_screw(45, 120)
    j = Joint("corner", "Outside wall corner", "teal", "pcs", [(x, y, zf + s["wall_h"] / 2) for x, y in ((0, 0), (L, 0), (0, W), (L, W))], "Two walls meet stud on stud. Screws pass through the first stud into the second, never through insulation.")
    j.box("Wall A, end stud", "wood", 0, 0, 0, 45, D, 600).box("Wall A, backing stud", "wood", D - 45, 0, 0, D, D, 600).box("Wall A, next stud", "wood", 600, 0, 0, 645, D, 600).box("Wall B, end stud", "wood", 0, D, 0, D, D + 45, 600).box("Wall B, next stud", "wood", 0, 600 + 45, 0, D, 690, 600)
    j.box("Insulation, wall A", "ins", D, 0, 0, 600, D, 600).box("Insulation, wall B", "ins", 0, D + 45, 0, D, 645, 600).box("Insulation in the corner", "ins", 45, 0, 0, D - 45, D, 600)
    for z in (100, 400):
        for x in (22, D - 22):
            j.put("screw", (x, D + 45, z), (x, D - 75, z), 6)
    vert, out_ = worst["force"] / max(1, worst["height"]), s["suction"] * 0.3
    f = math.hypot(vert, out_) * 0.3 / 2
    j.row("Each 6×120 screw, " + mode6, "EC5 8.2.2, 8.7", f, cap6, f / cap6)
    pullc = fx.design(fx.screw_pull(6, 70) / 1000)
    j.row("Wall B sucked off wall A, screws pulled", "EC5 8.7.2", out_ * .3 / 2, pullc, out_ * .15 / pullc)
    j.must("Screw in the second stud", "EC5 8.7.2, 6d", 75, 36).must("Screw to stud edge", "EC5 table 8.2, 3d with pilot hole", 22, 18)
    for c_, sg in (("wind", 1), ("back", -1)):
        j.act(c_, (D / 2, 0 if sg > 0 else 690, 300), (0, sg, 0), max(.05, out_ * .5), "wind on wall A" if sg > 0 else "suction on wall A").act(c_, (D / 2, D + 45, 600), (0, 0, sg), max(.05, vert), "bracing of wall B, each metre").rest(c_, (D / 2, D / 2, 0), "screws and floor hold")
    j.act("weight", (22, D / 2, 600), (0, 0, -1), ax / 2, "roof on each stud").rest("weight", (22, D / 2, 0), "floor carries")
    j.act("lift", (22, D / 2, 600), (0, 0, 1), max(.1, worst["lift"]), "bracing tips the wall").rest("lift", (22, D / 2, 0), "hold-down holds")
    j.say("6×120 screws every 300 mm in two rows.", "The upper top plate of one wall runs over the lower plate of the other and is nailed with six 3.1×90.", "The backing stud also gives the inside boards an edge.")
    n_c = math.ceil(H / .3) * 2
    j.need(.012 * n_c + .1, ("Screw 6×120", n_c, .15), ("Nail 3.1×90 in the top plates", 6, .013))
    close(j, cap6=cap6, vert=vert, out_=out_, ax=ax)

    # interior walls
    li, wi = L - 2 * t, W - 2 * t
    ie, ii = [], []
    for a1, b1, a2, b2 in segs:
        for x, y in ((a1, b1), (a2, b2)):
            (ie if x < .02 or y < .02 or x > li - .02 or y > wi - .02 else ii).append((x + t, y + t, zf + 1.2))
    helped = max(br["S"]["tie"], br["W"]["tie"])
    share = helped / max(1, len(ie) / 2)
    q = CAT["partition"][p["partition"]]
    c = q["core"] if q["stud"] == "timber" else 70
    note = [] if q["stud"] == "timber" else ["Drawn for timber studs. " + ("Steel studs: fix the end stud with 4.8×60 self-drilling screws to the same backing." if q["stud"] == "steel" else "Block walls: bed a flat steel tie into every second joint and screw it to the backing stud.")]
    cs, ms = fx.wood_screw(45, 100, t_gap=12)
    osb = 12 if p["bracing"] == "osb_in" else 0

    def head(j, y0, y1, h):
        """Top plates and the steel plate that ties them."""
        j.box("Tie plate 60×240×2 across the top plates", "steel", -30, y0 - 110, h, 30, y1 + 130, h + 2)
        for k in (0, 1, 2):
            for x in (-14, 14):
                j.put("nail", (x, y0 - 90 + 35 * k, h + 3), (x, y0 - 90 + 35 * k, h - 38), 4)
                j.put("nail", (x, y1 + 40 + 35 * k, h + 3), (x, y1 + 40 + 35 * k, h - 38), 4)

    j = Joint("int_ext", "Interior wall to outside wall", "brown", "pcs", ie, "A flat backing stud in the outside wall gives the interior wall solid wood to be screwed to. The screws go from wood into wood.")
    yi = D + osb
    j.box("Backing stud 45×145, flush with the inside", "wood", -72, D - 45, 0, 72, D, 560).box("Outside wall stud", "wood", -322, 0, 0, -278, D, 560).box("Outside wall stud", "wood", 278, 0, 0, 322, D, 560)
    j.box("Insulation behind the backing stud", "ins", -278, 0, 0, 278, D - 45, 560).box("Outside wall top plate", "wood", -420, 0, 560, 420, D, 605)
    if osb:
        j.box("OSB 12 mm", "osb", -420, D, 0, 420, yi, 560)
    j.box("Interior wall, end stud 45×{}".format(c), "wood", -c / 2, yi, 0, c / 2, yi + 45, 560).box("Interior wall, next stud", "wood", -c / 2, yi + 600, 0, c / 2, yi + 645, 560).box("Interior wall top plate", "wood", -c / 2, yi, 560, c / 2, yi + 645, 605)
    ln = 100 if osb else 90
    for z in (120, 420):
        for x in (-14, 14):
            j.put("screw", (x, yi + 46, z), (x, yi + 46 - ln, z), 6)
    head(j, D, yi, 605)
    f = share / 2 * 0.3 / s["wall_h"] * 2
    j.row("Each 6×{} screw, {}".format(ln, ms), "EC5 8.2.2, 8.7", max(.05, f), cs, max(.05, f) / cs)
    j.row("Tie plate, 6 nails 4×40 each side", "EC5 8.2.3", share, 6 * ap, share / (6 * ap))
    j.row("Tie plate steel at the holes", "EC3 6.2.3", share, .9 * (60 - 9) * 2 * 330 / 1.25 / 1000, share / (.9 * 51 * 2 * 330 / 1.25 / 1000))
    j.must("Screw in the backing stud", "EC5 8.7.2, 6d", ln - 45 - osb, 36)
    for c_, sg in (("wind", 1), ("back", -1)):
        j.act(c_, (0, D if sg > 0 else yi + 645, 625), (0, sg, 0), share, "outside wall pushes" if sg > 0 else "outside wall pulls away").act(c_, (0, yi + 645 if sg > 0 else D, 540), (0, -sg, 0), share, "interior wall holds")
    j.act("weight", (-300, D / 2, 605), (0, 0, -1), ax, "roof goes past, into the outside studs").rest("weight", (-300, D / 2, 0), "floor carries").act("lift", (-300, D / 2, 605), (0, 0, 1), s["uplift_tie"], "roof, outside wall only").rest("lift", (-300, D / 2, 0), "stud fixings hold")
    j.say("6×{} screws every 300 mm in two rows through the end stud into the backing stud.".format(ln), "Stand the interior wall before the service cavity is built. Lay a strip of vapour barrier behind its end stud and tape the room side to it later.", *note)
    n_c = math.ceil(p["height"] / .3) * 2
    back = lambda b: ("Backing stud 45×{}".format(b), 1, .045 * b / 1000 * p["height"] * 385)
    j.need(.012 * n_c + .12, back(145), ("Screw 6×{}".format(ln), n_c, .12 if ln == 100 else .11), ("Tie plate 60×240×2", 1, 1.1), ("Anchor nail 4×40", 12, .03))
    close(j, yi=yi, osb=osb, c=c, share=share, ln=ln, ap=ap, note=note)

    c9, m9 = fx.wood_screw(45, 90)
    j = Joint("int_int", "Interior wall to interior wall", "teal2", "pcs", ii, "The same idea between two light walls. The boards go on afterwards, so the screws join wood to wood and not plasterboard.")
    j.box("Through wall, backing stud 45×95", "wood", -47, c - 45, 0, 47, c, 560).box("Through wall, stud", "wood", -322, 0, 0, -278, c, 560).box("Through wall, stud", "wood", 278, 0, 0, 322, c, 560).box("Through wall top plate", "wood", -420, 0, 560, 420, c, 605)
    j.box("Joining wall, end stud 45×{}".format(c), "wood", -c / 2, c, 0, c / 2, c + 45, 560).box("Joining wall, next stud", "wood", -c / 2, c + 600, 0, c / 2, c + 645, 560).box("Joining wall top plate", "wood", -c / 2, c, 560, c / 2, c + 645, 605)
    j.box("Plasterboard, fitted last", "gypsum", -420, -12.5, 0, 420, 0, 560).box("Plasterboard, fitted last", "gypsum", c / 2 + 12.5, c, 0, 420, c + 12.5, 560).box("Plasterboard, fitted last", "gypsum", c / 2, c, 0, c / 2 + 12.5, c + 645, 560)
    for z in (120, 420):
        for x in (-14, 14):
            j.put("screw", (x, c + 46, z), (x, c - 44, z), 6)
    j.box("Tie plate 60×200×2 across the top plates", "steel", -30, 5, 605, 30, c + 130, 607)
    for x in (-14, 14):
        j.put("nail", (x, 25, 608), (x, 25, 567), 4).put("nail", (x, c - 20, 608), (x, c - 20, 567), 4).put("nail", (x, c + 40, 608), (x, c + 40, 567), 4).put("nail", (x, c + 75, 608), (x, c + 75, 567), 4)
    slam = 0.5
    j.row("Each 6×90 screw, door slam 0.5 kN", "EC5 8.2.2, 8.7", slam / 4 * 1.5, c9, slam / 4 * 1.5 / c9)
    j.row("Tie plate, 4 nails 4×40 each side", "EC5 8.2.3", share / 2, 4 * ap, share / 2 / (4 * ap)).must("Screw in the backing stud", "EC5 8.7.2, 6d", 45, 36)
    for c_, sg in (("wind", 1), ("back", -1)):
        j.act(c_, (0, 0 if sg > 0 else c + 645, 625), (0, sg, 0), share / 2, "wind shared between walls").act(c_, (0, c + 300, 300), (sg, 0, 0), slam, "door slam").rest(c_, (0, c, 20), "screws and plate hold")
    j.act("weight", (0, c + 300, 605), (0, 0, -1), .3, "only its own weight").rest("weight", (0, c + 300, 0), "floor carries")
    j.say("6×90 screws every 300 mm in two rows into the backing stud.", *note)
    if ii:
        j.need(.012 * n_c + .1, back(95), ("Screw 6×90", n_c, .11), ("Tie plate 60×200×2", 1, .9), ("Anchor nail 4×40", 8, .03))
        close(j, yi=c, osb=0, c=c, share=share, ln=90, ap=ap, note=note, inner=True)

    length = sum(abs(a2 - a1) + abs(b2 - b1) for a1, b1, a2, b2 in segs)
    if length:
        each = share / max(.6, length / max(1, len(segs)))
        j = Joint("int_floor", "Interior wall to floor", "black", "m", [((a1 + a2) / 2 + t, (b1 + b2) / 2 + t, zf) for a1, b1, a2, b2 in segs], "A wall that helps against wind has to hand its force to the floor. It needs solid wood below, not just the floor board.")
        j.d["count"] = round(length)
        j.box("Bottom plate 45×{}".format(c), "wood", -c / 2, -420, 22, c / 2, 420, 67).box("Stud", "wood", -c / 2, -22, 67, c / 2, 22, 420).box("Floor board 22 mm", "osb", -420, -420, 0, 420, 420, 22)
        if slab:
            j.d["parts"][2] = dict(name="Concrete slab", kind="concrete", box=[-420, -420, -100, 420, 420, 22])
            for y in (-300, 200):
                j.put("bolt", (0, y, 75), (0, y, -30), 8)
            j.row("Each 8 mm concrete screw", "EC5 8.2.3", each * 0.5, 2.4, each * .5 / 2.4)
            j.say("8×100 concrete screws every 500 mm over a damp-proof strip.", *note)
        else:
            j.box("Double joist 2×45×{}".format(hj), "wood", -45, -420, -hj, 0, 420, 0).box("Double joist 2×45×{}".format(hj), "wood", 0, -420, -hj, 45, 420, 0)
            ci, mi = fx.wood_screw(45, 140, t_gap=22)
            for i, y in enumerate(range(-380, 381, 190)):
                x = 17 if i % 2 else -17
                j.put("screw", (x, y, 68), (x, y, -72), 6)
            j.row("Each 6×140 screw, " + mi, "EC5 8.2.2, 8.7", each * 0.4, ci, each * .4 / ci)
            j.must("Screw in the joist", "EC5 8.7.2, 6d", 73, 36).must("Screw to plate edge", "EC5 table 8.2, 3d with pilot hole", c / 2 - 17, 18)
            line = q["kg"] / 100 * p["height"]
            m = 1.35 * line * raw["joist"]["span"] ** 2 / 8 + 1.35 * raw["joist"]["g"] * raw["joist"]["span"] ** 2 / 8 + 1.5 * raw["joist"]["q"] * raw["joist"]["span"] ** 2 / 8
            cap = 2 * s["joist"][0] * s["joist"][1] ** 2 / 6 * 24 * .8 / 1.3 / 1e6
            j.row("Double joist bending under the wall", "EC5 6.1.6", m, cap, m / cap, "kNm")
            j.say("6×140 screws every 400 mm, alternating left and right.", "Across the joists: one screw into every joist, and blocking where the wall ends between two.", *note)
        for c_, sg in (("wind", 1), ("back", -1)):
            j.act(c_, (0, -sg * 420, 45), (0, sg, 0), each, "wall pushes along itself, each metre").act(c_, (45, sg * 420, -60), (0, -sg, 0), each, "floor holds")
        j.act("weight", (0, 0, 420), (0, 0, -1), q["kg"] / 100 * p["height"], "weight of the wall, each metre").rest("weight", (0, 0, -100 if slab else -hj), "slab carries" if slab else "joists carry")
        j.d["unit_cost"] = "metre of wall"
        j.need(*((.12, ("Concrete screw 8×100", 2, .5), ("Damp-proof strip, m", 1, .4)) if slab else (.05, ("Screw 6×140", 2.5, .18), ("Second joist {}×{}, m".format(*s["joist"]), 1, s["joist"][0] * s["joist"][1] / 1e6 * 385 * .5))))
        close(j, each=each, c=c, note=note, q=q)

    hd = [((x, 0 if k == "S" else W) if k in "SN" else (0 if k == "W" else L, x)) + (zf,) for k, b in br.items() if b["holddowns"] for q_ in b["parts"] for x in q_]
    if hd:
        more = 2.05 if p["bracing"] == "strap" else 1.25                   # the 3D model: a sagging floor edge also hangs from the stiff piece, twice the hand pull with straps, up to a fifth more with boards
        T = max([more * b["force"] * b["height"] / sum(y - x for x, y in b["parts"]) for b in br.values() if b["holddowns"]] + [b["lift"] for b in br.values()])
        n = 2 * math.ceil(max(4, T / nv + 2) / 2)
        tall_ = max(560, 200 + 20 * n)
        j = Joint("holddown", "Hold-down at the ends of bracing", "navy", "pcs", hd, "Wind tries to tip each bracing piece over. The bracket and rod tie its end stud to the " + ("slab." if slab else "ground beam."))
        ym, far = D / 2, 1000
        j.box("Bottom plate 45×{}".format(D), "wood", -90, 0, 22, far + 90, D, 67).box("OSB 12 mm", "osb", -90, D, 22, far + 90, D + 12, tall_)
        if slab:
            j.box("Concrete slab with edge beam", "concrete", -90, -60, -250, far + 90, 500, 22)
        else:
            j.box("Floor board 22 mm", "osb", -90, 0, 0, far + 90, 420, 22).box("Ground beam", "glulam", -90, ym - s["beam"][0] / 2, -(0 if flush else hj) - s["beam"][1], far + 90, ym + s["beam"][0] / 2, -(0 if flush else hj))
        for x0_, sg in ((0, 1), (far, -1)):                                # the same at both ends: the wind can turn
            q_ = lambda a, b: (min(x0_ + sg * a, x0_ + sg * b), max(x0_ + sg * a, x0_ + sg * b))
            bx = lambda n_, k_, a, b, y0, z0, y1, z1: j.box(n_, k_, q_(a, b)[0], y0, z0, q_(a, b)[1], y1, z1)
            bx("Double end stud 2×45×{}".format(D), "wood", -90, 0, 0, 67, D, tall_)
            bx("Hold-down bracket, 3 mm", "steel", 0, 3, ym - 32, 67, ym + 32, 67 + 60 + 20 * n)
            bx("Base of the bracket, 12 mm", "steel", 0, 75, ym - 32, 67, ym + 32, 79)
            for i in range(n):
                j.put("nail", (x0_ + sg * 4, ym + (15 if i % 2 else -15), 140 + 20 * i), (x0_ - sg * 37, ym + (15 if i % 2 else -15), 140 + 20 * i), 4)
            if slab:
                j.put("bolt", (x0_ + sg * 40, ym, 95), (x0_ + sg * 40, ym, -160), 16)
            else:
                dz = -(0 if flush else hj) - s["beam"][1]
                if not flush:
                    bx("Solid blocking 90 mm", "wood", -20, 100, 0, -hj, D, 0)
                bx("Washer 70×70×8", "steel", 5, 75, ym - 35, dz - 8, ym + 35, dz)
                j.put("bolt", (x0_ + sg * 40, ym, 95), (x0_ + sg * 40, ym, dz - 24), 16)
        bw_ = max((b for b in br.values() if b["holddowns"]), key=lambda b: b["force"] / sum(y - x for x, y in b["parts"]))
        F1 = bw_["force"] / sum(y - x for x, y in bw_["parts"]) * 1.2
        for c_, a_, b_ in (("wind", 0, far), ("back", far, 0)):
            sg = 1 if c_ == "wind" else -1
            low = -(0 if slab else hj + s["beam"][1])
            j.act(c_, (a_ - sg * 90, D / 2, 520), (sg, 0, 0), F1, "wind on this piece").act(c_, (b_ + sg * 90, D / 2, 40), (-sg, 0, 0), F1, "plate screws hold").act(c_, (a_ + sg * 40, ym, low), (0, 0, -1), T, "this end lifts, the rod holds").act(c_, (b_ + sg * 45, ym, low), (0, 0, 1), T, "this end is squeezed, the beam carries" if not slab else "this end is squeezed, the slab carries")
        j.act("weight", (-45, ym, 560), (0, 0, -1), ax, "roof helps to keep it down", hold=False).rest("weight", (-45, ym, -(0 if slab else hj + s["beam"][1])), "slab carries" if slab else "beam carries")
        j.row("{} nails 4×40 in the stud".format(n), "EC5 8.2.3", T, n * nv, T / (n * nv)).row("M16 rod 4.6 in tension", "EC3-1-8 table 3.4", T, .9 * 400 * 157 / 1250, T / (.9 * 400 * 157 / 1250))
        j.row("Bracket steel at the nail holes", "EC3 6.2.3", T, .9 * (64 - 9) * 3 * 360 / 1250, T / (.9 * 55 * 3 * 360 / 1250))
        ts_, Ws = T * 1e3 / (90 * D), 2 * D * 45 ** 2 / 6
        es = ts_ / (14.5 * .9 / 1.3) + T * 1e3 * 85 / 2 / Ws / (24 * .9 / 1.3)
        j.row("End studs pulled and bent, the rod stands 85 mm off their middle", "EC5 6.2.3", es, 1, es, "")
        mb = T * 1e3 * 40 / 1.0
        j.row("Base of the bracket bending", "EC3 6.2.5", mb / 1e6, 64 * 144 / 4 * FY / 1e6 * 2, mb / (64 * 144 / 4 * FY * 2), "kNm")
        if not slab:
            j.row("Washer pressing into the beam", "EC5 10.4.3", T * 1e3 / 4900, 3 * 2.5 * .9 / 1.25, T * 1e3 / 4900 / (3 * 2.5 * .9 / 1.25), "N/mm²")
        j.say("Bracket with {} anchor nails 4×40 and one M16 rod.".format(n), "One at each end of every braced piece. Wind from one side lifts one end, wind from the other side lifts the other end.", "Sized for {:g} times the hand-calculated pull, without help from weight: the 3D model shows that the floor edge also hangs from the stiff piece.".format(more), "Double the floor joist under each end wall.", "Drawn shorter than real: the braced piece is 1.2 m long and full height.")
        j.need(.3, ("Hold-down bracket for {} nails".format(n), 1, 7 + .25 * n), ("Rod M16, washer and nuts", 1, 6), ("Anchor nail 4×40", n, .03))
        close(j, T=T, n=n, ym=ym, far=far, tall=tall_, ax=ax)
    return out
