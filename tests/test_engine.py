import math
import json
import os
import shutil
import subprocess
import tempfile
import sys
import unittest
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from geometry import faults
from engine import climate, envelope, fasteners, fire, layout, moisture, structure, truss, variants
from engine.model import more as _more, compute, influence, ranking, smallest
from engine.params import SCHEMA, clean


def more(raw, what, choice):
    return _more(raw, what, choice or 0)


CASES = [(l, w, b, u) for l in (6.6, 7.8, 9.6, 12, 14.4, 18) for w in (4.8, 6, 7.2, 8.4, 10.8) for b in range(5) for u in ("yes", "no")]


class Plans(unittest.TestCase):
    def test_every_plan_is_sound(self):
        fitted = 0
        for l, w, b, u in CASES:
            li, wi = round(l - .39, 3), round(w - .39, 3)
            for _, sig, rooms, xw, _ in layout.plan(li, wi, b, layout.services(b, u, "auto", "auto", li * wi), (5, 5, 5, 5), (30, 13, 10, 5.5), 0.095)[1]:
                fitted += 1
                self.assertAlmostEqual(sum((r[3] - r[1]) * (r[4] - r[2]) for r in rooms), li * wi, 4, (l, w, b, sig))
                for i, r in enumerate(rooms):
                    self.assertTrue(r[1] > -1e-6 and r[2] > -1e-6 and r[3] < li + 1e-6 and r[4] < wi + 1e-6)
                    for q in rooms[i + 1:]:
                        ox, oy = min(r[3], q[3]) - max(r[1], q[1]), min(r[4], q[4]) - max(r[2], q[2])
                        self.assertFalse(ox > 1e-6 and oy > 1e-6, (l, w, b, sig, r, q))
                kinds = [r[0] for r in rooms]
                self.assertEqual(kinds.count("bed") + kinds.count("master"), b)
                self.assertEqual(kinds.count("util"), u == "yes")
                doors = layout.doors(rooms, sig[0], xw)
                self.assertEqual(len(doors), len([k for k in kinds if k not in ("day", "hall")]))
                segs = layout.partitions(rooms, li, wi)
                for x, y, vert, wd in doors:                 # every door sits fully in an interior wall
                    self.assertTrue(any((abs(s[0] - x) < .02 and abs(s[2] - x) < .02 and s[1] - .02 <= y - wd / 2 and y + wd / 2 <= s[3] + .02) if vert else
                                        (abs(s[1] - y) < .02 and abs(s[3] - y) < .02 and s[0] - .02 <= x - wd / 2 and x + wd / 2 <= s[2] + .02) for s in segs), (l, w, b, sig, (x, y, vert)))
                    hit = [r[0] for r in rooms if (abs(r[1] - x) < .02 or abs(r[3] - x) < .02) and r[2] < y < r[4]] if vert else \
                          [r[0] for r in rooms if (abs(r[2] - y) < .02 or abs(r[4] - y) < .02) and r[1] < x < r[3]]
                    self.assertTrue("day" in hit or "hall" in hit, (l, w, b, sig, (x, y, vert), hit))
        self.assertGreater(fitted, 300)

    def test_priorities_change_the_plan(self):
        for key, metric in (("w_wet", "wet_distance"), ("w_walk", "walk"), ("w_entry", "entry_distance")):
            low, high = (compute({key: v, "length": 9.6, "width": 8.4, "bedrooms": 1})["plan"]["info"][metric] for v in (0, 10))
            self.assertLess(high, low, key)

    def test_smallest_house_meets_targets(self):
        f = smallest({"bedrooms": 2})
        r = compute({"bedrooms": 2, "length": f["length"], "width": f["width"]}, f["choice"])
        for room in r["plan"]["rooms"]:
            if room["kind"] in ("master", "bed", "bath"):
                self.assertGreaterEqual(room["area"], 0.89 * room["target"])


