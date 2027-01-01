import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';

// ============================================================================
// BUILDING CATALOG — BLDGS 01–04 + FULL 4-BUILDING CITY AVENUE MODE
// Note on glTF Y-up coordinate mapping from Blender Z-up:
//   Blender (x, y, z) -> Three.js (x, z, -y)
//   Front (-Y in Blender)     -> +Z in Three.js
//   Side  (+X in Blender)     -> +X in Three.js
//   Rear  (+Y in Blender)     -> -Z in Three.js
// ============================================================================

const BUILDINGS = {
  bldg04: {
    id: 'bldg04',
    badge: 'BLDG 04 · BUILT',
    title: 'The Central Civic Athenaeum & Metro Pavilion',
    address: '1 Civic Plaza',
    dims: '26.0m × 19.0m × 28.72m',
    url: './models/bldg_04_athenaeum_metro.glb',
    poster: '/models/poster_bldg_04.png',
    cutawayHide: ['05_Glass_Curtain_Bays_And_Mullions', '06_BriseSoleil_Bronze_Fins'],
    warmLights: [
      { pos: [-2.0, 5.0, 7.4], intensity: 20, distance: 18 },    // Grand reading hall
      { pos: [4.0, 5.0, 7.4], intensity: 16, distance: 16 },     // East stacks reading room
      { pos: [0.0, 11.6, 7.4], intensity: 14, distance: 14 },    // Upper reading room under sawtooth
      { pos: [2.0, 14.5, 6.0], intensity: 12, distance: 12 },    // Clock belfry
      { pos: [15.5, 4.5, 3.7], intensity: 16, distance: 15 },    // Metro pavilion interior
      { pos: [19.5, 7.0, 4.0], intensity: 14, distance: 13 },    // Metro escalator canopy
    ],
    cameras: [
      { key: 'hero', label: 'Hero Civic Plaza', pos: [34.0, 20.0, 38.0], target: [4.5, 12.0, 2.0] },
      { key: 'steps', label: 'Monumental Steps', pos: [8.0, 3.5, 26.0], target: [0.0, 4.0, 2.5] },
      { key: 'clock', label: 'Clock Tower & Frieze', pos: [22.0, 16.0, 24.0], target: [0.0, 17.0, -2.0] },
      { key: 'sawtooth', label: 'Sawtooth Clerestory', pos: [-20.0, 15.0, 26.0], target: [0.0, 13.5, 14.5] },
      { key: 'metro', label: 'Metro Pavilion & Escalator', pos: [24.0, 8.0, 22.0], target: [19.5, 6.0, 3.5] },
      { key: 'roof', label: 'Rooftop MEP & Antenna', pos: [14.0, 40.0, 30.0], target: [0.0, 17.5, 14.5] },
      { key: 'interior', label: 'Reading Hall Cutaway', pos: [-18.0, 12.0, 22.0], target: [0.0, 5.0, 7.4] },
    ],
    subsystems: {
      '01_Civic_Plaza_Streetscape': {
        code: '01',
        label: 'Civic Plaza & Streetscape',
        desc: 'Slate paver civic plaza with granite curbs, ADA tactile warning pads, stainless bollards, bronze streetlamps, linden tree planters with canopy, cedar benches, and a civic flagpole.',
        explode: [0, -2.2, 0],
      },
      '02_Granite_Stylobate_Podium': {
        code: '02',
        label: 'Granite Stylobate Podium',
        desc: '1.35m projecting granite stylobate podium with base course, main block, top cornice course, bronze drip edge, and flush water-table base molding.',
        explode: [0, 0, 0],
      },
      '03_Monumental_Steps_And_ADA_Ramp': {
        code: '03',
        label: 'Monumental Steps & ADA Ramp',
        desc: '12.0m-wide monumental granite front steps with bronze nosings and flanking wing walls, code-compliant 1:12 switchback ADA ramp with level landings and dual-height brushed-stainless handrails, plus bronze step-edge LED strips.',
        explode: [2.4, 0.3, 2.4],
      },
      '04_Limestone_Ashlar_Piers': {
        code: '04',
        label: 'Limestone Ashlar Piers',
        desc: 'Full-height fluted limestone ashlar piers on all four facades with projecting base and capital bands, plus fluted corner pilasters on the clock tower shaft.',
        explode: [0, 2.6, 0],
      },
      '05_Glass_Curtain_Bays_And_Mullions': {
        code: '05',
        label: 'Glass Curtain Bays & Mullions',
        desc: '11.0m-tall structural glass curtain bays with steel mullion grids and transoms on all facades, monumental bronze entrance doors with glass insets, bronze entrance canopy, and a book-return sign post.',
        explode: [4.2, 3.0, 4.2],
      },
      '06_BriseSoleil_Bronze_Fins': {
        code: '06',
        label: 'Brise-Soleil Bronze Fins',
        desc: 'Angled patinated-bronze brise-soleil fins shading the glass curtain bays on the front and side facades, with bronze top and bottom rails.',
        explode: [6.4, 3.4, 6.4],
      },
      '07_Interior_Reading_Rooms_And_Stacks': {
        code: '07',
        label: 'Interior Reading Rooms & Stacks',
        desc: 'Multi-story terrazzo floor slabs, ceiling coffer emitters, perimeter book stacks with colored book spines, reading tables, a central stair core, and an upper reading room under the sawtooth with warm ambient glow.',
        explode: [0, 1.6, 0],
      },
      '08_Sawtooth_Clerestory_Roof': {
        code: '08',
        label: 'Sawtooth Clerestory Roof',
        desc: 'North-facing sawtooth clerestory skylight roof with glazed panels, steel mullions, solid limestone back walls, copper ridge caps, and copper eave flashing.',
        explode: [0, 5.2, 6.8],
      },
      '09_Copper_Roof_And_Parapet_Crown': {
        code: '09',
        label: 'Copper Roof & Parapet Crown',
        desc: 'Patinated copper standing-seam roof slab over the main pavilion, limestone parapet walls, projecting copper coping caps, and concealed perimeter box gutters.',
        explode: [0, 8.0, 0],
      },
      '10_Civic_Clock_Tower_And_Frieze': {
        code: '10',
        label: 'Civic Clock Tower & Frieze',
        desc: 'Limestone clock tower shaft with projecting plinth and cornice, recessed clock stage with backlit four-faced civic clocks and brass rims, copper drum and pyramid spire with brass finial, and the Athenaeum entablature frieze sign above the entrance.',
        explode: [-3.6, 3.6, -2.0],
      },
      '11_Metro_Pavilion_And_Escalator': {
        code: '11',
        label: 'Metro Pavilion & Escalator',
        desc: 'Granite metro pavilion plinth with glass curtain walls and steel mullions, bronze entrance doors, fare-gate turnstiles, a portal sign, sloped escalator with steel truss and treads, and a sloped glass escalator canopy with bronze fascia.',
        explode: [7.0, 1.2, -3.5],
      },
      '12_Rooftop_MEP_And_Utilities': {
        code: '12',
        label: 'Rooftop MEP & Utilities',
        desc: 'Acoustic-louvered mechanical penthouse with RTU units and fan cylinders, exhaust stack, lattice-supported communications antenna mast on the clock spire, copper downspouts, roof drains, and an electric meter bank cabinet.',
        explode: [-4.0, 4.0, -4.0],
      },
      '13_Entrance_Portico_And_Colonnade': {
        code: '13',
        label: 'Entrance Portico & Colonnade',
        desc: 'Deep fluted-limestone entrance portico with five Doric columns, base plinths, capitals, entablature with triglyph frieze, projecting cornice, side walls, and a terrazzo portico floor.',
        explode: [-6.4, 4.8, -6.4],
      },
      '14_Plaza_Fountain_And_Water_Feature': {
        code: '14',
        label: 'Plaza Fountain & Water Feature',
        desc: 'Tiered civic fountain with granite outer basin, marble water basin, stacked water bowls, brass jet nozzles, and LED rim lighting.',
        explode: [8.0, 5.6, 8.0],
      },
      '15_Public_Art_And_Sculpture': {
        code: '15',
        label: 'Public Art & Sculpture',
        desc: 'Tiered granite sculpture plinths with abstract bronze civic sculptures, geometric forms, brass finials, and engraved bronze plaques.',
        explode: [-8.0, 6.4, -8.0],
      },
      '16_Rooftop_PV_And_Green_Roof': {
        code: '16',
        label: 'Rooftop PV Array & Green Roof',
        desc: 'Tilted photovoltaic solar array with steel mounting rails and status LEDs on the south roof, plus a sedum green roof with planter boxes, shrubs, and a wood walkway on the north roof.',
        explode: [0, 9.6, 8.4],
      },
      '17_Building_Envelope_Moldings': {
        code: '17',
        label: 'Building Envelope Moldings',
        desc: 'Limestone entablature cornice, belt course, dentil course, bronze ovolo moldings, window architrave surrounds, and foundation plinth water-table molding around the full envelope.',
        explode: [4.8, 7.2, 4.8],
      },
      '18_Site_Perimeter_And_Streetscape': {
        code: '18',
        label: 'Site Perimeter & Streetscape',
        desc: 'Granite perimeter wall with bronze coping, planting strip with shrub border, bollard lights, stainless wayfinding signage posts, curb extensions, and tree grates along the site frontage.',
        explode: [-9.6, 8.0, -9.6],
      },
      '19_Interior_Circulation_And_Stairways': {
        code: '19',
        label: 'Interior Circulation & Stairways',
        desc: 'Second stair core with balustrades and handrails, mezzanine railings with decorative balusters on two levels, glass-walled elevator shaft with bronze doors, interior atrium void railing, and landing platforms at each floor.',
        explode: [0, 10.8, 10.8],
      },
      '20_Window_Reveals_And_Glazing_Details': {
        code: '20',
        label: 'Window Reveals & Glazing Details',
        desc: 'Bronze window reveal frames around all glass curtain bays, limestone sill courses, transom bars above entrance doors, decorative mullion caps, and bronze cross-mullion glazing pattern insets on upper bays.',
        explode: [5.6, 8.4, 5.6],
      },
      '21_Sculptural_Ornament_And_Cresting': {
        code: '21',
        label: 'Sculptural Ornament & Cresting',
        desc: 'Limestone gargoyles with bronze spouts at all four roof corners, carved stone relief panels with bronze border frames, decorative bronze cresting finials on the parapets, modillion brackets under the cornice, and finial ornaments on the clock spire.',
        explode: [-8.0, 9.6, -8.0],
      },
      '22_Roof_Structure_And_Framing': {
        code: '22',
        label: 'Roof Structure & Framing',
        desc: 'Steel roof trusses with vertical and diagonal web members, purlins running across the roof surface, collar beams at the gable ends, steel roof access catwalk with railings, gable framing at the clock tower, and penthouse structural beams.',
        explode: [0, 11.2, -8.4],
      },
      '23_Plaza_Paving_Inlays_And_Directional_Details': {
        code: '23',
        label: 'Plaza Paving Inlays & Details',
        desc: 'Decorative marble and granite paving inlay rings at key plaza nodes, directional granite paving strips leading to the entrance, bronze engraved pavement markers, paving border bands, illuminated LED paver grid, and a granite compass rose at the plaza center.',
        explode: [0, -11.2, 0],
      },
      '24_Landscaping_And_Rain_Gardens': {
        code: '24',
        label: 'Landscaping & Rain Gardens',
        desc: 'Curbed rain garden bioswale with gravel and shrub planting along the rear boundary, additional tree planters with grates, ornamental corner trees, ground cover planting beds along the stylobate, curb extension planters, and a bronze trellis with climbing vines.',
        explode: [9.6, 9.6, 9.6],
      },
      '25_Entrance_Canopy_And_Door_Hardware': {
        code: '25',
        label: 'Entrance Canopy & Door Hardware',
        desc: 'Bronze entrance door frames with raised panel detail, glass vision portholes, polished brass handles, threshold plates, brass door knockers, mail slot, address plaque, and LED canopy light strips.',
        explode: [-10.8, 5.6, -10.8],
      },
      '26_Interior_Decorative_Finishes_And_Lighting': {
        code: '26',
        label: 'Interior Decorative Finishes & Lighting',
        desc: 'Oak wall wainscot paneling on all interior surfaces, bronze picture rails, decorative plaster ceiling rosettes, brass wall sconces, bronze pendant chandeliers with glowing arms, coffered ceiling beams, and terrazzo floor inlay with bronze dividers.',
        explode: [0, 12.0, 0],
      },
      '27_Rooftop_Mechanical_Screening': {
        code: '27',
        label: 'Rooftop Mechanical Screening',
        desc: 'Louvered mechanical screening walls around the penthouse with steel slats on all four faces, copper cap with bronze band, steel equipment platform with stainless railing, cylindrical exhaust vents, and louvered enclosures covering the condenser units.',
        explode: [5.6, 10.8, -8.4],
      },
      '28_Site_Lighting_And_Wayfinding': {
        code: '28',
        label: 'Site Lighting & Wayfinding',
        desc: 'Bronze wall-mounted floodlights on all facades, recessed ground step lights along the steps and ramp, illuminated paving lights on the walkway, stainless directory sign at the plaza entrance, directional ground lights, under-canopy light strips, and vertical step-face light strips.',
        explode: [-11.2, -11.2, 0],
      },
      '29_Entry_Plaza_Furnishings': {
        code: '29',
        label: 'Entry Plaza Furnishings',
        desc: 'Cedar benches with bronze frames in varied orientations, stainless bike racks with center bars, bronze split-bin trash receptacles, granite planter boxes with trees, stainless drinking fountain, bronze information kiosk with dual signage panels, and LED-rimmed planters at the steps approach.',
        explode: [11.2, 11.2, 11.2],
      },
      '30_Structural_Foundations_And_Basement': {
        code: '30',
        label: 'Structural Foundations & Basement',
        desc: 'Granite foundation footings below the stylobate, concrete basement walls with vertical fluting, steel basement access hatch with handle, stepped granite retaining wall at the rear, bronze weep holes for drainage, utility conduit markers, column footings under the portico, and a steel utility vault cover.',
        explode: [0, -12.0, 0],
      },
      '31_Clock_Tower_Interior_And_Bell_Mechanism': {
        code: '31',
        label: 'Clock Tower Interior & Bell',
        desc: 'Tower interior belfry floors, fluted limestone structural columns, cast bronze bell with yoke and rope, decorative clock mechanism gears, brass dial ring with hour markers, arched belfry openings with bronze surrounds, balustrade railing, and steel spire access ladder.',
        explode: [-10.4, 6.4, 10.4],
      },
      '32_Interior_Reading_Room_Furniture_And_Fixtures': {
        code: '32',
        label: 'Interior Furniture & Fixtures',
        desc: 'Oak reading desks with brass lamps and drawer pulls, study carrel dividers with individual lamps, card catalog cabinets with brass pulls, periodical display shelves with colored spines, reading lounge armchairs, and a central lectern.',
        explode: [0, 13.6, 0],
      },
      '33_Metro_Pavilion_Interior_Details': {
        code: '33',
        label: 'Metro Pavilion Interior Details',
        desc: 'Stainless ticket machines with glowing screens, fare gate barrier arms, extended tactile platform paving, stainless platform benches, backlit platform signage, linear ceiling light fixtures, terrazzo floor with bronze divider lines, and interior wall paneling.',
        explode: [8.4, 8.4, -10.4],
      },
      '34_Facade_Carved_Reliefs_And_Ornaments': {
        code: '34',
        label: 'Facade Carved Reliefs & Ornaments',
        desc: 'Carved limestone keystones above glass bays, circular stone medallions on pier faces, triangular limestone window pediments, coat-of-arms medallion above the entrance, bronze window grilles on upper bays, spandrel relief panels, and bronze louver vents above the entrance doors.',
        explode: [6.4, 10.4, 6.4],
      },
      '35_Rooftop_Water_Systems_And_Piping': {
        code: '35',
        label: 'Rooftop Water Systems & Piping',
        desc: 'Steel water storage tank with copper roof and access hatch, louvered pump equipment enclosure, steel piping runs with elbow joints across the roof, pipe support brackets, steel rooftop access ladder, bronze valve fittings, condensate drain pipes, and an expansion tank.',
        explode: [-11.2, -11.2, -11.2],
      },
      '36_Site_Infrastructure_And_Utilities': {
        code: '36',
        label: 'Site Infrastructure & Utilities',
        desc: 'Bronze storm drain inlets with steel grate bars along the roadway, steel utility cabinets with vented faces on the perimeter wall, bronze electrical handhole covers, irrigation controller, steel service gate with bars and latch, street sweeper station, utility pipe markers, and a water meter vault.',
        explode: [12.0, -12.0, 12.0],
      },
    },
  },

  bldg03: {
    id: 'bldg03',
    badge: 'BLDG 03 · BUILT',
    title: 'The Linden Courtyard Flats',
    address: '310 Linden Row',
    dims: '26.0m × 22.0m × 23.90m',
    url: './models/bldg_03_linden_courtyard.glb',
    poster: '/models/poster_bldg_03.png',
    cutawayHide: ['05_Terracotta_And_Charcoal_Rainscreen', '06_FloorToCeiling_Windows_And_Louvers'],
    warmLights: [
      { pos: [0.0, 3.3, -0.2], intensity: 18, distance: 15 },    // Courtyard lobby & parcel room
      { pos: [-7.2, 3.2, 5.8], intensity: 16, distance: 14 },    // Linden Coffee & Co-Work corner
      { pos: [7.1, 3.2, 4.5], intensity: 14, distance: 13 },     // East fitness/resident studio
      { pos: [8.5, 2.8, -4.6], intensity: 12, distance: 11 },    // Underground garage ramp portal
      { pos: [-7.2, 22.4, -0.3], intensity: 15, distance: 14 },  // Rooftop cedar pergola lounge
      { pos: [0.0, 12.0, -2.0], intensity: 14, distance: 16 },   // Glazed central stairwell spine
    ],
    cameras: [
      { key: 'hero', label: 'Hero Courtyard', pos: [24.5, 16.5, 28.5], target: [0.0, 10.5, 0.5] },
      { key: 'courtyard', label: 'Garden & Bike Shelter', pos: [5.2, 4.2, 21.5], target: [0.0, 3.6, 2.0] },
      { key: 'garage', label: 'Underground Garage Ramp', pos: [24.5, 5.6, -7.5], target: [8.5, 2.5, -4.5] },
      { key: 'penthouse', label: '6th-Floor Terraces', pos: [-19.5, 21.5, 21.0], target: [-4.5, 17.5, 4.5] },
      { key: 'greenroof', label: 'Sedum Roof & Pergola', pos: [-18.5, 31.5, 16.5], target: [-1.5, 20.8, -1.0] },
      { key: 'rear', label: 'Rear Service & VRF', pos: [-18.5, 13.5, -24.5], target: [0.5, 9.5, -5.5] },
      { key: 'interior', label: 'Apartment & Stair Cutaway', pos: [22.0, 14.8, 24.0], target: [0.0, 10.2, 0.0] },
    ],
    subsystems: {
      '01_Streetscape_Courtyard_And_Bikes': {
        code: '01',
        label: 'Courtyard, Trees & Bike Shelter',
        desc: 'Landscaped slate U-courtyard, board-formed concrete raised planters with Linden trees & cedar communal benches, glass/steel commuter bike shelter with 5 U-racks & 4 parked bikes, cafe bistro tables, ADA ramp & monument sign.',
        explode: [0, -2.2, 0],
      },
      '02_BoardFormed_Concrete_Podium': {
        code: '02',
        label: 'Board-Formed Concrete Podium',
        desc: 'Ground-story architectural board-formed concrete envelope (timber plank grain & snap-tie cone holes) over a flamed dark-granite splash plinth, capped by a continuous dark-bronze datum flashing band at Z=4.20m.',
        explode: [0, 0, 0],
      },
      '03_Lobby_PackageRoom_And_Cafe': {
        code: '03',
        label: 'Courtyard Lobby, Parcel & Cafe',
        desc: 'Central courtyard residential lobby beneath a cantilevered cedar canopy, video intercom pedestal, smart parcel locker wall & brass mailboxes, plus flush-threshold Linden Coffee & Co-Work corner storefront.',
        explode: [2.2, 0.3, 3.2],
      },
      '04_Underground_Garage_Portal_And_Ramp': {
        code: '04',
        label: 'Underground Garage & Ramp',
        desc: 'Driveway curb-cut apron, slotted trench drain, sloped asphalt ramp tunnel, partially raised perforated aluminum security grille, suspended 2.10m clearance bar, Red/Green signal light, RFID pedestal & convex safety mirror.',
        explode: [4.8, 0.2, -1.8],
      },
      '05_Terracotta_And_Charcoal_Rainscreen': {
        code: '05',
        label: 'Terracotta & Cedar Rainscreen',
        desc: 'Ventilated fluted kiln-fired terracotta rainscreen panels (Floors 2–5), oiled Western Red Cedar inner courtyard walls, charcoal slab-edge bands, and stepped-back 6th-floor charcoal fiber-cement penthouse envelope.',
        explode: [0, 2.6, 0],
      },
      '06_FloorToCeiling_Windows_And_Louvers': {
        code: '06',
        label: 'Window Pods & Bronze Sun-Louvers',
        desc: 'Deep-set dark-bronze floor-to-ceiling casement window pods, operable vent transoms, organic interior linen shades, staggered sliding perforated-bronze sun-louver shutters on stainless tracks, and glazed central stair curtain wall.',
        explode: [3.8, 2.8, 3.8],
      },
      '07_Cantilevered_Balconies_And_Cedar_Soffits': {
        code: '07',
        label: 'Cantilevered Balconies & Soffits',
        desc: 'Staggered cantilevered concrete balcony slabs with warm Western Red Cedar plank soffits & recessed LED puck lights, laminated glass + perforated bronze privacy guardrails, Corten trough planters, and outdoor lounge chairs.',
        explode: [5.6, 3.0, 5.6],
      },
      '08_Interior_Apartments_And_StairCores': {
        code: '08',
        label: 'Apartments & Scissor Stairwell',
        desc: 'Multi-story white-oak apartment floor plates, demising plaster partitions, ground-floor oak espresso bar, warm/soft glowing ceiling luminaires, and concrete scissor stair flights & landings inside the central glazed spine.',
        explode: [0, 1.4, 0],
      },
      '09_Penthouse_Setback_And_Parapet_Coping': {
        code: '09',
        label: '6th-Floor Terraces & Coping',
        desc: 'Sunlit 6th-floor South setback terraces with pedestal slate pavers, frameless glass balustrades, Corten planters & outdoor sofas, plus main TPO cool-roof deck and dark-bronze parapet coping caps.',
        explode: [0, 5.4, 0],
      },
      '10_Intensive_GreenRoof_And_Pergola': {
        code: '10',
        label: 'Sedum Green Roof & Pergola',
        desc: 'Three Corten-edged intensive sedum & ornamental grass green-roof gardens, dark-bronze & cedar louvered communal shade pergola with festoon LED bars, dining table, outdoor BBQ counter, and stair/elevator penthouse.',
        explode: [0, 7.8, 0],
      },
      '11_Rooftop_VRF_HeatPumps_And_Solar': {
        code: '11',
        label: 'VRF Heat Pumps, ERV & Solar PV',
        desc: 'Acoustic-screened all-electric mechanical yard with 6 centralized air-source VRF heat-pump condensers on steel rails, insulated refrigerant manifold & pipe portal, ERV fresh-air unit, EPDM walkways, and 8 tilted solar PV modules.',
        explode: [0, 10.4, 0],
      },
      '12_Rear_Service_Meters_Refuse_And_FDC': {
        code: '12',
        label: 'Refuse Pavilion, Meters & FDC',
        desc: 'Cedar-slat & dark-steel enclosed refuse/compost/recycling pavilion, 8-gang smart electric meter bank & conduit mast, louvered MEP room doors, brass Siamese FDC + alarm gong, and 4 full-height stormwater downspouts.',
        explode: [-3.5, 1.5, -4.5],
      },
    },
  },

  bldg02: {
    id: 'bldg02',
    badge: 'BLDG 02 · BUILT',
    title: 'The Meridian Financial Center',
    address: '200 Meridian Plaza',
    dims: '29.0m × 25.0m × 54.85m',
    url: './models/bldg_02_meridian_financial.glb',
    poster: '/models/poster_bldg_02.png',
    cutawayHide: ['05_Unitized_Curtain_Wall_Spandrels', '06_Curtain_Wall_Mullions_And_Glazing'],
    warmLights: [
      { pos: [0.0, 4.2, 6.2], intensity: 22, distance: 18 },
      { pos: [0.0, 4.5, 10.6], intensity: 16, distance: 14 },
      { pos: [8.6, 4.2, 1.5], intensity: 18, distance: 15 },
      { pos: [-7.2, 31.8, 6.5], intensity: 14, distance: 14 },
      { pos: [0.0, 52.0, 9.2], intensity: 20, distance: 22 },
      { pos: [0.0, 52.0, -9.2], intensity: 16, distance: 20 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Tower', pos: [37.5, 29.5, 44.5], target: [0.0, 24.5, 0.0] },
      { key: 'plaza', label: 'Plaza & Revolving Doors', pos: [11.5, 5.2, 23.5], target: [0.0, 4.2, 6.5] },
      { key: 'bank', label: 'Private Bank Colonnade', pos: [24.5, 5.8, 11.5], target: [8.5, 4.4, 1.5] },
      { key: 'terrace', label: '8th-Floor Sky Terrace', pos: [18.5, 36.5, 24.5], target: [-1.5, 30.8, 4.8] },
      { key: 'crown', label: 'Crown Plant & BMU', pos: [24.0, 62.5, 25.0], target: [0.0, 48.2, 0.0] },
      { key: 'dock', label: 'Loading Dock & FDC', pos: [-22.5, 11.5, -26.5], target: [-1.0, 5.2, -7.5] },
      { key: 'interior', label: 'Core & Office Cutaway', pos: [29.0, 26.0, 32.0], target: [0.0, 21.0, 0.0] },
    ],
    subsystems: {
      '01_Plaza_Curbs_And_Monument': {
        code: '01',
        label: 'Granite Plaza, Trees & Monument',
        desc: 'Honed charcoal granite civic plaza (+0.16m), street curbs, ADA tactile ramps, architectural light columns, illuminated security bollards, travertine planter benches with plaza trees, and glowing 200 Meridian Plaza monument sign.',
        explode: [0, -3.2, 0],
      },
      '02_Travertine_Colonnade_Podium': {
        code: '02',
        label: 'Travertine Colonnade Podium',
        desc: 'Double-height (7.20m) honed Roman travertine colonnade piers on flamed black granite bases with brushed stainless capitals, cedar slatted arcade soffit with recessed LED downlights, and carved entablature.',
        explode: [0, 0, 0],
      },
      '03_Revolving_Doors_And_Bank_Portal': {
        code: '03',
        label: 'Revolving Doors & Bank Portal',
        desc: 'Twin 4-wing curved-glass revolving doors with stainless drum canopies, cantilevered spider-fittings glass entrance marquee, ADA swing doors, spider-fittings lobby curtain wall, and Meridian Private Bank portal + 24h ATM vestibule.',
        explode: [3.2, 0.4, 4.2],
      },
      '04_Tower_Core_Slabs_And_Lobby_Interior': {
        code: '04',
        label: 'Core, Floor Slabs & Lobby Interior',
        desc: 'Reinforced concrete elevator/stair core, 12 multi-story floor plates, perimeter structural columns, travertine concierge desk, optical security turnstile lanes, stainless elevator bank with hall lanterns, and illuminated office ceilings.',
        explode: [0, 1.8, 0],
      },
      '05_Unitized_Curtain_Wall_Spandrels': {
        code: '05',
        label: 'Shadow-Box Spandrels & Bracing',
        desc: 'Unitized deep blue-silver shadow-box spandrel cassettes at every floor slab edge, champagne-bronze aluminum sill/head trim bands, re-entrant corner pilasters, and Floor 8 mid-tower stainless wind-bracing X-chevrons.',
        explode: [4.2, 3.0, 4.2],
      },
      '06_Curtain_Wall_Mullions_And_Glazing': {
        code: '06',
        label: 'Low-E Glazing, Mullions & Fins',
        desc: '1.5m-module unitized low-E reflective vision glazing (Floors 2–12), charcoal aluminum vertical/horizontal mullions, varied interior solar roller shades, and projecting 0.34m champagne-bronze vertical solar fins.',
        explode: [6.8, 3.4, 6.8],
      },
      '07_Setback_Sky_Terrace_Floor08': {
        code: '07',
        label: '8th-Floor Setback Sky Terrace',
        desc: 'Landscaped executive sky terrace at Z=30.0m with pedestal granite pavers, laminated glass wind-screen balustrade & stainless handrail, bronze louver pergola, travertine planters with shrubs, and outdoor lounge seating.',
        explode: [0, 4.8, 5.5],
      },
      '08_Illuminated_Crown_And_Louver_Screen': {
        code: '08',
        label: 'Illuminated Architectural Crown',
        desc: '4.80m-tall acoustic louver mechanical screen (Z=47.4m–52.2m) framed by vertical champagne-bronze pilasters, mitered crown coping, and continuous warm architectural LED frieze strips.',
        explode: [0, 8.2, 0],
      },
      '09_CoolRoof_Core_Penthouse_And_BMU': {
        code: '09',
        label: 'TPO Roof, Penthouse & BMU Crane',
        desc: 'White TPO cool-roof membrane, galvanized steel perimeter rail-track with parked telescoping BMU facade-maintenance gondola crane, elevator overrun penthouse, access ladders, and glowing red dual FAA obstruction beacons.',
        explode: [0, 11.5, 0],
      },
      '10_Cooling_Towers_And_Chilled_Water_Plant': {
        code: '10',
        label: 'Cooling Towers & Chilled-Water Plant',
        desc: 'Twin induced-draft counterflow cooling towers on elevated steel dunnage beams with 6-blade axial fans & fill louvers, color-coded Supply/Return chilled-water header piping, DOAS air handler, and stair pressurization fans.',
        explode: [0, 14.8, 0],
      },
      '11_Rear_Loading_Dock_And_Generator': {
        code: '11',
        label: 'Freight Loading Dock & Generator',
        desc: 'Recessed concrete freight loading bay with motorized ribbed steel roll-up shutter, rubber dock bumpers, safety-yellow steel bollards, acoustic generator intake/exhaust louvers, and roof-vented stainless exhaust silencer.',
        explode: [0, 1.2, -5.2],
      },
      '12_Fire_LifeSafety_And_Utility_Vaults': {
        code: '12',
        label: 'High-Rise FDCs & Transformer Yard',
        desc: 'Twin brass high-rise Siamese Fire Department Connections (Standpipe + Auto-Sprinkler) with red indicator signage & alarm gong, fenced pad-mounted 3-phase green utility transformer, sidewalk grates, and security CCTV.',
        explode: [-4.5, 1.0, -4.5],
      },
    },
  },

  bldg01: {
    id: 'bldg01',
    badge: 'BLDG 01 · BUILT',
    title: 'The Mercer Exchange',
    address: '142 Mercer Ave',
    dims: '20.9m × 18.3m × 23.43m',
    url: './models/bldg_01_mercer_exchange.glb',
    poster: '/models/poster.png',
    cutawayHide: ['04_Upper_Brick_Shaft_And_Quoins', '05_Deep_Window_Assemblies'],
    warmLights: [
      { pos: [-2.2, 3.3, 4.2], intensity: 14, distance: 12 },
      { pos: [3.2, 3.3, 4.2], intensity: 14, distance: 12 },
      { pos: [5.4, 3.3, -1.0], intensity: 13, distance: 11 },
      { pos: [5.6, 3.2, -4.8], intensity: 10, distance: 9 },
      { pos: [4.55, 4.1, 8.9], intensity: 11, distance: 14 },
      { pos: [3.15, 2.9, -6.65], intensity: 7, distance: 9 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Corner', pos: [23.5, 13.8, 25.5], target: [0.6, 10.2, -0.4] },
      { key: 'bistro', label: 'Mercer Bistro', pos: [-1.6, 3.2, 17.8], target: [-1.0, 3.4, 4.8] },
      { key: 'books', label: 'Books & Fire Escape', pos: [21.8, 8.8, 2.2], target: [5.8, 8.6, -1.0] },
      { key: 'rooftop', label: 'Rooftop MEP & Solar', pos: [13.5, 29.5, 14.5], target: [-0.8, 19.6, -0.8] },
      { key: 'alley', label: 'Rear Service Alley', pos: [-16.8, 9.8, -21.5], target: [-0.4, 7.6, -5.2] },
      { key: 'interior', label: 'Interior Cutaway', pos: [18.5, 9.2, 19.5], target: [0.5, 6.8, 0.5] },
    ],
    subsystems: {
      '01_Site_Streetscape_Plinth': {
        code: '01',
        label: 'Site, Curbs & Streetscape',
        desc: 'Asphalt collar, expansion-jointed concrete sidewalks (+0.16m), segmented granite curbs, ADA tactile blister ramp, cast-iron streetlamp, tree grate & urban tree, bollards, and outdoor bistro tables.',
        explode: [0, -1.6, 0],
      },
      '02_Ground_Limestone_Plinth': {
        code: '02',
        label: 'Limestone Plinth & Belt Course',
        desc: 'Flamed dark-granite water-table splash course, 8-course rusticated Indiana limestone piers, granite storefront bulkheads, and mitered entablature belt course with carved dentils.',
        explode: [0, 0.0, 0],
      },
      '03_Storefront_And_Entries': {
        code: '03',
        label: 'Storefronts, Canopy & Signage',
        desc: 'Anodized dark-bronze storefront glazing, frosted clerestory transoms, 45° chamfered steel & glass tie-rod canopy, striped canvas awnings, gold-leaf signage, and residential lobby 142.',
        explode: [2.4, 0.3, 2.4],
      },
      '04_Upper_Brick_Shaft_And_Quoins': {
        code: '04',
        label: 'Upper Brick Shaft & Quoins',
        desc: '360mm running-bond heritage clay brick masonry (Floors 2–5), recessed spandrel panels, interlocking limestone corner quoins, 5th-floor stringcourse, and cast-iron seismic star tie-rods.',
        explode: [0, 2.2, 0],
      },
      '05_Deep_Window_Assemblies': {
        code: '05',
        label: 'Deep Window Assemblies',
        desc: '180mm recessed masonry jamb reveals, eared limestone sills with sloped washes, jack-arch lintels, offset double-hung cream sashes with muntins, glazing, and varied interior blinds.',
        explode: [3.2, 2.2, 3.2],
      },
      '06_Interior_Rooms_And_Lighting': {
        code: '06',
        label: 'Interior Rooms & Lighting',
        desc: 'Multi-story hardwood floor slabs, partition walls, ground-floor oak & limestone espresso bar, bistro tables, bookstore stacks, brass pendant globes, and warm 2900K illuminated ceilings.',
        explode: [0, 1.2, 0],
      },
      '07_Balconies_And_Planters': {
        code: '07',
        label: 'Stone Balconies & Ironwork',
        desc: 'Cantilevered molded limestone balconies supported by carved S-curve stone corbels, 1.06m code wrought-iron railings with brass finials, and terracotta greenery planters.',
        explode: [4.5, 2.4, 4.5],
      },
      '08_Exterior_Steel_Fire_Escape': {
        code: '08',
        label: 'Exterior Steel Fire Escape',
        desc: 'Multi-story steel egress fire escape on +X cross-street facade with open-bar grating decks, diagonal wall gussets, channel stairs, counterbalanced drop ladder, and roof gooseneck.',
        explode: [5.5, 2.6, 0.0],
      },
      '09_Main_Cornice_And_Parapet_Crown': {
        code: '09',
        label: 'Main Cornice & Zinc Parapet',
        desc: 'Monumental 0.60m projecting classical cornice with exact 135° & 90° miters and modillion brackets, 1.22m brick parapet with scupper cutouts, and sloped zinc standing-seam coping.',
        explode: [0, 5.2, 0],
      },
      '10_Roof_Deck_And_Penthouse': {
        code: '10',
        label: 'SBS Roof Deck & Penthouse',
        desc: 'Recessed SBS modified-bitumen granule roof membrane, 45° cant strips & counter-flashing, rubber walkway pads, standing-seam elevator/stair penthouse, safety rail, and copper lightning rods.',
        explode: [0, 6.8, 0],
      },
      '11_Rooftop_MEP_HVAC_And_Solar': {
        code: '11',
        label: 'Rooftop HVAC, Ducts & Solar PV',
        desc: 'Dual packaged RTU HVAC units on insulated curbs with 3D 5-blade condenser fans & TDC ductwork, kitchen upblast hood, soil vents, roof drains, cellular sled, and 6 South-tilted solar panels.',
        explode: [0, 9.2, 0],
      },
      '12_Rear_Alley_Utilities_And_Drainage': {
        code: '12',
        label: 'Alley Drainage, FDC & Meters',
        desc: 'Parapet scuppers, box leader heads & strapped galvanized downspouts to cast-iron boots; brass Siamese FDC & gong bell; smart electric meters; gas regulator & bollards; mini-splits & dumpsters.',
        explode: [-3.8, 1.8, -3.8],
      },
    },
  },
};

const AVENUE_CAMERAS = [
  { key: 'skyline', label: 'Avenue Skyline (01+02+03+04)', pos: [48.0, 30.0, 95.0], target: [10.0, 17.0, 3.0] },
  { key: 'street', label: 'Pedestrian Streetfront', pos: [-22.0, 2.8, 40.0], target: [12.0, 8.5, 8.0] },
  { key: 'courtyard_link', label: 'Tower & Linden Courtyard', pos: [40.0, 14.0, 42.0], target: [20.0, 11.0, 3.0] },
  { key: 'civic_mile', label: 'Civic Mile — Athenaeum & Metro', pos: [52.0, 16.0, 44.0], target: [50.0, 10.0, 2.0] },
  { key: 'rooftops', label: 'Rooftop MEP & Green-Roof', pos: [34.0, 62.0, 58.0], target: [2.0, 22.0, 0.0] },
  { key: 'service_lane', label: 'Rear Alley, Dock & Garage', pos: [-34.0, 22.0, -58.0], target: [2.0, 12.0, -4.0] },
];

// ============================================================================
// THREE.JS SCENE, RENDERER & LIGHTING
// ============================================================================

const canvas = document.getElementById('viewport');
const renderer = new THREE.WebGLRenderer({
  canvas,
  antialias: true,
  powerPreference: 'high-performance',
});
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
renderer.shadowMap.enabled = true;
renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.toneMapping = THREE.ACESFilmicToneMapping;
renderer.toneMappingExposure = 1.05;
renderer.outputColorSpace = THREE.SRGBColorSpace;

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x131922);
scene.fog = new THREE.FogExp2(0x131922, 0.0024);

const camera = new THREE.PerspectiveCamera(38, window.innerWidth / window.innerHeight, 0.2, 450);

// Mobile / touch detection — drives phone-tuned gesture + UI behavior.
// Must match the CSS breakpoint (@media max-width: 640px) so the JS behavior
// (panel collapse, pinch-zoom) and the CSS layout never disagree.
const isMobile = window.matchMedia('(max-width: 640px)').matches;

const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.065;
controls.maxDistance = 195;
controls.minDistance = 2.5;
controls.maxPolarAngle = Math.PI * 0.495;
// Phone tuning: one-finger orbit, two-finger pinch-to-zoom (no pan — more intuitive on touch)
controls.enablePan = !isMobile;
controls.touches.ONE = THREE.TOUCH.ROTATE;
controls.touches.TWO = isMobile ? THREE.TOUCH.DOLLY : THREE.TOUCH.DOLLY_PAN;
controls.rotateSpeed = isMobile ? 0.85 : 1.0;
controls.zoomSpeed = isMobile ? 0.9 : 1.0;

// ---- Manual zoom controls (dolly camera toward/away from target) ----
// factor < 1 zooms in (closer), factor > 1 zooms out (farther), clamped to distance limits
function dollyCamera(factor) {
  const offset = new THREE.Vector3().subVectors(camera.position, controls.target);
  const dist = offset.length();
  if (dist < 1e-4) return;
  const newDist = THREE.MathUtils.clamp(dist * factor, controls.minDistance, controls.maxDistance);
  offset.setLength(newDist);
  camera.position.copy(controls.target).add(offset);
  controls.update();
}

function zoomIn() {
  dollyCamera(0.82); // get ~18% closer each press
}

function zoomOut() {
  dollyCamera(1.22); // get ~22% farther each press
}

function resetView() {
  // Return to the active mode's default (first) camera preset
  const preset = activePresets[0];
  if (preset) {
    camera.position.set(...preset.pos);
    controls.target.set(...preset.target);
    controls.update();
    camAnim = null;
  }
}

// Urban ground receiver disc beneath the site aprons
const groundGeo = new THREE.CircleGeometry(140, 72);
groundGeo.rotateX(-Math.PI / 2);
const groundMat = new THREE.MeshStandardMaterial({
  color: 0x151b24,
  roughness: 0.94,
  metalness: 0.04,
});
const groundMesh = new THREE.Mesh(groundGeo, groundMat);
groundMesh.position.y = -0.02;
groundMesh.receiveShadow = true;
scene.add(groundMesh);

const pmremGenerator = new THREE.PMREMGenerator(renderer);
pmremGenerator.compileEquirectangularShader();
let envRenderTarget = null;

const hemiLight = new THREE.HemisphereLight(0xcfe4ff, 0x3d352e, 0.65);
scene.add(hemiLight);

const sunLight = new THREE.DirectionalLight(0xffe6c2, 3.1);
sunLight.castShadow = true;
sunLight.shadow.mapSize.set(2048, 2048);
sunLight.shadow.camera.near = 2;
sunLight.shadow.camera.far = 210;
const sc = 62;
sunLight.shadow.camera.left = -sc;
sunLight.shadow.camera.right = sc;
sunLight.shadow.camera.top = sc + 18;
sunLight.shadow.camera.bottom = -sc + 4;
sunLight.shadow.bias = -0.00035;
sunLight.shadow.normalBias = 0.025;
scene.add(sunLight);
scene.add(sunLight.target);
sunLight.target.position.set(0, 14, 0);

const dynamicWarmGroup = new THREE.Group();
scene.add(dynamicWarmGroup);
let warmLightObjs = [];

function rebuildWarmLights(configs) {
  while (dynamicWarmGroup.children.length) {
    dynamicWarmGroup.remove(dynamicWarmGroup.children[0]);
  }
  warmLightObjs = configs.map((cfg) => {
    const pl = new THREE.PointLight(0xffb969, cfg.intensity, cfg.distance, 1.7);
    pl.position.set(...cfg.pos);
    dynamicWarmGroup.add(pl);
    return { light: pl, baseIntensity: cfg.intensity };
  });
}

function updateSkyEnvironment(elevationDeg, azimuthDeg, turbidity = 4.5, rayleigh = 1.6) {
  const sky = new Sky();
  sky.scale.setScalar(520);
  const uniforms = sky.material.uniforms;
  uniforms['turbidity'].value = turbidity;
  uniforms['rayleigh'].value = rayleigh;
  uniforms['mieCoefficient'].value = 0.005;
  uniforms['mieDirectionalG'].value = 0.8;

  const phi = THREE.MathUtils.degToRad(90 - elevationDeg);
  const theta = THREE.MathUtils.degToRad(azimuthDeg);
  const sunVec = new THREE.Vector3().setFromSphericalCoords(1, phi, theta);
  uniforms['sunPosition'].value.copy(sunVec);

  sunLight.position.copy(sunVec).multiplyScalar(92);
  sunLight.position.y = Math.max(sunLight.position.y, 9);

  const skyScene = new THREE.Scene();
  skyScene.add(sky);
  if (envRenderTarget) envRenderTarget.dispose();
  envRenderTarget = pmremGenerator.fromScene(skyScene, 0.03);
  scene.environment = envRenderTarget.texture;
}

const clayMaterial = new THREE.MeshStandardMaterial({
  color: 0xdcd7ce,
  roughness: 0.72,
  metalness: 0.03,
});

// ============================================================================
// MODEL CACHE, ACTIVE VIEW MODE & SUBSYSTEM STATE
// ============================================================================

const loader = new GLTFLoader();
const loadedModels = new Map();

let activeMode = 'bldg03'; // 'bldg03' | 'bldg02' | 'bldg01' | 'avenue'
let currentLightMode = 'golden';
let wireframeEnabled = false;
let soloKey = null;
let activePresets = [];
let camAnim = null;

const activeSubsystems = new Map();

function loadBuildingGLB(bldgId) {
  if (loadedModels.has(bldgId)) {
    return Promise.resolve(loadedModels.get(bldgId));
  }

  const spec = BUILDINGS[bldgId];
  const loaderOverlay = document.getElementById('loader');
  const progressBar = document.getElementById('progress-bar');
  const progressLabel = document.getElementById('progress-label');

  document.getElementById('loader-kicker').textContent =
    `URBAN ARCHITECTURAL DIGITAL TWIN · ${spec.badge}`;
  document.getElementById('loader-title').textContent = spec.title;
  document.getElementById('loader-sub').textContent = `${spec.address} · ${spec.dims}`;
  loaderOverlay.style.backgroundImage =
    `linear-gradient(180deg, rgba(11, 15, 21, 0.82), rgba(11, 15, 21, 0.94)), url('${spec.poster}')`;
  progressBar.style.width = '12%';
  progressLabel.textContent = `Loading ${spec.title}…`;
  loaderOverlay.classList.remove('done');

  return new Promise((resolve, reject) => {
    loader.load(
      spec.url,
      (gltf) => {
        const root = gltf.scene;
        let tris = 0;
        const origMats = new Map();
        const subsystems = new Map();

        root.traverse((child) => {
          if (child.isMesh) {
            child.castShadow = true;
            child.receiveShadow = true;
            origMats.set(child, child.material);

            if (child.geometry) {
              const idx = child.geometry.index;
              tris += idx ? idx.count / 3 : child.geometry.attributes.position.count / 3;
            }

            const mats = Array.isArray(child.material) ? child.material : [child.material];
            mats.forEach((m) => {
              if (!m) return;
              if (m.transparent || m.opacity < 0.98) {
                m.transparent = true;
                m.depthWrite = false;
                m.roughness = Math.min(m.roughness ?? 0.05, 0.14);
                m.envMapIntensity = 1.7;
              }
            });
          }
        });

        root.children.forEach((obj) => {
          obj.userData.basePosition = obj.position.clone();
          obj.userData.bldgId = bldgId;
          subsystems.set(obj.name, obj);
        });

        const record = { root, tris: Math.round(tris), subsystems, origMats };
        loadedModels.set(bldgId, record);
        scene.add(root);

        progressBar.style.width = '100%';
        progressLabel.textContent = 'Ready';
        setTimeout(() => loaderOverlay.classList.add('done'), 160);
        resolve(record);
      },
      (xhr) => {
        if (xhr.total > 0) {
          const pct = Math.min(98, Math.round((xhr.loaded / xhr.total) * 100));
          progressBar.style.width = `${Math.max(pct, 12)}%`;
          const mb = (xhr.loaded / (1024 * 1024)).toFixed(1);
          const totalMb = (xhr.total / (1024 * 1024)).toFixed(1);
          progressLabel.textContent = `Streaming GLB (${mb} / ${totalMb} MB)…`;
        }
      },
      (err) => {
        console.error('Failed to load GLB:', err);
        progressLabel.textContent = 'Error loading 3D model — check console.';
        reject(err);
      }
    );
  });
}

function applyLightingMode(mode) {
  currentLightMode = mode;

  loadedModels.forEach((rec) => {
    rec.origMats.forEach((mat, mesh) => {
      mesh.material = mat;
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      mats.forEach((m) => {
        if (m) m.wireframe = wireframeEnabled;
      });
    });
  });

  if (mode === 'golden') {
    updateSkyEnvironment(27, 40, 5.0, 1.85);
    scene.background.setHex(0x151c26);
    scene.fog.color.setHex(0x151c26);
    sunLight.color.setHex(0xffdfb3);
    sunLight.intensity = 3.25;
    hemiLight.intensity = 0.68;
    scene.environmentIntensity = 0.84;
    renderer.toneMappingExposure = 1.06;
    warmLightObjs.forEach(({ light, baseIntensity }) => (light.intensity = baseIntensity * 0.55));
  } else if (mode === 'midday') {
    updateSkyEnvironment(58, 28, 3.0, 1.1);
    scene.background.setHex(0x1b2430);
    scene.fog.color.setHex(0x1b2430);
    sunLight.color.setHex(0xfff7eb);
    sunLight.intensity = 3.6;
    hemiLight.intensity = 0.92;
    scene.environmentIntensity = 0.96;
    renderer.toneMappingExposure = 1.0;
    warmLightObjs.forEach(({ light, baseIntensity }) => (light.intensity = baseIntensity * 0.25));
  } else if (mode === 'dusk') {
    updateSkyEnvironment(3.5, 55, 8.0, 3.2);
    scene.background.setHex(0x0b1019);
    scene.fog.color.setHex(0x0b1019);
    sunLight.color.setHex(0x7ca2ff);
    sunLight.intensity = 0.78;
    hemiLight.intensity = 0.34;
    scene.environmentIntensity = 0.38;
    renderer.toneMappingExposure = 1.18;
    warmLightObjs.forEach(({ light, baseIntensity }) => (light.intensity = baseIntensity * 2.0));
  } else if (mode === 'clay') {
    updateSkyEnvironment(42, 38, 3.5, 1.2);
    scene.background.setHex(0x181d24);
    scene.fog.color.setHex(0x181d24);
    sunLight.color.setHex(0xfff3e0);
    sunLight.intensity = 3.1;
    hemiLight.intensity = 0.8;
    scene.environmentIntensity = 0.65;
    renderer.toneMappingExposure = 1.02;
    warmLightObjs.forEach(({ light }) => (light.intensity = 0));
    clayMaterial.wireframe = wireframeEnabled;
    loadedModels.forEach((rec) => {
      rec.origMats.forEach((_, mesh) => {
        mesh.material = clayMaterial;
      });
    });
  }
}

function resetSubsystemTransformsAndVisibility() {
  soloKey = null;
  const explodeSlider = document.getElementById('explode-slider');
  const explodeVal = document.getElementById('explode-val');
  explodeSlider.value = '0';
  explodeVal.textContent = '0%';

  loadedModels.forEach((rec) => {
    rec.subsystems.forEach((obj) => {
      obj.visible = true;
      if (obj.userData.basePosition) obj.position.copy(obj.userData.basePosition);
    });
  });
}

async function switchBuildingMode(mode, instantCam = false) {
  activeMode = mode;
  document.getElementById('pick-card').classList.add('hidden');

  document.querySelectorAll('#bldg-group .seg-btn').forEach((btn) => {
    btn.classList.toggle('active', btn.dataset.bldg === mode);
  });

  loadedModels.forEach((rec) => {
    rec.root.visible = false;
  });

  activeSubsystems.clear();

  if (mode === 'avenue') {
    const [rec01, rec02, rec03, rec04] = await Promise.all([
      loadBuildingGLB('bldg01'),
      loadBuildingGLB('bldg02'),
      loadBuildingGLB('bldg03'),
      loadBuildingGLB('bldg04'),
    ]);
    resetSubsystemTransformsAndVisibility();

    // Align all 4 buildings along a continuous 109m city avenue streetfront (Z = +12.5m front edge)
    const placements = [
      { id: 'bldg01', rec: rec01, x: -36.5, z: 3.35, prefix: '01' },
      { id: 'bldg02', rec: rec02, x: -8.0, z: 0.0, prefix: '02' },
      { id: 'bldg03', rec: rec03, x: 23.0, z: 1.5, prefix: '03' },
      { id: 'bldg04', rec: rec04, x: 54.0, z: 2.0, prefix: '04' },
    ];

    const shiftedLights = [];
    placements.forEach(({ id, rec, x, z, prefix }) => {
      rec.root.position.set(x, 0, z);
      rec.root.visible = true;
      BUILDINGS[id].warmLights.forEach((l) => {
        shiftedLights.push({ ...l, pos: [l.pos[0] + x, l.pos[1], l.pos[2] + z] });
      });
      Object.entries(BUILDINGS[id].subsystems).forEach(([name, meta]) => {
        const obj = rec.subsystems.get(name);
        if (obj) {
          activeSubsystems.set(`${id}:${name}`, {
            obj,
            meta: { ...meta, code: `${prefix}·${meta.code}`, label: meta.label },
            bldgId: id,
          });
        }
      });
    });

    sunLight.target.position.set(2, 16, 0);
    rebuildWarmLights(shiftedLights);

    const totalTris = rec01.tris + rec02.tris + rec03.tris + rec04.tris;
    document.getElementById('bldg-badge').textContent = 'CITY AVENUE · 01 + 02 + 03 + 04';
    document.getElementById('bldg-title').textContent = 'Mercer · Meridian · Linden · Athenaeum';
    document.getElementById('bldg-addr').textContent = '109.0m Continuous 1:1 Urban Streetfront';
    document.getElementById('scene-metrics').textContent =
      `109.0m Avenue × 54.85m Peak · 48 Subsystems · ${totalTris.toLocaleString()} Tris · Real-Time PBR`;
    document.getElementById('panel-subtitle').textContent = '48 Combined Subsystems';

    activePresets = AVENUE_CAMERAS;
  } else {
    const spec = BUILDINGS[mode];
    const rec = await loadBuildingGLB(mode);
    resetSubsystemTransformsAndVisibility();

    rec.root.position.set(0, 0, 0);
    rec.root.visible = true;
    sunLight.target.position.set(0, mode === 'bldg02' ? 22 : 11, 0);

    rebuildWarmLights(spec.warmLights);

    Object.entries(spec.subsystems).forEach(([name, meta]) => {
      const obj = rec.subsystems.get(name);
      if (obj) {
        activeSubsystems.set(`${mode}:${name}`, { obj, meta, bldgId: mode });
      }
    });

    document.getElementById('bldg-badge').textContent = spec.badge;
    document.getElementById('bldg-title').textContent = spec.title;
    document.getElementById('bldg-addr').textContent = spec.address;
    document.getElementById('scene-metrics').textContent =
      `${spec.dims} · ${rec.subsystems.size} Subsystems · ${rec.tris.toLocaleString()} Tris · Real-Time PBR`;
    document.getElementById('panel-subtitle').textContent = `${rec.subsystems.size} Building Subsystems`;

    activePresets = spec.cameras;
  }

  buildCameraDock();
  buildSubsystemList();
  applyLightingMode(currentLightMode);
  flyToPreset(activePresets[0].key, instantCam);
  syncBldgMenuLabel();
}

// ============================================================================
// CAMERA BOOKMARK DOCK & FLIGHT
// ============================================================================

function buildCameraDock() {
  const dock = document.getElementById('camera-dock');
  dock.innerHTML = '';
  activePresets.forEach((p, idx) => {
    const btn = document.createElement('button');
    btn.className = `cam-btn${idx === 0 ? ' active' : ''}`;
    btn.dataset.cam = p.key;
    btn.textContent = p.label;
    btn.addEventListener('click', () => {
      dock.querySelectorAll('.cam-btn').forEach((b) => b.classList.remove('active'));
      btn.classList.add('active');
      if (p.key !== 'interior' && soloKey === null) {
        activeSubsystems.forEach(({ obj }) => (obj.visible = true));
        syncSubsystemUI();
      }
      flyToPreset(p.key, false);
    });
    dock.appendChild(btn);
  });
}

function flyToPreset(key, instant = false) {
  const preset = activePresets.find((p) => p.key === key);
  if (!preset) return;

  if (instant) {
    camera.position.set(...preset.pos);
    controls.target.set(...preset.target);
    controls.update();
    camAnim = null;
  } else {
    camAnim = {
      startPos: camera.position.clone(),
      endPos: new THREE.Vector3(...preset.pos),
      startTarget: controls.target.clone(),
      endTarget: new THREE.Vector3(...preset.target),
      t: 0,
    };
  }

  if (key === 'interior' && activeMode !== 'avenue') {
    const spec = BUILDINGS[activeMode];
    const rec = loadedModels.get(activeMode);
    if (spec && rec) {
      spec.cutawayHide.forEach((subName) => {
        const obj = rec.subsystems.get(subName);
        if (obj) obj.visible = false;
      });
      syncSubsystemUI();
    }
  }
}

// ============================================================================
// SUBSYSTEM INSPECTOR LIST, SOLO & TECTONIC EXPLODE
// ============================================================================

const listEl = document.getElementById('subsystem-list');

function buildSubsystemList() {
  listEl.innerHTML = '';

  activeSubsystems.forEach(({ obj, meta }, key) => {
    const row = document.createElement('div');
    row.className = 'sub-item';
    row.dataset.sub = key;

    row.innerHTML = `
      <div class="sub-left">
        <span class="sub-num">${meta.code}</span>
        <span class="sub-name" title="${meta.label}">${meta.label}</span>
      </div>
      <div class="sub-actions">
        <button class="solo-btn" data-solo="${key}" title="Solo Subsystem">SOLO</button>
      </div>
    `;

    row.addEventListener('click', (e) => {
      if (e.target.closest('.solo-btn')) return;
      soloKey = null;
      obj.visible = !obj.visible;
      syncSubsystemUI();
    });

    row.querySelector('.solo-btn').addEventListener('click', (e) => {
      e.stopPropagation();
      if (soloKey === key) {
        soloKey = null;
        activeSubsystems.forEach((entry) => (entry.obj.visible = true));
      } else {
        soloKey = key;
        activeSubsystems.forEach((entry, k) => (entry.obj.visible = k === key));
      }
      syncSubsystemUI();
    });

    listEl.appendChild(row);
  });
}

function syncSubsystemUI() {
  document.querySelectorAll('.sub-item').forEach((row) => {
    const entry = activeSubsystems.get(row.dataset.sub);
    row.classList.toggle('hidden-sub', entry ? !entry.obj.visible : false);
    const sbtn = row.querySelector('.solo-btn');
    if (sbtn) sbtn.classList.toggle('active', soloKey === row.dataset.sub);
  });
}

const explodeSlider = document.getElementById('explode-slider');
const explodeVal = document.getElementById('explode-val');
explodeSlider.addEventListener('input', () => {
  const frac = Number(explodeSlider.value) / 100;
  explodeVal.textContent = `${explodeSlider.value}%`;
  activeSubsystems.forEach(({ obj, meta }) => {
    const base = obj.userData.basePosition || new THREE.Vector3();
    const off = meta.explode || [0, 0, 0];
    obj.position.set(base.x + off[0] * frac, base.y + off[1] * frac, base.z + off[2] * frac);
  });
});

// ============================================================================
// TOP-BAR, MODAL & VIEWPORT CLICK-TO-INSPECT BINDINGS
// ============================================================================

document.querySelectorAll('#bldg-group .seg-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    switchBuildingMode(btn.dataset.bldg, false);
    // On mobile, close the building picker sheet after a switch
    if (isMobile) closeMobileMenus();
  });
});

