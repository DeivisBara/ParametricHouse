# ParametricHouse

Concept calculator for a single-storey timber frame house in Latvia. Settings go in; room plans, frame, wind bracing,
foundation, layer build-ups, quantities, joints, building methods, cost and heat loss come out.

**Concept stage only. Not a structural design, an energy certificate or a quote.**

## Run

**One file, no internet, nothing to install:** download [`standalone/ParametricHouse.html`](standalone/ParametricHouse.html) and open it with
a double click in a current browser (tested in Chrome). Python, the 3D library and the fonts are packed inside.

**As a desktop program:** with [Node.js](https://nodejs.org) installed,

    cd desktop
    npm install
    npm start          # opens the window
    npm run dist       # makes a program file for this computer: Windows .exe, macOS .dmg or Linux AppImage, in desktop/dist

The File menu opens and saves projects, and makes a PDF report, a materials list and a fixings list (CSV for Excel). Without Node.js, start
"Desktop program" by hand under Actions on GitHub: it builds the program for Windows, macOS and Linux. The programs are not signed, so the
system warns at the first start. The browser version has the same choices under File.

**From the source files:** `python -m http.server 8000`, then open http://localhost:8000. This works offline too.

After a change: `python build_start.py && python build_standalone.py`.

## Layout

| File | Purpose |
|---|---|
| `engine/params.py` | Every input. The settings panel is generated from this list |
| `engine/catalogue.json` | Products, layers, timber strengths, sections and prices. `checked` names the few prices read from suppliers |
| `engine/layout.py` | Room planner: tries plans in three families against room targets and priorities |
| `engine/structure.py` | Loads, trusses or rafters, studs, bracing, joists, ground beams, supports |
| `engine/truss.py`, `engine/checks.py`, `engine/joints.py` | Truss forces, worked checks, load paths, joint types with fixings |
| `engine/variants.py`, `engine/alternatives.py` | Every way to make each joint, when it fits, and its geometry, checks, parts and hours |
| `engine/fasteners.py`, `engine/soil.py`, `engine/fire.py` | Nail, screw and bolt strength; screw piles and pads in five soils; fire resistance |
| `engine/fem.py`, `fem.js` | The whole house as 3D bars and boards with ten load cases (Python writes it), and the solver: statics, hinges, every board as a plane stress membrane on nail springs, linear buckling |
| `engine/schedule.py`, `engine/sequence.py` | Building programme for a chosen crew, and its small steps. Every row of the materials list is shared out over the steps |
| `engine/modular.py` | Cheaper choices, second-hand parts and replaceability |
| `engine/comfort.py`, `engine/furnish.py` | Cooling curve, CO₂, humidity, ducts, light map; furniture and appliances at real size |
| `engine/envelope.py`, `engine/moisture.py` | Layer build-ups, U-values, dew point (Glaser) |
| `engine/climate.py`, `engine/energy.py` | Riga weather, sun position, monthly heat balance, room heat loads, daylight |
| `engine/systems.py` | Water, drains, heating, ventilation and electricity placed on the plan |
| `engine/quantities.py` | Materials, hours, weights, building methods, joints |
| `engine/model.py` | `compute`, `influence`, `ranking` and `smallest`; plain data out, for the page now and an IFC writer later |
| `index.html`, `app.js`, `draw.js`, `views.js`, `views2.js` | Interface, plans, services, energy and joint pages |
| `fe.js`, `sketch.js` | 3D calculation views (model, diagrams, stresses, support forces, buckling) and the drawings of the hand calculations |
| `model3d.js`, `build4d.js` | 3D views and joints; the building sequence with every part |
| `build_standalone.py`, `standalone/` | Packs everything into one HTML file |
| `project.js` | Project files, CSV lists and the report, for the browser and the desktop program |
| `desktop/` | Electron window with a File menu around that file. The page itself has no access to files or the internet |
| `start.json` | Default house shown while Python loads. Rebuild with `python build_start.py` after engine changes |

Third-party parts: `lib/three.min.js` three.js 0.149 (MIT), `lib/barlow/` Barlow typeface (SIL OFL 1.1), `pyodide/` Pyodide 314.0.8 (MPL 2.0) with Python (PSF licence).

Tests: `python -m unittest discover -s tests` and `node tests/fem.test.js`. `tests/geometry.py` looks for parts that overlap, fixings that end in air
and fixings too close to an edge, in every way of every joint. `tests/desktop.test.js` drives the packed desktop program.

## Dependency order

Site and settings → room plan → openings and wall weights → roof → studs and bracing → floor → ground beams → supports
→ quantities → hours, weight and cost. Each step uses only earlier steps, so there are no loops.
`NODES` and `EDGES` in `engine/model.py` describe the network drawn in the Influence view.

## Known simplifications

- First-generation Eurocodes with recommended values, not checked against every Latvian national annex. No seismic design.
- Wind: EN 1991-1-4 zones for walls and roof. Wall sheets to EN 1995-1-1 method A. On a slab interior walls relieve the outside ones by at most a third, with assumed strengths; on beams and piles they are not counted as help, and the wall sheets also carry the wall between the beams. Interior walls are checked for the share that their stiffness attracts. The ceiling is assumed to be stiff.
- 3D model: linear. Boards are orthotropic plane stress membranes that touch the frame only through nails with linear slip; boards do not press on each other. Studs, joists and webs are hinged. Bracket slip, cracking and building stages are not modelled. Interior walls move to the 600 mm grid. Monopitch wind coefficients are approximate. Floor vibration is not checked.
- Fire: reduced cross-section method of EN 1995-1-2 with typical protection times.
- Programme: hours from the materials list; no rain, delivery or inspection delays.
- Ceiling sheet strength (1.2 kN/m gypsum, 4 kN/m OSB) and interior wall strengths are assumptions.
- Joints: Johansen formulas with typical nail, screw and bolt steel. Steel angles, hangers and brackets use typical values, not those of one product. Part prices are estimates. Use ETA values of the chosen products in the final design.
- Ground: EN 1997-1 design approach 2 with five typical soil profiles. They do not replace a soil survey or a pile load test. Settlement is a rough elastic value.
- Heat: ISO 13790 monthly idea, 41 K design temperature difference. An air-to-air unit is assumed to reach half of the closed rooms' need.
- Dew point: steady state. Air leaks are only marked, not calculated. Daylight: average daylight factor, no trees or neighbours. Cooling uses one time constant. Air movement is a sketch, not a simulation.
- Pipes, ducts and cables follow right-angled routes and ignore joist directions.
- Hours are estimates with 35 % added for handling. Most prices are estimates.
- Room targets are design values, not legal minimums. The planner ignores sun direction and plot shape.
