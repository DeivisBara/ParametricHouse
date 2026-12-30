"""Layer build-ups, U-values, vapour check and heat loss."""
from . import energy, structure as st

LIMITS = {"wall": 0.23, "roof": 0.20, "floor": 0.20, "window": 1.10}  # LBN 002-19 maxima, W/m2K; check edition
TIMBER = 0.13
DESIGN_DT = 41          # 20 C inside, -21 C outside, assumption


def layer(name, mm, lam=None, sd=0.0, kind="", frac=0.0, key=None, wood=None):
    return dict(name=name, mm=mm, lam=lam, sd=sd, kind=kind, frac=frac, key=key, wood=wood)


def u_mixed(layers, rs):
    """Mean of upper and lower resistance limits (ISO 6946 idea). Layer: (m, lambda, timber share)."""
    parts, lower = [(1.0, [])], rs
    for d, lam, frac in layers:
        if d <= 0:
            continue
        parts = [(f * s, r + [d / l]) for f, r in parts for s, l in ((1 - frac, lam), (frac, TIMBER)) if s > 0]
        lower += d / ((1 - frac) * lam + frac * TIMBER)
    upper = 1 / sum(f / (rs + sum(r)) for f, r in parts)
    return 2 / (upper + lower)


def assemblies(p, joist=195, rafter=None):
    """Every build-up from the warm side to the cold side."""
    C, ins = st.CAT, st.CAT["insulation"][p["ins"]]
    lam, name = ins["lambda"], ins["label"]
    ir, jf = C["insulation"][p["ins_roof"]], C["insulation"][p["ins_floor"]]
    inn, vap, bar, clad, out = C["inner"][p["inner"]], C["vapour"][p["vapour"]], C["windbarrier"][p["barrier"]], C["cladding"][p["cladding"]], C["outer"][p["outer"]]
    fr = 0.15 if p["stud_spacing"] == 600 else 0.19
    lining = [layer(inn["label"], inn["mm"], 0.25 if p["inner"] != "timber" else 0.13, 0.1, "board", key="inner")]
    if p["cavity"] != "0":
        lining.append(layer("Service cavity" + (", insulated" if p["cavity"] == "45i" else ""), 45, 0.035 if p["cavity"] == "45i" else 0.25, 0.05,
                            "ins" if p["cavity"] == "45i" else "air", 0.08 if p["cavity"] == "45i" else 0, "cavity"))
    wall = list(lining)
    osb_in = p["bracing"] == "osb_in"
    sd = vap["sd"] if p["vapour"] != "osb" or osb_in else 0.05
    wall.append(layer("Vapour barrier: " + vap["label"].replace("Humidity", "humidity").replace("None", "none"), 0.2 if p["vapour"] in ("pe", "smart") else 0, None, sd if p["vapour"] != "osb" else 0, "foil", key="vapour"))
    if osb_in:
        wall.append(layer("OSB sheathing, taped" if p["vapour"] == "osb" else "OSB sheathing", 12, 0.13, 2.4, "osb", key="bracing"))
    wall.append(layer("Studs {} mm with {}".format(p["stud"], name.lower()), p["stud"], lam, 0.2, "ins", fr, "stud", (45, p["stud_spacing"])))
    if p["bracing"] == "osb_out":
        wall.append(layer("OSB sheathing", 12, 0.13, 2.4, "osb", key="bracing"))
    if p["bracing"] == "strap":
        wall.append(layer("Steel straps at the corners", 2, None, 0, "steel", key="bracing"))
    if out["mm"]:
        wall.append(layer(out["label"], out["mm"], 0.034, 0.06, "outer", key="outer"))
    wall += [layer(bar["label"], bar["mm"], None if p["barrier"] == "membrane" else 0.05 if p["barrier"] == "fibre" else 0.25, bar["sd"], "barrier", key="barrier"),
             layer("Ventilation gap with battens", p["gap"], None, 0, "gap", key="gap"), layer(clad["label"], clad["mm"], None, 0, "clad", key="cladding")]
    roof = [layer("Gypsum board 12.5 mm", 12.5, 0.25, 0.1, "board"), layer("Battens 22 mm", 22, 0.14, 0.05, "air"),
            layer("Vapour barrier: " + (vap["label"].replace("Humidity", "humidity").replace("None", "none") if p["vapour"] != "osb" else "PE membrane"), 0.2, None, vap["sd"] if p["vapour"] != "osb" else 50, "foil", key="vapour")]
    if p["roof"] == "gable":
        roof += [layer(ir["label"] + " around the truss chords", 100, ir["lambda"], 0.1, "ins", 0.08, "ins_roof", (45, p["roof_spacing"])), layer(ir["label"] + ", loose above", p["roof_ins"] - 100, ir["lambda"], 0.2, "ins", key="roof_ins"),
                 layer("Ventilated attic", 300, None, 0, "gap")]
    else:
        depth = min(p["roof_ins"], rafter or 245)
        extra = min(95, max(0, p["roof_ins"] - depth))
        if extra:
            roof.append(layer("Cross battens with insulation", extra, ir["lambda"], 0.1, "ins", 0.08))
        roof += [layer("Rafters with " + ir["label"].lower(), depth, ir["lambda"], 0.2, "ins", 0.03 if p["rafter_type"] == "ijoist" else 0.08, "roof_ins", (45, p["roof_spacing"]))]
    roof += [layer("Breathable underlay", 0.5, None, 0.05, "barrier"), layer("Ventilation gap with battens", 50, None, 0, "gap"), layer(C["roofing"][p["roofing"]]["label"], 20, None, 0, "clad", key="roofing")]
    if p["foundation"] == "slab":
        floor = [layer("Concrete slab", 100, 2.0, 0, "stone"), layer("EPS insulation", 200 + p["under"], 0.036, 0, "outer", key="under"), layer("Compacted gravel", 200, None, 0, "gap")]
    else:
        floor = [layer("Grooved boards for later pipes", 30, 0.05, 0.1, "ins", key="floor_zone")] if p["floor_zone"] == "ready" else []
        floor += [layer("Floor board 22 mm", 22, 0.13, 3, "osb"), layer("Joists {} mm with {}".format(joist, jf["label"].lower()), joist, jf["lambda"], 0.2, "ins", 0.10, "ins_floor", (45, 600))]
        if p["under"]:
            floor.append(layer("Facade wool under the joists", p["under"], 0.034, 0.05, "outer", key="under"))
        floor.append(layer("Wind-barrier board 9 mm", 9, 0.25, 0.1, "barrier"))
    q = C["partition"][p["partition"]]
    core = layer(q["label"], q["core"], 0.2, 0, "stone" if q["stud"] == "block" else "ins" if p["part_ins"] == "yes" else "air", 0, "partition", None if q["stud"] == "block" else (45 if q["stud"] == "timber" else 8, 600))
    face = "Plaster 10 mm" if q["stud"] == "block" else "Gypsum board" + (" on OSB" if q["board"] > 20 else "")
    part = [layer(face, q["board"], 0.25, 0.1, "board"), core, layer(face, q["board"], 0.25, 0.1, "board")]
    return dict(wall=wall, roof=roof, floor=floor, partition=part)


