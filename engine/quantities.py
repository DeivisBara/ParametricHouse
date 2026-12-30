"""Materials, hours and weights. One row per item, so cost, transport and labour all come from the same list."""
import math
from . import soil
from .structure import CAT


HANDLING = 1.35  # setting out, moving material, weather and tidying, on top of the bare task time


def items(p, s, a, part_len, n_doors, sv, net, footprint, layers):
    c, out = CAT["price"], []

    def add(group, name, qty, unit, price, hours, kg, how, stage="now", prefab=0.0, pieces=0, source=None):
        """price, hours and kg are per unit. prefab is the share of the hours a workshop could take over."""
        hours *= HANDLING
        if qty > 0:
            out.append(dict(group=group, name=name, qty=qty, unit=unit, cost=qty * price, hours=qty * hours, kg=qty * kg, stage=stage, prefab=prefab, pieces=pieces,
                            how="{} {}: €{:g} and {:g} h a unit, {}.".format(how, unit, round(price, 2), round(hours, 2), "price from a " + CAT["checked"][source] if source else "price is an estimate")))

    L, W, per = p["length"], p["width"], 2 * (p["length"] + p["width"])
    ins, C = CAT["insulation"][p["ins"]], CAT
    allm = [m for w in s["walls"].values() for m in w]

    # frame
    sec = 0.045 * p["stud"] / 1000
    vert = sum(m[3] - m[2] for m in allm if m[0] in ("stud", "jack", "cripple"))
    flat = sum(m[3] - m[1] for m in allm if m[0] == "sill") + 3 * per
    n_st = sum(m[0] in ("stud", "jack", "cripple") for m in allm)
    add("Outside wall frame", "Studs and plates 45×{}".format(p["stud"]), (vert + flat) * sec * 1.1, "m³", c["c24"], 14, 460, "{:.0f} m of studs + {:.0f} m of plates and sills, × section, + 10 % waste".format(vert, flat), prefab=.9, pieces=n_st + 24, source="c24")
    lint = [m[3] - m[1] + 0.1 for m in allm if m[0] == "lintel"]
    add("Outside wall frame", "Lintels {}×{}".format(*s["lintel"]), sum(lint) * s["lintel"][0] * s["lintel"][1] / 1e6 * 1.1, "m³", c["c24"], 20, 460, "{} lintels, {:.1f} m".format(len(lint), sum(lint)), prefab=.9, pieces=len(lint), source="c24")
    if p["bracing"] == "strap":
        n = sum(len(w["parts"]) * w["straps"] for w in s["brace"].values()) * 2
        add("Outside wall frame", "Bracing straps", n, "pcs", c["strap"], 0.4, 3, "Two crossing straps for each braced wall piece, on both faces where one is too weak", prefab=.8, pieces=n)
    else:
        nail = min(w["nail"] for w in s["brace"].values())
        sheet = a["wall"] if p["bracing"] != "corner" else sum((b - x) * w["height"] for w in s["brace"].values() for x, b in w["parts"])
        add("Outside wall frame", "OSB sheathing 12 mm", sheet * 1.12, "m²", c["osb"], 0.12 + 6 / nail, 7.5, "Sheeted area + 12 % offcuts, nailed every {} mm".format(nail), prefab=.95, pieces=math.ceil(sheet / 2.6))
    add("Outside wall frame", "Angle brackets with nails, stud to plate", 4 * sum(m[0] == "stud" for m in allm), "pcs", 0.9, 0.06, 0.12, "One on each side of the stud, at both ends of every full stud", prefab=.9)
    add("Outside wall frame", "Lintel ties with nails", 4 * len(lint), "pcs", 1.2, 0.07, 0.15, "A flat plate outside and an angle inside, at both ends of every lintel", prefab=.9)
    hold = sum(w["holddowns"] for w in s["brace"].values())
    add("Outside wall frame", "Hold-down brackets", hold, "pcs", c["holddown"], 0.3, 0.8, "Both ends of each braced piece that tries to lift")

    # wall layers
    clad, bar, inn, vap, outer = C["cladding"][p["cladding"]], C["windbarrier"][p["barrier"]], C["inner"][p["inner"]], C["vapour"][p["vapour"]], C["outer"][p["outer"]]
    skin = a["wall"] + s["gables"]
    add("Outside wall layers", "Insulation between studs", a["wall"] * p["stud"] / 1000 * 0.85, "m³", ins["price"], 0.6, ins["kg"], "Wall area × {} mm × 85 % between timbers".format(p["stud"]), prefab=.9)
    if outer["mm"]:
        add("Outside wall layers", outer["label"], a["wall"] * 1.05, "m²", outer["price"], 0.12, outer["mm"] * 0.05, "Wall area + 5 %", prefab=.8)
    add("Outside wall layers", "Wind barrier: " + bar["label"].lower(), skin * 1.1, "m²", bar["price"], bar["h"], bar["kg"], "Wall and gable area + 10 % laps", prefab=.8)
    add("Outside wall layers", "Vapour barrier: " + vap["label"].replace("Humidity", "humidity").replace("None", "none"), a["wall"] * 1.1, "m²", vap["price"], 0.05, 0.2, "Wall area + 10 % laps", prefab=.8)
    add("Outside wall layers", "Battens for the ventilation gap", skin, "m²", c["batten"] * (1.4 if p["gap"] == 45 else 1), 0.12, 1.2, "Wall and gable area", prefab=.7)
    add("Outside wall layers", "Cladding: " + clad["label"].lower(), skin * 1.08, "m²", clad["price"], clad["h"], clad["kg"], "Wall and gable area + 8 % offcuts", prefab=.6)
    if p["cavity"] != "0":
        add("Outside wall layers", "Service cavity battens", a["wall"], "m²", 2.2 + (2.2 if p["cavity"] == "45i" else 0), 0.14, 2.2, "Wall area", prefab=.4)
    add("Outside wall layers", "Inside lining: " + inn["label"].lower(), a["wall"] * 1.08, "m²", inn["price"], inn["h"], inn["kg"], "Wall area + 8 % offcuts", prefab=.4, pieces=math.ceil(a["wall"] / 3))

    q = C["partition"][p["partition"]]
    pa = max(0, part_len * p["height"] - n_doors * 1.7)
    add("Interior walls", q["label"], pa, "m²", q["price"], q["h"], q["kg"], "{:.1f} m × {:.2f} m less doors".format(part_len, p["height"]), prefab=0 if q["stud"] == "block" else .5, pieces=math.ceil(pa * (8 if q["stud"] == "block" else 2.2)))
    if p["part_ins"] == "yes" and q["stud"] != "block":
        add("Interior walls", "Sound insulation 50 mm", pa, "m²", 2.6, 0.08, 1.2, "Interior wall area", prefab=.5)

    # roof
    if s["mono"]:
        if s["light"]:
            add("Roof", "I-beam rafters {}×{}, {} pcs".format(*s["rafter"], s["roof_count"]), s["roof_count"] * s["slope_len"] * 1.03, "m", c["irafter"] * (0.6 + s["rafter"][1] / 600), 0.22, 4.2, "{} rafters of {:.1f} m + 3 %".format(s["roof_count"], s["slope_len"]), prefab=.5, pieces=s["roof_count"])
        else:
          add("Roof", "Rafters {}×{}, {} pcs".format(*s["rafter"], s["roof_count"]), s["roof_m3"] * 1.05, "m³", c["c24"], 16, 460, "{} rafters of {:.1f} m + 5 %".format(s["roof_count"], s["slope_len"]), prefab=.5, pieces=s["roof_count"], source="c24")
    else:
        add("Roof", "Trusses, chord {}×{}, {} pcs".format(*s["chord"], s["roof_count"]), s["roof_m3"], "m³", c["truss_m3"], 9, 460, "Timber in {} trusses; the section grows with snow, span and spacing".format(s["roof_count"]), prefab=.2, pieces=s["roof_count"])
    rf = C["roofing"][p["roofing"]]
    ra = s["roof_area"]
    add("Roof", "Covering: " + rf["label"].lower(), ra * 1.06, "m²", rf["price"], rf["h"], rf["kg"], "Sloping area including the overhang + 6 %", prefab=.3, pieces=math.ceil(ra / (6 if p["roofing"] == "metal" else 1.2)))
    add("Roof", "Underlay and battens", ra * 1.1, "m²", c["membrane"] + 2 * c["batten"], 0.22, 3, "Sloping area + 10 %", prefab=.4)
    add("Roof", "Angle brackets, truss to wall", 4 * s["roof_count"], "pcs", 1.6, 0.1, 0.3, "Two at each end of every truss or rafter; wind uplift {:.1f} kN an end".format(s["uplift_tie"]))
    lines = 1 if s["mono"] else 3
    add("Roof", "Boards joining the {}, 22×100".format("rafters" if s["mono"] else "trusses"), lines * L * 1.1, "m", 1.2, 0.06, 1.0, "{} line{} along the house + 10 % laps; the roof battens join the top chords".format(lines, "s" if lines > 1 else ""))
    add("Roof", "Crossed steel straps on the rafters", s["diagonals"] * s["diag_len"] * 1.05, "m", 2.6, 0.1, 0.65, "{} straps 40×2, crossing on each slope at each end".format(s["diagonals"]))
    if s["deck"]:
        add("Roof", "OSB 12 mm on the rafters", ra * 1.08, "m²", c["osb"], 0.16, 7.5, "Sloping area + 8 %", prefab=.3, pieces=math.ceil(ra / 2.6))
    eaves = 2 * (L + 0.6)
    add("Roof", "Gutters and downpipes", eaves + 4 * p["height"], "m", c["gutter"], 0.35, 1.5, "Both eaves + four downpipes")
    if p["overhang"] > 0:
        add("Roof", "Eaves lining and fascia", eaves * p["overhang"] + eaves * 0.2, "m²", c["soffit"], 0.7, 9, "Both eaves × overhang + fascia")
    ir = CAT["insulation"][p["ins_roof"]]
    add("Roof", "Roof insulation", a["ceiling"] * p["roof_ins"] / 1000, "m³", ir["price"], 0.35, ir["kg"] * 0.8, "Ceiling area × {} mm".format(p["roof_ins"]), prefab=.3)
    if p["ceil_sheet"] == "osb":
        add("Roof", "OSB 12 mm on the ceiling", a["ceiling"] * 1.08, "m²", c["osb"], 0.2, 7.5, "Ceiling area + 8 %", prefab=.3, pieces=math.ceil(a["ceiling"] / 2.6))
    add("Roof", "Ceiling: vapour barrier, battens, gypsum", a["ceiling"] * 1.08, "m²", 0.8 + c["batten"] + 4.5, 0.42, 11, "Ceiling area + 8 %", prefab=.3)

    # openings
    win = C["window"][p["window"]]
    nw = sum(m[0] == "lintel" for m in allm) - 1
    add("Openings", "Windows, {}".format(win["label"].lower()), a["window"], "m²", win["price"], 1.4, 36, "{} windows".format(nw), prefab=.7, pieces=nw, source="window")
    add("Openings", "Flashings, sills and sealing tape", a["opening_edge"], "m", c["flashing"], 0.25, 0.6, "Perimeter of all openings", prefab=.5)
    add("Openings", "Entrance door", 1, "pcs", c["door_ext"], 5, 60, "One", prefab=.6, pieces=1)
    fin = "now" if p["finish"] == "now" else "later"
    add("Openings", "Interior doors", n_doors, "pcs", c["door_int"] * (0.35 if p["doors"] == "used" else 1), 3 if p["doors"] == "used" else 2.5, 25, "One for each closed room", fin, .4)

    # foundation and floor
    if p["foundation"] == "slab":
        add("Foundation and floor", "Groundworks and gravel", footprint * 1.3, "m²", 18, 0.35, 0, "Footprint + 30 % working edge")
        add("Foundation and floor", "Concrete slab 100 mm, reinforced, with edge beam", footprint, "m²", c["slab"], 1.1, 330, "Footprint")
        add("Foundation and floor", "EPS under the slab", footprint * (200 + p["under"]) / 1000, "m³", c["eps"], 0.5, 20, "Footprint × {} mm".format(200 + p["under"]))
    else:
        n = len(s["supports"])
        if p["foundation"] == "piles":
            add("Foundation and floor", "Screw piles {} m, installed".format(p["pile_len"]), n, "pcs", c["pile_m"] * p["pile_len"] * soil.PILES[p["pile_type"]]["price"], 0, 0, "As drawn, installation included", source="pile")
        else:
            add("Foundation and floor", "Concrete pads", n, "pcs", c["pad"] * p["pad_size"] ** 2 / 0.25, 3, 0, "As drawn, digging included in the hours")
        add("Foundation and floor", "Ground beams {}×{} glulam".format(*s["beam"]), len(s["lines"]) * L * s["beam"][0] * s["beam"][1] / 1e6 * 1.03, "m³", c["gl"], 12, 450, "{} lines × {:.1f} m".format(len(s["lines"]), L), prefab=0, pieces=len(s["lines"]) * math.ceil(L / 9))
        add("Foundation and floor", "Floor joists {}×{}, {} pcs".format(*s["joist"], s["joists"]), ((s["joists"] + 2) * W + 2 * L) * s["joist"][0] * s["joist"][1] / 1e6 * 1.05, "m³", c["c24"], 11, 460, "Joists every 600 mm, doubled under the end walls, + rim joists + 5 %", prefab=.8, pieces=s["joists"], source="c24")
        n_ends = s["joists"] * 2 * (len(s["lines"]) - 1)
        if s["flush"]:
            add("Foundation and floor", "Joist hangers with nails", n_ends, "pcs", c["hanger"], 0.16, 0.4, "One at every joist end; joists are cut between the beams")
        else:
            add("Foundation and floor", "Angles, joist to beam, and blocking", s["joists"] * len(s["lines"]), "pcs", 2 * c["floor_angle"] + 2.5, 0.2, 1.4, "Two angles at every crossing, and blocking between the joists")
        if p["floor_zone"] == "ready":
            add("Foundation and floor", "Dry zone: grooved wood-fibre boards 30 mm", net, "m²", 12, 0.12, 5, "Floor area, loose laid")
        add("Foundation and floor", "Floor board 22 mm", a["floor"] * 1.08, "m²", c["board"], 0.2, 15, "Floor area + 8 %", prefab=.8, pieces=math.ceil(a["floor"] / 1.5))
        add("Foundation and floor", "Floor insulation", a["floor"] * s["joist"][1] / 1000 * 0.9, "m³", CAT["insulation"][p["ins_floor"]]["price"], 0.6, CAT["insulation"][p["ins_floor"]]["kg"], "Floor area × joist depth × 90 %", prefab=.8)
        if p["under"]:
            add("Foundation and floor", "Wool under the joists", a["floor"] * 1.05, "m²", 9 * p["under"] / 50, 0.15, 0.05 * p["under"], "Floor area + 5 %", prefab=.8)
        add("Foundation and floor", "Wind-barrier board under the floor", a["floor"] * 1.05, "m²", 5.5, 0.2, 7, "Floor area + 5 %", prefab=.8)
    timber = sum(i["qty"] for i in out if i["unit"] == "m³" and any(w in i["name"] for w in ("Studs", "Lintels", "Rafters", "Trusses", "beams", "joists")))
    add("Outside wall frame", "Nails, screws, plates and tapes", timber, "m³", 45, 0, 8, "Allowance per m³ of structural timber")

    # services
    h = CAT["heating"][p["heating"]]
    add("Services", sv["heating"], 1, "set", h["price"], h["h"], 60, "One system")
    hs = sv["heat"]
    if hs and hs["emit"] == "floor":
        add("Services", "Warm floor pipes, plates and manifold", net, "m²", 24, 0.4, 2, "Floor area, loops every 150 mm")
    elif hs and hs["emit"] == "rad":
        add("Services", "Radiators with valves", len(hs["units"]), "pcs", 150, 1.6, 22, "One under each window")
        add("Services", "Heating pipes", hs["pipe_m"], "m", 5, 0.15, 0.3, "Routes in the Heating view, there and back")
    elif hs and p["heating"] in ("airair", "stove", "combo"):
        add("Services", "Electric panels in closed rooms", sum(u["kind"] == "panel" for u in hs["units"]), "pcs", 110, 0.8, 6, "Rooms the living-room heater cannot reach")
    add("Services", "Ventilation, " + ("heat recovery" if p["vent"] == "hrv" else "natural"), 1, "set", c[p["vent"]], 20 if p["vent"] == "hrv" else 8, 60, "One system")
    if p["vent"] == "hrv" and sv["air"]:
        add("Services", "Ventilation ducts and grilles", sv["air"]["duct_m"], "m", 14, 0.45, 1, "Routes in the Ventilation view")
    add("Services", "Electrical points and cable", sv["points"], "pcs", c["el_point"], 1.1, 1.5, "Counted room by room")
    add("Services", "Distribution board and earthing", 1, "set", c["el_board"], 12, 15, "One")
    add("Services", "Solar panels", p["pv"], "kWp", c["pv"], 5, 60, "Chosen size", "later")
    add("Services", "Water and drain pipes", sv["pipe_m"] + sv["drain_m"], "m", c["pipe"], 0.6, 1, "Routes in the Water view")
    add("Services", "Sanitary fixtures", sv["fixtures"], "pcs", c["fixture"] * (0.45 if p["fixtures"] == "used" else 1), 4.4 if p["fixtures"] == "used" else 4, 25, "From the room list")
    add("Services", "Hot water tank", 1, "set", c["tank"], 5, 50, "One, {} litres".format(sv["tank_l"]))
    add("Services", "Water supply", 1, "set", c["w_" + p["water"]], 12, 0, "Connection or well")
    add("Services", "Sewerage", 1, "set", c["s_" + p["sewer"]], 20, 0, "Connection or treatment")

    # finishes
    wet = sv["wet_area"]
    fl = C["flooring"][p["floor_fin"]]
    add("Finishes", "Floor finish: " + fl["label"].lower().replace("osb", "OSB"), net - wet, "m²", fl["price"], fl["h"], 9, "Dry floor area", fin)
    if p["tiles"] == "shower":
        add("Finishes", "Tiles in the shower", 7, "m²", c["tile"], 1.7, 22, "Two shower walls and the floor", fin)
        add("Finishes", "Welded vinyl and wet-room paint", wet * 2.6, "m²", 17, 0.5, 3, "The rest of the wet rooms", fin)
    else:
        add("Finishes", "Tiles in wet rooms", wet * 3.2 * (1.06 if p["tiles"] == "seconds" else 1), "m²", c["tile"] * (0.5 if p["tiles"] == "seconds" else 1), 1.6 if p["tiles"] == "seconds" else 1.5, 22, "Wet floor area × 3.2 for floor and part of the walls", fin)
    add("Finishes", "Filling and painting", a["wall"] + a["ceiling"] + 2 * pa, "m²", c["wall"], 0.4, 0.5, "Walls, ceiling and both sides of interior walls", fin)
    add("Finishes", "Kitchen units", 1, "set", c["kitchen"] * dict(new=1, simple=.55, used=.35)[p["kitchen"]], dict(new=16, simple=10, used=22)[p["kitchen"]], 250, "One", fin)
    order = list(dict.fromkeys(i["group"] for i in out))
    return sorted(out, key=lambda i: order.index(i["group"]))


