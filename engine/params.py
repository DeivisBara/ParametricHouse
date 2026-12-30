"""Every input of the concept model. The settings panel is generated from SCHEMA."""
from . import soil, truss, variants
from .structure import CAT


def num(key, label, group, default, lo, hi, step, unit="", how=""):
    return dict(key=key, label=label, group=group, type="range", default=default, min=lo, max=hi, step=step, unit=unit, how=how)


def opt(key, label, group, default, options, how=""):
    pairs = [(k, v["label"]) for k, v in CAT[options].items()] if isinstance(options, str) else options
    return dict(key=key, label=label, group=group, type="select", default=default, options=[dict(value=v, label=l) for v, l in pairs], how=how)


YN = [("auto", "Automatic"), ("yes", "Yes"), ("no", "No")]
SCHEMA = [
    num("length", "Length of frame", "Size", 12.0, 5.4, 18.0, 0.6, "m", "Steps of 600 mm keep studs, sheets and trusses on one grid."),
    num("width", "Width of frame", "Size", 7.2, 4.8, 10.8, 0.6, "m", "Also the truss span."),
    num("height", "Clear room height", "Size", 2.5, 2.5, 3.0, 0.05, "m", "LBN 200-21 asks for at least 2.5 m in living rooms."),

    num("snow", "Snow load on the ground", "Site", 1.25, 1.0, 2.5, 0.05, "kN/m²", "Characteristic value. 1.25 is used in Riga projects; take yours from the Latvian national annex."),
    opt("wind", "Basic wind speed", "Site", 24, [(21, "21 m/s"), (24, "24 m/s"), (27, "27 m/s")], "The three Latvian zones: 21 inland, 24 near the Gulf of Riga, 27 on the Baltic coast."),
    opt("terrain", "Surroundings", "Site", "III", [("II", "Open fields"), ("III", "Village, suburb or forest")], "Terrain category II or III of EN 1991-1-4."),
    opt("facing", "Entrance side faces", "Site", 0, [(0, "North"), (45, "North-east"), (90, "East"), (135, "South-east"), (180, "South"), (225, "South-west"), (270, "West"), (315, "North-west")], "Turns the whole house. It changes sun in the rooms, solar heat and daylight."),
    opt("soil", "Soil", "Site", "till", [(k, v["label"]) for k, v in soil.SOILS.items()], "The Latvian climate regulation counts 56 % of soils as clayey, 36 % as sandy and 8 % as peaty. A soil survey must confirm yours."),
    opt("cap_mode", "Pile or pad capacity", "Site", "calc", [("calc", "Calculated from the soil"), ("own", "My own value")], "Eurocode 7, Design Approach 2, which Latvia uses for piles."),
    num("support_cap", "Own capacity value", "Site", 25, 5, 80, 1, "kN", "Used only with “My own value”, for example from a pile load test."),

    num("bedrooms", "Bedrooms", "Rooms", 2, 0, 4, 1),
    opt("utility", "Utility room", "Rooms", "yes", [("yes", "Yes"), ("no", "No")]),
    opt("wc", "Second toilet", "Rooms", "auto", YN, "Automatic adds one from three bedrooms."),
    opt("store", "Storage room", "Rooms", "auto", YN, "Automatic adds one when the inside area passes 75 m²."),
    num("t_day", "Living and kitchen target", "Rooms", 30, 18, 50, 1, "m²", "Kitchen about 9, dining about 7 and seating about 14 m²."),
    num("t_master", "Main bedroom target", "Rooms", 13, 9, 18, 0.5, "m²", "Double bed, wardrobe and 0.7 m to walk around it."),
    num("t_bed", "Other bedroom target", "Rooms", 10, 7, 14, 0.5, "m²", "Single bed, desk and wardrobe."),
    num("t_bath", "Bathroom target", "Rooms", 5.5, 3.5, 9, 0.5, "m²", "Shower, basin, toilet and room to turn. Add about 1.5 m² for a bath."),

    num("w_wet", "Short pipes", "Room plan priorities", 7, 0, 10, 1, "", "Keeps kitchen, bathroom, toilet and utility together. A drain longer than 6 m always counts against a plan."),
    num("w_walls", "Fewer interior walls", "Room plan priorities", 5, 0, 10, 1, "", "Reduces wall length and the number of separate straight walls."),
    num("w_walk", "Shorter walks", "Room plan priorities", 5, 0, 10, 1, "", "Shortens the way from bedrooms to the bathroom and living space."),
    num("w_entry", "Kitchen and bathroom near entrance", "Room plan priorities", 5, 0, 10, 1),

    opt("stud", "Stud", "Outside walls", 195, [(145, "45 × 145"), (195, "45 × 195"), (245, "45 × 245")], "The insulation between the studs always fills this depth."),
    opt("stud_spacing", "Stud spacing", "Outside walls", 600, [(400, "400 mm"), (600, "600 mm")]),
    opt("ins", "Insulation between studs", "Outside walls", "mineral", "insulation", "Its thickness follows the stud depth. Floor and roof have their own setting."),
    opt("outer", "Extra layer outside the studs", "Outside walls", "mw50", "outer", "A separate board across the outside of the studs. It covers the cold bridge that every stud makes."),
    opt("bracing", "Wind bracing", "Outside walls", "osb_in", [("osb_in", "Full OSB sheet inside the studs"), ("osb_out", "Full OSB sheet outside the studs"), ("corner", "OSB only at the corners"), ("strap", "Steel cross straps at the corners")], "A full sheet turns the whole wall into a stiff plate. Corner bracing leaves the force in short, highly loaded pieces."),
    opt("vapour", "Vapour barrier", "Outside walls", "pe", "vapour"),
    opt("cavity", "Service cavity", "Outside walls", "45", [("0", "None"), ("45", "45 mm, empty"), ("45i", "45 mm, insulated")], "Cables and pipes run here without piercing the vapour barrier."),
    opt("inner", "Inside lining", "Outside walls", "gypsum", "inner"),
    opt("barrier", "Wind barrier", "Outside walls", "membrane", "windbarrier"),
    opt("gap", "Ventilation gap", "Outside walls", 25, [(25, "25 mm"), (45, "45 mm")]),
    opt("cladding", "Cladding", "Outside walls", "timber", "cladding"),

    opt("partition", "Construction", "Interior walls", "t70", "partition"),
    opt("int_brace", "Help against wind", "Interior walls", "yes", [("yes", "Yes, boards nailed as bracing"), ("no", "No, outside walls only")], "On a concrete slab, interior walls can take up to a third of the wind if they are fixed to the floor and to a stiff ceiling. On beams and piles the floor gives way under them, so the hand check leaves them out; the 3D calculation shows what they really take."),
    opt("part_ins", "Sound insulation", "Interior walls", "yes", [("yes", "50 mm mineral wool"), ("no", "None")]),

    opt("roof", "Roof type", "Roof", "gable", [("gable", "Gable, prefabricated trusses"), ("mono", "Single slope, rafters")]),
    opt("truss", "Truss shape", "Roof", "fink", [(k, v["label"]) for k, v in truss.KINDS.items()], "Only for gable roofs. All are standard shapes that a truss maker can press. " + " ".join(v["label"].split(",")[0] + ": " + v["note"] for v in truss.KINDS.values())),
    opt("rafter_type", "Rafter", "Roof", "solid", [("solid", "Solid timber"), ("ijoist", "I-beam, veneer flanges and board web")], "Only for single-slope roofs. An I-beam is lighter, spans further and lets less heat through, but costs more a metre and must not be notched."),
    opt("roof_brace", "Roof bracing", "Roof", "strap", [("strap", "Crossed steel straps and battens"), ("deck", "OSB sheets on the rafters")], "Stops the rafters from buckling sideways and takes the wind on the gables. Bitumen shingle always needs the sheets."),
    opt("ceil_sheet", "Ceiling sheet", "Roof", "gypsum", [("gypsum", "Gypsum board, screwed at 200 mm"), ("osb", "OSB 12 mm under the trusses, then gypsum")], "The ceiling hands wind from the long walls to the end walls."),
    num("pitch", "Pitch", "Roof", 22, 5, 45, 1, "°"),
    opt("roofing", "Covering", "Roof", "metal", "roofing"),
    opt("roof_spacing", "Truss or rafter spacing", "Roof", 600, [(600, "600 mm"), (900, "900 mm"), (1200, "1200 mm")]),
    opt("roof_ins", "Insulation", "Roof", 300, [(150, "150 mm"), (200, "200 mm"), (250, "250 mm"), (300, "300 mm"), (350, "350 mm"), (400, "400 mm"), (450, "450 mm"), (500, "500 mm")],
        "With trusses this is loose fill on the ceiling. With rafters it is limited to the rafter depth plus a 95 mm cross layer."),
    opt("ins_roof", "Insulation material", "Roof", "mineral", "insulation"),
    num("overhang", "Eaves overhang", "Roof", 0.4, 0.0, 1.0, 0.1, "m"),

    num("glazing", "Window area to floor area", "Windows", 16, 10, 35, 1, "%", "LBN 200-21 asks for at least 1:8 (12.5 %) in living rooms and kitchens."),
    opt("win_size", "Window height", "Windows", "h12", [("h12", "Standard, 1190 mm"), ("h15", "Large, 1490 mm"), ("floor_day", "To the floor in the living room, 2090 mm"), ("floor_all", "To the floor in all rooms, 2090 mm")], "Widths come from a common ready-made series: 590, 890, 1190, 1490 and 1790 mm. All heads line up at 2.1 m."),
    opt("window", "Glazing", "Windows", "triple", "window"),

    opt("foundation", "Type", "Floor and foundation", "piles", [("piles", "Screw piles"), ("pads", "Concrete pads"), ("slab", "Insulated concrete slab")]),
    opt("pile_type", "Screw pile", "Floor and foundation", "89", [(k, v["label"]) for k, v in soil.PILES.items()]),
    opt("pad_size", "Pad size", "Floor and foundation", 0.5, [(0.4, "0.4 × 0.4 m"), (0.5, "0.5 × 0.5 m"), (0.6, "0.6 × 0.6 m"), (0.8, "0.8 × 0.8 m")]),
    opt("pile_len", "Pile length", "Floor and foundation", 2, [(2, "2 m"), (3, "3 m"), (4, "4 m")], "2 m suits firm or sandy soil, 3 m soft soil, 4 m peat."),
    opt("max_joist", "Longest joist span", "Floor and foundation", 3.6, [(2.4, "2.4 m"), (3.0, "3.0 m"), (3.6, "3.6 m"), (4.2, "4.2 m"), (4.8, "4.8 m")], "Sets how many lines of ground beams are needed."),
    opt("joist_level", "Joists and ground beams", "Floor and foundation", "over", [("over", "Joists rest on the beams"), ("flush", "Joists hang between the beams")], "Resting is faster and needs no hangers. Hanging lowers the house by the joist depth and stops the joists from rolling, but needs a hanger at every joist end."),
    opt("ins_floor", "Insulation between joists", "Floor and foundation", "mineral", "insulation", "It fills the joist depth."),
    opt("floor_zone", "Dry zone for later warm floors", "Floor and foundation", "none", [("none", "None"), ("ready", "30 mm grooved boards under a loose floor")], "Lets you press heating pipes into the floor years later without breaking anything. Raises the floor by 30 mm; the walls grow with it."),
    opt("under", "Extra layer under the joists or slab", "Floor and foundation", 50, [(0, "None"), (50, "50 mm"), (100, "100 mm")], "The insulation between joists fills their depth. A slab always has 200 mm."),

    opt("heating", "Heat source", "Heating and ventilation", "airair", "heating"),
    opt("emit", "Heat in the rooms", "Heating and ventilation", "floor", [("floor", "Warm floors"), ("rad", "Radiators")], "Only for the air-to-water heat pump. The other sources heat the living room directly and need electric panels in closed rooms."),
    num("rh", "Indoor humidity in winter", "Heating and ventilation", 50, 30, 70, 5, "%", "Used for the dew point. 50 % is the usual design value; a well aired house in winter has 30 to 45 %."),
    num("cold", "Outdoor temperature for the dew point", "Heating and ventilation", -5, -25, 5, 1, "°C", "−5 °C is the usual value for a whole winter."),
    opt("vent", "Ventilation", "Heating and ventilation", "natural", [("natural", "Natural"), ("hrv", "Mechanical, heat recovery")]),
    opt("cooking", "Cooking", "Electricity", "electric", [("electric", "Electric"), ("gas", "Bottled gas")]),
    num("pv", "Solar panels", "Electricity", 0, 0, 12, 1, "kWp"),
    opt("water", "Supply", "Water and sewerage", "central", [("central", "Mains connection"), ("well", "Own well")]),
    opt("sewer", "Sewerage", "Water and sewerage", "central", [("central", "Mains connection"), ("bio", "Biological treatment unit"), ("septic", "Septic tank")]),

    opt("method", "Building method", "Construction and cost", "site", [("site", "Stick-built on site"), ("panel", "Prefabricated wall and floor panels"), ("module", "Prefabricated room modules")]),
    num("panel_len", "Longest wall panel", "Construction and cost", 6.0, 2.4, 12.0, 0.6, "m", "Longer panels mean fewer lifts but heavier ones."),
    num("distance", "Distance from workshop", "Construction and cost", 80, 10, 300, 10, "km"),
    num("rate", "Labour rate", "Construction and cost", 25, 0, 45, 1, "€/h", "What a contractor charges, before VAT. Set 0 to see the cost of building with your own hands."),
    num("crew", "Crew", "Construction and cost", 3, 1, 6, 1, "people"),
    opt("fire", "Fire target for the frame", "Construction and cost", 30, [(0, "None"), (15, "15 minutes"), (30, "30 minutes"), (60, "60 minutes")], "Latvian LBN 201-15 sets no fire resistance for the frame of a class U3 building, the usual class of a small timber house. 30 minutes is a sensible own target: time to wake up and leave."),
    opt("floor_fin", "Floor finish", "Construction and cost", "parquet", "flooring"),
    opt("tiles", "Tiles in wet rooms", "Construction and cost", "all", [("all", "New tiles, floor and part of the walls"), ("seconds", "Second-grade tiles, same area"), ("shower", "Tiles in the shower only, vinyl elsewhere")]),
    opt("fixtures", "Toilet, basins, sinks", "Construction and cost", "new", [("new", "New"), ("used", "Used, with new seals")]),
    opt("kitchen", "Kitchen", "Construction and cost", "new", [("new", "New"), ("simple", "Simple, base cabinets only"), ("used", "Used, new worktop")]),
    opt("doors", "Interior doors", "Construction and cost", "new", [("new", "New"), ("used", "Used")]),
    opt("finish", "Interior finishes", "Construction and cost", "later", [("later", "Add later"), ("now", "Include now")]),

    *variants.settings(opt),
]
BY = {f["key"]: f for f in SCHEMA}
DEFAULTS = {f["key"]: f["default"] for f in SCHEMA}


def clean(raw):
    """Fill gaps, cast to the right type and clamp to the allowed range."""
    out = {}
    for f in SCHEMA:
        v = (raw or {}).get(f["key"], f["default"])
        if f["type"] == "range":
            try:
                v = min(f["max"], max(f["min"], float(v)))
            except (TypeError, ValueError):
                v = f["default"]
            v = int(round(v)) if isinstance(f["default"], int) and isinstance(f["step"], int) else round(v, 3)
        else:
            v = next((o["value"] for o in f["options"] if str(o["value"]) == str(v)), f["default"])
        out[f["key"]] = v
    return out
