"""Step-by-step checks. Each returns the numbers for a sketch, the working and the verdict."""
import math
from .structure import CAT, G, KDEF, KMOD, KWIND, Q, i_rafter, patterns, run_through, run_use

r1 = lambda v: "{:.1f}".format(v)
r2 = lambda v: "{:.2f}".format(v)


def beam(key, name, d, what):
    m = CAT["timber"][d["grade"]]
    b, h, L, g, q = d["b"], d["h"], d["span"], d["g"], d["q"]
    w, ws = G * g + Q * q, g + q
    M, V, Wy, I = w * L * L / 8, w * L / 2, b * h * h / 6, b * h ** 3 / 12
    sm, st = M * 1e6 / Wy, 1.5 * V * 1e3 / (0.67 * b * h)
    fm, fv = m["fm"] * KMOD / m["gM"], m["fv"] * KMOD / m["gM"]
    sag, lim = 5 * ws * (L * 1e3) ** 4 / (384 * m["E"] * I), L * 1e3 / 300
    psi = 0.0 if key in ("lintel", "rafter") else 0.3
    late = 5 * (g * (1 + KDEF) + q * (1 + psi * KDEF)) * (L * 1e3) ** 4 / (384 * m["E"] * I)
    sup = 45 if key == "lintel" else 76 if d.get("hung") else 90
    bear, fb = V * 1e3 / (b * (sup + 30)), 1.5 * 2.5 * KMOD / m["gM"]
    out = dict(id=key, name="{} {}×{} {}".format(name, b, h, d["grade"]), what=what, sketch=dict(type="beam", span=L, load=round(w, 2), g=round(g, 2), q=round(q, 2), M=round(M, 2), V=round(V, 2), sag=round(sag, 1), b=b, h=h),
               steps=[["Design load", "1.35 × {} + 1.5 × {}".format(r2(g), r2(q)), r2(w) + " kN/m"], ["Bending moment", "w × L² / 8 = {} × {}² / 8".format(r2(w), r2(L)), r2(M) + " kNm"], ["Shear and support force", "w × L / 2", r2(V) + " kN"],
                      ["Section modulus", "b × h² / 6", "{:.0f} cm³".format(Wy / 1e3)], ["Design bending strength", "{} × {} / {}".format(m["fm"], KMOD, m["gM"]), r1(fm) + " N/mm²"]],
               verdict=[["Bending, 6.1.6", r1(sm) + " N/mm²", r1(fm) + " N/mm²", sm / fm], ["Shear, 6.1.7 with kcr 0.67", r2(st) + " N/mm²", r2(fv) + " N/mm²", st / fv], ["Sag at once, 7.2", r1(sag) + " mm", r1(lim) + " mm", sag / lim], ["Sag after years of creep, 7.2", r1(late) + " mm", r1(L * 4) + " mm", late / (L * 4)], ["Bearing on {} mm support, plus 30 mm spread{}, 6.1.5".format(sup, ""), r2(bear) + " N/mm²", r2(fb) + " N/mm²", bear / fb]])
    if key == "joist":
        mass = g * 1000 / 9.81
        f1 = math.pi / 2 / L ** 2 * math.sqrt(m["E"] * 1e6 * I * 1e-12 / mass)
        out["verdict"].append(["Floor bounce, 7.3.3", r1(f1) + " Hz", "at least 8 Hz", 8 / f1])
    return out