METHODS = {"site": "Stick-built on site", "panel": "Wall and floor panels", "module": "Room modules"}


def methods(p, s, rows, wall_kg):
    """Compare the three building methods on the same house."""
    now = [i for i in rows if i["stage"] == "now"]
    L, W, per = p["length"], p["width"], 2 * (p["length"] + p["width"])
    kg = sum(i["kg"] for i in now if "slab" not in i["name"].lower())
    hours = sum(i["hours"] for i in now)
    shift = sum(i["hours"] * i["prefab"] for i in now)
    pieces = sum(i["pieces"] for i in now)
    left = sum(i["pieces"] * (1 - i["prefab"]) for i in now)
    c, out = CAT["price"], []
    hi = max(s["wall_h"], s["high"] if s["mono"] else 0)
    pl = sum(math.ceil(x / p["panel_len"] - 1e-6) for x in (L, L, W, W))
    cass = 0 if p["foundation"] == "slab" else math.ceil(L / 2.4 - 1e-6)
    panel_kg = min(p["panel_len"], max(L, W)) * hi * wall_kg * 0.8
    cass_kg = 2.4 * W * 55 if cass else 0
    truss_kg = s["roof_m3"] * 460 / s["roof_count"]
    nm = math.ceil(L / 4.2 - 1e-6)
    beam_kg = 0 if not s["beam"] else min(L, 9) * s["beam"][0] * s["beam"][1] / 1e6 * 450
    for key in METHODS:
        if key == "site":
            f, n, lifts, big, bigname, work, crane, trucks = 0, pieces, s["roof_count"], max(truss_kg, beam_kg, 40), "ground beam" if beam_kg > truss_kg else "truss", 0, 0.5, math.ceil(kg / 9000) + 1
        elif key == "panel":
            f, lifts = 0.75, pl + cass + s["roof_count"]
            n, big, bigname, work, crane = left + pl + cass, max(panel_kg, cass_kg), "wall panel" if panel_kg >= cass_kg else "floor cassette", shift * f * 0.75, math.ceil(lifts / 22), 
            trucks = math.ceil(max((pl * 0.32 + cass * 0.35 + s["roof_count"] * 0.05) / 2.3, kg * 0.6 / 14000)) + 1
        else:
            extra = 0.35 * sum(i["hours"] for i in now if i["group"] in ("Services", "Openings", "Roof", "Interior walls") and i["prefab"] < .7)
            f, lifts = 0.95, nm + (0 if s["mono"] else s["roof_count"])
            n, big, bigname, work, crane, trucks = left * 0.6 + nm, kg / nm * 0.85, "module", (shift * f + extra) * 0.75, max(1, math.ceil(nm / 5)), nm + 1
        moved = shift * f + (extra if key == "module" else 0)
        site = hours - moved
        labour = (site + work) * p["rate"]
        overhead = work * 14                                         # workshop rent, machines and handling
        move = crane * c["crane_day"] * (1.8 if key == "module" else 1) + trucks * 2 * p["distance"] * c["truck_km"] * (2.2 if key == "module" else 1)
        note = ""
        if key == "module" and W > 12:
            note = "Too long for a normal trailer."
        elif key == "module":
            note = "Modules of {:.1f} × {:.1f} m need a wide-load permit.".format(L / nm, W)
        elif key == "panel" and big > 1500:
            note = "Heavy pieces need a larger crane or shorter panels."
        elif key == "site":
            note = "Everything can be carried by hand except trusses and beams."
        out.append(dict(key=key, name=METHODS[key], pieces=round(n), lifts=lifts, heaviest=round(big), heaviest_name=bigname, site_hours=round(site), shop_hours=round(work),
                        weeks=round(site / (p["crew"] * 40), 1), crane_days=crane, trucks=trucks, transport=round(move), labour=round(labour), overhead=round(overhead),
                        extra=round(labour + overhead + move), note=note,
                        how="Workshop takes over {:.0f} h of the {:.0f} h total and does them 25 % faster. Workshop costs €14 an hour on top of labour. Crane €{} a day, trucks €{} a km both ways.".format(moved, hours, c["crane_day"], c["truck_km"])))
    return out, round(kg)


