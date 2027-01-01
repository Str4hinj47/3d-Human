# Urban 3D Architectural Masterplan & Real-Building Tectonic Specification

**Role:** Principal 3D Urban Architect & Technical Environment Director  
**Coordinate & Export Standard:**
- **Primary Street Frontage:** `-Y` (`Azimuth = 0°`)
- **Secondary Cross Street:** `+X` (`Azimuth = +90°`)
- **Rear Service Alley:** `+Y` (`Azimuth = 180°`)
- **Side Party/Service Lot Line:** `-X` (`Azimuth = -90°`)
- **Vertical Axis & Ground Datum:** `+Z` Up, finished street curb-base resting cleanly at `Z = 0.000 m`
- **Scale:** `1.0 Blender Unit = 1.000 real-world meter`, positive applied transforms (`scale = 1, 1, 1`), outward manifold normals, explicit calibrated PBR materials (`Albedo + Normal + Roughness + Metallic + Transmission/IOR + Emission`).

---

## Part I — Architectural Research: Everything a Real Building Actually Has

Most 3D city buildings look synthetic ("colored boxes") because they omit **tectonic depth, water-shedding geometry, interior parallax, life-safety hardware, and utility/MEP infrastructure**. Every building in this masterplan is engineered across **12 physical building systems**:

### 1. Site, Curb & Streetscape Interface (`Z = 0.00 m – 0.18 m`)
- **Granite Street Curb (`150 mm` rise):** Chamfered upper arris (`25 mm` bevel) to resist tire spalling, segmented into `1.20 m` granite curb stones.
- **ADA Corner Curb Ramp:** Sloped concrete apron (`1:12` pitch) with **cast-iron tactile warning blister plate** (`truncated domes`) at the pedestrian crossing corner.
- **Broom-Finished Sidewalk Apron:** Control/expansion joints every `1.50 m`, recessed cast-iron utility vault covers, street tree pit with **slotted cast-iron tree grate & wrought-iron trunk guard**, cast-iron perimeter **traffic bollards**, fluted **streetlamp**, municipal **slatted steel waste receptacle**, and active street furniture (bistro sidewalk seating).

### 2. Ground-Floor Plinth & Water-Table Protection (`Z = 0.15 m – 4.95 m`)
- **Granite Splash Plinth (`500–600 mm` high):** Dense, low-porosity flamed dark granite course at the base of all masonry piers and beneath storefront windows (**storefront bulkheads**) to resist de-icing salts, rain splashback, and mechanical impact.
- **Rusticated Structural Piers & Pilasters:** Dressed Indiana limestone piers (`0.70–0.85 m` wide) with **deeply grooved horizontal rustication channels (`20 mm` deep)**, molded plinth bases, and capitals carrying upper masonry loads visually and structurally to grade.
- **Projecting Entablature / Belt Course (`Z = 4.50 m – 4.98 m`):** Architrave molding, sign-band frieze, carved **dentil course**, and projecting cornice shelf with an **angled top wash slope** and **underside drip throat** so rainwater drips clear of the glass storefronts below.

### 3. Active Commercial Storefronts & Separate Residential Entry
- **Chamfered 45° Corner Hero Entrance:** Recessed vestibule (`0.55–0.80 m` deep) sheltering pedestrians from rain and preventing outward-swinging doors from obstructing the public sidewalk.
- **Commercial Door Hardware:** Thermally broken dark-bronze anodized aluminum double doors, `38 mm` tubular stainless push/pull bars, brass kickplates (`250 mm`), overhead hydraulic door closer housings, threshold saddle, and glazed overhead **transom lite**.
- **Cantilevered Entrance Canopy:** Structural steel channel fascia + laminated glass deck suspended from **diagonal stainless steel tie-rods** with clevis forks and cast wall anchor rosettes.
- **Retail Storefront Bays:** Plate-glass display windows divided by extruded mullions & transom bars, upper clerestory lights, **retractable sloped fabric awnings** on tubular steel arms with scalloped valances, and **3D raised channel-letter signage** illuminated by curved **gooseneck conduit lamps**.
- **Dedicated Upper-Floor Residential Lobby:** Separate street entrance with paneled glazed door, **recessed brass intercom / directory callbox**, apartment mailbox bank, dimensional street address numbers (`"142"`), and warm **up/down architectural wall sconces**.

