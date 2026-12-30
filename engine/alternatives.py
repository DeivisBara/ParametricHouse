"""Other ways to make each joint: real parts, fixings and checks. Loads and wood come from the usual way in joints.py; c holds its forces and sizes.

A skew screw is given by its start on the face of the wood and its end. Force along the screw and across it are checked together, EN 1995-1-1 8.7.3.
"""
import math
from . import fasteners as fx

FY, GM2 = 235, 1.25


def long(a, b):
    return math.dist(a, b)


def angle_down(j, x, y0, y1, z, leg, t, pts_v, pts_h, side=1, length=40, name="Angle"):
    """Steel angle under an edge: a leg down the face at x and a leg out below the face at z."""
    s = side
    j.box(name, "steel", min(x, x + s * t), y0, z - leg, max(x, x + s * t), y1, z)
    j.box(name, "steel", min(x, x + s * leg), y0, z - t, max(x, x + s * leg), y1, z)
    for y, d in pts_v:
        j.put("nail", (x + s * (t + 1), y, z - d), (x + s * (t - length), y, z - d), 4)
    for y, d in pts_h:
        j.put("nail", (x + s * d, y, z - t - 1), (x + s * d, y, z - t + length), 4)


# ---- ground beam to pile or pad
KEEP = ("Beam crushing on the plate", "4 mm weld", "Tube squeezed")


def beam_flat(j, c):
    k = j.fork(keep=("Pile tube",), rows=KEEP, words=[("plate in the soil", "pile holds in the soil")])
    x = c.r + 16
    pl = max(c.pl, 10 * math.ceil((2 * x + 28) / 10))
    over = max(5, pl / 2 - c.r)
    tp = next((q for q in (10, 12, 15, 20) if c.N * 1e3 / (c.bw * c.pl) * over ** 2 / 2 <= q * q / 4 * FY), 25)
    k.box("Head plate {:.0f}×150×{}, S235".format(pl, tp), "steel", -pl / 2, -75, -c.tp - tp + c.tp, pl / 2, 75, 0)
    y = c.bw / 2 - 25
    for a in (-x, x):
        for b in (-y, y):
            k.put("screw", (a, b, -tp - 4), (a, b, 96), 8)
    ef, pen = 1.1 * 5.4, 96
    pull = fx.screw_pull(8, pen - 8, 385)
    v = fx.design(fx.steel_wood(tp, pen, fx.bearing(385, ef), fx.yielding(ef, 800), ef, pull, 1.0)[0])
    m, mr = c.N * 1e3 / (c.bw * c.pl) * over ** 2 / 2, tp * tp / 4 * FY
    k.row("Head plate bending beside the tube", "EC3 6.2.5", m / 1e3, mr / 1e3, m / mr, "kNmm/mm")
    k.row("Each 8×100 screw pushed sideways by wind", "EC5 8.2.3, 8.7", c.side / 4, v, c.side / 4 / v)
    pd = fx.design(pull / 1000)
    k.row("Uplift, each screw pulled from the beam", "EC5 8.7.2", c.up / 4, pd, c.up / 4 / pd)
    k.must("Screw to beam edge", "EC5 table 8.6, 3d", 25, 24).must("Between screws across the beam", "EC5 table 8.6, 5d", 2 * y, 40)
    k.need(.22, ("Head plate {:.0f}×150×{}, welded and galvanised".format(pl, tp), 1, 9), ("Screw 8×100, stainless", 4, .55), ("Bitumen felt pad", 1, .3))
    return k.say("Four 8×100 screws from below, through holes of 9 mm.", "Weld the plate to the tube before galvanising, or paint the weld with zinc.", "Bitumen felt between steel and wood.")


def beam_knife(j, c):
    k = j.fork(keep=("Pile tube", "Head plate"), rows=KEEP[1:] + ("Head plate bending", "Beam splitting", "Bolt to beam edge", "Between bolts", "Each M12 anchor"), fix=lambda f: abs(f["a"][2] - 12) < 1 and f["d"] == 12 and f["a"][0] == f["b"][0] and f["a"][1] == f["b"][1])
    k.box("Hidden plate 100×110×8 in a 10 mm slot", "steel", -50, -4, 0, 50, 4, 110)
    for x in (-25, 25):
        k.put("bolt", (x, -c.bw / 2 - 14, 70), (x, c.bw / 2 + 14, 70), 12)
    F, t1 = max(c.side, c.up) / 2, (c.bw - 10) / 2
    v, mode = fx.wood_steel_wood(t1, fx.bearing(385, 12, True) / (1.35 + .015 * 12), fx.yielding(12, 400), 12)
    vd = 2 * fx.design(v)
    k.row("Each M12 bolt, 4.6, " + mode, "EC5 8.11", F, vd, F / vd)
    fb = 2.5 * 360 * 12 * 8 / GM2 / 1000
    k.row("Bolt hole in the hidden plate", "EC3-1-8 table 3.4", F, fb, F / fb)
    from .joints import press
    got, lim = press(c.N, c.bw - 10, c.pl, 1.75, "GL24h")
    k.row("Beam crushing beside the slot", "EC5 6.1.5", got, lim, got / lim, "N/mm²")
    k.need(.5, ("Head with hidden plate, welded, galvanised", 1, 15), ("Bolt M12×{:.0f}, nut, 2 washers".format(c.bw + 30), 2, 1.3), ("Bitumen felt pad", 1, .3))
    return k.say("Cut a 10 mm slot, 115 mm deep, in the underside of the beam with a chainsaw guide or a hand saw.", "Lower the beam over the plate, then drill the bolt holes through wood and steel marks.", "Close the slot ends with sealant, so that no water stands in it.")


def beam_adjust(j, c):
    gap = 70
    k = j.fork(keep=("Head plate", "Side plate"), rows=[r[0] for r in j.d["rows"] if "Tube squeezed" not in r[0]], fix=lambda f: f["a"][1] != f["b"][1], drop=("Concrete",))
    z = -c.tp - gap
    k.box("Cap plate 140×140×10", "steel", -70, -70, z - 10, 70, 70, z)
    k.tube("Threaded spindle M30", 0, 0, 15, z, -c.tp).tube("Lock nut M30", 0, 0, 26, z, z + 24)
    if c.base["kind"] == "pile":
        k.tube("Pile tube {:g}×{:g}".format(c.base["tube"], c.base["wall"]), 0, 0, c.r, -360, z - 10)
        k.d["rows"] += [r for r in j.d["rows"] if "Tube squeezed" in r[0]]
    else:
        k.box("Concrete pad column 300×300", "concrete", -150, -150, -360, 150, 150, z - 10)
        for x in (-50, 50):
            k.put("bolt", (x, 0, z + 12), (x, 0, z - 120), 12)
    A, W = 561, 26.7 ** 3 / 6
    m = c.side * gap / 1000
    u = c.N * 1e3 / (A * 240) + m * 1e6 / (W * 240)
    k.row("Spindle M30, squeezed and bent at full height", "EC3 6.2.9", u, 1, u, "")
    t = c.up * 1e3 / (.9 * 400 * A / GM2)
    k.row("Spindle pulled in a storm, uplift", "EC3-1-8 table 3.4", c.up, .9 * 400 * A / GM2 / 1000, t)
    k.need(.4, ("Cradle on a spindle M30, galvanised", 1, 27), ("Bolt M12×{:.0f}, nut, 2 washers".format(c.bw + 40), 2, 1.3), ("Bitumen felt pad", 1, .3), *([] if c.base["kind"] == "pile" else [("Anchor M12×110", 2, 1.4)]))
    return k.say("Set all spindles to the middle, place the beams, then level with a spanner and tighten the lock nuts.", "At most 70 mm of thread may show.", "Check the level again after the first winter.")