def details(p, s, rows, segs, doors, openings):
    """Joints by type: how many times each repeats and which drawing it needs."""
    studs = sum(m[0] in ("stud", "jack", "cripple") for w in s["walls"].values() for m in w)
    opens = sum(len(o) for o in openings.values())
    wins = sum(o[3] == "window" for v in openings.values() for o in v)
    sizes = len({(o[1], o[2], o[3]) for v in openings.values() for o in v})
    per = 2 * (p["length"] + p["width"])
    slab, piles = p["foundation"] == "slab", p["foundation"] == "piles"
    rows_ = [("Wall corner", 4, "pcs", 1, "Four outside corners"), ("Wall to foundation or floor edge", per, "m", 2, "Perimeter; one drawing for long walls, one for gables"),
             ("Wall to roof at the eaves", 2 * p["length"], "m", 1, "Two long sides"), ("Wall to roof at the gable", 2 * p["width"], "m", 1, "Two gables"),
             ("Window head, sill and jamb", wins, "pcs", 3, "Every window; {} opening sizes in total".format(sizes)), ("Entrance door threshold and frame", 1, "pcs", 2, "One door"),
             ("Stud to plate", 2 * studs, "joints", 1, "Two ends of {} studs, jacks and cripples".format(studs)), ("Lintel bearing", 2 * opens, "joints", 1, "Two ends of each lintel"),
             ("{} to wall tie".format("Rafter" if s["mono"] else "Truss"), 2 * s["roof_count"], "joints", 1, "Both ends; uplift {:.1f} kN each".format(s["uplift_tie"])),
             ("Interior wall junctions", 2 * len(segs), "pcs", 2, "Both ends of {} straight walls".format(len(segs))), ("Interior wall to ceiling and floor", sum(abs(q[2] - q[0]) + abs(q[3] - q[1]) for q in segs), "m", 1, "Interior wall length"),
             ("Bracing hold-down", sum(w["holddowns"] for w in s["brace"].values()), "joints", 1, "Ends of braced wall pieces that try to lift"),
             ("Pipe and cable openings in the airtight layer", 8 + (2 if p["vent"] == "hrv" else 5), "pcs", 2, "Allowance for water, sewer, power, data and vents")]
    if not slab:
        rows_ += [("Ground beam to " + ("pile head" if piles else "pad"), len(s["supports"]), "joints", 1, "Every support"), ("Joist to ground beam", s["joists"] * len(s["lines"]), "joints", 1, "{} joists × {} beams".format(s["joists"], len(s["lines"])))]
    out = [dict(name=n, count=round(c), unit=u, drawings=d, how=h) for n, c, u, d, h in rows_ if c > 0]
    joints = sum(d["count"] for d in out if d["unit"] in ("joints", "pcs"))
    osb = next((i["qty"] for i in rows if i["name"].startswith("OSB")), 0)
    nail = min((w["nail"] for w in s["brace"].values() if w["nail"]), default=150)
    nails = round((osb * (2.6 / (nail / 1000)) + osb * 1.2 / 0.3 + studs * 6 + s["joists"] * len(s["lines"]) * 4) / 100) * 100
    return dict(rows=out, joints=joints, drawings=sum(d["drawings"] for d in out), nails=nails, nails_how="Sheet edges every {} mm, sheet middle every 300 mm, 6 a stud and 4 a joist support".format(nail))
