"""Settings in, plain dictionary out. compute(), influence(), ranking() and smallest() are all the interface uses."""
import json, math
from . import checks, climate, comfort, energy, fem, fire, furnish, modular, schedule, envelope, joints, layout, moisture, quantities, structure, systems, variants
from .params import BY, SCHEMA, clean
from .structure import CAT

FAMILY = {"open": "Rooms at the ends", "row": "Rooms along the back", "hall": "Rooms along a hall"}
GROUP1_FOOTPRINT, NOTE_LIMIT = 60, 200
SITE_COST, RESERVE, VAT = 0.08, 0.10, 0.21
TARGET_KEY = {"day": "t_day", "master": "t_master", "bed": "t_bed", "bath": "t_bath"}


def inside(p, layers):
    """Thickness from the outer face of the studs to the room."""
    t = 0.0
    for l in layers["wall"]:
        t += l["mm"] / 1000
        if l["key"] == "stud":
            break
    return round(t, 4)


def get_plans(p, li, wi, thick):
    extra = layout.services(p["bedrooms"], p["utility"], p["wc"], p["store"], li * wi)
    return layout.plan(li, wi, p["bedrooms"], extra, (p["w_wet"], p["w_walls"], p["w_walk"], p["w_entry"]), (p["t_day"], p["t_master"], p["t_bed"], p["t_bath"]), thick,
                       p["heating"] in ("airair", "stove", "combo"))