# ---- joist to ground beam
def joist_screws(j, c):
    k = j.fork(rows=("Joist crushing",), words=[("blocking and angles hold", "blocking and screws hold")])
    y = c.bw / 2 - 25
    for sg in (1, -1):
        a = (sg * c.jb / 2, sg * y, 60)
        k.put("screw", a, (a[0] - sg * 80, a[1], 60 - 138.6), 6)
    k.box("Blocking against the joist 45×{}".format(c.jh), "wood", -c.jb / 2 - 95, -22, 0, -c.jb / 2, 22, c.jh).box("Blocking against the joist 45×{}".format(c.jh), "wood", c.jb / 2, -22, 0, c.jb / 2 + 95, 22, c.jh)
    v, _ = fx.wood_screw(69, 160)
    k.row("Sliding from wind, 2 screws 6×160", "EC5 8.2.2, 8.7", c.h1, 2 * v, c.h1 / (2 * v))
    T, ax = c.h1 * c.jh / c.jb / math.cos(math.radians(30)), fx.design(fx.screw_pull(6, 80, 385, 60) / 1000)
    k.row("Rolling over, one screw pulled", "EC5 8.7.2", T, ax, T / ax)
    k.must("Screw in the beam, straight down", "EC5 8.7.2, 6d", 78, 36).must("Screw to beam edge", "EC5 table 8.2, 4d", 25, 24).must("Between screws", "EC5 table 8.2, 5d", 2 * y, 30)
    k.need(.09, ("Screw 6×160", 2, .22), ("Blocking 45×{}, its share".format(c.jh), 1, 2.5))
    return k.say("One screw from each side, at 30° from upright, starting 60 mm above the beam. They cross inside the joist.", "Solid blocking between joists over every beam and at 2.4 m spacing: without it the joists can roll over.")


def joist_ties(j, c):
    k = j.fork(rows=("Joist crushing",), words=[("blocking and angles hold", "blocking and ties hold")])
    for sg in (1, -1):                                                       # diagonally opposite, so the joist cannot turn
        x, y = sg * c.jb / 2, -sg * c.bw / 2
        xs, ys = lambda a, b: sorted((x + sg * a, x + sg * b)), lambda a, b: sorted((y - sg * a, y - sg * b))
        k.box("Twisted tie 40×1.5", "steel", xs(0, 1.5)[0], ys(-39, 1.5)[0], 0, xs(0, 1.5)[1], ys(-39, 1.5)[1], 130)
        k.box("Twisted tie 40×1.5", "steel", xs(0, 58)[0], ys(0, 1.5)[0], -115, xs(0, 58)[1], ys(0, 1.5)[1], 0)
        for dy, z in ((-12, 45), (-30, 62), (-12, 85), (-30, 105)):
            k.put("nail", (x + sg * 2.5, y - sg * dy, z), (x - sg * 38, y - sg * dy, z), 4)
        for dx, z in ((14, -40), (44, -40), (14, -90), (44, -90)):
            k.put("nail", (x + sg * dx, y - sg * 2.5, z), (x + sg * dx, y + sg * 38, z), 4)
    v, p = fx.angle_nail(ts=1.5)
    k.row("Sliding from wind, 4 nails pulled from the beam side", "EC5 8.3.2", c.h1, 4 * p, c.h1 / (4 * p))
    k.row("Sliding from wind, 8 nails in the joist", "EC5 8.2.3", c.h1, 8 * v, c.h1 / (8 * v))
    roll = c.h1 * c.jh / 1000 / (c.jb / 1000 + .029)
    net = .9 * (39 - 4.5) * 1.5 * 330 / GM2 / 1000
    k.row("Rolling over, 4 nails of one tie", "EC5 8.2.3", roll, 4 * v, roll / (4 * v)).row("Tie steel at the holes", "EC3 6.2.3", roll, net, roll / net)
    k.must("Nail to beam edge", "EC5 table 8.2, 7d", 40, 28)
    k.need(.14, ("Twisted tie 40×1.5×170", 2, .55), ("Anchor nail 4×40", 16, .03), ("Blocking 45×{}, its share".format(c.jh), 1, 2.5))
    return k.say("Two ties at opposite corners of the crossing, four 4×40 anchor nails in each end.", "Solid blocking between joists over every beam and at 2.4 m spacing: without it the joists can roll over.")


def joist_nails(j, c):
    k = j.fork(rows=("Joist crushing",), words=[("blocking and angles hold", "blocking and nails hold")])
    for sg in (1, -1):
        for y in (-26, 10):
            a = (sg * c.jb / 2, sg * y, 45)
            k.put("nail", a, (a[0] - sg * 50, a[1], 45 - 86.6), 3.4)
    v, p, m = fx.smooth_nail(52, 100, 3.4)
    k.row("Sliding from wind, 4 nails 3.4×100, " + m, "EC5 8.2.2", c.h1, 4 * v, c.h1 / (4 * v))
    T = c.h1 * c.jh / c.jb / math.cos(math.radians(30))
    k.row("Rolling over, two smooth nails pulled", "EC5 8.3.2", T, 2 * p, T / (2 * p))
    k.must("Nail in the beam", "EC5 8.3.1.2, 8d", 48, 27.2).must("Between nails", "EC5 table 8.2, 0.7 × 5d", 16, 11.9)
    k.need(.06, ("Nail 3.4×100", 4, .015), ("Blocking 45×{}, its share".format(c.jh), 1, 2.5))
    return k.say("Two skew nails from each side, set apart so that they do not meet.", "Smooth nails give way slowly under a lasting pull (EC5 8.3.2), so the blocking has to stop the rolling.")