def ground_beam(d, load):
    """One beam over several supports. People and snow stand on the worst mix of spans, EN 1990 6.4.3 and EN 1995-1-1."""
    m = CAT["timber"]["GL24h"]
    b, h, L, g, q, n = d["b"], d["h"], d["span"], d["g"], d["q"], min(6, d["n"] - 1)
    u, f = run_use(b, h, L, g, q, n)
    Wy, EI, fd = b * h * h / 6, m["E"] * b * h ** 3 / 12 / 1e9, KMOD / m["gM"]
    now, late = run_through(n, L, g, q)["bow"] / EI, run_through(n, L, g * (1 + KDEF), q * (1 + .2 * KDEF))["bow"] / EI
    w = G * g + Q * q
    simple = w * L * L / 8
    M = [x * L * L for x in ([0.0] + patterns(n)[0][1][1:-1] + [0.0])]
    M = [w * x for x in M]
    fb = 1.75 * 2.5 * fd
    sup = next((x for x in (150, 200, 250, 300) if load * 1e3 / (b * (x + 60)) <= fb), 350)
    sm, st, bear = max(f["hog"], f["sag"]) * 1e6 / Wy, 1.5 * f["V"] * 1e3 / (.67 * b * h), load * 1e3 / (b * (sup + 60))
    return dict(id="beam", name="Ground beam {}×{} GL24h".format(b, h), what="The ground beam collects floor and walls and hands them to the piles or pads. It runs through over {} supports, so it bends down in the spans and up over the supports.".format(d["n"]),
                sketch=dict(type="run", n=n, more=d["n"] - 1 > n, span=L, load=round(w, 2), M=[round(x, 2) for x in M], hog=round(f["hog"], 2), sag=round(f["sag"], 2), V=round(f["V"], 1), R=round(f["R"] or f["end"], 1), end=round(f["end"], 1), simple=round(simple, 2), sinks=round(now * 1000, 1)),
                steps=[["Design load", "1.35 × {} + 1.5 × {}".format(r2(g), r2(q)), r2(w) + " kN/m"], ["Bending up over a support", "Three-moment equation, load on the two spans beside it", r2(f["hog"]) + " kNm"], ["Bending down in a span", "Load on every second span", r2(f["sag"]) + " kNm"],
                       ["If each span were a separate beam", "w × L² / 8", r2(simple) + " kNm"], ["Largest shear", "Beside the second support", r1(f["V"]) + " kN"], ["Load on an inner support", "{} × w × L; separate beams would give 1.00".format(r2((f["R"] or 0) / w / L)), r1(f["R"]) + " kN"]],
                verdict=[["Bending, 6.1.6", r1(sm) + " N/mm²", r1(m["fm"] * fd) + " N/mm²", sm / (m["fm"] * fd)], ["Shear, 6.1.7 with kcr 0.67", r2(st) + " N/mm²", r2(m["fv"] * fd) + " N/mm²", st / (m["fv"] * fd)], ["Sag at once, 7.2", r1(now * 1e3) + " mm", r1(L * 1e3 / 300) + " mm", now * 300 / L], ["Sag after years of creep, 7.2", r1(late * 1e3) + " mm", r1(L * 4) + " mm", late * 250 / L],
                         ["Bearing on the {} mm head plate, 6.1.5".format(sup), r2(bear) + " N/mm²", r2(fb) + " N/mm²", bear / fb]])


def light_rafter(d):
    s = i_rafter(d["h"])
    g, q, L = d["g"], d["q"], d["span"]
    w, r = G * g + Q * q, KMOD / 1.3
    M, V, sag, late = w * L * L / 8, w * L / 2, 5 * (g + q) * L ** 4 / 384 / s["EI"] * 1e3, 5 * (g * 1.6 + q) * L ** 4 / 384 / s["EI"] * 1e3
    return dict(id="rafter", name="I-beam rafter 60×{}".format(d["h"]), what="The two flanges take the bending: the top one is squeezed, the bottom one stretched. The thin web keeps them apart and takes the shear.", sketch=dict(type="beam", span=L, load=round(w, 2), g=round(g, 2), q=round(q, 2), M=round(M, 2), V=round(V, 2), sag=round(sag, 1), b=60, h=d["h"]),
                steps=[["Design load", "1.35 × {} + 1.5 × {}".format(r2(g), r2(q)), r2(w) + " kN/m"], ["Bending moment", "w × L² / 8", r2(M) + " kNm"], ["Pull in the bottom flange", "Moment / {} mm between flanges".format(s["z"]), r1(M / s["z"] * 1e3) + " kN"], ["Stiffness", "Flanges only, E = 13 000 N/mm²", "{:.0f} kNm²".format(s["EI"])]],
                verdict=[["Bending, typical maker's value", r1(M) + " kNm", r1(s["Mk"] * r) + " kNm", M / s["Mk"] / r], ["Web shear, typical maker's value", r1(V) + " kN", r1(s["Vk"] * r) + " kN", V / s["Vk"] / r], ["Sag at once, 7.2", r1(sag) + " mm", r1(L * 1e3 / 300) + " mm", sag * 300 / L / 1e3], ["Sag after years of creep, 7.2", r1(late) + " mm", r1(L * 4) + " mm", late / L / 4]])


