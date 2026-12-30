"""Cheaper choices, second-hand parts and how easily each part of the house can be replaced later."""

HOWTO = {"easy": "Easy, one room at a time", "medium": "Some work, no damage to other parts", "hard": "Hard, other layers must come off"}
# id, title, settings to change, effort to upgrade later, why it is safe, how to upgrade
IDEAS = [
    ("floor_osb", "Sanded and lacquered OSB as the floor", dict(floor_fin="osb"), "easy", "The structural floor board is there anyway. Two coats of hard oil or floor lacquer make it washable.", "Click boards go straight on top. Leave 15 mm under the doors now."),
    ("floor_lam", "Laminate instead of parquet", dict(floor_fin="laminate"), "easy", "Floating click floor on a thin underlay, 10 to 15 years.", "Lift the skirting boards and click it apart."),
    ("tiles_small", "Tiles only in the shower corner, vinyl elsewhere", dict(tiles="shower"), "medium", "The waterproof layer behind matters, not the tile. Welded vinyl is a full wet-room floor.", "Tiles can go on the primed board later."),
    ("tiles_second", "Second-grade or leftover tiles", dict(tiles="seconds"), "hard", "Marks and shade differences are only cosmetic. Refuse warped or cracked tiles.", "Tiles are hard to remove, so choose a colour you can live with."),
    ("wc", "Used toilet, basins and sinks", dict(fixtures="used"), "easy", "Ceramic and steel last for decades. Standard sizes connect to the same pipes.", "Two bolts and one hose for each."),
    ("kitchen_used", "Used kitchen", dict(kitchen="used"), "easy", "Cabinets are 600 mm modules. Buy a new worktop if the old one is cut wrong.", "Hang cabinets on a rail, so they lift off."),
    ("kitchen_simple", "Simple new kitchen, open shelves instead of wall cabinets", dict(kitchen="simple"), "easy", "Base cabinets, sink and worktop first.", "Add wall cabinets to the same rail."),
    ("doors", "Used interior doors", dict(doors="used"), "easy", "Common sizes 800 and 900 mm. Collect them before framing, so the openings fit.", "Hang a new leaf or replace the frame."),
    ("clad_board", "Rough-sawn boards, untreated, instead of planed cladding", dict(cladding="rough"), "medium", "The ventilation gap and wind barrier keep the wall dry. Spruce or larch turns grey but lasts if water runs off.", "Fix with visible screws. Take boards off wall by wall; the battens stay."),
    ("clad_metal", "Metal profile sheets on the outside", dict(cladding="metal"), "medium", "Quick to fix and needs no paint.", "Unscrew the sheets; the battens stay."),
    ("roofing", "Steel sheet roof", dict(roofing="metal"), "medium", "The lightest common covering. The underlay is what keeps water out during storms.", "Unscrew the sheets; check battens and spacing first."),
    ("stove", "Stove and air-to-air heat pump, warm floors later", dict(heating="combo", floor_zone="ready"), "medium", "Low first cost, and the stove works without electricity. The floor gets an empty zone for pipes.", "Lift the click floor, press the pipes into the grooved boards, connect an air-to-water heat pump."),
    ("win_std", "Standard window height", dict(win_size="h12"), "hard", "Fewer square metres of the most expensive part of the wall.", "Bigger windows later mean cutting the wall. A lintel for a later door can be built in now for about €60."),
    ("part_t70", "Simple timber stud interior walls", dict(partition="t70"), "medium", "They carry no roof load, so they can be moved.", "Cut the tie plates, screws and boards. The trusses span over them."),
    ("natural", "Natural ventilation with extract fans", dict(vent="natural"), "medium", "Cheapest to build. Uses more heat.", "Keep a 300 mm free strip above the hall ceiling for ducts."),
    ("pv", "Solar panels later", dict(pv=0), "easy", "Prices fall and nothing else depends on them.", "Lay an empty 40 mm conduit from roof to fuse board now."),
]
KEEP = [
    ("Foundation and frame", "Cannot be changed under a finished house. Use graded C24 timber only."),
    ("Vapour barrier and its tape", "A few hundred euro. A leak here wets the insulation, and the repair means opening every wall."),
    ("Wind barrier, underlay and flashings", "They keep water out even when the cladding or roof sheet is cheap or missing."),
    ("Insulation", "Adding it later means new cladding or lost room width."),
    ("Windows", "Used ones rarely match sizes, seals and U-value. The heat loss costs more than you save."),
    ("Pipes and cables inside walls", "Buy new. Leaks and faults are hidden."),
    ("Waterproofing in the shower", "Save on the tile, not on what is behind it."),
    ("Flue and chimney parts", "Tested system only, approved by a chimney sweep."),
]
USED = [
    ("Toilet, basin, kitchen sink", "Yes", "No cracks when you tap it. New seals, flush valve and hoses, about €40."),
    ("Taps", "With care", "New cartridge and hoses. Skip old taps with worn chrome or unknown brass."),
    ("Tiles, second grade", "Yes", "Flat, same thickness and same size. Mix boxes so shades blend. Buy 15 % extra."),
    ("Floor boards with cosmetic faults", "Yes", "Knots, colour and short lengths are fine. Refuse cupped or damp boards: 8 to 10 % moisture."),
    ("Interior doors", "Yes", "Measure leaf and frame together. Doors from the same building save time."),
    ("Kitchen cabinets", "Yes", "Dry chipboard edges and straight frames. Plan a new worktop."),
    ("Cast iron stove", "With care", "No cracks, new gaskets and grate, type plate with efficiency and approval. Ask the chimney sweep first."),
    ("Radiators", "Yes", "Pressure test before fitting."),
    ("Roof sheets, facing boards", "Yes", "Rust only at cut edges. New screws with seals."),
    ("Structural timber", "No", "Only graded and marked timber may carry load."),
    ("Heat pump, fuse board, electric panels", "No", "No warranty, old refrigerants and safety rules."),
    ("Insulation, membranes, tapes", "No", "They lose strength and stick badly."),
]