### 4. Upper Structural Wall Envelope (`Floors 2–5`, `3.40 m` Floor-to-Floor)
- **Real Wall Thickness (`360 mm`):** Exterior walls are modeled with true structural depth—never single-sided paper planes—creating authentic **`180–220 mm` deep window & door jamb reveals**.
- **Flemish/Running-Bond Fired Clay Brick:** Calibrated `215 × 65 mm` brick coursing with `10 mm` recessed concave lime mortar joints, kiln-fired color variation, and subtle ambient weathering.
- **Interlocking Limestone Quoins:** Alternating long (`580 mm`) and short (`340 mm`) dressed stone blocks reinforcing exterior corners with beveled edges.
- **Spandrel Panels & Soldier Courses:** Recessed brick spandrels between vertical window stacks accented by vertical soldier courses and intermediate stringcourses.

### 5. Multi-Part Fenestration (Window Tectonics)
Every punched window opening is a **7-component assembly**, never a flat colored quad:
1. **Deep Masonry Jamb & Head Reveal (`200 mm` inset)**
2. **Projecting Sloped Stone Sill (`140 mm` thick, `7°` outward wash)** with `80 mm` side **ears/horns** keyed into the brickwork and a drip groove underneath
3. **Structural Flat-Arch Stone Lintel with Projecting Central Keystone**
4. **Outer Perimeter Sub-Frame / Brick-Mold (`60 mm` profile)**
5. **Stepped Double-Hung Sashes:** Upper sash sits **`30 mm` proud (forward)** of the lower sash, separated by a horizontal **meeting/check rail**, complete with muntin glazing bars
6. **Physical Refractive Glazing (`IOR 1.52`, `Roughness 0.03`)** catching sky/street reflections while transmitting into the interior
7. **Varied Interior Window Treatments:** Venetian blinds & roller shades set at organic, non-uniform heights per window

### 6. Interior Architectural Depth & Lighting Parallax
- **Real Floor Slabs & Partition Walls:** Modeled concrete floor plates at every story (`Z = 0.18, 4.65, 8.05, 11.45, 14.85, 18.25 m`) plus interior partition walls and structural columns prevent "see-through hollow shell" artifacts.
- **Ground-Floor Retail Fit-Out:** Modeled bistro espresso/pastry counter, pendant warm ceiling globes, café tables, and bookshop shelving visible through the clear storefront glass.
- **Upper-Room Warm Illumination:** Recessed warm ceiling luminaire panels (`2900K–3200K`) with natural room-to-room variation.

### 7. Balconies & Exterior Vertical Egress (Fire Escape)
- **Cantilevered Balconies:** Molded stone slabs supported on **carved scroll/stepped corbel brackets**, accessed via glazed French double doors, enclosed by **`1.07 m` code-height wrought-iron guardrails** (`<100 mm` picket spacing, newel posts with ball finials, scrollwork frieze) and terracotta planter boxes.
- **Multi-Story Steel Fire Escape:** Slotted steel bar-grating landings bolted to structural piers with triangular gusset brackets, steel channel diagonal stair stringers with open treads & pipe handrails, counterbalanced **2nd-floor drop ladder**, and **gooseneck roof access ladder** cresting the parapet.

### 8. Classical Crown Cornice & Parapet Coping (`Z = 18.60 m – 20.20 m`)
- **Projecting Main Cornice:** Frieze band, dentil course, closely spaced **carved modillion S-brackets**, recessed soffit coffers, corona fascia, and ogee crown molding.
- **Perimeter Parapet Wall (`1.20 m` above roof deck, `380 mm` thick):** Conceals rooftop mechanical equipment from immediate street view and provides fall protection.
- **Standing-Seam Sheet-Metal Coping Cap:** Sloped slightly inward (`2%`) toward the roof membrane with raised standing-seam joints every `1.20 m` and overhanging drip cleats.