def joist_ledger(j, c):
    k = j.fork(rows=())
    z1 = c.bh - c.jh
    for sg in (1, -1):
        y = lambda a, b: sorted((sg * (c.bw / 2 + a), sg * (c.bw / 2 + b)))
        k.box("Ledger strip 45×70 C24", "wood", -380, y(0, 45)[0], z1 - 70, 380, y(0, 45)[1], z1)
        for x, dz in ((-60, -45), (0, -25), (60, -45)):
            x += 14 * sg
            k.put("screw", (x, sg * (c.bw / 2 + 46), z1 + dz), (x, sg * (c.bw / 2 - 74 if c.bw >= 85 else c.bw / 2 - c.bw + 10), z1 + dz), 6)
        for q, z in ((1, z1 + 60), (-1, z1 + c.jh - 50)):
            k.put("screw", (q * c.jb / 2, sg * (c.bw / 2 + 53), z + 6 * sg), (q * (c.jb / 2 - 45), sg * (c.bw / 2 - 46), z + 6 * sg), 5)
    pen = min(74, c.bw - 10)
    v, _ = fx.wood_screw(45, 45 + pen, kmod=.8, rho2=385)
    R1 = c.R / 2
    k.row("Ledger, 3 screws 6×{:.0f} for each joist".format(45 + pen), "EC5 8.2.2, 8.7", R1, 3 * v, R1 / (3 * v))
    T, p = R1 * 22 / 45, 3 * fx.design(fx.screw_pull(6, pen * .8, 385) / 1000, .8)
    k.row("Ledger twisting off the beam, screws pulled", "EC5 8.7.2", T, p, T / p)
    sg_, lim = R1 * 1e3 / (c.jb * (42 + 30)), 1.5 * 2.5 * .8 / 1.3
    k.row("Joist crushing on the strip", "EC5 6.1.5", sg_, lim, sg_ / lim, "N/mm²")
    n = fx.wood_screw(55, 108, 5, 3.2)[0] * .707 + fx.design(fx.screw_pull(5, 45, 385, 45) / 1000) * .707
    k.row("Joist pulled out by wind, 2 skew screws 5×110", "EC5 8.7.3", c.h1, 2 * n, c.h1 / (2 * n))
    k.must("Screw to strip edge", "EC5 table 8.2, 4d", 25, 24).must("Beam below the strip", "to protect its lower edge", z1 - 70, 2)
    k.need(.15, ("Strip 45×70 C24, m", .6, .045 * .07 * 385), ("Screw 6×120", 3, .16), ("Screw 5×110", 2, .11))
    return k.say("Screw the strip to the beam first: its top is the joist depth below the top of the beam.", "Two skew screws hold every joist end.", "Cut joists 3 to 5 mm short and set them 5 mm proud of the glulam: sawn wood shrinks more.")