// Mobile: two small top buttons — building picker + tools (explode & navigation)
const topBar = document.querySelector('.top-bar');
const btnBldgMenu = document.getElementById('btn-bldg-menu');
const btnToolsMenu = document.getElementById('btn-tools-menu');

function closeMobileMenus() {
  topBar.classList.remove('bldg-open', 'tools-open');
  btnBldgMenu.classList.remove('open');
  btnToolsMenu.classList.remove('open');
}

function toggleMobileMenu(which) {
  const openClass = which === 'bldg' ? 'bldg-open' : 'tools-open';
  const btn = which === 'bldg' ? btnBldgMenu : btnToolsMenu;
  const otherClass = which === 'bldg' ? 'tools-open' : 'bldg-open';
  const otherBtn = which === 'bldg' ? btnToolsMenu : btnBldgMenu;
  if (topBar.classList.contains(openClass)) {
    topBar.classList.remove(openClass);
    btn.classList.remove('open');
  } else {
    topBar.classList.remove(otherClass);
    otherBtn.classList.remove('open');
    topBar.classList.add(openClass);
    btn.classList.add('open');
  }
}

btnBldgMenu.addEventListener('click', (e) => {
  e.stopPropagation();
  toggleMobileMenu('bldg');
});
btnToolsMenu.addEventListener('click', (e) => {
  e.stopPropagation();
  toggleMobileMenu('tools');
});
// Close either menu when tapping anywhere outside the top bar
document.addEventListener('click', (e) => {
  if (isMobile && (topBar.classList.contains('bldg-open') || topBar.classList.contains('tools-open'))) {
    if (!topBar.contains(e.target)) {
      closeMobileMenus();
    }
  }
});