def u_of(layers, rs):
    use = []
    for l in layers:
        if l["kind"] == "gap":
            break                                               # everything beyond the ventilated gap is outside
        if l["lam"]:
            use.append((l["mm"] / 1000, l["lam"], l["frac"]))
    return u_mixed(use, rs)


def vapour_ratio(layers):
    """Resistance on the warm side of the main insulation divided by the resistance on its cold side."""
    i = max((n for n, l in enumerate(layers) if l["kind"] == "ins"), key=lambda n: layers[n]["mm"])
    cold = []
    for l in layers[i + 1:]:
        if l["kind"] == "gap":
            break
        cold.append(l["sd"])
    return sum(l["sd"] for l in layers[:i]) / max(0.05, sum(cold))


def build(p, area, layers, wins):
    w = st.CAT["window"][p["window"]]
    U = dict(wall=u_of(layers["wall"], 0.26), roof=u_of(layers["roof"], 0.20), floor=u_of(layers["floor"], 0.6 if p["foundation"] == "slab" else 0.34), window=w["u"])
    line = lambda n, u, a: (n, u * a, "U-value × area = {:.2f} × {:.1f} m²".format(u, a))
    parts = [line("Walls", U["wall"], area["wall"]), line("Roof", U["roof"], area["ceiling"]), line("Floor", U["floor"], area["floor"]),
             line("Windows", w["u"], area["window"]), line("Entrance door", 1.2, area["door"])]
    tb = 0.04 * area["perimeter"] * 2 + 0.03 * area["opening_edge"]
    parts.append(("Junctions", tb, "0.04 W/mK along eaves and floor edge ({:.0f} m) + 0.03 W/mK around openings ({:.0f} m)".format(area["perimeter"] * 2, area["opening_edge"])))
    ach = 0.5 if p["vent"] == "natural" else 0.18
    parts.append(("Ventilation", 0.34 * ach * area["volume"], "0.34 × {} air changes an hour × {:.0f} m³{}".format(ach, area["volume"], "" if p["vent"] == "natural" else " (0.1 leakage + 0.4 with 80 % recovery)")))
    H = sum(x[1] for x in parts)
    ratio = vapour_ratio(layers["wall"])
    out = dict(U={k: round(v, 3) for k, v in U.items()}, limits=LIMITS, ok={k: v <= LIMITS[k] + 1e-9 for k, v in U.items()},
               parts=[dict(name=n, value=round(v, 1), how=h) for n, v, h in parts], H=round(H, 2), peak_kw=round(H * DESIGN_DT / 1000, 2), vapour_ratio=round(ratio, 1))
    months = energy.balance(p, out, area, wins)
    need = sum(m["heat"] for m in months)
    out.update(months=months, heat_kwh=need, heat_m2=round(need / max(1, area["net"]), 1),
               how="Month by month: losses {} kWh a year minus useful heat from people and sun {} kWh, divided by {:.0f} m². See Heat balance.".format(sum(m["loss"] for m in months), sum(m["useful"] for m in months if m["loss"]), area["net"]))
    return out