def joist_cleats(j, c):
    k = j.fork(rows=("Nail to beam edge",))
    z1, h = c.bh - c.jh, min(c.jh - 40, 180)
    n = min(6, int((h - 30) // 28) + 1)
    for sg in (1, -1):
        y0 = sg * c.bw / 2
        f = lambda a, b: sorted((y0 + sg * a, y0 + sg * b))
        for q in (1, -1):
            x = lambda a, b: sorted((q * (c.jb / 2 + a), q * (c.jb / 2 + b)))
            k.box("Upright angle 60×60×2.5", "steel", x(0, 2.5)[0], f(0, 63)[0], z1 + 20, x(0, 2.5)[1], f(0, 63)[1], z1 + 20 + h)
            k.box("Upright angle 60×60×2.5", "steel", x(0, 60)[0], f(0, 2.5)[0], z1 + 20, x(0, 60)[1], f(0, 2.5)[1], z1 + 20 + h)
            for i in range(n):
                z = z1 + 35 + i * (h - 30) / (n - 1)
                k.put("nail", (q * (c.jb / 2 + (28 if i % 2 else 44)), y0 + sg * 3.5, z), (q * (c.jb / 2 + (28 if i % 2 else 44)), y0 - sg * 37, z), 4)
                k.put("nail", (q * (c.jb / 2 + 3.5), y0 + sg * (45 if (i + (q > 0)) % 2 else 54), z + 6 * q), (q * (c.jb / 2 - 37), y0 + sg * (45 if (i + (q > 0)) % 2 else 54), z + 6 * q), 4)
    v, _ = fx.angle_nail(kmod=.8)
    V, e, step = c.R / 4, 50, (h - 30) / (n - 1)
    zz = sum((i * step - (h - 30) / 2) ** 2 for i in range(n))
    F = math.hypot(V / n, V * e * (h - 30) / 2 / zz)
    k.row("Hardest nail in the joist, with twisting", "EC5 8.2.3", F, v, F / v)
    k.row("Nails in the beam, {} in each angle".format(n), "EC5 8.2.3", V, n * v, V / (n * v))
    s_ = V * 1e3 / (2.5 * (h - n * 4.5)) / (FY / math.sqrt(3))
    k.row("Angle steel at the holes", "EC3 6.2.6", s_, 1, s_, "")
    he = z1 + 20 + h - 15
    spl = 14 * c.bw * math.sqrt(he / max(.05, 1 - min(.95, he / c.bh))) / 1000 * .8 / 1.25
    k.row("Angles pulling the beam apart below the top nail", "EC5 8.1.4", c.R / 2, spl, c.R / 2 / spl)
    p = 2 * n * fx.angle_nail()[1]
    k.row("Joist pulled out by wind, nails pulled from the beam", "EC5 8.3.2", c.h1, p, c.h1 / p).must("Nail to joist end", "EC5 table 8.2, 10d", 42, 40)
    k.need(.24, ("Upright angle 60×60×{:.0f}×2.5".format(h), 2, 1.15), ("Anchor nail 4×40", 4 * n, .03))
    return k.say("Hold the joist with a clamp, nail one angle, then the other.", "{} nails 4×40 in every leg.".format(n), "Good for a joist that is added later.")


# ---- outside wall to floor
def wall_nails(j, c):
    k = j.fork(rows=("Plate crushed",), words=[("screws hold", "nails hold")])
    v, p, m = fx.ring_nail(45, 150, 5, t_gap=22, bored=True)
    step = next((q for q in (600, 400, 300, 200, 150) if c.res * q / 1000 <= v and uplift(j, c, q) <= p), 100)
    for x in range(-400, 401, max(100, step)):
        if abs(abs(x) - 300) > 30:
            k.put("nail", (x, 22, 68), (x, 22, -82), 5)
    k.row("Each 5×150 ring nail, " + m, "EC5 8.2.2", c.res * step / 1000, v, c.res * step / 1000 / v)
    lift = uplift(j, c, step)
    if lift:
        k.row("Uplift at a board edge, each nail pulled", "EC5 8.3.2", lift, p, lift / p)
    k.must("Nail in the rim joist", "EC5 8.3.2, 8d", 83, 40).must("Nail to plate edge", "EC5 table 8.2, 3d in drilled holes", 22, 15)
    k.need(.035 * 1000 / step, ("Ring nail 5×150", 1000 / step, .11))
    return k.say("Drill 4 mm through plate and board, then 5×150 ring nails every {} mm into the rim joist.".format(step), "Tape the vapour barrier to the floor board before the wall lining goes on.")


def uplift(j, c, step):
    """The usual way already worked out the pull of one of its own screws; scaled to this spacing."""
    r = next((r for r in j.d["rows"] if r[0].startswith("Uplift at a board edge")), None)
    return float(r[2].split()[0]) * step / c.step if r else 0


def wall_plates(j, c):
    k = j.fork(rows=("Plate crushed",), words=[("screws hold", "plates hold")])
    v, p = fx.angle_nail(ts=1.5)
    cap = 3 * v
    need = lambda q: c.v * q / 1000 / cap + c.w * q / 1000 / (3 * p)
    step = next((q for q in (1200, 900, 600, 400, 300) if need(q) <= 1 and uplift(j, c, q) <= cap), 200)
    for x in (-150, 150) if step <= 300 else (0,) if step >= 600 else (-200, 200):
        k.box("Perforated plate 100×200×1.5", "steel", x - 50, -1.5, -132, x + 50, 0, 68)
        for dx in (-32, 0, 32):
            k.put("nail", (x + dx, -2.5, 45), (x + dx, 38, 45), 4)
            k.put("nail", (x + dx, -2.5, -45 - (28 if dx == 0 else 0)), (x + dx, 38, -45 - (28 if dx == 0 else 0)), 4)
    u = c.v * step / 1000
    k.row("Along the wall, 3 nails 4×40 in each wood", "EC5 8.2.3", u, cap, u / cap)
    q = c.w * step / 1000
    k.row("Wall sucked outwards, 3 nails pulled", "EC5 8.3.2", q, 3 * p, q / (3 * p)).row("Both together", "EC5 8.27", need(step), 1, need(step), "")
    lift = uplift(j, c, step)
    if lift:
        k.row("Uplift at a board edge, 3 nails", "EC5 8.2.3", lift, cap, lift / cap)
    k.must("Nail to plate edge", "EC5 table 8.2, 5d", 22, 20)
    k.need(.08 * 1000 / step, ("Perforated plate 100×200×1.5", 1000 / step, .85), ("Anchor nail 4×40", 6000 / step, .03), ("Nail 3.1×90 while raising", 2, .013))
    return k.say("A plate on the outside every {} mm, over bottom plate, floor board and rim joist, before the facade insulation.".format(step), "Three 4×40 nails in the bottom plate and three in the rim joist.", "Nail the bottom plate to the floor board with a few 3.1×90 so that it stays in place while you work.")


def slab_fix(d, hole, length, cap_c, name, price, hours, steps, text):
    def make(j, c):
        k = j.fork(rows=("Plate crushed",), words=[("screws hold", "anchors hold")])
        ef = 1.1 * 7.5 if d == 10 else 12
        v = min(cap_c, fx.design(fx.steel_wood(3, 45, fx.bearing(350, ef, True) / (1 if d == 10 else 1.53), fx.yielding(ef, 800 if d == 10 else 500), ef)[0]))
        step = next((q for q in steps if c.res * q / 1000 <= v), steps[-1])
        for x in (-150, 150):
            k.put("bolt", (x, c.D / 2, 57), (x, c.D / 2, 57 - length), d)
        k.row("Each {}, sideways".format(name), "EC5 8.2.3, EN 1992-4", c.res * step / 1000, v, c.res * step / 1000 / v)
        k.must("Depth in the concrete", "typical approval", length - 57, hole).must("To the slab edge", "typical approval", c.D / 2 + 60, 60 if d == 10 else 45)
        k.need(hours * 1000 / step, (name[0].upper() + name[1:] + ", washer 50×50", 1000 / step, price), ("Damp-proof strip, m", 1, .4))
        return k.say(*[t.format(step) for t in text])
    return make


# ---- stud to plate
def stud_small(j, c):
    from .joints import angle
    k = j.fork(rows=("Plate crushed", "Nail in the wood", "Between nails"))
    y, U, pull = c.D / 2, c.U, c.pull
    for sg, dz in ((1, 0), (-1, 8)):
        angle(k, sg * 22.5, y - 27, y + 27, 45, 70, 2, None, sg, [(y - 15, 25 + dz), (y + 15, 25 + dz), (y, 50 + dz)], [(y - 15, 35), (y + 15, 35), (y, 58)], name="Angle 70×70×55×2")
    ap, nx = fx.angle_nail(ts=2.0)[0], c.nx
    k.row("2 × 3 nails 4×40 against suction", "EC5 8.2.3", pull, 6 * ap, pull / (6 * ap))
    arm, tip, mp = 35, 30, 55 * 4 / 4 * 250
    pry = max(0, U / 2 * 1e3 * arm - mp) / tip / 1e3
    k.row("Uplift, 2 × 3 nails into the stud", "EC5 8.2.3", U, 6 * ap, U / (6 * ap)).row("Uplift, 2 × 3 nails pulled from the plate, with prying", "EC5 8.3.2", U + 2 * pry, 6 * nx, (U + 2 * pry) / (6 * nx))
    fo = 2 * 2 * mp / arm / 1e3
    k.row("Angle legs bending open under uplift", "EC3 6.2.5", U, fo, U / fo)
    b = math.hypot(pull, U) / (6 * ap)
    k.row("Uplift and suction together", "EC5 8.2.3", b, 1, b, "")
    k.need(.1, ("Angle 70×70×55×2", 2, .42), ("Anchor nail 4×40", 12, .03))
    return k.say("Two light angles at each stud end, one on each side, three 4×40 anchor nails in each leg.")


def skew4(k, c, ys, z=95):
    """Four 5x100 screws, two from each side, 30 degrees from the stud. Returns shear and pull of one."""
    for sg, yy in ((1, ys[:2]), (-1, ys[2:])):
        for y in yy:
            k.put("screw", (sg * 22.5, c.D / 2 + y, z), (sg * (22.5 - 50), c.D / 2 + y, z - 86.6), 5)
    return fx.wood_screw(58, 100, 5, 3.2)[0], fx.design(fx.screw_pull(5, 37, 350, 60) / 1000)


def stud_screws(j, c):
    k = j.fork(rows=("Plate crushed",), words=[("nails hold", "screws hold")])
    v, a = skew4(k, c, (-40, 14, -14, 40))
    al = c.U / 4 / math.cos(math.radians(30))
    k.row("4 screws 5×100 against suction", "EC5 8.2.2, 8.7", c.pull, 4 * v, c.pull / (4 * v))
    k.row("Uplift, each screw pulled from the plate", "EC5 8.7.2", al, a, al / a)
    b = math.hypot(al / a, c.pull / (4 * v))
    k.row("Uplift and suction together", "EC5 8.28", b, 1, b, "")
    k.must("Screw in the plate", "EC5 8.7.2, 6d", 42, 30).must("Between screws", "EC5 table 8.2, 5d", 26, 25).must("Screw and stud grain, degrees", "EC5 8.7.2", 30, 30, "°")
    k.need(.05, ("Screw 5×100", 4, .1))
    return k.say("Two skew screws from each side, 50 mm above the plate, 30° from the stud. A drilled block of wood gives the angle.", "Screws from both sides hold the stud square, like angles on both sides.", "Screws straight up through the plate into the end grain of the stud do not count (EC5 8.7.2).")


def stud_wrap(j, c):
    k = j.fork(rows=("Plate crushed",), words=[("nails hold", "strap holds")])
    for y0, y1 in ((-1.5, 0), (c.D, c.D + 1.5)):
        k.box("Strap 40×1.5, up both faces of the stud", "steel", -20, y0, -1.5, 20, y1, 235)
        s = 1 if y0 < 0 else -1
        for i in range(4):
            k.put("nail", (0, y0 - 1 if s > 0 else y1 + 1, 112 + 32 * i), (0, y0 + 38.5 if s > 0 else y1 - 38.5, 112 + 32 * i), 4)
    k.box("Strap 40×1.5, under the plate", "steel", -20, 0, -1.5, 20, c.D, 0)
    v = fx.angle_nail(ts=1.5)[0]
    k.row("Uplift, 8 nails 4×40 in the stud", "EC5 8.2.3", c.U, 8 * v, c.U / (8 * v))
    net = 2 * .9 * (40 - 4.5) * 1.5 * 330 / GM2 / 1000
    k.row("Uplift, strap steel at the holes", "EC3 6.2.3", c.U, net, c.U / net)
    lim = 1.25 * 2.5 * .9 / 1.3
    cr = c.U * 1e3 / (40 * (c.D - 30))
    k.row("Uplift, strap pressing into the plate", "EC5 6.1.5", cr, lim, cr / lim, "N/mm²")
    for sg in (1, -1):
        k.put("screw", (sg * 22.5, c.D / 2 + 22 * sg, 95), (sg * (22.5 - 50), c.D / 2 + 22 * sg, 8.4), 5)
    q = fx.wood_screw(58, 100, 5, 3.2)[0]
    k.row("2 skew screws 5×100 against suction", "EC5 8.2.2, 8.7", c.pull, 2 * q, c.pull / (2 * q))
    k.must("Nail to stud edge", "EC5 table 8.2, 5d", 22.5, 20).must("Nail to stud end", "EC5 table 8.2, 15d", 67, 60)
    k.need(.1, ("Strap 40×1.5, m", (c.D + 470) / 1000, 1.3), ("Anchor nail 4×40", 8, .03), ("Screw 5×100", 2, .1))
    return k.say("Lay the strap under the bottom plate, or over the top plate, before the wall frame is raised.", "Bend it up both faces of the stud and nail with four 4×40 on each face.", "Two skew screws stop the stud from sliding when wind sucks.")


# ---- lintel
def lintel_angles(j, c):
    from .joints import angle
    k = j.fork(rows=("Lintel crushing", "Short studs"), fix=lambda f: f["d"] == 3.1, words=[("angle holds", "upper angle holds"), ("plate holds", "lower angle holds")])
    y = c.ya
    angle(k, 0, y - 27, y + 27, c.lh, 70, 2, None, 1, [(y - 15, 35), (y + 15, 35), (y, 58)], [(y - 15, 35), (y + 15, 35), (y, 58)], name="Angle 70×70×55×2 on top of the lintel")
    angle_down(k, 45 * c.n, y - 27, y + 27, 0, 70, 2, [(y - 15, 35), (y + 15, 35), (y, 58)], [(y - 15, 35), (y + 15, 35), (y, 58)], name="Angle 70×70×55×2 below the lintel")
    for a in k.d["acts"]:
        if a["text"] == "lower angle holds":
            a["at"] = [round(45 * c.n + 40), round(y), -30]
    k.row("6 nails 4×40 against suction", "EC5 8.2.3", c.Fw, 6 * c.ap, c.Fw / (6 * c.ap))
    q = c.Uw / 2
    k.row("Uplift on both angles, nails pulled out, with prying", "EC5 8.3.2", q * 2, 6 * c.nx, q * 2 / (6 * c.nx))
    b = 3 * fx.smooth_nail(45, 80, 3.1)[0]
    k.row("Uplift, short stud held by 3 nails 3.1×80", "EC5 8.2.2", q / 2, b, q / 2 / b)
    k.must("Nail to lintel edge", "EC5 table 8.2, 5d", min(y - 15, c.lb - y - 15), 12)
    k.need(.16, ("Angle 70×70×55×2", 2, .6), ("Anchor nail 4×40", 12, .03), ("Nail 3.1×80", 3 * c.n, .012))
    return k.say("{} short stud{} under each end, nailed to the full stud with 3.1×80 every 300 mm.".format(c.n, "s" if c.n > 1 else ""), "One angle on top and one below, both near the middle of the lintel, three 4×40 nails in each leg.", "Leave 5 mm more room above the window frame for the lower angle.")


def lintel_screws(j, c):
    k = j.fork(rows=("Lintel crushing", "Short studs"), fix=lambda f: f["d"] == 3.1, words=[("plate holds", "outer screws hold"), ("angle holds", "inner screws hold")])
    t = min(1, .55 * c.lb / 45)
    L = 120 / math.hypot(1, t)
    for sg, y0, zs in ((1, 0, (-34, 14)), (-1, c.lb, (-14, 34))):
        for dz in zs:
            k.put("screw", (45, y0, c.zc + dz), (45 - L, y0 + sg * t * L, c.zc + dz), 6)
    ang = math.degrees(math.atan(t))
    v = fx.wood_screw(45 * math.hypot(1, t), 120)[0]
    k.row("4 skew screws 6×120 against suction", "EC5 8.2.2, 8.7", c.Fw, 4 * v, c.Fw / (4 * v)).row("Uplift, 4 screws", "EC5 8.2.2, 8.7", c.Uw / 2, 4 * v, c.Uw / 2 / (4 * v))
    b = math.hypot(c.Fw, c.Uw / 2) / (4 * v)
    k.row("Uplift and suction together", "EC5 8.28", b, 1, b, "")
    k.must("Screw and lintel grain, degrees", "EC5 8.7.2", ang, 28, "°").must("Between screws", "EC5 table 8.2, 5d", 48, 30).must("Screw in the full stud", "EC5 8.7.2, 6d", 120 - 45 * math.hypot(1, t), 36)
    k.need(.08, ("Screw 6×120", 4, .16), ("Nail 3.1×80", 3 * c.n, .012))
    return k.say("{} short stud{} under each end, nailed to the full stud with 3.1×80 every 300 mm.".format(c.n, "s" if c.n > 1 else ""), "Two skew screws from the outside and two from the inside, 45 mm from the end of the lintel, into the full stud.")


# ---- truss or rafter to wall
def truss_ties(j, c):
    k = j.fork(keep=("Pressed nail plate",), rows=("Crushing on",), words=[("angles pull down", "ties pull down")])
    x0 = c.bc / 2
    for sg, y, d in ((1, 0, 1), (-1, c.D if not c.s["mono"] else c.D, -1)):
        lift = max(0, (y - 60) * c.tn) if c.s["mono"] else 0
        xs, ys = lambda a, b: sorted((sg * (x0 + a), sg * (x0 + b))), lambda a, b: sorted((y + d * a, y + d * b))
        k.box("Twisted tie 40×1.5", "steel", xs(1.3, 2.8)[0], ys(-1.5, 40)[0], 0, xs(1.3, 2.8)[1], ys(-1.5, 40)[1], 95 + lift)
        k.box("Twisted tie 40×1.5", "steel", xs(1.3, 60)[0], ys(-1.5, 0)[0], -90, xs(1.3, 60)[1], ys(-1.5, 0)[1], 0)
        for i, (a, z) in enumerate(((10, 26), (30, 40), (10, 56), (30, 72))):
            k.put("nail", (sg * (x0 + 3.8), y + d * a, z + lift), (sg * (x0 - 36.7), y + d * a, z + lift), 4)
        for a, z in ((16, -32), (46, -32), (16, -68), (46, -68)):
            k.put("nail", (sg * (x0 + a), y - d * 2.5, z), (sg * (x0 + a), y + d * 38, z), 4)
    v, p = fx.angle_nail(ts=1.5)
    k.row("Uplift, 8 nails 4×40, pushed sideways", "EC5 8.2.3", c.up, 8 * v, c.up / (8 * v))
    net = 2 * .9 * (40 - 4.5) * 1.5 * 330 / GM2 / 1000
    k.row("Uplift, tie steel at the holes", "EC3 6.2.3", c.up, net, c.up / net)
    k.row("Wall top sucked outwards, 4 nails pulled", "EC5 8.3.2", c.ws, 4 * p, c.ws / (4 * p))
    b = c.up / (8 * v) + c.ws / (4 * p)
    k.row("Uplift and suction together", "EC5 8.27", b, 1, b, "")
    k.must("Nail to the upper edge of the plates", "EC5 table 8.2, 7d", 32, 28)
    k.need(.14, ("Twisted tie 40×1.5×170", 2, .55), ("Anchor nail 4×40", 16, .03))
    return k.say("One tie on the outside face and one on the inside face, at opposite sides of the {}.".format("rafter" if c.s["mono"] else "truss"), "Four 4×40 nails in each end. The lower four go into both top plates.")


def truss_screws(j, c):
    k = j.fork(keep=("Pressed nail plate",), rows=("Crushing on",), words=[("angles pull down", "screws pull down")])
    x0, sl = c.bc / 2 + 17, .3
    f = math.hypot(1, sl)
    zt, y1, y2 = -90 + 160 / f, 24 if c.s["mono"] else 40, 50 if c.s["mono"] else 76
    for sg, y in ((1, y1), (-1, y2)):
        k.put("screw", (sg * x0, y, -90), (sg * (x0 - sl * (zt + 90)), y, zt), 8)
    ax = fx.design(fx.screw_pull(8, zt * f - 8, 350, 90) / 1000)
    n = c.up / 2 * f
    k.row("Uplift, each 8×160 screw pulled from the {}".format("rafter" if c.s["mono"] else "truss"), "EC5 8.7.2", n, ax, n / ax)
    h = fx.head_pull(20)
    k.row("Uplift, head pulled through the plate", "EC5 8.40", n, h, n / h)
    v = fx.wood_screw(90 * f, 160, 8, 5.4)[0]
    k.row("Wall top sucked outwards, 2 screws", "EC5 8.2.2, 8.7", c.ws, 2 * v, c.ws / (2 * v))
    b = math.hypot(n / min(ax, h), c.ws / (2 * v))
    k.row("Uplift and suction together", "EC5 8.28", b, 1, b, "")
    k.must("Screw in the wood above", "EC5 8.7.2, 6d", zt, 48).must("Between screws", "EC5 table 8.6, 3d", y2 - y1, 24)
    k.need(.07, ("Screw 8×160 with washer head", 2, .42))
    return k.say("From inside, one screw on each side of the stud, straight up through both top plates and leaning 17° towards the {}.".format("rafter" if c.s["mono"] else "truss"), "Mark the screws before the ceiling hides them: they must be in before the crane lets go of the next truss." if not c.s["mono"] else "Hold the rafter down with a clamp while you drive them.")


# ---- outside corner
def corner_nails(j, c):
    k = j.fork(words=[("screws and floor hold", "nails and floor hold")])
    v, p, m = fx.smooth_nail(45, 90, 3.1)
    for i, z in enumerate((75, 225, 375, 525)):
        for x in (18, 27) if i % 2 else (22,):
            pass
        for x in (22, c.D - 22):
            k.put("nail", (x + (5 if i % 2 else -5), c.D + 46, z), (x + (5 if i % 2 else -5), c.D - 44, z), 3.1)
    f = math.hypot(c.vert, c.out_) * .15 / 2
    k.row("Each nail 3.1×90, " + m, "EC5 8.2.2", f, v, f / v)
    q = c.out_ * .15 / 2
    k.row("Wall B sucked off wall A, smooth nails pulled", "EC5 8.3.2", q, p, q / p)
    k.must("Nail in the second stud", "EC5 8.3.1.2, 8d", 45, 24.8).must("Nail to stud edge", "EC5 table 8.2, 5d", 17, 15.5)
    n = math.ceil(c.H / .15) * 2
    k.need(.004 * n + .06, ("Nail 3.1×90", n + 6, .013))
    return k.say("3.1×90 nails every 150 mm in two rows, in a zigzag.", "Clamp the studs together first: nails do not pull a gap closed.", "The upper top plate of one wall runs over the lower plate of the other and is nailed with six 3.1×90.")


def corner_bolts(j, c):
    k = j.fork(words=[("screws and floor hold", "bolts and floor hold")])
    for z, x in ((300, c.D - 22), (150, 22), (450, 22)):
        k.put("bolt", (x, c.D + 45 + 14, z), (x, -14, z), 10)
    f0 = fx.bearing(350, 10, True)
    v = fx.design(fx.wood_wood(45, c.D, f0, f0, fx.yielding(10, 400), 10, 3000, .25)[0])
    f = math.hypot(c.vert, c.out_) * .3
    k.row("Each bolt M10, 4.6", "EC5 8.2.2, 8.5", f, v, f / v)
    q, w = c.out_ * .3, 3 * 2.5 * .9 / 1.3 * (math.pi / 4 * (34 ** 2 - 11 ** 2)) / 1000
    k.row("Wall B sucked off wall A, washer pressing into the wood", "EC5 8.5.2", q, w, q / w)
    k.must("Bolt to stud edge", "EC5 table 8.4, 3d is 30 mm: use a second stud where walls carry more", 22, 22)
    k.d["rows"][-1][3], k.d["rows"][-1][4] = "at least 22 mm, unloaded edge", 1.0
    n = math.ceil(c.H / .6) * 2
    k.need(.05 * n + .06, ("Bolt M10×{:.0f}, nut, 2 washers 34 mm".format(c.D + 70), n, 1.5), ("Nail 3.1×90 in the top plates", 6, .013))
    return k.say("M10 bolts every 600 mm in each of the two rows, with washers on both sides.", "Drill 11 mm holes while the walls are clamped together.", "Tighten again after the first winter, when the wood has dried.")


# ---- interior walls
def noggings(j, c):
    inner = getattr(c, "inner", False)
    k = j.fork(keep=("Tie plate",), rows=("Tie plate",), drop=("Backing stud", "Through wall, backing stud"), fix=lambda f: f["d"] == 4, words=[])
    y1 = c.D if not inner else c.c
    for z in (90, 420):
        k.box("Cross piece 45×95 between the studs", "wood", -278, y1 - 45, z, 278, y1, z + 95)
        for x in (-16, 16):
            k.put("screw", (x, c.yi + 46, z + (32 if x < 0 else 62)), (x, c.yi + 46 - c.ln, z + (32 if x < 0 else 62)), 6)
        for q in (-1, 1):
            k.put("screw", (q * 238, y1, z + 48), (q * (238 + 76), y1 - 40, z + 48), 5)
    cap = fx.wood_screw(45, c.ln, t_gap=c.osb)[0]
    f = max(.05, .25 if inner else c.share / 2 * .6 / c.s["wall_h"] * 2)
    k.row("Each 6×{} screw into a cross piece".format(c.ln), "EC5 8.2.2, 8.7", f / 2, cap, f / 2 / cap)
    e = fx.wood_screw(47, 86, 5, 3.2)[0]
    k.row("Cross piece held by 2 skew screws 5×90", "EC5 8.2.2, 8.7", f, 2 * e, f / (2 * e))
    M, W = f * .556 / 4, 95 * 45 ** 2 / 6
    k.row("Cross piece bending", "EC5 6.1.6", M, W * 24 * .9 / 1.3 / 1e6, M / (W * 24 * .9 / 1.3 / 1e6), "kNm")
    k.must("Screw in the cross piece", "EC5 8.7.2, 6d", c.ln - 45 - c.osb, 36)
    n = math.ceil(c.p["height"] / .6)
    k.need(.07 * n + .1, ("Cross piece 45×95, 0.56 m", n, .045 * .095 * .56 * 385), ("Screw 6×{}".format(c.ln), 2 * n, .12), ("Screw 5×90", 2 * n, .08), ("Tie plate", 1, 1.1), ("Anchor nail 4×40", 12 if not inner else 8, .03))
    return k.say("A flat cross piece every 600 mm, flush with the room side of the studs, two skew screws at each end.", "Two 6×{} screws through the end stud into each.".format(c.ln), "Drawn closer together than real, to show two of them.", *(["Fill the wool behind the cross pieces before they go in."] if not inner else []), *c.note)


def wall_bolts(j, c):
    inner = getattr(c, "inner", False)
    k = j.fork(keep=("Tie plate",), rows=("Tie plate",), fix=lambda f: f["d"] == 4)
    y0 = (c.D if not inner else c.c) - 45
    for z in (120, 420):
        k.put("bolt", (0, c.yi + 45 + 9, z), (0, y0 + 1, z), 8)
    f0 = fx.bearing(350, 8, True)
    v = fx.design(fx.wood_wood(45, 44, f0, f0, fx.yielding(8, 400), 8, 2000, .25)[0])
    f = max(.05, .25 if inner else c.share / 2 * .6 / c.s["wall_h"] * 2)
    k.row("Each bolt M8 every 600 mm", "EC5 8.2.2, 8.5", f, v, f / v)
    w = 3 * 2.5 * .9 / 1.3 * (math.pi / 4 * (30 ** 2 - 9 ** 2)) / 1000
    k.row("Washer pressing into the end stud", "EC5 8.5.2", f, w, f / w)
    k.must("Thread in the drive-in nut", "maker's data", 20, 12).must("Bolt to stud edge", "EC5 table 8.4, 3d", 35, 24)
    n = math.ceil(c.p["height"] / .6)
    k.need(.04 * n + .12, ("Backing stud 45×{}, its cost".format(145 if not inner else 95), 1, .045 * (.145 if not inner else .095) * c.p["height"] * 385), ("Bolt M8×100 with washer and drive-in nut", n, .75), ("Tie plate", 1, 1.1), ("Anchor nail 4×40", 12 if not inner else 8, .03))
    return k.say("Hammer drive-in nuts M8 into the back of the backing stud before it is set.", "Bolt the end stud every 600 mm. The heads sit below the wall board, behind a small cover.", "To move the wall: take off the board strip, undo the bolts and the tie plate.", *c.note)


def floor_nails(j, c):
    k = j.fork(rows=("Double joist",), words=[("floor holds", "nails hold")])
    v, p, m = fx.ring_nail(45, 100, 4, t_gap=22)
    for i, y in enumerate(range(-380, 381, 190)):
        k.put("nail", (18 if i % 2 else -18, y, 68), (18 if i % 2 else -18, y, -32), 4)
    k.row("Each 4×100 ring nail, " + m, "EC5 8.2.2", c.each * .3, v, c.each * .3 / v)
    k.must("Nail in the joist", "EC5 8.3.1.2, 6d", 33, 24).must("Nail to plate edge", "EC5 table 8.2, 5d is 20 mm for loads across", c.c / 2 - 18, 14)
    k.need(.02, ("Ring nail 4×100", 3.4, .04), ("Second joist below the wall, m", 1, c.s["joist"][0] * c.s["joist"][1] / 1e6 * 385 * .5))
    return k.say("4×100 ring nails every 300 mm, alternating left and right.", "Across the joists: two nails into every joist, and blocking where the wall ends between two.", *c.note)


def floor_pins(j, c):
    k = j.fork(words=[("floor holds", "pins hold")])
    for y in (-300, 0, 300):
        k.put("bolt", (0, y, 70), (0, y, 2), 4)
    k.row("Each shot pin 3.7×62, typical value", "maker's data", c.each * .3, .35, c.each * .3 / .35)
    k.must("Pin in the concrete", "maker's data", 20, 18)
    k.need(.03, ("Shot pin 3.7×62 and cartridge", 3.4, .3), ("Damp-proof strip, m", 1, .3))
    return k.say("A pin every 300 mm over a damp-proof strip. Not closer than 60 mm to the edge of the concrete.", "Try one first: in hard gravel concrete some pins bend.", *c.note)


# ---- hold-down
def hold_rod(j, c):
    k = j.fork(keep=("Washer",), drop=("Hold-down", "Base"), rows=("M16 rod", "Washer pressing"), words=[("rod holds", "rod holds"), ("plate screws hold", "plate screws hold")])
    k.box("Double top plate 2×45×{}".format(c.D), "wood", -90, 0, c.tall, c.far + 90, c.D, c.tall + 90)
    low = min(q["box"][2] for q in k.d["parts"] if q["name"].startswith("Washer"))
    for x0, sg in ((0, 1), (c.far, -1)):
        x = x0 + sg * 40
        k.box("Upper washer 70×70×8", "steel", x - 35, c.ym - 35, c.tall + 90, x + 35, c.ym + 35, c.tall + 98)
        k.put("bolt", (x, c.ym, c.tall + 122), (x, c.ym, low - 16), 16)
    up, lim = c.T * 1e3 / 4900, 3 * 2.5 * .9 / 1.3
    k.row("Upper washer pressing into the top plate", "EC5 10.4.3", up, lim, up / lim, "N/mm²")
    m, mr = c.T * .04, 2 * c.D * 45 ** 2 / 6 * 24 * .9 / 1.3 / 1e6
    k.row("Top plates bending between rod and end studs", "EC5 6.1.6", m, mr, m / mr, "kNm")
    L = c.H * 1000 + 700
    k.row("Rod gets longer when it pulls, over {:.1f} m".format(L / 1000), "keeps the wall top within 6 mm", c.T * 1e3 * L / (157 * 210000), 6, c.T * 1e3 * L / (157 * 210000) / 6, "mm")
    k.need(.32, ("Threaded rod M16, m", L / 1000, 2.6), ("Nut M16 and washer 70×70×8", 2, 1.6), ("Coupling nut M16", 1, 1.5))
    return k.say("One rod M16 beside the end studs, from above the top plates to below the ground beam, at each end of every braced piece.", "Drill 18 mm holes on one line before the wall is raised. Drop the rod in from above.", "Tighten again after the first winter: the plates shrink about 3 mm.", "Drawn shorter than real: the braced piece is 1.2 m long and full height.")


def hold_cast(j, c):
    k = j.fork(fix=lambda f: f["d"] == 4, words=[("the rod holds", "the strap holds")])
    top = 67 + 80 + 20 * c.n
    for x0, sg in ((0, 1), (c.far, -1)):
        x = sorted((x0, x0 + sg * 3))
        k.box("Strap 60×3, cast into the slab", "steel", x[0], c.ym - 30, -170, x[1], c.ym + 30, top)
        h = sorted((x0, x0 + sg * 80))
        k.box("Hooked foot of the strap", "steel", h[0], c.ym - 30, -173, h[1], c.ym + 30, -170)
    v = fx.angle_nail(ts=3.0)[0]
    k.row("{} nails 4×40 in the stud".format(c.n), "EC5 8.2.3", c.T, c.n * v, c.T / (c.n * v))
    net = min(60 * 3 * 250 / 1000, .9 * (60 - 9) * 3 * 330 / GM2 / 1000)
    k.row("Strap steel at the nail holes", "EC3 6.2.3", c.T, net, c.T / net)
    cone = 7.2 * math.sqrt(20) * 170 ** 1.5 * .55 / 1.5 / 1000
    k.row("Hook pulled out of the concrete, near an edge", "EN 1992-4 7.2.1.4", c.T, cone, c.T / cone)
    es = c.T * 1e3 / (90 * c.D) / (14.5 * .9 / 1.3) + c.T * 1e3 * 45 / 2 / (2 * c.D * 45 ** 2 / 6) / (24 * .9 / 1.3)
    k.row("End studs pulled and bent, the strap lies on their face", "EC5 6.2.3", es, 1, es, "")
    k.need(.18, ("Strap 60×3 with hook, galvanised, {:.0f} mm".format(top + 253), 1, 4.6), ("Anchor nail 4×40", c.n, .03))
    return k.say("Wire the strap to the mesh before the concrete is poured. It must stand within 5 mm of the line of the end stud: make a wooden template.", "Bend it once only, and only if you must.", "Nail with {} anchor nails 4×40 when the wall stands.".format(c.n), "Drawn shorter than real: the braced piece is 1.2 m long and full height.")


MAKE = {
    "beam_pile": dict(flat=beam_flat, knife=beam_knife, adjust=beam_adjust),
    "joist_beam": dict(screws=joist_screws, ties=joist_ties, nails=joist_nails, ledger=joist_ledger, cleats=joist_cleats),
    "wall_floor": dict(nails=wall_nails, plates=wall_plates,
                       concrete=slab_fix(10, 55, 115, 8.0, "concrete screw 10×110", 1.3, .06, (1200, 900, 600, 400, 300), ("Concrete screws 10×110 with washers 50×50 every {} mm. Drill 10 mm, clean the hole, drive.", "Damp-proof strip below the plate.")),
                       resin=slab_fix(12, 80, 167, 11.0, "threaded rod M12×170 in resin", 2.6, .14, (1200, 900, 600, 400, 300), ("Rods M12 in resin every {} mm, 110 mm deep. Brush and blow the holes clean, or the resin does not hold.", "Wait until it has hardened: an hour at 20 °C, a day near freezing.", "Damp-proof strip below the plate."))),
    "stud_plate": dict(small=stud_small, screws=stud_screws, wrap=stud_wrap),
    "lintel_stud": dict(angles=lintel_angles, screws=lintel_screws),
    "truss_wall": dict(ties=truss_ties, screws=truss_screws),
    "corner": dict(nails=corner_nails, bolts=corner_bolts),
    "int_ext": dict(noggings=noggings, bolts=wall_bolts), "int_int": dict(noggings=noggings, bolts=wall_bolts),
    "int_floor": dict(nails=floor_nails, pins=floor_pins),
    "holddown": dict(rod=hold_rod, cast=hold_cast),
}