def build(p, s, footprint):
    raw, out = s["raw"], []
    if "truss" in raw:
        t = raw["truss"]
        b, h = t["chord"]
        out.append(dict(id="truss", name="Roof truss {}, chords {}×{}, webs 45×95".format(t["label"].split(",")[0], b, h), what="Snow and roof weight press on the rafters. The rafters are squeezed, the ceiling tie is stretched and stops the walls from spreading.",
                        sketch=dict(type="truss", nodes=t["nodes"], tops=[i for i, q in enumerate(t["nodes"]) if q[1] > 1e-6], ridge=max(range(len(t["nodes"])), key=lambda i: t["nodes"][i][1]), bars=[dict(a=x["a"], b=x["b"], kind=x["kind"], force=round(x["force"], 1), use=round(x["use"], 2)) for x in t["bars"]], load=round(t["top"], 2), reaction=round(t["reaction"], 1)),
                        steps=[["Load on the rafters", "(1.35 × roof + 1.5 × {} snow) × {} m spacing".format(r2(s["snow"]), s["roof_spacing"]), r2(t["top"]) + " kN/m"], ["Load on the ceiling tie", "1.35 × (ceiling + insulation) × spacing", r2(t["bottom"]) + " kN/m"],
                               ["Force on each wall", "Half of everything on one truss", r1(t["reaction"]) + " kN"], ["Largest rafter force", "Balance of forces at every joint", r1(t["ft"]) + " kN squeezing"], ["Largest tie force", "Balance of forces at every joint", r1(t["fb"]) + " kN stretching"],
                               ["Bending between joints", "w × bay² / 10", r2(t["mt"]) + " kNm"], ["Buckling factor of the rafter", "Free length {} m between joints".format(r2(t["bay"])), r2(t["kc"])]],
                        verdict=[["Rafter, squeezing and bending", "", "", t["comp"]], ["Ceiling tie, stretching and bending", "", "", t["tie"]], ["Webs", "", "", t["web"]], ["Rafter bowing sideways, held by battens every 350 mm, 6.3.2", "slenderness {}".format(s["stay"]["slender"]), "factor {}".format(s["stay"]["kz"]), t["ft"] * 1e3 / (b * h) / (s["stay"]["kz"] * 21 * KMOD / 1.3)]]))
    else:
        out.append(light_rafter(raw["rafter"]) if raw["rafter"]["light"] else beam("rafter", "Rafter", raw["rafter"], "Snow and roof weight bend the rafter between its supports."))
    d = raw["stud"]
    A, W, m = 45 * d["h"], 45 * d["h"] ** 2 / 6, CAT["timber"]["C24"]
    fc, fm = m["fc0"] / m["gM"], m["fm"] / m["gM"]
    out.append(dict(id="stud", name="Wall stud 45×{} C24".format(d["h"]), what="The stud carries the roof and also bends when wind pushes on the wall. The boards stop it from buckling sideways.", sketch=dict(type="stud", length=round(d["length"], 2), axial=round(d["axial"], 1), wind=round(d["wind"], 2), moment=round(d["moment"], 2), h=d["h"]),
                    steps=[["Roof load on one stud", "(1.35 × {} + 1.5 × {}) kN/m × {} m".format(r2(d["roof_g"]), r2(d["roof_q"]), d["spacing"]), r1(d["axial"]) + " kN"], ["Wind on one stud", "1.5 × {} × {} kN/m² × {} m, corner suction with inside pressure".format(r2(d["cw"]), r2(s["qp"]), d["spacing"]), r2(d["wind"]) + " kN/m"],
                           ["Wind bending", "w × H² / 8, H = {} m".format(r2(d["length"])), r2(d["moment"]) + " kNm"], ["Buckling factor", "Slenderness {:.0f}".format(d["length"] * 1e3 / (d["h"] / math.sqrt(12))), r2(d["kc"])]],
                    verdict=[["Full snow, 6.3.2", r2(d["axial"] * 1e3 / A) + " N/mm²", r1(d["kc"] * fc * KMOD) + " N/mm²", d["u1"]], ["Half snow with full wind, 6.3.2", "{} squeeze, {} bend".format(r2(d["axial_w"] * 1e3 / A), r1(d["moment"] * 1e6 / W)), "{} and {}".format(r1(d["kc"] * fc * KWIND), r1(fm * KWIND)), d["u2"]]]))
    out.append(beam("lintel", "Lintel", raw["lintel"], "The beam above the widest window collects the roof load and passes it to the studs beside the opening."))
    worst = max(s["brace"], key=lambda k: s["brace"][k]["use"])
    b = s["brace"][worst]
    side = dict(S="entrance side", N="back", W="left end", E="right end")[worst]
    mode = p["bracing"]
    what = dict(corner="Only short boarded pieces near the corners brace the wall. Each is a stiff plate that carries much more force and tries to tip over, so its ends need hold-downs.",
                strap="Near each corner two studs, the plates and a pulled strap form a triangle, like a small truss standing in the wall. One strap works for each wind direction; the other goes slack.").get(
        mode, "The OSB sheets and nails turn the whole wall into one stiff plate, called a diaphragm. It needs no diagonals: the nails along the sheet edges pass the force from plate to plate.")
    strap = mode == "strap"
    z = s["zones"]
    out.append(dict(id="brace", name="Wind bracing, " + side, what=what, sketch=dict(type="brace", length=p["width"] if worst in "WE" else p["length"], height=b["height"], parts=b["parts"], force=b["force"], lift=b["lift"], nail=b["nail"], mode=mode, strap=b["strap_force"]),
                    steps=[["Wind pressure", "EN 1991-1-4, {} m/s".format(p["wind"]), r2(s["qp"]) + " kN/m²"], ["Pressure in front and suction behind", "0.85 × ({} + {})".format(r2(z["D"]), r2(-z["E"])), r2(0.85 * (z["D"] - z["E"]))], ["Wind on this face, upper half", "1.5 × pressure × area", r1(b["whole"]) + " kN"], ["Taken by interior walls", "Their capacity, at most a third" if p["foundation"] == "slab" else "Not counted: they stand on a floor that gives", r1(b["inner"]) + " kN"], ["Left for this wall", "Half of the rest", r1(b["force"]) + " kN"]]
                    + ([["Force in the strap", "Force × slope length / width", r1(b["strap_force"]) + " kN"]] if strap else [["Useful bracing length", "Pieces shorter than half the height count less", r1(b["eff"]) + " m"], ["One nail 2.5×60", "Johansen, " + b["nail_mode"] + ", × 1.2", r2(b["nail_rd"]) + " kN"], ["Strength of each metre", "{} / {} m".format(r2(b["nail_rd"]), b["nail"] / 1000), r1(b["nail_rd"] / b["nail"] * 1000) + " kN/m"]]
                       + ([["Used by weight", "The stiff wall also spans between the beams below", r1(b["bridge"]) + " kN/m"], ["Left for wind", "(strength − weight) × useful length", r1(b["capacity"]) + " kN"]] if b["bridge"] else []))
                    + [["Uplift at the ends of a piece", "Force × height / length − 0.9 × weight", r1(b["lift"]) + " kN"]],
                    verdict=[["Sideways strength, 9.2.4.2" if not strap else "Strap and its nails", r1(b["force"]) + " kN", r1(b["capacity"]) + " kN", b["use"]]]))
    lines = [["Walls, corner strip", "A", z["A"]], ["Walls, long sides in side wind", "B", z["B"]], ["Wall facing the wind", "D", z["D"]], ["Wall behind", "E", z["E"]], ["Roof, windward slope", "H", z["H"]], ["Roof, behind the ridge", "J", z["J"]], ["Roof, wind along the ridge", "H", z["H90"]], ["Roof corners at the gables", "F", z["F90"]], ["Roof edge at the gables", "G", z["G90"]]]
    out.append(dict(id="lift", name="Wind suction and uplift", what="Wind does not only push. It sucks on the roof and on most walls. Storm uplift is checked against 90 % of the weight only, because weight helps here.", sketch=dict(type="lift", zones=z, pitch=p["pitch"], q=round(s["qp"], 2), mid=s["mid_lift"], end=s["end_lift"], mono=s["mono"]),
                    steps=[[a, "zone {}, coefficient {}".format(k, r2(c)), r2(c * s["qp"]) + " kN/m²"] for a, k, c in lines] + [["Lift at one truss end, middle of the house", "1.5 × wind − 0.9 × roof weight", r1(s["mid_lift"]) + " kN"], ["Lift at one truss end, near the gable", "Same with the stronger edge suction", r1(s["end_lift"]) + " kN"], ["Suction on cladding at the corners", "1.5 × ({} + 0.2 inside) × {}".format(r2(-z["A"]), r2(s["qp"])), r2(s["suction"]) + " kN/m²"]],
                    verdict=[["Truss held down by two angles", r1(s["uplift_tie"]) + " kN", "2.3 kN", s["uplift_tie"] / 2.27]]))
    y = s["stay"]
    out.append(dict(id="stay", name="Roof bracing, " + ("boards" if s["deck"] else "straps"), what="A squeezed rafter wants to bow sideways and fall over. Battens hold every rafter at 350 mm. The " + ("roof boards" if s["deck"] else "crossed straps") + " stop the battens and rafters from moving together, and carry the wind on the gable to the walls.",
                    sketch=dict(type="stay", rise=s["rise"], L=p["length"], half=round(math.sqrt(max(0, y["length"] ** 2 - y["run"] ** 2)), 2), run=y["run"], n=s["roof_count"], pull=y["pull"], force=y["force"], N=y["N"], deck=s["deck"], batten=y["batten"], mono=s["mono"], pairs=y["pairs"]),
                    steps=[["Squeeze in one rafter", "From the " + ("bending, on its unsupported edge, 9.36" if s["mono"] else "truss calculation"), r1(y["N"]) + " kN"], ["Force to keep the rafters straight", "kl × n × N / 50 for half of the {} rafters, 9.37".format(s["roof_count"]), r2(y["hold"]) + " kN"], ["Wind on the gable triangle", "Half of it goes to the ceiling, half to the roof", r2(y["gable"]) + " kN"], ["Force on one slope at one end", "Both together", r2(y["force"]) + " kN"]] + ([] if s["deck"] else [["Pull in the strap", "Force × strap length / run = × {} / {}".format(r2(y["length"]), r2(y["run"])), r2(y["pull"]) + " kN"]]),
                    verdict=([["Nails along the sheet edges", r2(y["flow"]) + " kN/m", r2(y["flow_cap"]) + " kN/m", y["flow"] / y["flow_cap"]]] if s["deck"] else [["Strap 40×2 and its 12 nails", r2(y["pull"]) + " kN", r1(y["strap"]) + " kN", y["pull"] / y["strap"]]]) + [["Batten screw holding one rafter, N / 50, 9.2.5.2", r2(y["batten"]) + " kN", r2(y["screw"]) + " kN", y["batten"] / y["screw"]]]))
    c = s["ceil"]
    out.append(dict(id="ceil", name="Ceiling as a stiff sheet", what="Wind on a long wall bends it between floor and ceiling. The ceiling works like a deep beam lying flat: it carries the push to the end walls. One long edge is squeezed, the other stretched.",
                    sketch=dict(type="ceil", L=p["length"], W=p["width"], w=round((b_ := s["brace"]["W"])["whole"] / p["length"], 2), end=round(b_["force"], 1), flow=c["flow"], chord=c["chord"], M=c["moment"], inner=b_["inner"]),
                    steps=[["Wind at ceiling level", "Force on the upper half of the wall / length", r2(b_["whole"] / p["length"]) + " kN/m"], ["Force into each end wall", "After the interior walls take their share", r1(b_["force"]) + " kN"], ["Bending of the ceiling", "(wind − interior walls) × L / 8", r1(c["moment"]) + " kNm"], ["Pull and squeeze in the wall plates", "Bending / width", r1(c["chord"]) + " kN"]],
                    verdict=[["Shear along the end wall", r2(c["flow"]) + " kN/m", r2(c["cap"]) + " kN/m, assumed", c["use"]]]))
    if "joist" in raw:
        out.append(beam("joist", "Floor joist", dict(raw["joist"], hung=s["flush"]), "Joists carry people, furniture and light walls to the ground beams."))
        out.append(ground_beam(raw["beam"], raw["pile"]["load"]))
        d, n, f = raw["pile"], len(s["supports"]), s["base"]
        pile = f["kind"] == "pile"
        steps = [["Load on the beam", "1.35 × {} + 1.5 × {}".format(r1(d["g"]), r1(d["q"])), r1(G * d["g"] + Q * d["q"]) + " kN/m"], ["Load on one support", "× {} m, + 14 % for the continuous beam".format(r2(d["spacing"])), r1(d["load"]) + " kN"]]
        own = [["Your own capacity value", "Replaces the calculated one", r1(f["cap"]) + " kN"]] if f["own"] else []
        verdict = [["Downwards, 7.6.2", r1(d["load"]) + " kN", r1(f["cap"]) + " kN", d["load"] / f["cap"]]]
        if pile:
            steps += [["Soil at the plate", f["tip"], "{:.0f} kPa overburden".format(f["stress"][-3])], ["Pressure the soil can take", f["rule"], "{} kPa".format(f["qb"])], ["Plate", "× area {:.4f} m² of the {} mm plate".format(f["area"], f["plate"]), r1(f["base"]) + " kN"], ["Friction on the tube", "Below 1 m and above the disturbed zone", r1(f["shaft"]) + " kN"],
                      ["Design capacity", "({} + {}) / 1.40 / 1.10".format(r1(f["base"]), r1(f["shaft"])), r1(f["Rcd"]) + " kN"]] + own + [["Tube strength with buckling", "χ = {}, 1.2 mm lost to rust".format(r2(f["chi"])), r1(f["Nrd"]) + " kN"], ["Pull-out", "Soil held above the plate / 1.40 / 1.15", r1(f["Rtd"]) + " kN"], ["Sideways push", "Wind shared by {} supports".format(n), r2(f["push"]) + " kN"], ["Bending in the tube", "{} kN × {} m".format(r2(f["push"]), r2(f["arm"])), r2(f["push"] * f["arm"]) + " kNm"]]
            m = f["push"] * f["arm"] / f["Mrd"]
            a = (f["plate"] - f["tube"]) / 2
            mp, mr = d["load"] / f["area"] / 1000 * a * a / 2, f["plate_t"] ** 2 / 4 * 235
            verdict += [["Tube squeezed, EN 1993-1-1 6.3.1", r1(d["load"]) + " kN", r1(f["Nrd"]) + " kN", d["load"] / f["Nrd"]], ["Tube squeezed and bent, 6.3.3", "", "", d["load"] / f["Nrd"] + m], ["Screw plate bending, 6.2.5", r2(mp / 1000) + " kNmm/mm", r2(mr / 1000) + " kNmm/mm", mp / mr], ["Sideways, soil and tube", r2(f["push"]) + " kN", r2(f["Hrd"]) + " kN", f["push"] / f["Hrd"]],
                        ["Pull-out in a storm, 7.6.3", r1(f["net_up"]) + " kN", r1(f["Rtd"]) + " kN", f["net_up"] / f["Rtd"]]]
            if f["heave"]:
                verdict.append(["Frost lifting the tube", r1(f["heave"]) + " kN", r1(f["hold"]) + " kN", f["heave"] / f["hold"]])
        else:
            steps += [["Soil below the pad", f["tip"], "{} m deep, below frost at {} m".format(f["depth"], f["frost"])], ["Pressure the soil can take", f["rule"], "{} kPa".format(f["qb"])], ["Design capacity", "× {} m² / 1.40".format(r2(f["area"])), r1(f["Rcd"]) + " kN"], ["Weight of the pad and column", "1.35 × concrete", r1(f["own"]) + " kN"]] + own
            verdict += [["Sideways", r2(f["push"]) + " kN", r2(f["Hrd"]) + " kN", f["push"] / f["Hrd"]], ["Lifted in a storm", r1(f["net_up"]) + " kN", r1(f["Rtd"]) + " kN", f["net_up"] / f["Rtd"]]]
        verdict.append(["Settlement, 7.6.4", r1(f["settle"]) + " mm", "10 mm, my limit", f["settle"] / 10])
        out.append(dict(id="pile", name=("Screw pile" if pile else "Concrete pad") + " in " + f["soil"].lower(), what="Eurocode 7, Design Approach 2: the soil's resistance is divided by a scatter factor for one soil test (1.40) and a safety factor. Soil values are typical ones for this soil type, not measurements.",
                        sketch=dict(type="pile", base=f, load=round(d["load"], 1)), steps=steps, verdict=verdict))
    for c in out:
        c["use"] = round(max(v[3] for v in c["verdict"]), 3)
        c["verdict"] = [[v[0], v[1], v[2], round(v[3], 3)] for v in c["verdict"]]
    return out


