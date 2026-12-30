"""Every way to make each joint. params.py turns this list into settings; alternatives.py holds the parts and checks of all but the first way."""

# joint: short name, name in the settings, group and beginning of its row in the materials list, explanation
JOINTS = {
    "beam_pile": ("beam to support", "Ground beam to pile or pad", "Foundation and floor"),
    "joist_beam": ("joist to beam", "Joist to ground beam", "Foundation and floor"),
    "wall_floor": ("wall to floor", "Outside wall to floor or slab", "Outside wall frame"),
    "stud_plate": ("stud to plate", "Stud to plate", "Outside wall frame"),
    "strap": ("bracing strap ends", "Bracing strap", "Outside wall frame"),
    "sheet_edge": ("board fixings", "Boards to studs", "Outside wall frame"),
    "lintel_stud": ("lintel to studs", "Lintel to studs", "Outside wall frame"),
    "truss_wall": ("roof to wall", "Truss or rafter to wall", "Roof"),
    "roof_brace": ("roof bracing", "Roof straps, battens or boards", "Roof"),
    "corner": ("wall corners", "Outside wall corner", "Outside wall frame"),
    "int_ext": ("interior to outside wall", "Interior wall to outside wall", "Interior walls"),
    "int_int": ("interior to interior wall", "Interior wall to interior wall", "Interior walls"),
    "int_floor": ("interior wall to floor", "Interior wall to floor", "Interior walls"),
    "holddown": ("hold-downs", "Hold-down", "Outside wall frame"),
}
T, C, D = "Comes apart with a spanner or screwdriver", "Comes apart with effort", "Coming apart damages the wood"

# joint: (key, name, when it can be used, how it comes apart, good and bad sides)
WAYS = {
    "beam_pile": [
        ("std", "Cradle with two bolts", "", T, "Common and strong. The side plates stay visible under the house."),
        ("flat", "Flat plate, four screws from below", "piles", T, "Cheapest head. The screws are pulled in a storm, and you work lying under the beam."),
        ("knife", "Hidden plate in a slot", "", T, "Steel is covered by wood, so it lasts longer in a fire. The slot must be cut exactly."),
        ("adjust", "Cradle on a threaded spindle", "", T, "Height can be corrected by 30 mm, now and after the ground settles. Costs more."),
    ],
    "joist_beam": [
        ("std", "Two angles, or a hanger when the tops are level", "", C, "Easy to place and to check."),
        ("screws", "Two crossed screws", "over", T, "Fast, no steel sheet. Needs a guide for the angle."),
        ("ties", "Two twisted ties", "over", C, "Light and cheap. They bend when somebody pushes the joist before the floor board is on."),
        ("nails", "Four skew nails", "over", D, "The old way. Almost free, but smooth nails hold little when pulled."),
        ("ledger", "Strip under the joist ends", "ledger", T, "No special steel. Needs a beam at least 72 mm deeper than the joist."),
        ("cleats", "Two upright angles", "flush", C, "Can be added when the joist is already in place. Takes more nails than a hanger."),
    ],
    "wall_floor": [
        ("std", "Screws, or M12 anchors in a slab", "", T, "Quick, and the wall can be moved again."),
        ("nails", "Ring nails 5×150 in drilled holes", "timber", D, "No screws to buy. Drilling takes time."),
        ("plates", "Steel plates over the outside edge", "plates", C, "Ties wall, floor board and rim joist in one go. Weak against suction, so there are many."),
        ("concrete", "Concrete screws 10×110", "slab", T, "Faster than anchors: drill, screw, done. They can come out again."),
        ("resin", "Threaded rods in resin", "slab", C, "Works close to the slab edge and in weak concrete. Must harden, and needs warm days."),
    ],
    "stud_plate": [
        ("std", "Two angles 90", "", C, "Strong in every direction and easy to inspect."),
        ("small", "Two light angles 70", "", C, "Cheaper. Enough in sheltered places."),
        ("screws", "Four skew screws", "", T, "Nothing sticks out, so boards lie flat. Needs a guide for the angle."),
        ("wrap", "Strap wrapped under the plate", "", C, "Best in uplift: the plate cannot split. Must be laid under the plate before the wall is raised."),
    ],
    "strap": [
        ("std", "Strap 40×2, 12 nails", "", C, "Usual size."),
        ("wide", "Strap 60×2, 18 nails", "", C, "Half as strong again, so often one strap is enough where two thin ones were needed."),
    ],
    "sheet_edge": [
        ("std", "Ring nails 2.5×60", "", D, "Fast with a nail gun."),
        ("nail28", "Ring nails 2.8×65 on doubled studs", "", D, "Stronger, but thicker nails split a single 45 mm stud where two boards meet, so every joint needs two studs."),
        ("screw", "Screws 3.5×50 with drill tip", "", T, "Boards can come off again without damage. Twice the time of nails."),
        ("staple", "Staples 1.53×50", "", D, "Fastest of all. The two thin legs hold as much as one nail, but they give more before they do, so the wall moves a little more in wind."),
    ],
    "lintel_stud": [
        ("std", "Flat plate outside, angle inside", "", C, "Holds on both sides of the middle."),
        ("angles", "Two angles, above and below", "", C, "Both sit in the middle of the lintel. The lower one shows until the window frame covers it."),
        ("screws", "Four skew screws", "", T, "No steel in the way of boards."),
    ],
    "truss_wall": [
        ("std", "Two angles 90, or two straps on I-beams", "", C, "Usual with prefabricated trusses."),
        ("ties", "Two twisted ties", "solid", C, "Nails are pushed sideways, not pulled out, so they are strong in storms."),
        ("screws", "Two long screws from below", "solid", T, "Quickest: no work on the ladder from above, nothing in the way of the underlay."),
    ],
    "roof_brace": [
        ("std", "Straps 40×2, or boards with ring nails", "", C, "Usual size."),
        ("wide", "Straps 60×2", "straps", C, "For large roofs: one pair instead of two."),
        ("nails", "Battens with ring nails 3.4×120", "straps", D, "Faster than screws, but the nails hold less in suction."),
        ("screws", "Boards with screws 3.5×50", "deck", T, "Stronger than nails and removable, slower."),
    ],
    "corner": [
        ("std", "Screws 6×120", "", T, "Pulls the two walls tight."),
        ("nails", "Nails 3.1×90, every 150 mm", "", D, "Fast with a nail gun. Smooth nails can be pulled apart."),
        ("bolts", "Bolts M10 through both walls", "", T, "For a house that may move one day. Bolts and washers cost more."),
    ],
    "int_ext": [
        ("std", "Backing stud", "", T, "Solid wood along the whole height."),
        ("noggings", "Cross pieces between the studs", "", T, "Less timber and a smaller cold bridge. More cutting."),
        ("bolts", "Backing stud with bolts M8", "", T, "The wall can be taken out from the room later."),
    ],
    "int_int": [
        ("std", "Backing stud", "", T, "Solid wood along the whole height."),
        ("noggings", "Cross pieces between the studs", "", T, "The wall may stand anywhere, not only at a stud."),
        ("bolts", "Backing stud with bolts M8", "", T, "The wall can be taken out from the room later."),
    ],
    "int_floor": [
        ("std", "Screws, 6×140 or 8 mm in concrete", "", T, "The wall can be moved again."),
        ("nails", "Ring nails 4×100", "timber", D, "Fast. Moving the wall later leaves holes and broken wood."),
        ("pins", "Shot pins 3.7×62", "slab", D, "Fastest on concrete. Needs a permit-free cartridge tool and ear protection."),
    ],
    "holddown": [
        ("std", "Bracket and rod M16", "", T, "Usual product with tested values."),
        ("rod", "Rod through the whole wall", "timber", T, "Presses the wall down from its top plate. No nails, no bending in the stud, and it can be tightened later."),
        ("cast", "Strap cast into the slab", "slab", C, "Cheap, but it must be in the right place before the concrete comes."),
    ],
}
KEY = {id: "j_" + id for id in JOINTS}
COUPLED = ("sheet_edge", "strap", "roof_brace")                              # these change the bracing itself, not only the joint
STRAPS = {"std": (40, 2, 12), "wide": (60, 2, 18)}                           # width, thickness, nails at each end