### 9. Engineered Commercial Roof Deck & Bulkhead Penthouse (`Z = 19.00 m – 22.65 m`)
- **Recessed SBS Modified-Bitumen Membrane Roof:** Set `1.20 m` below parapet coping (never a flat box top!), complete with **45° perimeter cant strips & metal counter-flashing** at all wall intersections.
- **Non-Slip Maintenance Walkway Pads:** High-visibility dark/safety-edged rubber paver paths routing technicians from the stair door to every serviceable unit without puncturing the membrane.
- **Stairwell & Elevator Overrun Penthouse Bulkhead:** Clad in brick base + standing-seam architectural metal panels, sloped metal roof, **hollow-metal roof access door** over a raised water-stop threshold curb, exterior vapor-proof bulkhead light, OSHA pipe guardrails, and **copper lightning arrestor rods**.

### 10. Rooftop MEP, HVAC, Exhaust & Renewable Systems
- **Packaged Commercial RTU HVAC Units on Insulated Curbs:** Raised `350 mm` galvanized roof curbs, ribbed sheet-metal cabinets with service doors & latches, louvered condenser coil intakes, **twin top-discharge fan shrouds with 3D swept axial fan blades & wire grilles**, local **NEMA electrical disconnect switches**, condensate traps, and **insulated rectangular supply/return sheet-metal ductwork** with flanged TDC joints plunging through curbed roof penetrations.
- **Commercial Kitchen Upblast Mushroom Exhaust Fan:** Dedicated grease-rated spun-aluminum exhaust fan serving the ground-floor bistro.
- **Plumbing Vent Stacks & Roof Drains:** `100 mm` cast-iron soil vent pipes with stepped EPDM neoprene boots + recessed **cast-iron dome strainer drains**.
- **Tilted Solar PV Array & Ballasted Cellular/Telecom Sled:** 6 framed monocrystalline PV panels on aluminum racking + non-penetrating steel sled carrying sector antennas and a microwave dish.

### 11. Stormwater Drainage, Fire Protection & Rear Alley Utilities
- **Through-Parapet Scuppers & Downspouts:** Rectangular sheet-metal scuppers piercing the rear parapet (plus secondary emergency overflow slots) feeding **tapered sheet-metal collector leader heads**, vertical `120 mm` downspouts with S-offsets, **wall-mounted steel pipe straps every `2.4 m`**, and **cast-iron base boots** over splash blocks.
- **Fire Department Connection (FDC):** Twin-inlet **polished brass Siamese Y-valve** at `0.95 m` AFF, chained caps, red `"AUTO SPKR"` wall sign, **Knox Box** rapid-entry key safe, and exterior **fire alarm bell & strobe**.
- **Electric, Gas & Split-HVAC Services:** **3-gang electric smart meter bank** with glass domes & **galvanized rigid conduit mast + weatherhead**, **diaphragm natural gas meter** with pressure regulator & **yellow steel concrete-filled protection bollards**, staggered **wall-mounted mini-split condenser units** on L-brackets with PVC line-set covers, **hollow-metal rear service door** with louver & cage security lamp, **CCTV camera**, and **enclosed commercial refuse/recycling bins**.

### 12. Physically-Based Surface Weathering (Zero Flat Vertex/Solid Colors)
- Every surface uses real-world UV texel scaling (`1.0 UV = 1.0 m` metric projection) backed by high-resolution procedural PBR maps (`Albedo`, `Tangent-Space Normal`, `Roughness`) plus Principled BSDF dielectric/conductor calibration (`Metallic`, `IOR`, `Transmission`, `Emission`), ensuring micro-surface realism in both **Blender Cycles** and exported **glTF 2.0 (`.glb`)**.

---

## Part II — City Masterplan: 6 Distinct Urban Building Typologies

To populate a believable, architecturally diverse city, all buildings share a **standardized `2.40 m / 3.60 m` structural module**, unified curb height (`0.15 m`), consistent eye-level scale, and coordinated utility grammar across **6 core urban typologies**:

| ID | Building Name & Typology | District Role | Footprint (Lot) | Stories / Height | Primary Envelope & Tectonic Signature | Key Rooftop & Street-Level Features | Status |
|---|---|---|---|---|---|---|---|
| **01** | **The Mercer Exchange**<br>*Heritage-Modern Corner Mixed-Use* | Main Street / Historic Commercial Core | `19.6 m × 17.2 m`<br>*(Bldg: `15.2 × 12.8 m`)* | 5 Stories + Penthouse<br>`22.65 m` peak |Flamed granite plinth, rusticated Indiana limestone ground piers, aged red-terracotta brick shaft, interlocking quoins, projecting bracketed cornice | 45° chamfered corner glass/tie-rod canopy, bistro & bookshop storefronts, striped awnings, wrought-iron balconies, steel fire escape, 2 RTU HVACs + ducts, solar array, rear alley meters/FDC/downspouts | **BUILT & VERIFIED (`v1.0`)** |
| **02** | **The Meridian Financial Center**<br>*Class-A Curtain-Wall Office Tower* | Central Business District (CBD) | `29.0 m × 25.0 m`<br>*(Tower: `21.0 × 18.0 m`)* | 12 Stories + Crown<br>`54.85 m` peak | Double-height honed Roman travertine colonnade podium, unitized low-E curtain wall, blue-silver shadow-box spandrels, bronze solar fins, Floor 8 setback terrace & wind-bracing X-chevrons | Twin 4-wing revolving glass doors, lobby concierge & optical turnstiles, Private Bank portal, illuminated louver crown, twin cooling towers + chilled-water piping, BMU gondola crane, dual FAA beacons, rear truck dock & twin FDCs | **BUILT & VERIFIED (`v1.0`)** |
| **03** | **The Linden Courtyard Flats**<br>*Contemporary Multi-Family Residential* | High-Density Urban Neighborhood | `26.0 m × 22.0 m`<br>*(U-Courtyard: `20.4 × 15.2 m`)* | 6 Stories + Penthouse<br>`23.90 m` peak | Board-formed architectural concrete podium, fluted kiln-fired terracotta & charcoal fiber-cement rainscreen, oiled Western Red Cedar inner courtyard walls & balcony soffits | Underground parking garage portal with 2.10 m clearance bar & Red/Green signal, landscaped U-courtyard & commuter bike shelter, staggered balconies & bronze sun-louvers, sedum green roof & pergola, 6 VRF heat pumps + 8 solar PV panels | **BUILT & VERIFIED (`v1.0`)** |
| **04** | **The Central Civic Athenaeum & Metro Pavilion**<br>*Monumental Civic / Cultural Landmark* | Civic Plaza & Transit Interchange | `27.2 m × 19.2 m`<br>*(Stylobate: `27.2 × 19.2 m`)* | 3 Monumental Stories + Clock Tower<br>`28.72 m` peak | 1.35m bush-hammered granite stylobate podium, monumental fluted limestone ashlar colonnade piers, 11.0m structural glass curtain bays, angled patinated-bronze brise-soleil fins, north-light sawtooth clerestory roof, copper standing-seam roof & parapet crown | 12.0m monumental granite steps with bronze nosings & flanking wing walls, code-compliant 1:12 ADA switchback ramp with level landings & dual-height stainless handrails, bronze step-edge LED strips, civic four-faced clock tower with backlit clocks & copper pyramid spire, Athenaeum entablature frieze sign, metro pavilion with glass curtain walls, fare gates, sloped escalator & glass canopy | **BUILT & VERIFIED (`v1.0`)** |
| **05** | **Foundry Works No. 4**<br>*Adaptive-Reuse Industrial Loft & Logistics* | Makers / Warehouse / Harbor District | `26.0 m × 18.0 m` | 4 High-Bay Stories<br>`20.40 m` peak | Soot-weathered dark red brick with stepped brick corbeling, cast-iron pilasters, arched multi-pane steel factory sash windows, exposed steel tie-rod star plates | Raised `1.20 m` concrete truck loading dock with rubber dock bumpers, 2 corrugated roll-up bay doors, cantilevered Pratt-truss hoist beam, rooftop riveted steel/cedar water tank on cross-braced dunnage, cyclone dust collector | Planned — Phase 5 |
| **06** | **Precinct 7 Urgent Care & Fire-EMS**<br>*Civic Emergency & Healthcare Corner* | Neighborhood Arterial / Service Node | `22.0 m × 18.0 m` | 3 Stories + Mast<br>`16.80 m` peak | High-durability glazed ceramic rainscreen tile + architectural precast concrete panels, high-visibility red/white aluminum portal frames | 2 drive-thru apparatus/ambulance bays with red glazed bi-fold sectional doors, cantilevered weather apron canopy, acoustic-louvered backup diesel generator enclosure, illuminated red cross / EMS signage, rooftop lattice radio mast | Planned — Phase 6 |