def paths(p, s, area):
    """Where the weight goes, characteristic totals in kN."""
    L, W = p["length"], p["width"]
    snow = s["snow"] * L * (W + 2 * p["overhang"])
    roof = s["roof_dead"] * L * (W + 2 * p["overhang"])
    walls = s["wall_dead"] * (s["wall_gross"] + s["gables"])
    live, floor = 2.0 * L * W, (s["floor_load"] - 2.0) * L * W
    lines = [dict(y=l["y"], total=round(l["total"]), each=round(l["load"], 1), n=l["n"], per_m=round(G * l["g"] + Q * l["q"], 1)) for l in s["lines"]]
    b = s["brace"]
    return dict(rows=[["Snow", round(snow), "{:.2f} kN/m² on the roof".format(s["snow"])], ["Roof", round(roof), "{:.2f} kN/m²".format(s["roof_dead"])], ["Outside walls", round(walls), "{:.2f} kN/m² of wall".format(s["wall_dead"])], ["Floor and interior walls", round(floor), "{:.2f} kN/m²".format(s["floor_load"] - 2)], ["People and furniture", round(live), "2.00 kN/m²"]],
                total=round(snow + roof + walls + floor + live), wall_line=round(G * s["roof_g"] + Q * s["roof_q"], 1), lines=lines,
                wind=dict(long=b["W"]["whole"], short=b["S"]["whole"], ends=[b["W"]["force"], b["E"]["force"]], sides=[b["S"]["force"], b["N"]["force"]], inner_y=b["W"]["inner"], inner_x=b["S"]["inner"], lifts={k: b[k]["lift"] for k in b}))