def fits(when, p, s=None):
    """Can this way be used in this house? s is the frame, when it is known."""
    slab, flush = p["foundation"] == "slab", p["joist_level"] == "flush"
    light = p["roof"] == "mono" and p["rafter_type"] == "ijoist"
    deck = p["roof_brace"] == "deck" or p["roofing"] == "shingle"
    if when == "ledger":
        return flush and not slab and (s is None or s["beam"] is None or s["beam"][1] - s["joist"][1] >= 72)
    return {"": True, "piles": p["foundation"] == "piles", "over": not flush and not slab, "flush": flush and not slab, "timber": not slab, "slab": slab,
            "plates": not slab and p["bracing"] != "osb_out", "solid": not light, "straps": not deck, "deck": deck}[when]


WHY_NOT = {"piles": "Only on steel piles", "over": "Only when joists lie on top of the beams", "flush": "Only when joists hang between the beams", "ledger": "Needs joists between beams that are 72 mm deeper", "timber": "Not on a concrete slab",
           "slab": "Only on a concrete slab", "plates": "Needs a free outside edge above a timber floor", "solid": "Not for I-beam rafters", "straps": "Only for a roof braced with straps", "deck": "Only for a boarded roof"}


def way(id, p, s=None):
    """The chosen way, or the usual one when the choice cannot be used in this house."""
    key = p.get(KEY[id], "std")
    w = next((w for w in WAYS[id] if w[0] == key), WAYS[id][0])
    return w if fits(w[2], p, s) else WAYS[id][0]


def label(id, w, p):
    """The name of a way in this house: the usual way of some joints depends on the floor or roof."""
    if w[0] == "std":
        slab, deck = p["foundation"] == "slab", p["roof_brace"] == "deck" or p["roofing"] == "shingle"
        return {"joist_beam": "Steel hanger" if p["joist_level"] == "flush" else "Two angles", "wall_floor": "Anchors M12" if slab else "Screws 6×160", "int_floor": "Concrete screws 8×100" if slab else "Screws 6×140",
                "truss_wall": "Two straps" if p["roof"] == "mono" and p["rafter_type"] == "ijoist" else "Two angles 90", "roof_brace": "Boards with ring nails 2.5×60" if deck else "Straps 40×2, battens screwed"}.get(id, w[1])
    return w[1]


def settings(opt):
    return [opt(KEY[id], v[1], "Joints", "std", [(w[0], w[1]) for w in WAYS[id]], "See Structure › Joints for parts, checks and price of every way. A way that cannot be used in this house is replaced by the first one.") for id, v in JOINTS.items()]
