"""Fire resistance by the reduced cross-section method, EN 1995-1-2. Fire inside the house, standard fire curve."""
import math
from .structure import CAT, kc

K0, KFI = 7.0, 1.25                     # zero-strength layer mm; mean strength factor for solid timber
PSI = dict(snow=0.2, floor=0.5)         # frequent share of the variable loads during a fire, EN 1990


def shield(layers):
    """Minutes until the timber behind the lining starts to char, 3.4.3. Later layers count half: they are already hot."""
    t, names, first = 0.0, [], True
    for l in layers:
        n, mm = l["name"], l["mm"]
        if mm < 5:
            continue
        if "ypsum" in n:
            v = 2.8 * (mm if mm < 20 else mm * .75) - 14
        elif "OSB" in n or "timber" in n.lower() or "panel" in n.lower() or "board" in n.lower():
            v = mm / ((0.65 if mm >= 20 else 0.9) * max(1, math.sqrt(20 / mm)))
        else:
            continue
        t += v if first else v / 2
        first = False
        names.append("{} {:g} mm".format(n.split(" 1")[0].split(" 2")[0], mm))
    return max(0, t), names


def lasts(use, tch, rate):
    """Follow the fire minute by minute: (time of collapse, curve of use, char depth curve)."""
    curve, end = [], None
    for t in range(0, 121, 1):
        d = max(0, t - tch) * rate
        u = use(d + (K0 if d > 0 else 0))
        curve.append((t, round(min(u, 3), 3), round(d, 1)))
        if u >= 1:
            end = t
            break
    return end if end is not None else 120, curve


def build(p, s, layers):
    raw, out, m = s["raw"], [], CAT["timber"]["C24"]
    k = KFI                                                             # kmod,fi = 1 and gamma M,fi = 1
    aim = p["fire"]
    wool = p["ins"] == "mineral"
    ks = 1.3                                                            # 45 mm timber with insulation on both sides, table C.1

    def add(id, name, faces, tch, names, rate, use, b, h, side, note):
        t, curve = lasts(use, tch, rate)
        at = max(0, (aim or 30) - tch) * rate
        out.append(dict(id=id, name=name, faces=faces, tch=round(tch), shield=names, rate=round(rate, 2), time=t, curve=curve, b=b, h=h, side=side, char=round(min(at, h if side != "inner" else b), 1), left=round(max(0, h - at - (K0 if at else 0))) if side != "inner" else h, note=note, ok=t >= aim))

    rate_ins = lambda tf: ks * 1.5 * 0.65 * (1 + 0.036 * tf)            # C.2.1 and C.2.2, after the lining has fallen
    inside = []
    for l in layers["wall"]:
        if l["key"] == "stud":
            break
        inside.append(l)
    tch, names = shield(inside)
    d = raw["stud"]
    N = (d["roof_g"] + PSI["snow"] * d["roof_q"]) * d["spacing"]

    def stud(c):
        h = d["h"] - c
        if h < 25:
            return 9
        return N * 1e3 / (45 * h) / (kc(h, d["length"]) * m["fc0"] * k) + N * 1e3 * c / 2 / (45 * h * h / 6) / (m["fm"] * k)
    add("stud", "Wall stud 45×{}".format(d["h"]), "One narrow face; the insulation covers the sides", tch, names, rate_ins(tch), stud, 45, d["h"], "bottom", "Roof load without wind. " + ("Stone wool stays in place and protects the sides. Glass wool melts and would not." if wool else "The insulation must stay in place: check the maker's fire test."))

    ceil = [l for l in layers["roof"] if l["kind"] == "board"] + ([dict(name="OSB", mm=12, kind="osb")] if p["ceil_sheet"] == "osb" else [])
    tch, names = shield(ceil)
    if "truss" in raw:
        t = raw["truss"]
        b, h = t["chord"]
        g, q = t["bottom"] / 1.35 + 0, t["top"]
        share = (s["roof_dead"] - s["ceiling_dead"] + PSI["snow"] * s["snow"]) / max(.01, 1.35 * (s["roof_dead"] - s["ceiling_dead"]) + 1.5 * s["snow"])

        def tie(c):
            x = h - c
            return 9 if x < 20 else t["fb"] * share * 1e3 / (b * x) / (14.5 * k) + (t["mb"] / 1.35 * 1e6 + t["fb"] * share * 1e3 * c / 2) / (b * x * x / 6) / (m["fm"] * k)
        add("tie", "Ceiling tie of the truss {}×{}".format(b, h), "Bottom edge; loose insulation lies around it", tch, names, rate_ins(tch), tie, b, h, "bottom", "The nail plates and the rest of the truss sit above the ceiling and its insulation. Once the tie burns through, the truss falls.")
    else:
        t = raw["rafter"]
        b, h = t["b"], t["h"]
        M = (t["g"] + PSI["snow"] * t["q"]) * t["span"] ** 2 / 8
        if t["light"]:
            use = lambda c: 9 if c >= 36 else M * 1e6 / (60 * (39 - c) * (h - 39) * 24 * k)
            note = "The thin bottom flange carries all the pull, so an I-beam fails soon after its cover falls. It needs a thicker ceiling than solid timber."
        else:
            use = lambda c: 9 if h - c < 40 else M * 1e6 / (b * (h - c) ** 2 / 6) / (m["fm"] * k)
            note = "Weight with a fifth of the snow."
        add("rafter", "Rafter {}×{}".format(b, h), "Bottom edge; insulation covers the sides", tch, names, rate_ins(tch) if b < 60 else rate_ins(tch) / 1.2, use, b, h, "bottom", note)
    t = raw["lintel"]
    M = (t["g"] + PSI["snow"] * t["q"]) * t["span"] ** 2 / 8
    tch, names = shield(inside)
    lin = lambda c: 9 if t["b"] - c < 15 else M * 1e6 / ((t["b"] - c) * (t["h"] - c * .5) ** 2 / 6) / (m["fm"] * k)
    add("lintel", "Lintel {}×{}".format(t["b"], t["h"]), "Inner face, and part of the bottom at the window", tch, names, 0.8 * 2, lin, t["b"], t["h"], "inner", "Charring runs at double speed after the lining falls, until a layer of char has built up.")
    if "joist" in raw:
        t = raw["joist"]
        M = (t["g"] + PSI["floor"] * t["q"]) * t["span"] ** 2 / 8
        tch, names = shield([l for l in layers["floor"] if l["key"] != "ins_floor" and l["kind"] in ("osb", "board", "clad")][:2])
        add("joist", "Floor joist {}×{}".format(t["b"], t["h"]), "Top edge, after the floor has burnt through", tch, names, 0.8 * 1.3, lambda c: 9 if t["h"] - c < 40 else M * 1e6 / (t["b"] * (t["h"] - c) ** 2 / 6) / (m["fm"] * k), t["b"], t["h"], "top", "Heat rises, so a floor burns slowly. This is on the safe side.")
    return dict(aim=aim, items=out, worst=min(x["time"] for x in out), warn=[x["name"] for x in out if not x["ok"]])