// Mobile explode slider — mirrors the desktop inspector slider
const explodeSliderM = document.getElementById('explode-slider-mobile');
const explodeValM = document.getElementById('explode-val-mobile');
explodeSliderM.addEventListener('input', () => {
  // Drive the desktop slider too so both stay in sync
  explodeSlider.value = explodeSliderM.value;
  explodeSlider.dispatchEvent(new Event('input'));
});

// Mobile zoom + reset + quick-action buttons (mirror desktop handlers)
document.getElementById('btn-zoom-out-m').addEventListener('click', zoomOut);
document.getElementById('btn-zoom-in-m').addEventListener('click', zoomIn);
document.getElementById('btn-reset-view-m').addEventListener('click', resetView);
document.getElementById('btn-show-all-m').addEventListener('click', () => {
  resetSubsystemTransformsAndVisibility();
  syncSubsystemUI();
});
const wireBtnM = document.getElementById('btn-wireframe-m');
wireBtnM.addEventListener('click', () => {
  wireBtn.click();
});
const autoBtnM = document.getElementById('btn-autorotate-m');
autoBtnM.addEventListener('click', () => {
  autoBtn.click();
});

// Keep the building menu button label in sync with the active building
function syncBldgMenuLabel() {
  const active = document.querySelector('#bldg-group .seg-btn.active');
  if (active && btnBldgMenu) {
    document.getElementById('bldg-menu-label').textContent = active.textContent.trim();
  }
}