def compute(raw=None, choice=0):
    p = clean(raw)
    L, W = p["length"], p["width"]
    layers = envelope.assemblies(p)
    t = inside(p, layers)
    q = CAT["partition"][p["partition"]]
    thick = round((q["core"] + 2 * q["board"]) / 1000, 4)
    li, wi = round(L - 2 * t, 3), round(W - 2 * t, 3)
    tried, plans = get_plans(p, li, wi, thick)
    warnings, rooms, segs, doors, wins, kit, info = [], [], [], [], [], None, {}
    choice = min(max(0, int(choice)), max(0, len(plans) - 1))
    if plans:
        _, sig, rooms, xw, info = plans[choice]
        segs, doors = layout.partitions(rooms, li, wi), layout.doors(rooms, sig[0], xw)
        kit = layout.kitchen_rect(rooms[-1], xw, rooms, wi)
        wins = layout.windows(rooms, li, wi, p["glazing"] / 100, p["win_size"], kit)
    else:
        warnings.append("No room plan fits these sizes. Make the house larger or remove a room.")
        wins = [("S", li / 2, 1.0, 2.1, "door")]
    openings = {k: [(c + t, w, h, kind) for wall, c, w, h, kind in wins if wall == k] for k in "SNEW"}
    part_len = sum(abs(a[2] - a[0]) + abs(a[3] - a[1]) for a in segs)
    inn, clad, bar = CAT["inner"][p["inner"]], CAT["cladding"][p["cladding"]], CAT["windbarrier"][p["barrier"]]
    wall_kg = inn["kg"] + clad["kg"] + bar["kg"] + (7.5 if p["bracing"] in ("osb_in", "osb_out") else 0) + p["stud"] / 1000 * (0.17 * 460 + CAT["insulation"][p["ins"]]["kg"]) + CAT["outer"][p["outer"]]["mm"] * 0.05 + 4
    s = structure.build(p, openings, wall_kg, part_len * p["height"] * q["kg"] / (li * wi), segs, doors)
    warnings += s.pop("warnings")
    if s["joist"] or s["rafter"]:
        layers = envelope.assemblies(p, (s["joist"] or (0, 195))[1], (s["rafter"] or (0, 245))[1])

    win_area = sum(w * h for _, _, w, h, k in wins if k == "window")
    door_area = sum(w * h for _, _, w, h, k in wins if k == "door")
    net = li * wi - part_len * thick
    skin = 0.0
    for l in reversed(layers["wall"]):                               # everything outside the studs
        if l["key"] == "stud":
            break
        skin += l["mm"] / 1000
    footprint = (L + 2 * skin) * (W + 2 * skin)
    area = dict(wall=s["wall_gross"] - win_area - door_area + 2 * (L + W) * 0.25, ceiling=L * W / (math.cos(math.radians(p["pitch"])) if s["mono"] else 1), floor=L * W,
                window=win_area, door=door_area, perimeter=2 * (L + W), opening_edge=sum(2 * (w + h) for _, _, w, h, _ in wins), net=net, volume=net * (p["height"] + (s["rise"] / 2 if s["mono"] else 0)))
    e = envelope.build(p, area, layers, wins)
    for k, name in (("wall", "Wall"), ("roof", "Roof"), ("floor", "Floor"), ("window", "Window")):
        if not e["ok"][k]:
            warnings.append("{} U-value {:.2f} is above the {:.2f} limit.".format(name, e["U"][k], e["limits"][k]))
    if e["vapour_ratio"] < 5:
        warnings.append("Moisture risk in the wall: the warm side is only {:.1f} times as vapour-tight as the cold side. A common rule asks for 5.".format(e["vapour_ratio"]))
    if p["vapour"] == "osb" and p["bracing"] != "osb_in":
        warnings.append("Taped OSB can only be the vapour barrier when the OSB is on the inside.")
    if q["stud"] == "block" and p["foundation"] != "slab":
        warnings.append("Block walls on a timber floor add weight and can crack as the joists bend. They suit a concrete slab.")
    if s["mono"] and p["roof_ins"] > s["rafter"][1] + 95:
        warnings.append("Only {} mm of roof insulation fits between these rafters and a 95 mm cross layer.".format(s["rafter"][1] + 95))

    room_out, need = [], 0
    for r in rooms:
        a, target = layout.net(r), layout.SPEC[r[0]][1] if r[0] in layout.SPEC else None
        if r[0] in TARGET_KEY:
            target = p[TARGET_KEY[r[0]]]
        need += target or 0
        room_out.append(dict(kind=r[0], name=layout.NAMES[r[0]], box=[round(v, 3) for v in r[1:]], area=round(a, 1), target=target, min=layout.SPEC[r[0]][0] if r[0] in layout.SPEC else None))
        if r[0] in ("day", "bed", "master"):
            faces = sum(w * h for wall, c, w, h, k in wins if k == "window" and (
                (wall in "SN" and r[1] <= c <= r[3] and (r[2] < .01 if wall == "S" else r[4] > wi - .01)) or
                (wall in "EW" and r[2] <= c <= r[4] and (r[1] < .01 if wall == "W" else r[3] > li - .01))))
            if faces < a / 8 - 0.05:
                warnings.append("{} has less window area than 1:8 of its floor.".format(layout.NAMES[r[0]]))
    hall = sum(r["area"] for r in room_out if r["kind"] == "hall")
    spare = sum(r["area"] for r in room_out) - need - hall
    if footprint <= GROUP1_FOOTPRINT:
        route = dict(name="Notification", detail="Group 1: single storey, footprint up to 60 m²")
    elif net <= NOTE_LIMIT:
        route = dict(name="Explanatory note", detail="Group 2: single-family house up to 200 m² in total")
    else:
        route = dict(name="Building permit", detail="Total area above 200 m²")

    loads = energy.room_loads(p, e, room_out, wins, li, wi, net) if rooms else []
    furniture, sink = furnish.furnish(room_out, kit, doors, wins, li, wi, any(r[0] == "util" for r in rooms)) if rooms else ([], None)
    nets = systems.build(p, room_out, furniture, sink, wins, loads, li, wi, e) if rooms else None
    light = energy.daylight(p, room_out, wins, li, wi)
    closed = sum(w for w, r in zip(loads, room_out) if r["kind"] != "day") / max(1, sum(loads))
    bill = energy.summary(p, e["months"], e, light, closed)
    if nets and nets["heat"]["shared"]:
        warnings.append("The {} heats only the living space. Closed bedrooms get small electric panels, which use three times as much power for the same heat.".format("stove" if p["heating"] == "stove" else "stove and heat pump" if p["heating"] == "combo" else "air-to-air heat pump"))
    if nets and nets["water"]["longest"] > 6:
        warnings.append("The longest drain is {} m and needs {:.0f} cm of fall. Choose a plan with the kitchen nearer the bathroom.".format(nets["water"]["longest"], nets["water"]["fall"]))
    damp = {k: moisture.profile(layers[k], 0.10 if k == "roof" else 0.17 if k == "floor" else 0.13, rh=p["rh"] / 100, cold=p["cold"]) for k in (("wall", "roof") if p["foundation"] == "slab" else ("wall", "roof", "floor"))}
    for k, d in damp.items():
        if d["wet"] > 0.05:
            warnings.append("Water can condense in the {}: about {} kg/m² in a winter, at: {}.".format(k, d["wet"], d["where"].lower()))
    cool = comfort.cooling(p, e, area, part_len * p["height"], loads, room_out) if rooms else None
    fresh = comfort.air(p, room_out, nets)
    tight = [r["name"].lower() + " (" + ", ".join(r["missing"]) + ")" for r in room_out if r["missing"]]
    if tight:
        warnings.append("Not everything fits: " + "; ".join(tight) + ".")
    sv = services(p, rooms, kit, net, e, nets, bill)
    conn = joints.build(p, s, segs, openings, t)
    rows = quantities.items(p, s, area, part_len, len(doors), sv, net, footprint, layers, conn)
    ways, weight = quantities.methods(p, s, rows, wall_kg)
    way = next(w for w in ways if w["key"] == p["method"])
    det = quantities.details(p, s, rows, segs, doors, openings)

    def total(stage, moving):
        mat = sum(i["cost"] for i in rows if i["stage"] == stage)
        lab = (way["labour"] + way["overhead"]) if stage == "now" else sum(i["hours"] for i in rows if i["stage"] == stage) * p["rate"]
        site = (mat + lab) * SITE_COST
        reserve = (mat + lab + site + moving) * RESERVE
        vat = (mat + lab + site + moving + reserve) * VAT
        return dict(materials=round(mat), labour=round(lab), transport=round(moving), site=round(site), reserve=round(reserve), vat=round(vat), total=round(mat + lab + site + moving + reserve + vat))
    now, later = total("now", way["transport"]), total("later", 0)

    def without_labour(stage, moving):
        mat = sum(i["cost"] for i in rows if i["stage"] == stage)
        return round((mat * (1 + SITE_COST) + moving) * (1 + RESERVE) * (1 + VAT))
    own_now, own_later = without_labour("now", way["transport"]), without_labour("later", 0)
    costs = dict(all=now["total"] + later["total"], own=own_now + own_later, shell=own_now)
    for w in ways:
        w["total"] = round(now["total"] + (w["extra"] - way["extra"] + SITE_COST * (w["labour"] + w["overhead"] - way["labour"] - way["overhead"])) * (1 + RESERVE) * (1 + VAT))
    count = lambda *kind: sum(1 for w in s["walls"].values() for m in w if m[0] in kind)
    s.update(stud_count=count("stud", "jack"), cripple_count=count("cripple"), support_count=len(s["supports"]))
    timber = sum(i["qty"] for i in rows if i["unit"] == "m³" and any(k in i["name"] for k in ("Studs", "Lintels", "Rafters", "Trusses", "beams", "joists")))

    how = dict(
        footprint="Outer face of the cladding: ({:.2f} + 2 × {:.3f}) × ({:.2f} + 2 × {:.3f}) m. Eaves are not counted here; ask the building authority if yours are deep.".format(L, skin, W, skin),
        net="Inside the outer walls {:.2f} × {:.2f} m, less {:.1f} m of interior wall {:.0f} mm thick".format(li, wi, part_len, thick * 1000),
        spare="Room areas {:.0f} m² minus the sum of your targets {:.0f} m² and hall {:.0f} m²".format(sum(r["area"] for r in room_out), need, hall),
        studs="Grid every {} mm + ends + one full stud and one jack at each side of {} openings. {} short cripples are extra.".format(p["stud_spacing"], sum(len(o) for o in openings.values()), s["cripple_count"]),
        roof="Length {:.1f} m / {:.1f} m spacing + 1".format(L, s["roof_spacing"]),
        supports="Total factored load {:.0f} kN on {} lines. Each line gets enough supports for pile capacity and beam span.".format(s["support_total"], len(s["lines"])) if s["lines"] else "The slab spreads the load",
        now="Materials {materials} + labour {labour} + transport and crane {transport} + site costs 8 % {site} + reserve 10 % {reserve} + VAT 21 % {vat}".format(**now),
        all="Now {} + later {}. Built by a contractor, with VAT, reserve and site costs".format(now["total"], later["total"]),
        own="Everything, but nobody is paid for work: materials, transport, site costs, reserve and VAT. Screw piles still include their installation",
        shell="As before, leaving out finishes, interior doors, kitchen and solar panels",
        later="Same method for the rows marked later",
        hours="Sum of hours in the materials table, {:.0f} on site and {:.0f} in the workshop".format(way["site_hours"], way["shop_hours"]),
        timber="Studs, plates, lintels, joists, ground beams and roof timber", weight="Sum of all rows for the first stage, without a slab")
    burn = fire.build(p, s, layers)
    if burn["warn"]:
        warnings.append("In a fire this may last less than {} minutes: {}.".format(p["fire"], ", ".join(burn["warn"])))
    calc = checks.build(p, s, footprint)
    if not any("overloaded" in w for w in warnings):                      # one line for each part or joint that the detailed checks refuse
        warnings += ["{} is overloaded: {}.".format(q["name"], max(q["verdict"], key=lambda v: v[3])[0]) for q in calc if q["use"] > 1.004]
    warnings += ["The joint “{}” is overloaded: {}.".format(j["name"], max(j["rows"], key=lambda v: v[4])[0]) for j in conn if j["use"] > 1.004]
    return dict(
        params=p, footprint=round(footprint, 1), net=round(net, 1), spare=round(spare, 1), route=route, warnings=warnings, how=how, timber=round(timber, 2), weight=weight,
        plan=dict(furniture=furniture, offset=t, thick=thick, skin=skin, rooms=room_out, kitchen=kit, partitions=segs, doors=doors, openings=openings, info=info, choice=choice, tried=tried,
                  options=[dict(name=FAMILY[o[1][0]], score=round(o[0], 2), **o[4]) for o in plans]),
        costs=costs, cool=cool, fresh=fresh, damp=damp, nets=nets, light=light, bill=bill, checks=calc, fire=burn, paths=checks.paths(p, s, area), joints=conn,
        sun=dict(dates=climate.DATES, paths=climate.PATHS),
        layers=layers, structure=s, envelope=e, services=sv, items=rows, now=now, later=later, methods=ways, details=det)