class Numbers(unittest.TestCase):
    def test_beam_by_hand(self):
        # 45x195 C24, 3.6 m, 0.42 + 1.2 kN/m: sag now 11.58 mm; with creep 3.0*1.6 + 8.58*1.18 = 14.93 mm, limit L/250 = 14.4 mm
        self.assertAlmostEqual(structure.beam_use(45, 195, 3.6, 0.42, 1.2), 1.037, 2)

    def test_wind_by_hand(self):
        # 24 m/s, open country, 5 m: vm = 0.19*ln(100)*24 = 21.0; Iv = 1/4.605; qp = (1+7/4.605)*0.625*21^2 = 0.695 kN/m2
        self.assertAlmostEqual(structure.wind_pressure(24, "II", 5), 0.695, 2)

    def test_u_value_homogeneous(self):
        self.assertAlmostEqual(envelope.u_mixed([(0.2, 0.04, 0)], 0.17), 1 / 5.17, 6)

    def test_stud_count(self):
        self.assertEqual(sum(m[0] == "stud" for m in structure.wall_frame(6.0, 2.6, 0.6, [])), 11)

    def test_insulation_follows_the_stud(self):
        for d in (145, 195, 245):
            wall = compute({"stud": d})["layers"]["wall"]
            self.assertEqual(next(l["mm"] for l in wall if l["key"] == "stud"), d)

    def test_moisture_rule(self):
        self.assertTrue(any("Moisture" in w for w in compute({"vapour": "none", "bracing": "osb_out"})["warnings"]))
        self.assertFalse(any("Moisture" in w for w in compute()["warnings"]))

    def test_all_options_run_and_supports_hold(self):
        for f in SCHEMA:
            for v in ([f["min"], f["max"]] if f["type"] == "range" else [o["value"] for o in f["options"]]):
                r = compute({f["key"]: v})
                self.assertGreater(r["now"]["total"], 20000)
                for l in r["structure"]["lines"]:
                    self.assertLessEqual(max(l["support_use"], l["beam_use"]), 1)

    def test_loads_flow_to_the_ground(self):
        n = {x["id"]: x["change"] for x in influence({}, "snow")["nodes"]}
        self.assertTrue(n["snowr"] > 0 and n["stud"] > 0 and n["load"] > 0 and n["sup"] >= 0)
        self.assertEqual(n["windp"], 0)
        self.assertEqual(len(ranking({}, ["snow", "length"], "cost")), 2)

    def test_truss_is_in_balance(self):
        W, rise, top, bot = 7.2, 1.45, 1.5, 0.3
        _, bars, reaction = truss.forces(W, rise, top, bot)
        self.assertAlmostEqual(reaction, (top + bot) * W / 2, 6)
        # cut through the middle: tie x height = moment of all joint loads = 11.46 kNm
        moment = reaction * W / 2 - (top * W / 8 + bot * W / 6) * W / 2 - top * W / 4 * W / 4 - bot * W / 3 * W / 6
        self.assertAlmostEqual(next(b["force"] for b in bars if (b["a"], b["b"]) == (5, 6)), moment / rise, 6)

    def test_sun_at_noon(self):
        self.assertAlmostEqual(climate.sun(80, 12)[0], 90 - climate.LAT, 0)
        self.assertAlmostEqual(climate.sun(172, 12)[0], 90 - climate.LAT + 23.45, 1)
        self.assertAlmostEqual(climate.sun(80, 12)[1], 180, 3)
        self.assertLess(climate.sun(80, 8)[1], 180)

    def test_dew_point(self):
        self.assertAlmostEqual(moisture.dew(0.5 * moisture.psat(20)), 9.3, 1)
        self.assertEqual(compute()["damp"]["wall"]["wet"], 0)
        self.assertGreater(compute({"vapour": "none", "bracing": "osb_out"})["damp"]["wall"]["wet"], 0.5)

    def test_wind_is_shared_and_complete(self):
        for v in ("yes", "no"):
            b = compute({"int_brace": v})["structure"]["brace"]
            for x, y in ("SN", "WE"):
                self.assertAlmostEqual(b[x]["force"] + b[y]["force"] + b[x]["inner"], b[x]["whole"], 1)
                self.assertLessEqual(b[x]["inner"], b[x]["whole"] / 3 + 0.01)

    def test_energy_and_services(self):
        r = compute({"heating": "airwater", "vent": "hrv"})
        for m in r["envelope"]["months"]:
            self.assertLessEqual(abs(m["loss"] - m["useful"] - m["heat"]), 2)
        self.assertAlmostEqual(sum(r["nets"]["heat"]["loads"]) / 1000, r["envelope"]["peak_kw"], 0)
        a = r["nets"]["air"]
        self.assertLessEqual(abs(sum(x["flow"] for x in a["inlets"]) - sum(x["flow"] for x in a["extracts"])), 3)
        self.assertGreater(r["costs"]["all"], r["costs"]["own"])
        self.assertGreater(r["costs"]["own"], r["costs"]["shell"])

    def test_windows_are_ready_made_sizes(self):
        for size in ("h12", "h15", "floor_day", "floor_all"):
            for side in compute({"win_size": size})["plan"]["openings"].values():
                for _, w, h, kind in side:
                    if kind == "window":
                        self.assertIn(w, layout.WIDTHS)
                        self.assertIn(h, (1.19, 1.49, 2.09))

    def test_repeat_gives_the_same_answer(self):
        a = compute(); compute({"partition": "lwa", "t_day": 45})
        self.assertEqual(a, compute())

    def test_bad_input_is_clamped(self):
        self.assertEqual(clean({"length": "x", "width": 900})["width"], 10.8)