document.querySelectorAll('#lighting-group .seg-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    document.querySelectorAll('#lighting-group .seg-btn').forEach((b) => b.classList.remove('active'));
    btn.classList.add('active');
    applyLightingMode(btn.dataset.light);
  });
});

document.getElementById('btn-show-all').addEventListener('click', () => {
  resetSubsystemTransformsAndVisibility();
  syncSubsystemUI();
});

// Manual zoom controls
document.getElementById('btn-zoom-out').addEventListener('click', zoomOut);
document.getElementById('btn-zoom-in').addEventListener('click', zoomIn);
document.getElementById('btn-reset-view').addEventListener('click', resetView);

const wireBtn = document.getElementById('btn-wireframe');
wireBtn.addEventListener('click', () => {
  wireframeEnabled = !wireframeEnabled;
  wireBtn.classList.toggle('active', wireframeEnabled);
  clayMaterial.wireframe = wireframeEnabled;
  loadedModels.forEach((rec) => {
    rec.origMats.forEach((_, mesh) => {
      const mats = Array.isArray(mesh.material) ? mesh.material : [mesh.material];
      mats.forEach((m) => {
        if (m) m.wireframe = wireframeEnabled;
      });
    });
  });
});

const autoBtn = document.getElementById('btn-autorotate');
autoBtn.addEventListener('click', () => {
  controls.autoRotate = !controls.autoRotate;
  controls.autoRotateSpeed = 1.05;
  autoBtn.classList.toggle('active', controls.autoRotate);
});