def ideas(p, base, total):
    """total(settings) returns the full cost. Lists only choices that differ from the present ones and really save."""
    out = []
    for id, title, change, effort, why, later in IDEAS:
        if all(p[k] == v for k, v in change.items()):
            continue
        if id == "stove" and p["heating"] not in ("airwater",):
            continue
        save = base - total({**p, **change})
        if save >= 40:
            out.append(dict(id=id, title=title, change=change, effort=effort, how=HOWTO[effort], why=why, later=later, save=round(save)))
    return sorted(out, key=lambda x: -x["save"])


def parts(p, s, rows, net):
    """Replaceability: name, fixing, life in years, hours to swap, what it disturbs, ease 1 to 5, how to make it easier."""
    cost = lambda *w: round(sum(r["cost"] for r in rows if any(r["name"].startswith(x) for x in w)))
    ready, click = p["floor_zone"] == "ready", p["floor_fin"] in ("parquet", "laminate")
    a = [
        ("Furniture, lamps, curtains", "Loose", 10, 4, "Nothing", 5, "Standard sockets and hooks", 0),
        ("Floor finish", "Click floor, not glued" if click else "Lacquer on the board" if p["floor_fin"] == "osb" else "Screwed boards", 15 if click else 8 if p["floor_fin"] == "osb" else 40, round(net * .35), "Skirting boards", 5 if click else 4, "Float it, never glue. Keep one spare pack.", cost("Floor finish")),
        ("Interior doors", "Screwed frames", 40, 12, "Trim", 5, "One size for all rooms", cost("Interior doors")),
        ("Toilet, basin, taps", "Bolts and hoses", 25, 8, "Nothing", 5, "A shut-off valve before each one", cost("Sanitary")),
        ("Kitchen", "Hung on a rail, base units on legs", 20, 16, "Nothing", 5, "600 mm modules, pipes in the back 60 mm", cost("Kitchen")),
        ("Wall paint and lining", "Screwed boards", 40, 60, "Paint, skirting", 4 if p["cavity"] != "0" else 3, "Screws, not glue", cost("Inside lining", "Filling")),
        ("Cables and pipes in walls", "In the 45 mm service cavity" if p["cavity"] != "0" else "Inside the insulated wall", 40, 40, "Lining of one wall" if p["cavity"] != "0" else "Lining, vapour barrier, insulation", 4 if p["cavity"] != "0" else 2, "Keep the service cavity; put cables in conduit", cost("Electrical points", "Water and drain")),
        ("Heat source", "Free-standing unit", 15, 16, "Nothing", 5 if ready or p["heating"] == "airwater" else 4, "Leave a socket, a drain and a wall sleeve for the next one", cost("Air", "Wood stove", "Stove", "Electric panels")),
        ("Heat in the floor", "Grooved boards under a click floor" if ready else "None planned", 50, round(net * .7), "Click floor only" if ready else "Floor finish, thresholds and doors", 4 if ready else 2, "Prepare a 30 mm dry zone now", cost("Dry zone")),
        ("Interior walls", "Screwed to backing studs, no roof load", 60, 40, "Lining and floor along the wall", 3 if "aac" not in p["partition"] and "lwa" not in p["partition"] else 1, "Finish floor and ceiling before the wall, if the plan may change", cost(*[r["name"] for r in rows if r["group"] == "Interior walls"]) if rows else 0),
        ("Cladding", "Visible screws into battens", 30 if p["cladding"] != "metal" else 40, 90, "Nothing; wind barrier stays", 4 if p["cladding"] != "render" else 1, "Screw, do not nail. Each board can come off alone.", cost("Cladding")),
        ("Roof covering", "Screwed to battens", 40, 60, "Gutters", 4 if p["roofing"] != "shingle" else 2, "Keep the drawing of the batten lines", cost("Covering")),
        ("Windows", "Adjustable frame screws", 35, 40, "Trim, tape, one row of cladding", 3, "Fit from outside, with loose trim", cost("Windows")),
        ("Insulation in walls", "Pressed between studs", 60, 120, "Lining and vapour barrier", 1, "Do it right once", cost("Insulation between")),
        ("Piles, beams, frame", "Structural screws and bolts", 100, 400, "Everything above", 1, "Bolts, not glue; keep the crawl space open for checks", cost("Screw piles", "Ground beams", "Studs")),
    ]
    return [dict(zip(("name", "fix", "life", "hours", "hurts", "ease", "tip", "cost"), x)) for x in a]