def services(p, rooms, kit, net, e, nets, bill):
    h = CAT["heating"][p["heating"]]
    people = p["bedrooms"] + 1
    n = nets or dict(water=dict(cold_m=0, hot_m=0, drain_m=0, fixtures=[], longest=0, fall=0), grid=dict(lights=[], sockets=[], circuits=[], main=16, together=0), air=None, heat=None)
    w, g = n["water"], n["grid"]
    rows = [("Heat source", h["label"], "Your choice"), ("Heat output on the coldest day", "{:.1f} kW".format(e["peak_kw"]), "Heat loss {:.0f} W/K × 41 K (20 °C inside, −21 °C outside)".format(e["H"])),
            ("Hot water tank", "{} l".format(max(80, 45 * people)), "45 l for each of {} people, at least 80".format(people)), ("Lights and sockets", "{} and {}".format(len(g["lights"]), len(g["sockets"])), "Counted room by room, see Electricity"),
            ("Circuits", len(g["circuits"]), "See Electricity"), ("Main fuse", "3 × {} A".format(g["main"]), "About {} kW used at the same time".format(g["together"])),
            ("Electricity a year", "{} kWh".format(bill["electricity"]), "Hot water {hot} + appliances {appliances} + lighting {lights} + heating".format(**bill)),
            ("Water use a day", "{} l".format(people * 100), "100 l a person"), ("Water points", len(w["fixtures"]), "See Water"), ("Cold and hot pipes", "{:.0f} m".format(w["cold_m"] + w["hot_m"]), "Routes in the Water view"),
            ("Longest drain", "{} m".format(w["longest"]), "Needs {:.0f} cm of fall at 2 cm a metre".format(w["fall"]))]
    return dict(rows=[dict(name=a, value=str(b), how=c) for a, b, c in rows], heating=h["label"], fuel=h["fuel"], tank_l=max(80, 45 * people), points=len(g["lights"]) + len(g["sockets"]) + 4, fixtures=len(w["fixtures"]),
                pipe_m=w["cold_m"] + w["hot_m"], drain_m=w["drain_m"], wet_area=sum(layout.net(r) for r in rooms if r[0] in layout.WET), heat=n["heat"], air=n["air"])