const panelEl = document.getElementById('inspector-panel');
const togglePanelBtn = document.getElementById('btn-toggle-panel');
function setPanelCollapsed(collapsed) {
  panelEl.classList.toggle('collapsed', collapsed);
  togglePanelBtn.textContent = collapsed ? '+' : '−';
  mobilePanelToggle.classList.toggle('hidden', !(isMobile && collapsed));
}
togglePanelBtn.addEventListener('click', () => {
  setPanelCollapsed(!panelEl.classList.contains('collapsed'));
});

// Mobile floating toggle — reopens the collapsed panel on small screens
const mobilePanelToggle = document.getElementById('btn-mobile-panel');
mobilePanelToggle.addEventListener('click', () => {
  setPanelCollapsed(false);
});

const modalEl = document.getElementById('masterplan-modal');
document.getElementById('btn-masterplan').addEventListener('click', () => modalEl.classList.remove('hidden'));
document.getElementById('modal-close').addEventListener('click', () => modalEl.classList.add('hidden'));
modalEl.addEventListener('click', (e) => {
  if (e.target === modalEl) modalEl.classList.add('hidden');
});

document.querySelectorAll('[data-jump-bldg]').forEach((card) => {
  card.addEventListener('click', () => {
    modalEl.classList.add('hidden');
    switchBuildingMode(card.dataset.jumpBldg, false);
  });
});