---

## Part III — Detailed Architectural Blueprints for Building Types 02–06

### Type 02 — *The Meridian Financial Center* (Class-A Office High-Rise)
- **Structural Grid:** `7.20 m × 7.20 m` perimeter steel/composite column grid; `6.00 m` lobby ground floor + `3.90 m` typical office floor-to-floor + `5.20 m` mechanical outrigger floor.
- **Curtain Wall Assembly:** `65 mm × 180 mm` extruded aluminum mullions at `1.50 m` horizontal spacing, horizontal vision/spandrel transoms, low-E solar-control double glazing (`IOR 1.52`, subtle cool-neutral reflection) with recessed dark insulated shadow-box spandrel cavities hiding concrete slab edges and perimeter HVAC induction units.
- **Ground Level:** Recessed colonnade arcade, 4-wing stainless **revolving entrance door** flanked by ADA swing doors, granite security turnstiles visible inside the double-height lobby, underground loading bay ramp on `+Y`.
- **Crown & Roof:** Louvered mechanical screen wall concealing two fiberglass/galvanized **cooling towers**, chilled-water header pipes, **BMU davit track** for facade cradle maintenance, and twin **FAA L-810 red obstruction lights**.

### Type 03 — *The Linden Courtyard Flats* (Contemporary Residential Block)
- **Massing:** Street-wall U-plan wrapping a semi-private landscaped south courtyard, stepping back `2.40 m` at Floor 6 for penthouse terraces.
- **Envelope:** Exposed board-formed concrete base (`Z = 0.0–4.2 m`) transitioning to ventilated **fiber-cement rainscreen panels** with visible horizontal/vertical open reveal joints (`12 mm`), aluminum window pods, and warm cedar wood plank soffits beneath every balcony.
- **Street & Basement Access:** Sloped concrete **underground garage ramp** (`15%` grade with transition slopes), overhead yellow/black height-clearance bar (`2.10 m`), motorized aluminum slat roll-up gate, keycard pedestal, convex blind-spot mirror, and package locker vestibule.
- **Roof:** Intensive **green roof** planter beds with sedum/ornamental grasses, timber/steel shade pergola, communal deck pavers on pedestals, elevator bulkhead, and centralized **air-to-water VRF heat pump bank**.

### Type 04 — *Central Civic Athenaeum & Metro Pavilion* (Civic Landmark)
- **Massing:** Symmetrical neoclassical-modern pavilion raised on a `1.35 m` granite podium (**stylobate**) to establish civic permanence above flood/street datum.
- **Circulation:** `12.0 m` wide monumental granite front steps interwoven with a **code-compliant ADA switchback ramp** (`1:12` slope, `1.50 m` level landings, dual-height `900 mm / 700 mm` brushed stainless handrails) + integrated metro escalator canopy on `+X`.
- **Facade:** Full-height limestone ashlar piers alternating with `11.0 m` tall structural glass curtain bays shaded by angled **patinated bronze brise-soleil fins** tuned to block high summer sun while admitting winter daylight.
- **Roof:** North-facing **sawtooth clerestory skylights** flooding the upper reading room with diffuse daylight, copper standing-seam flashing, and concealed perimeter box gutters.

### Type 05 — *Foundry Works No. 4* (Adaptive-Reuse Industrial Loft)
- **Massing:** Heavy-timber & cast-iron mill construction (`4.40 m` floor-to-floor) with thick load-bearing soot-weathered brick piers, corbeled brick spandrel hoods, and cast-iron **seismic star tie-rod washers** anchored through the masonry at each floor line.
- **Fenestration:** Segmental-arched brick window heads with `4 × 5` divided-lite black steel factory casement sashes (including pivoted center hopper vents).
- **Logistics & Loading Dock:** Raised `1.20 m` reinforced concrete truck dock along `+X`/`+Y`, steel edge angle, laminated **rubber dock bumpers**, two corrugated galvanized **coiling overhead doors**, yellow pipe bollards, exterior steel staircase, and a projecting overhead **I-beam monorail hoist**.
- **Roof:** Iconic **rooftop cedar-stave water tank** with steel tension hoops and conical cap mounted on a riveted cross-braced steel dunnage tower, galvanized **cyclone dust separator**, and brick boiler chimney stack with iron bands.