# ---- how settings influence results -------------------------------------------------------------------------------

NODES = [  # id, label, column, unit, value
    ("snowr", "Snow on roof", 1, "kN/m²", lambda r: r["structure"]["snow"]), ("roofd", "Roof weight", 1, "kN/m²", lambda r: r["structure"]["roof_dead"]),
    ("windp", "Wind pressure", 1, "kN/m²", lambda r: r["structure"]["qp"]), ("walld", "Wall weight", 1, "kN/m²", lambda r: r["structure"]["wall_dead"]),
    ("floorl", "Floor load", 1, "kN/m²", lambda r: r["structure"]["floor_load"]), ("size", "Floor area", 1, "m²", lambda r: r["net"]), ("inwall", "Interior walls", 1, "m", lambda r: r["plan"]["info"].get("wall_length", 0)),
    ("glass", "Window area", 1, "m²", lambda r: next(i["qty"] for i in r["items"] if i["name"].startswith("Windows,"))  if any(i["name"].startswith("Windows,") for i in r["items"]) else 0),
    ("roofm", "Roof timber", 2, "m³", lambda r: r["structure"]["roof_m3"]), ("stud", "Stud, used", 2, "%", lambda r: 100 * next(c["use"] for c in r["structure"]["checks"] if c["name"].startswith("Wall stud"))),
    ("brace", "Wind force in walls", 2, "kN", lambda r: max(b["force"] for b in r["structure"]["brace"].values())), ("load", "Load on the ground", 2, "kN", lambda r: r["structure"]["support_total"]),
    ("loss", "Heat loss", 2, "W/K", lambda r: r["envelope"]["H"]), ("joints", "Joints", 2, "pcs", lambda r: r["details"]["joints"]),
    ("sup", "Piles or pads", 3, "pcs", lambda r: r["structure"]["support_count"]), ("timber", "Timber", 3, "m³", lambda r: r["timber"]), ("weight", "Weight", 3, "t", lambda r: r["weight"] / 1000),
    ("mat", "Materials", 3, "€", lambda r: r["now"]["materials"] + r["later"]["materials"]), ("hours", "Site hours", 3, "h", lambda r: next(m for m in r["methods"] if m["key"] == r["params"]["method"])["site_hours"]),
    ("heat", "Heating need", 4, "kWh/m²", lambda r: r["envelope"]["heat_m2"]), ("cost", "Total cost", 4, "€", lambda r: r["costs"]["all"])]