def inside(p,q):
    x,y,z=q
    if 'box' in p:
        a=p['box']
        if p.get('turn'):
            c,s=math.cos(-math.radians(p['turn'])),math.sin(-math.radians(p['turn']));mx,my=(a[0]+a[3])/2,(a[1]+a[4])/2;x,y=mx+(x-mx)*c-(y-my)*s,my+(x-mx)*s+(y-my)*c
        return a[0]<=x<=a[3] and a[1]<=y<=a[4] and a[2]<=z<=a[5]
    if 'poly' in p:
        if not p['x'][0]<=x<=p['x'][1]:return False
        P=p['poly'];c=False
        for i in range(len(P)):
            (y1,z1),(y2,z2)=P[i],P[i-1]
            if (z1>z)!=(z2>z) and y<(y2-y1)*(z-z1)/(z2-z1)+y1:c=not c
        return c
    if 'tube' in p:
        a=p['tube'];return (x-a[0])**2+(y-a[1])**2<=a[2]**2 and a[3]<=z<=a[4]
    if 'strap' in p: return -2<=y<=0


class Connections(unittest.TestCase):
    def test_every_fixing_joins_two_solid_parts(self):
        for d in ({}, {"bracing": "corner"}, {"bracing": "strap"}, {"bracing": "osb_out"}, {"foundation": "slab"}, {"foundation": "pads"},
                  {"roof": "mono", "pitch": 8}, {"stud": 145}, {"stud": 245, "partition": "t95"}, {"pitch": 40}, {"joist_level": "flush"}, {"joist_level": "flush", "bracing": "corner"}, {"roof": "mono", "rafter_type": "ijoist", "pitch": 8}, {"roof_brace": "deck"}, {"truss": "fan", "length": 18}):
            for j in compute(d)["joints"]:
                for f in j["fix"]:
                    n, length = 300, sum((a - b) ** 2 for a, b in zip(f["a"], f["b"])) ** .5
                    got = {}
                    for i in range(n):
                        q = [a + (b - a) * (i + .5) / n for a, b in zip(f["a"], f["b"])]
                        for k, p in enumerate(j["parts"]):
                            if inside(p, q):
                                got[k] = got.get(k, 0) + length / n
                    kinds = {j["parts"][k]["kind"] for k in got if got[k] > 1}
                    self.assertFalse(kinds & {"ins", "gypsum"}, (d, j["id"], f))
                    self.assertGreaterEqual(sum(got[k] >= 1 and j["parts"][k]["kind"] not in ("ins", "gypsum") for k in got), 2, (d, j["id"], f))


class Ground(unittest.TestCase):
    def test_plate_in_clay_by_hand(self):
        # 300 mm plate, cu = 110 kPa: qb = 9 * 110 = 990 kPa; design = 990 * 0.0707 / (1.4 * 1.1) = 45.4 kN less nothing
        b = compute({"soil": "till", "foundation": "piles"})["structure"]["base"]
        self.assertAlmostEqual(b["qb"], 990, 0)
        self.assertAlmostEqual(b["area"], 3.1416 * .3 ** 2 / 4, 2)

    def test_friction_starts_below_frost(self):
        b = compute()["structure"]["base"]
        self.assertTrue(all(f == 0 for z, f in zip(b["z"], b["fs"]) if z < b["frost"] - .01))
        self.assertGreater(max(b["fs"]), 0)

    def test_weak_soil_needs_more_piles(self):
        n = [len(compute({"soil": s})["structure"]["supports"]) for s in ("till", "loose", "peat")]
        self.assertTrue(n[0] < n[1] < n[2], n)