### Type 06 — *Precinct 7 Urgent Care & Municipal Emergency Station*
- **Massing:** High-visibility corner civic utility building combining ground-floor drive-thru emergency vehicle bays with 2 stories of clinical/operations rooms above.
- **Apparatus / Ambulance Bays:** Two `4.20 m × 4.40 m` clear-span openings with **four-fold red powder-coated glazed sectional doors**, concrete apron trench drain with cast-iron grating, red/green bay traffic signal beacons, and a `3.20 m` cantilevered steel weather canopy.
- **Resilience Infrastructure:** Dedicated fenced/walled **emergency power yard** housing an acoustic-attenuated **diesel backup generator**, belly fuel tank vent risers, automatic transfer switch (ATS) cabinet, oxygen/medical-gas manifold cage, and a `7.5 m` rooftop **galvanized lattice communications tower** with VHF/UHF whip antennas and microwave link.

---

## Part IV — Engineering Specification for Building 01 (*The Mercer Exchange*)

- **Script:** `buildings/bldg_01_mercer_exchange.py`
- **PBR Texture Generator:** `buildings/shared/pbr_textures.py`
- **Deliverable Exports:**
  - `exports/bldg_01_mercer_exchange.blend` (Native Blender 4.3 scene with packed/linked PBR textures & organized subsystem meshes)
  - `exports/bldg_01_mercer_exchange.glb` (Game/WebGPU-ready glTF 2.0 binary with embedded PBR textures, normal maps, roughness maps, and real-world metric scale)
- **Subsystem Object Hierarchy (12 Named Meshes for Focused Inspection):**
  1. `01_Site_Streetscape_Plinth` — Sidewalk, granite curbs, ADA ramp & tactile pad, tree pit/grate/guard/tree, bollards, streetlamp, waste bin, bistro patio table & chairs
  2. `02_Ground_Limestone_Plinth` — Flamed granite splash base & bulkheads, rusticated Indiana limestone piers, chamfered corner portal, entablature belt course with dentils & drip cornice
  3. `03_Storefront_And_Entries` — Chamfered corner double doors + glass/steel tie-rod marquee canopy, Bistro & Bookshop mullion storefronts, striped canvas awnings, 3D channel signage, gooseneck lamps, residential lobby door, intercom, mailboxes, sconces
  4. `04_Upper_Brick_Shaft_And_Quoins` — 360mm-thick punched brick masonry walls (Floors 2–5), interlocking limestone corner quoins, soldier courses, 5th-floor stringcourse
  5. `05_Deep_Window_Assemblies` — 60+ multi-part windows (sloped stone sills with ears, keystone flat-arch lintels, recessed frames, stepped upper/lower double-hung sashes, muntins, refractive glass, varied interior blinds)
  6. `06_Interior_Rooms_And_Lighting` — All 5 floor slabs, partition walls, ground-floor bistro counter/pendants/tables, bookshop shelves, warm upper-floor room illumination
  7. `07_Balconies_And_Planters` — Molded cantilevered stone balconies on corbel brackets, French doors, wrought-iron guardrails with finials & scrollwork, terracotta planters & foliage
  8. `08_Exterior_Steel_Fire_Escape` — 4-story steel grating platforms, triangular wall brackets, diagonal stair stringers & open treads, handrails, counterbalanced drop ladder, roof gooseneck ladder
  9. `09_Main_Cornice_And_Parapet_Crown` — Classical main cornice with S-curve modillion brackets, dentils & crown molding, 380mm perimeter masonry parapet wall, standing-seam metal coping cap
  10. `10_Roof_Deck_And_Penthouse` — Recessed SBS membrane roof deck, 45° cant strips & flashing, maintenance walkway pads, brick/standing-seam stair-elevator bulkhead, hollow-metal roof door, OSHA railing, lightning rods
  11. `11_Rooftop_MEP_HVAC_And_Solar` — 2 curbed RTU HVAC units with swept axial fan blades, wire guards & flanged rectangular ductwork, kitchen mushroom exhaust fan, plumbing vent stacks, dome roof drains, tilted solar PV array, cellular antenna sled
  12. `12_Rear_Alley_Utilities_And_Drainage` — Through-parapet scuppers, collector leader heads, strapped downspouts & cast-iron boots, brass Siamese FDC + `"AUTO SPKR"` sign + alarm bell, 3-gang electric meter bank & conduit mast, gas meter + yellow protection bollards, 3 wall-mounted mini-split AC condensers with line-sets, rear hollow-metal exit door, cage light, CCTV camera, and wheeled refuse bins