EDGES = [("snowr", "roofm"), ("snowr", "stud"), ("snowr", "load"), ("roofd", "roofm"), ("roofd", "stud"), ("roofd", "load"), ("windp", "stud"), ("windp", "brace"), ("walld", "load"), ("floorl", "load"),
         ("size", "roofm"), ("size", "load"), ("size", "loss"), ("size", "brace"), ("size", "joints"), ("inwall", "floorl"), ("inwall", "joints"), ("inwall", "mat"), ("glass", "loss"), ("glass", "brace"), ("glass", "joints"), ("glass", "mat"),
         ("roofm", "timber"), ("load", "sup"), ("loss", "heat"), ("joints", "hours"), ("sup", "mat"), ("timber", "mat"), ("timber", "weight"), ("timber", "hours"), ("brace", "hours"), ("walld", "weight"), ("roofd", "weight"),
         ("mat", "cost"), ("hours", "cost")]


def step_value(key, value):
    """The next sensible value to try: about a tenth of the range, or the next option."""
    f = BY[key]
    if f["type"] == "select":
        vals = [o["value"] for o in f["options"]]
        return vals[(vals.index(value) + 1) % len(vals)]
    st = max(f["step"], round((f["max"] - f["min"]) / 10 / f["step"]) * f["step"])
    v = value + st if value + st <= f["max"] + 1e-9 else value - st
    return round(v, 3)


def moved(p, key, new):
    """Settings with one change. A single-slope roof also needs its own usual pitch, as in the interface."""
    return {**p, key: new, **(dict(pitch=8 if new == "mono" else 22) if key == "roof" else {})}


def shift(a, b):
    return 0 if abs(b - a) < 1e-9 else 100 * (b - a) / a if a else 100


def influence(raw, key, choice=0, to=None):
    p = clean(raw)
    a = compute(p, choice)
    new = to if to is not None else step_value(key, p[key])
    b = compute(moved(p, key, new), choice)
    nodes = [dict(id=i, label=l, col=c, unit=u, before=round(f(a), 2), after=round(f(b), 2), change=round(shift(f(a), f(b)), 1)) for i, l, c, u, f in NODES]
    return dict(key=key, before=p[key], after=b["params"][key], nodes=nodes, edges=EDGES)


def ranking(raw, keys, target, choice=0):
    """Change of one result for one step of each setting."""
    p, f = clean(raw), next(n[4] for n in NODES if n[0] == target)
    base = f(compute(p, choice))
    out = []
    for k in keys:
        new = step_value(k, p[k])
        out.append(dict(key=k, before=p[k], after=new, diff=round(f(compute(moved(p, k, new), choice)) - base, 1)))
    return out


