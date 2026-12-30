"""The building work in small steps. Every row of the materials list is shared out over the steps, so hours, money and the 3D picture agree.

One line: task, step, name, layer in the 3D view, (start of the row's name, share), hours that no row covers, beside the step before, note."""

F, B, I, M, R, O, W, H, A, E, N, X = "Foundation", "Frame", "Insulation", "Membranes", "Roof", "Outside", "Water", "Heating", "Air", "Electricity", "Inside", "Boards"

STEPS = [
    ("prep", "setout", "Corner boards and string lines", F, [], 20, 0, "Measure both diagonals. They must match within 5 mm."),
    ("dig", "gravel", "Topsoil off, gravel in layers, compacted", F, [("Groundworks", 1)], 0, 0, "Compact every 200 mm."),
    ("dig", "holes", "Pad holes down to firm soil", F, [], "n", 0, "Keep the bottom undisturbed and dry."),
    ("form", "edge", "Edge forms", F, [("Concrete slab", .15)], 0, 0, ""),
    ("form", "eps", "Insulation under the slab", F, [("EPS", 1)], 0, 0, "Joints staggered, no gaps."),
    ("form", "mesh", "Steel mesh on spacers", F, [("Concrete slab", .45)], 0, 0, "35 mm of concrete below the steel."),
    ("pour", "slab", "Concrete, levelled and floated", F, [("Concrete slab", .4)], 0, 0, "Keep it wet and covered for a week."),
    ("pour", "pads", "Steel and concrete pads", F, [("Concrete pads", 1)], 0, 0, ""),
    ("piles", "piles", "Screw piles", F, [("Screw piles", 1)], "p", 0, "Write down the torque of every pile."),
    ("drain", "drain", "Drain pipes below the floor", W, [("Sewerage", .5)], 4, 0, "110 mm pipe, falling 20 mm in every metre."),
    ("drain", "mains", "Water main, insulated, with heating cable", W, [("Water supply", 1)], 4, 0, "It must come in below frost depth."),
    ("beams", "heads", "Pile heads cut level, steel heads on", F, [("Joints, beam to support", 1)], "h", 0, "Laser level. All within 3 mm."),
    ("beams", "beams", "Ground beams, bolted", F, [("Ground beams", 1)], 0, 0, "Bitumen felt between steel and wood."),
    ("joists", "joists", "Floor joists", B, [("Floor joists", 1)], 0, 0, "Crown side up."),
    ("joists", "blocking", "Blocking and joist fixings", B, [("Joints, joist to beam", 1)], 0, 0, "Without blocking the joists can roll over."),
    ("floor", "windboard", "Wind board under the floor", X, [("Wind-barrier board under", 1)], 0, 0, "Joints on battens, taped."),
    ("floor", "underwool", "Wool below the joists", I, [("Wool under", 1)], 0, 0, "It covers the cold bridges of the joists."),
    ("floor", "floorins", "Insulation between the joists", I, [("Floor insulation", 1)], 0, 0, "Fill the whole depth, press nothing."),
    ("floor", "floorboard", "Floor board, glued and screwed", X, [("Floor board", 1)], 0, 0, "Cover it against rain at once."),
    ("cut", "cut", "Studs, plates and lintels cut, frames nailed flat", B, [("Studs and plates", .7), ("Lintels", .7), ("Nails, screws", 1)], 0, 0, "Mark every stud on both plates together."),
    ("cut", "cutsheet", "Boards fixed on the flat frames", X, [("OSB sheathing", .8), ("Joints, board fixings", .8)], 0, 0, "Check the diagonals before the first nail."),
    ("walls", "walls", "Wall frames raised and propped", B, [("Studs and plates", .3), ("Lintels", .3)], 0, 0, "Two walls that meet in a corner go first."),
    ("walls", "sheets", "Last boards over the joints", X, [("OSB sheathing", .2), ("Joints, board fixings", .2)], 0, 1, ""),
    ("walls", "wallstraps", "Bracing straps, tightened", B, [("Bracing straps", 1), ("Joints, bracing strap ends", 1)], 0, 0, "Tighten both of a pair in turn."),
    ("walls", "angles", "Stud ends, lintels, corners and floor fixed", B, [("Joints, stud to plate", 1), ("Joints, lintel to studs", 1), ("Joints, wall corners", 1), ("Joints, wall to floor", 1)], 0, 0, "Both sides, or the free edge opens in a storm."),
    ("walls", "holddown", "Hold-downs", B, [("Joints, hold-downs", 1)], 0, 0, "One at each end of every braced piece."),
    ("trusses", "trusses", "Trusses or rafters set", B, [("Trusses", 1), ("Rafters", 1), ("I-beam", 1)], 0, 0, "Prop the first one to the ground."),
    ("trusses", "trussties", "Boards that join them", B, [("Boards joining", 1)], 0, 1, "Each new truss is tied before the crane lets go."),
    ("trusses", "roofangles", "Every roof end tied to the wall", B, [("Joints, roof to wall", 1)], 0, 0, ""),
    ("roofing", "roofstraps", "Crossed steel straps", B, [("Crossed steel", 1)], 0, 0, "Nobody walks on the roof before these are tight."),
    ("roofing", "roofdeck", "Boards on the rafters", X, [("OSB 12 mm on the rafters", 1), ("Joints, roof bracing: boards", 1)], 0, 0, "Staggered, 3 mm gaps."),
    ("roofing", "underlay", "Underlay", M, [("Underlay", .35)], 0, 0, "From the eaves up, each course 150 mm over the last."),
    ("roofing", "counter", "Counter battens", R, [("Underlay", .25)], 0, 0, "They keep the air gap open."),
    ("roofing", "battens", "Roof battens", R, [("Underlay", .4), ("Joints, roof bracing: straps", 1), ("Joints, roof bracing: battens", 1)], 0, 0, "One screw at every crossing."),
    ("roofing", "roof", "Roof covering", R, [("Covering", .92)], 0, 0, ""),
    ("roofing", "ridge", "Ridge and edge flashings", R, [("Covering", .08)], 0, 0, "Leave the ridge open for air."),
    ("flue", "flue", "Flue through the roof", H, [("Wood stove", .3)], "f", 0, "Keep wood at the distance the maker asks for."),
    ("barrier", "outerins", "Facade insulation", I, [("30 mm facade", 1), ("50 mm facade", 1), ("80 mm facade", 1), ("100 mm facade", 1)], 0, 0, ""),
    ("barrier", "barrier", "Wind barrier, taped", M, [("Wind barrier", 1)], 0, 0, "Overlap like roof tiles, so that water runs out."),
    ("windows", "windows", "Windows", O, [("Windows", 1)], 0, 0, "Set on blocks, screwed through the frame."),
    ("windows", "door", "Entrance door", O, [("Entrance door", 1)], 0, 0, ""),
    ("windows", "tapes", "Sealing tape round the openings", M, [("Flashings", .6)], 0, 0, "Inside airtight, outside open to vapour."),
    ("windows", "sills", "Outside sills and flashings", O, [("Flashings", .4)], 0, 0, "Fall outwards of at least 5°."),
    ("cladding", "cladbattens", "Battens for the air gap", O, [("Battens for the vent", 1)], 0, 0, "Insect mesh at the bottom and top."),
    ("cladding", "cladding", "Cladding", O, [("Cladding", 1)], 0, 0, ""),
    ("cladding", "eaves", "Eaves lining and fascia", O, [("Eaves", 1)], 0, 0, "Leave a slot for air into the roof."),
    ("cladding", "gutters", "Gutters and downpipes", O, [("Gutters", 1)], 0, 0, "Fall of 3 mm in every metre."),
    ("inner", "innerframes", "Interior wall frames", B, [("@Interior walls", .5), ("Joints, interior", 1)], 0, 0, "Before the boards, so that the backing studs can be reached."),
    ("pipes", "drainup", "Waste pipes and the vent stack", W, [("Water and drain", .4), ("Sewerage", .5)], 0, 0, "The stack goes through the roof."),
    ("pipes", "cold", "Cold water pipes", W, [("Water and drain", .35)], 0, 0, "No joints inside walls."),
    ("pipes", "hot", "Hot water pipes", W, [("Water and drain", .25)], 0, 0, "Pressure test before anything covers them."),
    ("pipes", "heatpipes", "Heating pipes", H, [("Heating pipes", 1)], 0, 0, ""),
    ("cables", "boxes", "Boxes for sockets and switches", E, [("Electrical points", .15)], 0, 0, ""),
    ("cables", "cables", "Cables", E, [("Electrical points", .5)], 0, 0, "Straight up or down from every box, never at an angle."),
    ("cables", "ducts", "Ventilation ducts and wall sleeves", A, [("Ventilation", .6)], 0, 0, ""),
    ("insul", "wallwool", "Insulation between the studs", I, [("Insulation between", 1)], 0, 0, "Cut 10 mm oversize."),
    ("insul", "innerwool", "Sound insulation in the interior walls", I, [("Sound insulation", 1)], 0, 0, ""),
    ("insul", "vapour", "Vapour barrier, taped", M, [("Vapour barrier", 1)], 0, 0, "Test the air-tightness now, while leaks can be reached."),
    ("ceiling", "ceilosb", "OSB below the trusses", X, [("OSB 12 mm on the ceiling", 1)], 0, 0, ""),
    ("ceiling", "ceilfoil", "Ceiling vapour barrier", M, [("Ceiling:", .15)], 0, 0, "Taped to the wall barrier."),
    ("ceiling", "ceilbattens", "Ceiling battens", N, [("Ceiling:", .3)], 0, 0, ""),
    ("ceiling", "ceilboards", "Ceiling boards", X, [("Ceiling:", .55)], 0, 0, "The wall props may go now."),
    ("ceiling", "roofwool", "Roof insulation", I, [("Roof insulation", 1)], 0, 0, "Keep the air path at the eaves open."),
    ("cavity", "cavity", "Service cavity battens", N, [("Service cavity", 1)], 0, 0, "Pipes and cables run here, so nothing pierces the barrier."),
    ("lining", "boards", "Boards on the outside walls", X, [("Inside lining", 1)], 0, 0, ""),
    ("lining", "innerboards", "Boards on the interior walls", X, [("@Interior walls", .5)], 0, 0, "One side, then pipes and wool, then the other."),
    ("tiles", "wetmembrane", "Waterproofing in wet rooms", M, [("Tiles", .3), ("Welded vinyl", .3)], 0, 0, "Two coats, a day apart."),
    ("tiles", "tiles", "Tiles or vinyl in wet rooms", N, [("Tiles", .7), ("Welded vinyl", .7)], 0, 0, ""),
    ("paint", "filler", "Joints filled and sanded", N, [("Filling", .4)], 0, 0, ""),
    ("paint", "paint", "Paint", N, [("Filling", .6)], 0, 0, ""),
    ("loops", "loops", "Warm floor pipes and plates", H, [("Warm floor", 1)], 0, 0, "Fill and pressure test before the floor goes on."),
    ("floors", "dryzone", "Dry zone for a later warm floor", N, [("Dry zone", 1)], 0, 0, ""),
    ("floors", "floorfin", "Floor finish", N, [("Floor finish", .9)], 0, 0, "10 mm gap at every wall."),
    ("floors", "skirting", "Skirting boards", N, [("Floor finish", .1)], 0, 0, ""),
    ("kitchen", "doors", "Interior doors", N, [("Interior doors", 1)], 0, 0, ""),
    ("kitchen", "kitchen", "Kitchen units", N, [("Kitchen units", 1)], 0, 0, ""),
    ("heat", "tank", "Hot water tank", W, [("Hot water tank", 1)], 0, 0, ""),
    ("heat", "sanitary", "Toilet, basin, shower and taps", W, [("Sanitary", 1)], 0, 0, ""),
    ("heat", "source", "Heat source", H, [("Air-to-", 1), ("Wood stove", .7)], 0, 0, ""),
    ("heat", "emitters", "Radiators or electric panels", H, [("Radiators", 1), ("Electric panels", 1)], 0, 0, ""),
    ("elec", "fuseboard", "Fuse board and earthing", E, [("Distribution", 1)], 0, 0, "By a certified electrician."),
    ("elec", "switches", "Sockets and switches", E, [("Electrical points", .2)], 0, 0, ""),
    ("elec", "lamps", "Lamps and smoke alarms", E, [("Electrical points", .15)], 0, 0, ""),
    ("elec", "valves", "Air valves, fan and controls", A, [("Ventilation", .4)], 0, 0, "Measure the flow at every valve."),
    ("elec", "pv", "Solar panels", E, [("Solar", 1)], 0, 0, ""),
    ("end", "tests", "Tests, papers, cleaning", N, [], 24, 0, "Electrical test, air-tightness, air flows, chimney."),
    ("end", "furniture", "Moving in", N, [], .1, 0, ""),
]