---

## Part V — Engineering Specification for Building 04 (*The Central Civic Athenaeum & Metro Pavilion*)

- **Script:** `buildings/bldg_04_athenaeum_metro.py`
- **PBR Texture Generator:** `buildings/shared/pbr_textures.py` (adds `copper_patina_*`, `limestone_fluted_*`, and civic signage plates)
- **Deliverable Exports:**
  - `exports/bldg_04_athenaeum_metro.blend` (Native Blender 4.3 scene with packed/linked PBR textures & organized subsystem meshes)
  - `exports/bldg_04_athenaeum_metro.glb` (Game/WebGPU-ready glTF 2.0 binary with embedded PBR textures, normal maps, roughness maps, and real-world metric scale)
- **Subsystem Object Hierarchy (12 Named Meshes for Focused Inspection):**
  1. `01_Civic_Plaza_Streetscape` — Slate paver civic plaza slab, asphalt curb strip, granite curbs, ADA tactile warning pads, stainless bollards, bronze streetlamps with outward arms & LED heads, linden tree planters with soil/mulch/canopy & ornamental shrubs, cedar plaza benches, civic flagpole with brass finial & red flag
  2. `02_Granite_Stylobate_Podium` — 1.35m granite stylobate: bottom base course, main stylobate block, top cornice course, bronze drip-edge band, and flush bronze water-table base molding
  3. `03_Monumental_Steps_And_ADA_Ramp` — 12.0m-wide monumental granite steps (9 risers × 0.15m, 0.667m treads) with bronze nosings, flanking wing walls, 1:12 ADA switchback ramp with two runs + level landings, granite curbs, dual-height (900/700mm) brushed-stainless handrails with posts, and bronze step-edge LED strips
  4. `04_Limestone_Ashlar_Piers` — Full-height fluted limestone ashlar piers on all four facades (front, back, both sides) with projecting base & capital bands, plus fluted corner pilasters on the clock tower shaft
  5. `05_Glass_Curtain_Bays_And_Mullions` — 11.0m-tall structural glass curtain bays with steel mullion grids & transoms on all facades, monumental bronze double entrance doors with glass insets & canopy, and a book-return sign post
  6. `06_BriseSoleil_Bronze_Fins` — Angled patinated-bronze brise-soleil fins shading the front and side glass bays, with bronze top & bottom rails
  7. `07_Interior_Reading_Rooms_And_Stacks` — Multi-story terrazzo floor slabs, ceiling coffer emitters, perimeter book stacks with colored book spines, reading tables, central stair core with stainless handrails, and upper reading room under the sawtooth with warm ambient glow
  8. `08_Sawtooth_Clerestory_Roof` — North-facing sawtooth clerestory roof: glazed panels tilted 35°, steel mullions, solid limestone back walls, copper ridge caps & eave flashing
  9. `09_Copper_Roof_And_Parapet_Crown` — Patinated copper standing-seam roof slab, limestone parapet walls, projecting copper coping caps, and concealed perimeter box gutters
  10. `10_Civic_Clock_Tower_And_Frieze` — Limestone clock tower shaft with plinth & cornice, recessed clock stage with backlit four-faced civic clocks & brass rims, copper drum + pyramid spire with brass finial, and the Athenaeum entablature frieze sign above the entrance
  11. `11_Metro_Pavilion_And_Escalator` — Granite metro pavilion plinth with glass curtain walls & steel mullions on 3 faces, bronze base molding, entrance doors, fare-gate turnstiles, metro portal sign, sloped escalator truss with treads & handrails, and sloped glass escalator canopy with bronze fascia & support posts
  12. `12_Rooftop_MEP_And_Utilities` — Acoustic-louvered mechanical penthouse with RTU units, fan cylinders & exhaust stack, communications antenna mast on the clock spire, copper downspouts, roof drains, and electric meter bank cabinet with indicator lights