def smallest(raw):
    """Smallest frame on the 600 mm grid where every room reaches 90 % of its target (living 85 %)."""
    p = clean(raw)
    q = CAT["partition"][p["partition"]]
    thick, t = round((q["core"] + 2 * q["board"]) / 1000, 4), inside(p, envelope.assemblies(p))
    sizes = sorted((round(l * .6 * w * .6, 3), round(abs(l - 1.5 * w), 1), round(l * .6, 1), round(w * .6, 1)) for l in range(9, 31) for w in range(8, 19) if l >= w)
    for _, _, l, w in sizes:
        for i, o in enumerate(get_plans(p, round(l - 2 * t, 3), round(w - 2 * t, 3), thick)[1]):
            if all(layout.net(r) >= (0.85 if r[0] == "day" else 0.9) * p[TARGET_KEY[r[0]]] for r in o[2] if r[0] in TARGET_KEY):
                return dict(length=l, width=w, choice=i)
    return None


def compare(r, id, choice=0):
    """Every way to make one joint in this house: does it hold, and what does the whole house cost with it?"""
    p, s, out = r["params"], r["structure"], []
    for w in variants.WAYS[id]:
        row = dict(key=w[0], name=variants.label(id, w, p), apart=w[3], note=w[4], fits=variants.fits(w[2], p, s), set={variants.KEY[id]: w[0]})
        if not row["fits"]:
            out.append({**row, "why": variants.WHY_NOT[w[2]]})
            continue
        q = compute({**p, variants.KEY[id]: w[0]}, choice)
        j = next((j for j in q["joints"] if j["id"] == id), None)
        if not j:
            return []
        worst = max((x for x in j["rows"] if x[4] > 1 or not x[3].startswith("at least")), key=lambda x: x[4], default=["", "", "", "", 0])
        frame = max((b["use"] for b in q["structure"]["brace"].values()), default=0) if id in ("sheet_edge", "strap") else q["structure"]["stay"]["use"] if id == "roof_brace" else 0      # these also decide the bracing of the whole wall or roof
        inside_ = q["structure"]["inner_use"] if id == "sheet_edge" else 0
        use = max(j["use"], frame, inside_)
        row.update(use=round(use, 3), worst="Interior walls: they take more wind when the outside boards slip more" if inside_ > max(frame, j["use"]) else "Bracing of the whole wall" if frame > j["use"] and id != "roof_brace" else worst[0], holds=use <= 1.004, each=j["each"], hours=round(j["hours"], 3), unit=j.get("unit_cost") or "joint", count=j["count"], diff=q["costs"]["all"] - r["costs"]["all"], own=q["costs"]["own"] - r["costs"]["own"],
                   chosen=next(x["way"] for x in r["joints"] if x["id"] == id) == w[0], extra="nails every {} mm".format(min(b["nail"] for b in q["structure"]["brace"].values() if b["nail"])) if id == "sheet_edge" else "{} strap{} in each place".format(max(b["straps"] for b in q["structure"]["brace"].values()), "s" if max(b["straps"] for b in q["structure"]["brace"].values()) > 1 else "") if id == "strap" else "")
        out.append(row)
    return out


def more(raw, what, choice=0):
    """Heavier results that only one view needs."""
    r = compute(raw, choice)
    p = r["params"]
    if what.startswith("joint:"):
        return compare(r, what[6:], choice)
    if what == "fem":
        return fem.build(p, r["structure"], r["plan"])
    if what == "schedule":
        return schedule.build(p, r["structure"], r["items"])
    if what == "savings":
        return dict(ideas=modular.ideas(p, r["costs"]["all"], lambda q: compute(q, choice)["costs"]["all"]), parts=modular.parts(p, r["structure"], r["items"], r["net"]), keep=modular.KEEP, used=modular.USED,
                    diy=[dict(name=i["name"], hours=round(i["hours"]), save=round(i["hours"] * p["rate"] * (1 + SITE_COST) * (1 + RESERVE) * (1 + VAT))) for i in sorted(r["items"], key=lambda i: -i["hours"]) if any(w in i["name"] for w in ("painting", "Insulation", "insulation", "Floor finish", "Inside lining", "Cladding", "Service cavity"))][:6])
    return comfort.light_map(p, r["plan"]["rooms"], r["plan"]["openings"], r["plan"]["offset"], 0)


def call(name, args):
    return json.dumps(dict(more=more, compute=compute, influence=influence, ranking=ranking, smallest=smallest)[name](*json.loads(args)))