def share(rows, extra):
    """Steps that this house really has, with their part of every row. extra: hours for the letters used above."""
    out = []
    for task, id, name, layer, takes, more, beside, note in STEPS:
        parts = []
        for key, part in takes:
            for r in rows:
                if r["group"] == key[1:] and r["group"] != r["name"] and "ound insulation" not in r["name"] and not r["name"].startswith("Joints") if key[0] == "@" else r["name"].startswith(key):
                    parts.append(dict(name=r["name"], qty=r["qty"] * part, unit=r["unit"], share=part, cost=r["cost"] * part, hours=r["hours"] * part, kg=r["kg"] * part))
        more = extra.get(more, 0) if isinstance(more, str) else more
        if parts or more:
            out.append(dict(id=id, task=task, name=name, layer=layer, beside=bool(beside), note=note, rows=parts, hours=sum(q["hours"] for q in parts) + more, cost=sum(q["cost"] for q in parts)))
    return out


def windows(steps, tasks):
    """Start and end day of every step inside the half days of its task."""
    for t in tasks:
        mine = [s for s in steps if s["task"] == t["id"]]
        blocks, total = t["blocks"], sum(k for _, k in t["blocks"])

        def when(f):
            """The day at which this part of the task's work is done."""
            left = f * total
            for a, k in blocks:
                if left <= k + 1e-9:
                    return a + .5 * left / k
                left -= k
            return blocks[-1][0] + .5
        size = lambda s: max(.6, s["hours"])
        lead = [s for s in mine if not s["beside"]] or mine
        whole, at = sum(size(s) for s in lead), 0
        for i, s in enumerate(mine):
            if s["beside"] and i:
                s["start"], s["end"] = mine[i - 1]["start"], mine[i - 1]["end"]
                continue
            a, b = when(at / whole), when(min(1, (at + size(s)) / whole))
            if at and a in {x + .5 for x, _ in blocks}:                 # a step never starts at the end of the last half day before a pause
                a = min([x for x, _ in blocks if x >= a - 1e-9] or [a])
            s["start"], s["end"] = round(a, 3), round(max(b, a + .05), 3)
            at += size(s)
    return steps