class House3D(unittest.TestCase):
    def test_solver_against_textbook(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("needs Node")
        here = os.path.dirname(__file__)
        self.assertEqual(subprocess.run([node, os.path.join(here, "fem.test.js")]).returncode, 0)
        for d in ({}, {"roof": "mono", "pitch": 8}, {"foundation": "slab"}, {"bracing": "strap"}, {"joist_level": "flush", "truss": "fan"}):
            with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
                json.dump(more(d, "fem", 0), f); f.flush()
                self.assertEqual(subprocess.run([node, os.path.join(here, "fem.house.js"), f.name]).returncode, 0, d)

    def test_three_moments(self):
        a, b = structure.run_through(2, 1, 1, 0), structure.run_through(3, 1, 1, 0)
        self.assertAlmostEqual(a["hog"], .125, 4); self.assertAlmostEqual(a["R"], 1.25, 4); self.assertAlmostEqual(b["hog"], .1, 4); self.assertAlmostEqual(b["R"], 1.1, 4)
        self.assertAlmostEqual(structure.run_through(1, 1, 1, 0)["sag"], .125, 4)

    def test_every_truss_balances(self):
        for k in truss.KINDS:
            P, bars, r = truss.forces(8, 1.6, 2, .5, k)
            self.assertAlmostEqual(r, 10, 4)
            self.assertEqual(len(bars), 2 * len(P) - 3)
            i = [(b["force"], P[b["a"]], P[b["b"]]) for b in bars if 0 in (b["a"], b["b"])]
            self.assertAlmostEqual(sum(f * (q[0] - a[0]) / math.dist(a, q) for f, a, q in i), 0, 4)


class ByHand(unittest.TestCase):
    """Values worked out here from the codes, not taken from the engine."""
    def test_loads(self):
        r = compute({"snow": 1.25, "wind": 24, "terrain": "III"}); s = r["structure"]
        self.assertAlmostEqual(s["snow"], .8 * 1.25, 3)                    # EN 1991-1-3, pitch below 30 degrees
        z = max(5, s["wall_h"] + s["rise"] + 1)
        kr = .19 * (.3 / .05) ** .07; cr = kr * math.log(z / .3); qp = (1 + 7 / math.log(z / .3)) * .5 * 1.25 * (cr * 24) ** 2 / 1000   # EN 1991-1-4, 4.5
        self.assertAlmostEqual(s["qp"], qp, delta=.05)

    def test_joist_and_stud(self):
        s = compute()["structure"]; j = s["raw"]["joist"]
        q = 1.35 * j["g"] + 1.5 * j["q"]; M = q * j["span"] ** 2 / 8; W = j["b"] * j["h"] ** 2 / 6
        c = next(c for c in compute()["checks"] if c["id"] == "joist")["sketch"]
        self.assertAlmostEqual(c["M"], M, 1); self.assertAlmostEqual(c["V"], q * j["span"] / 2, 1)
        self.assertLess(M * 1e6 / W, 24 * .8 / 1.3)

    def test_wall_u_value(self):
        """Centre of insulation and stud with plain resistances: the engine's value must lie between a wall without and with 25 % of timber."""
        U = compute()["envelope"]["U"]["wall"]
        rest = .13 + .0125 / .25 + .18 + .012 / .13 + .05 / .034 + .13
        full, wood = 1 / (rest + .195 / .035), 1 / (rest + .195 / .13)
        self.assertTrue(full < U < .75 * full + .25 * wood, (full, U, wood))


class Balance(unittest.TestCase):
    def test_every_joint_picture_is_in_balance(self):
        for d in ({}, {"joist_level": "flush"}, {"foundation": "slab"}, {"roof": "mono", "pitch": 8}, {"roof": "mono", "pitch": 8, "rafter_type": "ijoist"}, {"bracing": "strap"}, {"bracing": "corner"}, {"roof_brace": "deck"}):
            for j in compute(d)["joints"]:
                for c in {a["case"] for a in j["acts"]}:
                    a = [x for x in j["acts"] if x["case"] == c]
                    top = max(x["n"] for x in a)
                    for i in range(3):
                        self.assertLess(abs(sum(x["n"] * x["way"][i] for x in a)), .03 * top + .03, (d, j["id"], c))
                    self.assertTrue(any(x["hold"] for x in a) and any(not x["hold"] for x in a), (d, j["id"], c))

    def test_stud_angles_come_in_pairs(self):
        for d in ({}, {"foundation": "slab"}):
            j = next(j for j in compute(d)["joints"] if j["id"] == "stud_plate")
            x = [p["box"] for p in j["parts"] if p["name"].startswith("Angle")]
            self.assertAlmostEqual(sum(b[0] + b[3] for b in x), 0, 3)      # as much steel on one side as on the other


HOUSES = [{}, dict(joist_level="flush"), dict(foundation="slab"), dict(foundation="pads"), dict(roof="mono", pitch=8), dict(bracing="corner"), dict(bracing="corner", foundation="slab"), dict(bracing="strap"), dict(roof_brace="deck"), dict(stud=145, bracing="corner"),
          dict(stud=245, partition="t95"), dict(length=18, width=10.2, bedrooms=4, snow=2), dict(roof="mono", pitch=8, rafter_type="ijoist"), dict(wind=27, terrain="II", bracing="corner"), dict(joist_level="flush", foundation="pads", bracing="strap", max_joist=2.4), dict(pitch=40), dict(length=6.6, width=6, bedrooms=1)]


def every_way(house):
    """Every way of every joint that this house allows, each once."""
    done = set()
    for n in range(max(len(w) for w in variants.WAYS.values())):
        pick = {variants.KEY[i]: ws[min(n, len(ws) - 1)][0] for i, ws in variants.WAYS.items()}
        for j in compute({**house, **pick})["joints"]:
            if (j["id"], j["way"]) not in done:
                done.add((j["id"], j["way"]))
                yield j


class Variants(unittest.TestCase):
    def test_every_way_can_be_built_and_is_in_balance(self):
        seen = set()
        for h in HOUSES:
            for j in every_way(h):
                at = (h, j["id"], j["way"])
                seen.add(at[1:])
                self.assertEqual(faults(j), [], at)
                self.assertTrue(j["fix"] and j["rows"] and j["build"] and j["kit"] and j["hours"] > 0, at)
                self.assertTrue(all(q > 0 and c > 0 for _, q, c in j["kit"]), at)
                for r in j["rows"]:
                    self.assertTrue(math.isfinite(r[4]) and r[4] >= 0, (at, r))
                    if r[3].startswith("at least"):
                        self.assertLessEqual(r[4], 1.001, (at, r))           # no nail closer to an edge than the code allows
                for case in {a["case"] for a in j["acts"]}:
                    a = [x for x in j["acts"] if x["case"] == case]
                    for i in range(3):
                        self.assertLess(abs(sum(x["n"] * x["way"][i] for x in a)), .03 * max(x["n"] for x in a) + .03, (at, case))
                for f in j["fix"]:                                         # every nail, screw and bolt really joins two pieces
                    n, hit = 200, {}
                    for i in range(n):
                        q = [a + (b - a) * (i + .5) / n for a, b in zip(f["a"], f["b"])]
                        for k, p in enumerate(j["parts"]):
                            if inside(p, q):
                                hit[k] = hit.get(k, 0) + 1
                    kinds = [j["parts"][k]["kind"] for k, v in hit.items() if v * math.dist(f["a"], f["b"]) / n >= 1]
                    if f["kind"] == "bolt":                                 # its head and nut may stand in the wool
                        kinds = [k for k in kinds if k != "ins"]
                    self.assertFalse({"ins", "gypsum"} & set(kinds), (at, f))
                    self.assertGreaterEqual(len(kinds), 2, (at, f))
        self.assertEqual(seen, {(i, w[0]) for i, ws in variants.WAYS.items() for w in ws})          # nothing in the list that no house can use

    def test_the_same_part_costs_the_same_everywhere(self):
        price = {}
        for h in HOUSES:
            for j in every_way(h):
                for name, _, p in j["kit"]:
                    if name.startswith(("Backing stud", "Second stud", "Nogging")):
                        continue                                            # timber, as long as the wall is high
                    self.assertAlmostEqual(price.setdefault(name, p), p, 4, (h, j["id"], j["way"], name))

    def test_parts_add_up_to_the_cost_rows(self):
        r = compute({})
        for j in r["joints"]:
            row = next(i for i in r["items"] if i["name"].startswith("Joints, " + variants.JOINTS[j["id"]][0]))
            self.assertAlmostEqual(sum(q * p for _, q, p in j["kit"]) * j["amount"], row["cost"], delta=.01 * row["cost"] + .5)

    def test_a_way_that_does_not_fit_is_not_used(self):
        for d, id in ((dict(j_joist_beam="ledger"), "joist_beam"), (dict(j_wall_floor="resin"), "wall_floor"), (dict(j_beam_pile="flat", foundation="pads"), "beam_pile"), (dict(j_roof_brace="screws"), "roof_brace"), (dict(j_truss_wall="screws", roof="mono", pitch=8, rafter_type="ijoist"), "truss_wall")):
            self.assertEqual(next(j for j in compute(d)["joints"] if j["id"] == id)["way"], "std", d)

    def test_choice_reaches_cost_hours_and_programme(self):
        for h in ({}, dict(foundation="slab", bracing="corner"), dict(joist_level="flush", bracing="strap")):
            for id in variants.JOINTS:
                for w in more(h, "joint:" + id, 0):
                    if not w["fits"]:
                        continue
                    d = {**h, **w["set"]}
                    r = compute(d)
                    j, row = next(j for j in r["joints"] if j["id"] == id), next(i for i in r["items"] if i["name"].startswith("Joints, " + variants.JOINTS[id][0]))
                    self.assertEqual(j["way"], w["key"])
                    self.assertAlmostEqual(row["cost"], row["qty"] * j["each"], 6)
                    self.assertAlmostEqual(w["diff"], r["costs"]["all"] - compute(h)["costs"]["all"], 6)
                    got = sum(x[-1] for s in more(d, "schedule", 0)["steps"] for x in s["rows"] if x[0] == row["name"])
                    self.assertAlmostEqual(got, 1, 2, (d, row["name"]))

    def test_cheapest_set_still_holds_together(self):
        """The page picks the best way joint by joint. All of them at once must hold too, by hand and in 3D."""
        for h in ({}, dict(foundation="slab"), dict(bracing="corner"), dict(joist_level="flush", roof="mono", pitch=8), dict(bracing="strap")):
            pick = {}
            for j in compute(h)["joints"]:
                ok = [w for w in more(h, "joint:" + j["id"], 0) if w.get("holds")]
                self.assertTrue(ok, (h, j["id"]))
                pick.update(min(ok, key=lambda w: w["diff"])["set"])
            r = compute({**h, **pick})
            self.assertLessEqual(max(j["use"] for j in r["joints"]), 1.004, (h, pick, [(j["id"], j["way"], j["use"]) for j in r["joints"] if j["use"] > 1]))
            self.assertLess(r["costs"]["all"], compute(h)["costs"]["all"])
            if shutil.which("node"):
                with tempfile.NamedTemporaryFile("w", suffix=".json") as f:
                    json.dump(more({**h, **pick}, "fem", 0), f); f.flush()
                    self.assertEqual(subprocess.run(["node", os.path.join(os.path.dirname(os.path.abspath(__file__)), "fem.house.js"), f.name]).returncode, 0, (h, pick))

    def test_more_wind_never_helps(self):
        for id, ws in variants.WAYS.items():
            for w in ws:
                use = []
                for v in (21, 24, 27):
                    j = next((j for j in compute({variants.KEY[id]: w[0], "wind": v, "bracing": "strap" if id == "strap" else "corner" if id == "holddown" else "osb_in"})["joints"] if j["id"] == id), None)
                    use.append(max((r[4] for r in j["rows"] if r[5] == "lift" and not r[3].startswith("at least")), default=0) if j else 0)
                if id not in ("sheet_edge", "wall_floor", "holddown", "strap"):       # these choose more fixings by themselves when the wind grows
                    self.assertTrue(use[0] <= use[1] + .02 and use[1] <= use[2] + .02, (id, w[0], use))

    def test_strengths_by_hand(self):
        """Each value worked out here from the formulas of Eurocode 5 with the numbers put in, not through the functions of the engine."""
        s = math.sqrt
        # staple 1.53 through 12 mm OSB: fh1 = 65 d^-0.7 t^0.1, fh2 = 0.082 rho d^-0.3, My = 240 d^2.6; both parts yield, two legs, x 1.2
        f1, f2, My = 65 * 1.53 ** -.7 * 12 ** .1, .082 * 350 * 1.53 ** -.3, 240 * 1.53 ** 2.6
        b = f2 / f1
        self.assertAlmostEqual(fasteners.sheathing_nail(kind="staple")[0], 1.15 * s(2 * b / (1 + b)) * s(2 * My * f1 * 1.53) / 1000 * 2 * 1.2 * .9 / 1.3, 3)
        # M12 in a slotted plate, 40 mm of glulam each side: wood 0.082 x 0.88 x 385 / 1.53 = 18.16 N/mm2, My = 0.3 x 400 x 12^2.6 = 76745 Nmm
        f, My = .082 * .88 * 385 / 1.53, .3 * 400 * 12 ** 2.6
        want = min(f * 40 * 12, f * 40 * 12 * (s(2 + 4 * My / (f * 12 * 1600)) - 1), 2.3 * s(My * f * 12)) / 1000
        self.assertAlmostEqual(fasteners.wood_steel_wood(40, f, fasteners.yielding(12, 400), 12)[0], want, 3)
        # smooth nail 3.4 with 48 mm in the wood: 20e-6 x 350^2 x 3.4 x 48 = 400 N
        self.assertAlmostEqual(fasteners.smooth_nail(52, 100, 3.4)[1], 20e-6 * 350 ** 2 * 3.4 * 48 / 1000 * .9 / 1.3, 4)
        # ring nail 5x150: 50e-6 x 350^2 x 5 x (83 - 5) = 2389 N
        self.assertAlmostEqual(fasteners.ring_nail(45, 150, 5, t_gap=22)[1], 2.38875 * .9 / 1.3, 4)
        # screw 8 with 60 mm of thread across the grain: 0.52 x 8^-0.5 x 60^-0.1 x 350^0.8 x 8 x 60
        self.assertAlmostEqual(fasteners.screw_pull(8, 60), .52 * 8 ** -.5 * 60 ** -.1 * 350 ** .8 * 480, 3)
        # washer head 20 mm: 10 x 400 = 4 kN
        self.assertAlmostEqual(fasteners.head_pull(20), 4 * .9 / 1.3, 4)
        # strap 60x2: gross 30 kN, net 0.9 x 46.5 x 2 x 330 / 1.25 = 22.1 kN, 18 nails of 1 kN
        self.assertAlmostEqual(structure.strap_strength((60, 2, 18), 1), 18, 6); self.assertAlmostEqual(structure.strap_strength((60, 2, 18), 9), .9 * 46.5 * 2 * 330 / 1250, 6)

    def test_checks_inside_the_variants_by_hand(self):
        row = lambda j, name: next(r for r in j["rows"] if r[0].startswith(name))
        val = lambda t: float(t.split()[0])
        def one(house, id, way):
            return next(j for j in compute({**house, variants.KEY[id]: way})["joints"] if j["id"] == id)
        # skew screws at 30 degrees: pull in one = U / 4 / cos 30; 37 mm of thread at 60 degrees to the grain
        j = one({}, "stud_plate", "screws")
        U = sum(a["n"] for a in j["acts"] if a["case"] == "lift" and not a["hold"])
        r = row(j, "Uplift, each screw")
        self.assertAlmostEqual(val(r[2]), U / 4 / math.cos(math.pi / 6), 1)
        self.assertAlmostEqual(val(r[3]), .52 * 5 ** -.5 * 37 ** -.1 * 350 ** .8 * 5 * 37 * 5 / 8 / (1.2 * .25 + .75) / 1000 * .9 / 1.3, 1)
        # continuous rod: stretch = T L / (E A)
        j = one({"bracing": "corner"}, "holddown", "rod")
        T = val(row(j, "M16 rod")[2]); L = val(row(j, "Rod gets longer")[0].split("over ")[1]) * 1000
        self.assertAlmostEqual(val(row(j, "Rod gets longer")[2]), T * 1e3 * L / (157 * 210000), 1)
        # strip under the joist: half the crossing force on 45 x 72 mm
        j = one({"joist_level": "flush"}, "joist_beam", "ledger")
        R = next(a["n"] for a in j["acts"] if a["case"] == "weight" and not a["hold"])
        self.assertAlmostEqual(val(row(j, "Joist crushing on the strip")[2]), R * 1e3 / (45 * 72), 1)


class Programme(unittest.TestCase):
    def test_order_and_crew(self):
        for d in ({}, {"foundation": "slab", "crew": 2}, {"foundation": "pads", "crew": 1, "roof": "mono"}, {"crew": 6}):
            q = more(d, "schedule", 0)
            t = {x["id"]: x for x in q["tasks"]}
            for a, b in (("walls", "trusses"), ("trusses", "roofing"), ("insul", "lining"), ("windows", "insul"), ("paint", "floors")):
                self.assertLessEqual(t[a]["end"] + t[a]["wait"], t[b]["start"], (d, a, b))
            for day in range(int(q["days"] * 2)):
                self.assertLessEqual(sum(k for x in q["tasks"] if x["trade"] == "crew" for a, k in x["blocks"] if a * 2 == day), q["crew"])

    def test_steps_cover_every_material_and_hour(self):
        kinds = ({}, {"foundation": "slab", "heating": "airwater"}, {"foundation": "pads", "heating": "stove", "roof": "mono", "pitch": 8, "bracing": "strap", "pv": 5}, {"partition": "aac", "tiles": "shower", "roofing": "shingle", "ceil_sheet": "osb", "vent": "hrv"},
                 {"joist_level": "flush", "floor_zone": "ready", "cavity": "0", "barrier": "gypsum", "inner": "double", "cladding": "render"}, {"heating": "airwater", "emit": "rad", "water": "well", "sewer": "bio", "roof": "mono", "pitch": 8, "rafter_type": "ijoist"}, {"heating": "combo", "outer": "none", "under": 0})
        for d in kinds:
            r, q = compute(d), more(d, "schedule", 0)
            got = {}
            for x in q["steps"]:
                for name, *_, part in x["rows"]:
                    got[name] = got.get(name, 0) + part
            for i in r["items"]:
                self.assertAlmostEqual(got.get(i["name"], 0), 1, 2, (d, i["name"]))
            self.assertAlmostEqual(sum(x["cost"] for x in q["steps"]) / sum(i["cost"] for i in r["items"]), 1, 2)
            t = {x["id"]: x for x in q["tasks"]}
            for x in q["steps"]:
                self.assertTrue(t[x["task"]]["start"] <= x["start"] < x["end"] <= t[x["task"]]["end"] + 1e-6, (d, x))

    def test_steps_come_in_a_buildable_order(self):
        for d in ({}, {"foundation": "slab"}, {"roof": "mono", "pitch": 8, "roof_brace": "deck"}):
            t = {x["id"]: x for x in more(d, "schedule", 0)["steps"]}
            for a, b in (("walls", "trusses"), ("trusses", "roofstraps"), ("trusses", "roofdeck"), ("underlay", "counter"), ("counter", "battens"), ("battens", "roof"), ("outerins", "barrier"), ("barrier", "windows"), ("windows", "cladbattens"), ("cladbattens", "cladding"),
                         ("wallwool", "vapour"), ("vapour", "cavity"), ("cavity", "cables"), ("cavity", "cold"), ("cables", "ceilboards"), ("cables", "boards"), ("cold", "innerboards"), ("wetmembrane", "tiles"), ("filler", "paint"), ("paint", "floorfin"), ("floorfin", "skirting"), ("windboard", "underwool"), ("floorins", "floorboard")):
                if a in t and b in t:
                    self.assertLessEqual(t[a]["end"], t[b]["start"] + .001, (d, a, b))

    def test_savings_are_real(self):
        for x in more({}, "savings", 0)["ideas"]:
            self.assertGreater(x["save"], 0)


class Fire(unittest.TestCase):
    def test_gypsum_and_thickness(self):
        a, b = compute()["fire"]["items"], compute({"inner": "double"})["fire"]["items"]
        self.assertAlmostEqual(fire.shield([dict(name="Gypsum board 12.5 mm", mm=12.5)])[0], 21, 3)
        self.assertGreater(b[0]["time"], a[0]["time"])


class Comfort(unittest.TestCase):
    def test_cooling_follows_the_time_constant(self):
        c = compute()["cool"]
        for q in c["cases"]:
            self.assertTrue(0 < q["hour"] < q["night"] < q["day"] < 20 - q["out"])        # degrees lost
        self.assertGreater(compute({"foundation": "slab"})["cool"]["tau"], c["tau"])

    def test_floor_loss_ignores_wall_insulation(self):
        u = {compute({"ins": i})["envelope"]["U"]["floor"] for i in [o["value"] for f in SCHEMA if f["key"] == "ins" for o in f["options"]]}
        self.assertEqual(len(u), 1)

    def test_furniture_does_not_overlap(self):
        for l, b in ((9.6, 1), (12, 2), (14.4, 3), (16.8, 4)):
            f = compute({"length": l, "bedrooms": b})["plan"]["furniture"]
            for i, p in enumerate(f):
                for q in f[i + 1:]:
                    x = min(p["box"][2], q["box"][2]) - max(p["box"][0], q["box"][0]); y = min(p["box"][3], q["box"][3]) - max(p["box"][1], q["box"][1])
                    self.assertFalse(x > .02 and y > .02, (l, p, q))

    def test_floor_layer_can_be_removed(self):
        self.assertFalse(any(x["key"] == "under" for x in compute({"under": 0})["layers"]["floor"]))


if __name__ == "__main__":
    unittest.main()