// Raycast Click-to-Inspect
const raycaster = new THREE.Raycaster();
const pointerDown = new THREE.Vector2();
const pickCard = document.getElementById('pick-card');

canvas.addEventListener('pointerdown', (e) => {
  pointerDown.set(e.clientX, e.clientY);
  camAnim = null;
});

canvas.addEventListener('pointerup', (e) => {
  if (Math.hypot(e.clientX - pointerDown.x, e.clientY - pointerDown.y) > 5) return;
  const ndc = new THREE.Vector2(
    (e.clientX / window.innerWidth) * 2 - 1,
    -(e.clientY / window.innerHeight) * 2 + 1
  );
  raycaster.setFromCamera(ndc, camera);

  const candidates = [];
  activeSubsystems.forEach(({ obj }) => {
    if (obj.visible) candidates.push(obj);
  });
  const hits = raycaster.intersectObjects(candidates, true);
  if (!hits.length) return;

  const hitMesh = hits[0].object;
  let topObj = hitMesh;
  while (topObj.parent && !topObj.userData.bldgId) {
    topObj = topObj.parent;
  }
  const bldgId = topObj.userData.bldgId || 'bldg03';
  const entry = activeSubsystems.get(`${bldgId}:${topObj.name}`);
  const meta = entry?.meta || {
    code: '•',
    label: topObj.name,
    desc: 'Architectural building subsystem.',
  };

  const rec = loadedModels.get(bldgId);
  const origMat = rec?.origMats.get(hitMesh);
  const matName = Array.isArray(origMat)
    ? origMat.map((m) => m?.name).join(', ')
    : origMat?.name || hitMesh.material?.name || 'PBR Material';

  document.getElementById('pick-code').textContent = meta.code;
  document.getElementById('pick-title').textContent = meta.label;
  document.getElementById('pick-mat').textContent = `Material: ${matName}`;
  document.getElementById('pick-desc').textContent = meta.desc;
  pickCard.classList.remove('hidden');
});

document.getElementById('pick-close').addEventListener('click', () => {
  pickCard.classList.add('hidden');
});

window.addEventListener('resize', () => {
  camera.aspect = window.innerWidth / window.innerHeight;
  camera.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// Boot directly into Building 04: The Central Civic Athenaeum & Metro Pavilion!
switchBuildingMode('bldg04', true);

// On phones, start with the inspector collapsed so the 3D view gets full screen
if (isMobile) {
  setPanelCollapsed(true);
}

const clock = new THREE.Clock();
function animate() {
  requestAnimationFrame(animate);
  const dt = Math.min(clock.getDelta(), 0.05);

  if (camAnim) {
    camAnim.t = Math.min(1, camAnim.t + dt * 1.9);
    const ease = 1 - Math.pow(1 - camAnim.t, 3);
    camera.position.lerpVectors(camAnim.startPos, camAnim.endPos, ease);
    controls.target.lerpVectors(camAnim.startTarget, camAnim.endTarget, ease);
    if (camAnim.t >= 1) camAnim = null;
  }

  controls.update();
  renderer.render(scene, camera);
}
animate();
