import * as THREE from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { Sky } from 'three/examples/jsm/objects/Sky.js';

// ============================================================================
// BUILDING CATALOG — BLDGS 01, 02 & 03 + FULL 3-BUILDING CITY AVENUE MODE
// Note on glTF Y-up coordinate mapping from Blender Z-up:
//   Blender (x, y, z) -> Three.js (x, z, -y)
//   Front (-Y in Blender)     -> +Z in Three.js
//   Side  (+X in Blender)     -> +X in Three.js
//   Rear  (+Y in Blender)     -> -Z in Three.js
// ============================================================================

const BUILDINGS = {
  bldg08: {
    id: 'bldg08',
    badge: 'BLDG 08 · BUILT',
    title: 'The Orpheum Grand Cinema & Jazz Theater',
    address: '800 Theater Row',
    dims: '24.0m × 22.0m × 22.80m',
    url: './models/bldg_08_orpheum_theater.glb',
    poster: '/models/bldg_08_orpheum_theater_poster.png',
    cutawayHide: ['02_ArtDeco_Theater_Front_Facade', '05_Auditorium_Hall_Shell'],
    warmLights: [
      { pos: [0.0, 3.8, 8.8], intensity: 26, distance: 18 },
      { pos: [0.0, 10.0, 9.8], intensity: 18, distance: 14 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Art-Deco Cinema', pos: [24.0, 16.0, 26.0], target: [0.0, 10.5, 0.0] },
      { key: 'marquee', label: 'Marquee & Ticket Booth', pos: [7.5, 3.8, 17.5], target: [0.0, 3.5, 7.5] },
      { key: 'flytower', label: 'Stage Fly-Tower & Dock', pos: [-19.0, 16.0, -21.0], target: [0.0, 9.5, -5.0] },
    ],
    subsystems: {
      '01_Sidewalk_And_Terrazzo_Forecourt': { code: '01', label: 'Terrazzo Forecourt & Lamps', desc: 'Granite curb, concrete sidewalk, terrazzo theater vestibule & twin globe streetlamps.', explode: [0, -2.0, 0] },
      '02_ArtDeco_Theater_Front_Facade': { code: '02', label: 'Art-Deco Limestone Facade', desc: 'Stepped cream-limestone Art-Deco frontispiece with crimson enamel & brass flutes.', explode: [0, 0.8, 3.6] },
      '03_Cinema_Marquee_And_Blade_Tower': { code: '03', label: 'Marquee & Vertical Blade', desc: 'Cantilevered illuminated marquee with warm soffit bulbs & vertical ORPHEUM blade sign.', explode: [0, 0.8, 5.8] },
      '04_Ticket_BoxOffice_And_Posters': { code: '04', label: 'Box Office & Poster Cases', desc: 'Cylindrical Art-Deco ticket booth with curved glass & 4 backlit movie poster frames.', explode: [0, 0.4, 4.4] },
      '05_Auditorium_Hall_Shell': { code: '05', label: 'Auditorium Acoustic Shell', desc: 'Windowless limestone auditorium enclosure with pilaster bays & flat TPO roof.', explode: [0, 1.2, 0] },
      '06_Stage_FlyTower_Loft': { code: '06', label: '22.8m Stage Fly-Tower', desc: 'Tall red-brick stage rigging fly-tower crowned by an acoustic smoke-vent louver.', explode: [0, 3.0, -3.4] },
      '07_Interior_Auditorium_And_Stage': { code: '07', label: 'Raked Seating & Stage', desc: 'Stepped velvet auditorium seating, raised proscenium stage & framed cinema screen.', explode: [0, 0.6, 0] },
      '08_Parapet_And_Coping': { code: '08', label: 'Parapet & Brass Coping', desc: 'Limestone roof parapet walls capped with brushed-brass Art-Deco coping.', explode: [0, 3.2, 0] },
      '09_Rooftop_HVAC_Chillers': { code: '09', label: 'Twin Auditorium Chillers', desc: 'Dual rooftop galvanized HVAC chiller units serving the auditorium plenum.', explode: [0, 5.0, 0] },
      '10_Side_Emergency_Exits': { code: '10', label: 'Illuminated Side Exits', desc: 'Code-required crimson steel fire-exit doors with glowing exit sconces on both flanks.', explode: [3.2, 0.2, 0] },
      '11_Rear_Scenery_Loading_Dock': { code: '11', label: 'Scenery Loading Dock', desc: 'Rear stage roll-up scenery loading door with protective steel canopy.', explode: [0, 0.4, -4.4] },
      '12_Downspouts_And_FDC': { code: '12', label: 'Downspouts & Brass FDC', desc: 'Full-height galvanized downspouts & Siamese brass Fire Department Connection.', explode: [0, 0.2, -5.2] },
    },
  },
  bldg08b: {
    id: 'bldg08b',
    badge: 'BLDG 08B · REDESIGN',
    title: 'The Rialto Streamline Moderne Cinema & Sky-Lounge',
    address: '820 Theater Row',
    dims: '24.0m × 22.1m × 23.10m',
    url: './models/bldg_08b_orpheum_moderne.glb',
    poster: '/models/bldg_08b_orpheum_moderne_poster.png',
    cutawayHide: ['05_Auditorium_Shell_And_Portholes', '06_BarrelVault_Curved_Auditorium_Roof'],
    warmLights: [
      { pos: [0.0, 3.8, 8.8], intensity: 26, distance: 18 },
      { pos: [-5.2, 18.5, 4.8], intensity: 22, distance: 16 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Rotunda & Barrel Vault', pos: [24.0, 16.0, 26.0], target: [0.0, 10.5, 0.0] },
      { key: 'marquee', label: 'Curved Marquee & Rotunda', pos: [-14.0, 5.5, 18.0], target: [-2.0, 4.5, 5.5] },
      { key: 'skylounge', label: 'Sky-Lounge & Barrel Roof', pos: [14.0, 19.0, 18.0], target: [0.0, 14.5, 0.0] },
    ],
    subsystems: {
      '01_Curved_Terrazzo_Plaza_And_Bollards': { code: '01', label: 'Terrazzo Plaza & Bollards', desc: 'Granite curb, terrazzo arrival plaza, illuminated bollards & Moderne globe streetlamps.', explode: [0, -2.0, 0] },
      '02_Streamline_Corner_Rotunda_Tower': { code: '02', label: 'Corner Rotunda & Beacon', desc: '24-sided curved corner rotunda with chrome speed-bands & glowing circular glass lantern.', explode: [-3.5, 1.0, 3.5] },
      '03_WrapAround_Curved_Marquee_And_Fin': { code: '03', label: 'Curved Marquee & 23m Fin', desc: 'Wrap-around Streamline Moderne marquee & asymmetrical 23.1m fluted vertical fin-tower.', explode: [2.5, 0.8, 4.8] },
      '04_Recessed_Foyer_BoxOffice_And_Posters': { code: '04', label: 'Glazed Foyer & Ticket Booth', desc: 'Recessed glass foyer curtain wall, curved chrome ticket booth & backlit poster vitrines.', explode: [0, 0.4, 3.6] },
      '05_Auditorium_Shell_And_Portholes': { code: '05', label: 'Auditorium & Portholes', desc: 'White stucco acoustic shell with horizontal speed-grooves & nautical porthole windows.', explode: [0, 1.0, 0] },
      '06_BarrelVault_Curved_Auditorium_Roof': { code: '06', label: 'Barrel-Vaulted Zinc Roof', desc: 'True curved barrel-vaulted standing-seam zinc roof with 5 exposed chrome arch ribs.', explode: [0, 4.2, 0] },
      '07_Rooftop_SkyLounge_And_Terrace': { code: '07', label: 'Rooftop Glass Sky-Lounge', desc: 'Cantilevered glass-walled mezzanine Sky-Lounge & terrace overlooking the avenue.', explode: [0, 3.0, 3.2] },
      '08_Interior_Raked_Seating_And_Screen': { code: '08', label: 'Raked Seating & Screen', desc: '6-tier raked midnight-velvet auditorium seating, stage & framed cinema screen.', explode: [0, 0.5, 0] },
      '09_Rooftop_HVAC_And_Acoustic_Screen': { code: '09', label: 'Rooftop HVAC Yard', desc: 'Acoustic-screened dual rooftop chillers tucked behind the barrel vault.', explode: [0, 4.6, -2.4] },
      '10_Side_Exits_And_Canopies': { code: '10', label: 'Side Exits & Canopies', desc: 'Cobalt steel emergency exits with cantilevered chrome Streamline rain canopies.', explode: [3.2, 0.2, 0] },
      '11_Rear_Stage_Service_And_Dock': { code: '11', label: 'Rear Stage Service Dock', desc: 'Rear stage roll-up scenery loading door, steel canopy & chrome pipe bollards.', explode: [0, 0.4, -4.4] },
      '12_Stormwater_Downspouts_And_FDC': { code: '12', label: 'Downspouts & Chrome FDC', desc: 'Full-height galvanized downspouts & Siamese Fire Department Connection.', explode: [0, 0.2, -5.2] },
    },
  },
  bldg07b: {
    id: 'bldg07b',
    badge: 'BLDG 07B · VARIANT',
    title: 'The Grand Astoria (Terracotta Jazz-Age)',
    address: '760 Grand Boulevard',
    dims: '24.0m × 20.0m × 32.40m',
    url: './models/bldg_07b_astoria_terracotta.glb',
    poster: '/models/poster_bldg_07b.png',
    cutawayHide: ['04_ArtDeco_Limestone_Tower_Shaft', '05_Bronze_Spandrels_And_Windows'],
    warmLights: [
      { pos: [0.0, 3.8, 7.2], intensity: 22, distance: 16 },
      { pos: [0.0, 29.0, 0.0], intensity: 20, distance: 16 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Terracotta Hotel', pos: [26.0, 20.0, 28.0], target: [0.0, 14.5, 0.0] },
      { key: 'marquee', label: 'Brass Marquee & Arrival', pos: [8.5, 4.2, 16.5], target: [0.0, 3.2, 6.2] },
      { key: 'conservatory', label: 'Rooftop Glass Conservatory', pos: [15.0, 32.0, 16.0], target: [0.0, 28.0, 0.0] },
    ],
    subsystems: {
      '01_Valet_Plaza_And_RedCarpet': { code: '01', label: 'Valet Plaza & Arrival Carpet', desc: 'Slate arrival plaza, carpet runner with brass stanchions & Art-Deco streetlamps.', explode: [0, -2.0, 0] },
      '02_BlackGranite_Grand_Podium': { code: '02', label: 'Black Granite Grand Podium', desc: 'Flamed black-granite arrival podium crowned by a polished brass Art-Deco frieze.', explode: [0, 0, 0] },
      '03_ArtDeco_Marquee_And_BladeSign': { code: '03', label: 'Brass Marquee & Revolving Door', desc: 'Cantilevered brass-and-bronze hotel marquee with 1:1 THE GRAND ASTORIA sign & revolving drum.', explode: [0, 0.4, 4.4] },
      '04_ArtDeco_Limestone_Tower_Shaft': { code: '04', label: 'Jazz-Age Terracotta Shaft', desc: 'Warm Jazz-Age terracotta Art-Deco tower shaft with fluted pilasters & brass Deco finials.', explode: [0, 1.0, 0] },
      '05_Bronze_Spandrels_And_Windows': { code: '05', label: 'Bronze Spandrels & Windows', desc: 'Dark-bronze recessed spandrel panels & multi-story hotel suite casement glazing.', explode: [0, 1.0, 3.0] },
      '06_Floor07_Setback_And_Terrace': { code: '06', label: '7th-Floor Setback Terrace', desc: 'Executive 7th-floor terracotta setback suite level with glass & brass balustrade terrace.', explode: [0, 3.4, 0] },
      '07_Rooftop_Glass_Conservatory': { code: '07', label: 'Rooftop Glass Conservatory', desc: '8th-floor bronze-ribbed glass conservatory & sky bar crowned by an Art-Deco brass spire.', explode: [0, 6.2, 0] },
      '08_Interior_Lobby_And_SkyBar': { code: '08', label: 'Lobby Terrazzo & Chandeliers', desc: 'Grand terrazzo lobby floor & glowing warm rooftop sky-bar chandeliers.', explode: [0, 0.8, 0] },
      '09_Side_Glazing_And_Brass_Fins': { code: '09', label: 'Side Suite Glazing', desc: 'Side elevation hotel suite windows.', explode: [2.4, 1.0, 0] },
      '10_Rooftop_HVAC_Plant': { code: '10', label: 'Rooftop Cooling Plant', desc: 'Screened rooftop HVAC equipment.', explode: [0, 5.2, -2.0] },
      '11_Rear_Service_Linen_Dock': { code: '11', label: 'Rear Valet & Linen Dock', desc: 'Rear hotel service & linen delivery bay.', explode: [0, 0.2, -4.0] },
      '12_Downspouts_And_FDC': { code: '12', label: 'Downspouts & Brass FDC', desc: 'Bronze stormwater downspouts & polished brass Siamese FDC with alarm gong.', explode: [0, 0.2, -4.4] },
    },
  },
  bldg01c: {
    id: 'bldg01c', badge: 'BLDG 01C · VARIANT C', title: 'The Mercer Venetian-Gothic Campanile',
    address: '108 Mercer St', dims: '22m × 18m × 25.8m', url: './models/bldg_01c_mercer_gothic.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 3.0, -7.5], intensity: 18, distance: 16 }],
    cameras: [{ key: 'hero', label: 'Hero Campanile', pos: [24, 16, 24], target: [0, 9, 0] }], subsystems: {},
  },
  bldg02c: {
    id: 'bldg02c', badge: 'BLDG 02C · VARIANT C', title: 'The Meridian Cantilevered Diagrid Tower',
    address: '208 Meridian Ave', dims: '22m × 20m × 57.5m', url: './models/bldg_02c_meridian_diagrid.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 4.5, -7.5], intensity: 22, distance: 18 }],
    cameras: [{ key: 'hero', label: 'Hero Diagrid', pos: [42, 32, 46], target: [0, 24, 0] }], subsystems: {},
  },
  bldg03c: {
    id: 'bldg03c', badge: 'BLDG 03C · VARIANT C', title: 'The Linden Mediterranean Cloister & Pergola',
    address: '308 Linden Walk', dims: '24m × 18m × 20.6m', url: './models/bldg_03c_linden_cloister.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 3.0, -7.5], intensity: 18, distance: 16 }],
    cameras: [{ key: 'hero', label: 'Hero Cloister', pos: [24, 15, 25], target: [0, 8, 0] }], subsystems: {},
  },
  bldg04c: {
    id: 'bldg04c', badge: 'BLDG 04C · VARIANT C', title: 'Civic Athenaeum: Glass-Vault Library',
    address: '408 Civic Plaza', dims: '30m × 20m × 19.5m', url: './models/bldg_04c_civic_glassvault.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 6.0, -8.5], intensity: 22, distance: 18 }],
    cameras: [{ key: 'hero', label: 'Hero Glass Vault', pos: [28, 16, 28], target: [0, 8, 0] }], subsystems: {},
  },
  bldg05c: {
    id: 'bldg05c', badge: 'BLDG 05C · VARIANT C', title: 'Foundry Works: Water-Tower Loft',
    address: '508 Foundry Row', dims: '24m × 18m × 25.6m', url: './models/bldg_05c_foundry_watertower.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 3.0, -8.0], intensity: 18, distance: 16 }],
    cameras: [{ key: 'hero', label: 'Hero Water Tower', pos: [26, 16, 26], target: [0, 10, 0] }], subsystems: {},
  },
  bldg06c: {
    id: 'bldg06c', badge: 'BLDG 06C · VARIANT C', title: 'Precinct 7: Glass-Fin Medical & Fire Pavilion',
    address: '608 Civic Parkway', dims: '26m × 18m × 21.8m', url: './models/bldg_06c_precinct7_pavilion.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 3.0, -8.0], intensity: 18, distance: 16 }],
    cameras: [{ key: 'hero', label: 'Hero Pavilion', pos: [26, 14, 26], target: [0, 7, 0] }], subsystems: {},
  },
  bldg07c: {
    id: 'bldg07c', badge: 'BLDG 07C · VARIANT C', title: 'The Grand Astoria: Parisian Haussmann Hotel',
    address: '708 Grand Blvd', dims: '27m × 18m × 27.2m', url: './models/bldg_07c_astoria_haussmann.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 3.5, -8.5], intensity: 22, distance: 18 }],
    cameras: [{ key: 'hero', label: 'Hero Haussmann', pos: [28, 18, 28], target: [0, 11, 0] }], subsystems: {},
  },
  bldg08c: {
    id: 'bldg08c', badge: 'BLDG 08C · VARIANT C', title: 'The Orpheum: Neo-Classical Grand Opera House',
    address: '808 Theater Row', dims: '22m × 20m × 23.8m', url: './models/bldg_08c_orpheum_opera.glb',
    cutawayHide: [], warmLights: [{ pos: [0, 3.5, -8.0], intensity: 24, distance: 18 }],
    cameras: [{ key: 'hero', label: 'Hero Opera House', pos: [24, 15, 25], target: [0, 9, 0] }], subsystems: {},
  },
  bldg06b: {
    id: 'bldg06b',
    badge: 'BLDG 06B · VARIANT',
    title: 'Precinct 7 (Cobalt-Navy & Charcoal)',
    address: '720 Civic Parkway',
    dims: '22.0m × 18.0m × 19.60m',
    url: './models/bldg_06b_precinct7_navy.glb',
    poster: '/models/poster_bldg_06b.png',
    cutawayHide: ['05_Glazed_Ceramic_Rainscreen_Upper', '06_Clinical_Ribbon_Windows_And_Sunshades'],
    warmLights: [
      { pos: [-2.0, 4.2, 1.5], intensity: 22, distance: 16 },
      { pos: [8.2, 3.6, 1.0], intensity: 16, distance: 12 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Cobalt-Navy EMS', pos: [22.0, 14.5, 22.5], target: [-0.8, 7.2, 0.0] },
      { key: 'bays', label: 'Cobalt-Blue Apparatus Bays', pos: [-6.5, 4.2, 16.5], target: [-2.2, 3.2, 4.5] },
      { key: 'comms', label: 'Comms Tower & Solar Roof', pos: [-16.0, 22.0, 15.0], target: [-2.5, 14.5, -1.0] },
    ],
    subsystems: {
      '01_Apron_TrenchDrain_And_Streetscape': { code: '01', label: 'Apron, Trench Drain & Bollards', desc: 'Concrete apparatus driveway apron, slotted trench drain, safety bollards & LED streetlamps.', explode: [0, -2.0, 0] },
      '02_Precast_Concrete_Base_And_Portals': { code: '02', label: 'Charcoal Precast & Navy Portals', desc: 'Dark charcoal architectural precast base framed by municipal cobalt-navy apparatus portals.', explode: [0, 0, 1.8] },
      '03_Apparatus_Bay_BiFold_Doors_And_Beacons': { code: '03', label: 'Cobalt-Navy Bi-Fold Doors', desc: 'Two 4.2m x 4.4m cobalt-navy glazed sectional apparatus doors & Red/Green beacons.', explode: [0, 0.3, 3.8] },
      '04_Urgent_Care_Canopy_And_Ambulance_Dropoff': { code: '04', label: '24/7 Urgent Care Canopy', desc: 'Cantilevered white-and-navy ambulance drop-off canopy & automatic sliding glass doors.', explode: [4.6, 0.2, 0] },
      '05_Glazed_Ceramic_Rainscreen_Upper': { code: '05', label: 'Glazed Ceramic Rainscreen', desc: 'Crisp silver-white glazed ceramic rainscreen tiles with cobalt-navy crown band.', explode: [0, 1.2, 0] },
      '06_Clinical_Ribbon_Windows_And_Sunshades': { code: '06', label: 'Clinical Ribbon Windows', desc: 'Horizontal low-E clinical ribbon windows with aluminum brise-soleil sunshades.', explode: [0, 1.0, 3.2] },
      '07_Interior_Apparatus_Bay_And_Clinic': { code: '07', label: 'Apparatus Bay & Clinic', desc: 'Epoxy apparatus bay floor, parked emergency rig silhouette & brass fireman pole.', explode: [0, 0.8, 0] },
      '08_Parapet_TPO_Roof_And_Bulkhead': { code: '08', label: 'TPO Roof & Charcoal Bulkhead', desc: 'White TPO cool-roof deck & charcoal precast hose-drying bulkhead.', explode: [0, 3.2, 0] },
      '09_Rooftop_Lattice_Comms_Tower': { code: '09', label: '7.2m Lattice Dispatch Tower', desc: 'Galvanized steel lattice radio/dispatch tower with microwave drum & FAA beacon.', explode: [-2.0, 6.0, -1.0] },
      '10_Rooftop_Medical_HVAC_And_Solar': { code: '10', label: 'Medical HEPA/DOAS & 6 Solar PV', desc: 'Medical HEPA/DOAS air-handling unit & 6 resilient microgrid solar PV panels.', explode: [1.2, 5.2, 0] },
      '11_Emergency_Diesel_Generator_And_MedGas': { code: '11', label: 'Backup Generator & O2 Manifold', desc: 'Fenced rear resilience yard with backup diesel generator & green O2 cylinders.', explode: [2.2, 0.2, -4.6] },
      '12_Stormwater_FDC_And_Rear_Bay_Doors': { code: '12', label: 'Rear Drive-Thru Bays & FDC', desc: 'Rear cobalt-navy drive-thru exit bays, downspouts & polished brass Siamese FDC.', explode: [-1.2, 0.2, -4.6] },
    },
  },
  bldg05b: {
    id: 'bldg05b',
    badge: 'BLDG 05B · VARIANT',
    title: 'Foundry Works (Cream-City Brick)',
    address: '524 Foundry Row',
    dims: '26.0m × 18.0m × 24.30m',
    url: './models/bldg_05b_foundry_cream.glb',
    poster: '/models/poster_bldg_05b.png',
    cutawayHide: ['03_Soot_Brick_Walls_And_Corbel_Cornice', '04_Factory_Sash_Windows_And_Arches'],
    warmLights: [
      { pos: [-6.8, 3.8, 3.5], intensity: 20, distance: 15 },
      { pos: [-1.0, 11.5, 2.0], intensity: 16, distance: 16 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Cream-City Loft', pos: [24.0, 17.5, 25.0], target: [-0.8, 10.5, 0.0] },
      { key: 'dock', label: 'Raised Truck Loading Dock', pos: [23.0, 5.2, 7.5], target: [10.0, 3.2, 0.0] },
      { key: 'watertower', label: 'Water Tower & Cyclone', pos: [-18.0, 28.0, 14.0], target: [-3.5, 20.5, -1.5] },
    ],
    subsystems: {
      '01_Cobblestone_Apron_And_Streetscape': { code: '01', label: 'Streetscape & Taproom Patio', desc: 'Granite curbs, concrete sidewalk, forest-green streetlamps & taproom tables.', explode: [0, -2.0, 0] },
      '02_Granite_Plinth_And_CastIron_Pilasters': { code: '02', label: 'Granite Plinth & Green Pilasters', desc: 'Rusticated granite foundation plinth & heritage forest-green cast-iron pilasters.', explode: [0, 0, 1.8] },
      '03_Soot_Brick_Walls_And_Corbel_Cornice': { code: '03', label: 'Cream-City Buff Brick Walls', desc: '4-story Milwaukee/Chicago Cream-City yellow-buff brick walls, corbels & star plates.', explode: [0, 0.5, 0] },
      '04_Factory_Sash_Windows_And_Arches': { code: '04', label: 'Forest-Green Factory Sash', desc: '4x4 divided-lite heritage forest-green steel factory casement windows.', explode: [0, 0.4, 3.4] },
      '05_Brewpub_Entry_And_Steel_Canopy': { code: '05', label: 'Taproom Portal & Canopy', desc: 'Industrial glazed storefront, corrugated tie-rod canopy & gooseneck barn lamps.', explode: [-2.8, 0.2, 3.6] },
      '06_Raised_Loading_Dock_And_RollUp_Doors': { code: '06', label: 'Raised 1.2m Truck Loading Dock', desc: 'Concrete truck dock, rubber bumpers, 2 corrugated roll-up doors & 1:1 stencil sign.', explode: [4.8, 0.2, 0] },
      '07_Cantilevered_Pratt_Hoist_Beam': { code: '07', label: 'Pratt-Truss Monorail Hoist', desc: '4th-floor timber freight hatch with cantilevered steel I-beam hoist & pulley.', explode: [2.4, 1.8, 3.4] },
      '08_Heavy_Timber_Interior_And_Lofts': { code: '08', label: 'Heavy-Timber Lofts & Copper Tanks', desc: 'Heavy-timber slabs, post-and-beam columns & ground-floor copper fermentation tanks.', explode: [0, 1.0, 0] },
      '09_Stepped_Parapet_And_Roof_Deck': { code: '09', label: 'Copper Coping & Roof Deck', desc: 'Built-up roof deck, Cream-City brick parapet & patinated verdigris copper coping.', explode: [0, 3.0, 0] },
      '10_Rooftop_Cedar_Water_Tower': { code: '10', label: 'Cedar Water Tower & Green Cap', desc: 'Cedar-stave water tank with heritage green steel tension hoops & conical cap.', explode: [-2.0, 5.8, 0] },
      '11_Brick_Boiler_Chimney_And_Cyclone': { code: '11', label: 'Cream-Brick Chimney & Cyclone', desc: 'Cream-City brick boiler chimney stack & galvanized cyclone dust separator.', explode: [1.5, 6.2, -1.8] },
      '12_Exterior_Fire_Escape_FDC_And_Utilities': { code: '12', label: 'Fire Escape, FDC & Dumpsters', desc: 'Rear steel fire escape, galvanized downspouts, brass FDC & refuse dumpsters.', explode: [0, 0.2, -4.6] },
    },
  },
  bldg04b: {
    id: 'bldg04b',
    badge: 'BLDG 04B · VARIANT',
    title: 'Central Civic Athenaeum (Marble & Zinc)',
    address: '410 Civic Square',
    dims: '32.0m × 22.0m × 18.60m',
    url: './models/bldg_04b_civic_marble.glb',
    poster: '/models/poster_bldg_04b.png',
    cutawayHide: ['02_Granite_Stylobate_And_Colonnade', '04_Curtain_Glazing_And_Bronze_BriseSoleil'],
    warmLights: [
      { pos: [0.0, 9.8, -0.5], intensity: 22, distance: 18 },
      { pos: [14.0, 3.8, 1.2], intensity: 16, distance: 12 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Marble & Zinc', pos: [28.0, 16.0, 29.0], target: [0.0, 8.2, 0.0] },
      { key: 'metro', label: 'Civic Center Metro Hub', pos: [26.0, 5.8, 13.5], target: [13.8, 3.2, 1.5] },
      { key: 'sawtooth', label: 'Charcoal Zinc Sawtooth Roof', pos: [21.0, 26.5, 19.5], target: [0.0, 15.2, -0.5] },
    ],
    subsystems: {
      '01_Civic_Plaza_Stairs_And_ADA_Ramp': { code: '01', label: 'Civic Plaza, Stairs & ADA Ramp', desc: 'Granite-curbed slate plaza, grand 12m stair cascade, ADA switchback ramp & marble clock totem.', explode: [0, -2.2, 0] },
      '02_Granite_Stylobate_And_Colonnade': { code: '02', label: 'White Marble Fluted Colonnade', desc: 'Bush-hammered granite stylobate supporting a bright white Carrara marble peristyle colonnade.', explode: [0, 0, 2.2] },
      '03_Metro_Canopy_And_Transit_Portal': { code: '03', label: 'Civic Center Metro Hub', desc: 'Cantilevered steel-and-glass metro canopy, illuminated departure board & escalator well.', explode: [5.2, 0.4, 0] },
      '04_Curtain_Glazing_And_Bronze_BriseSoleil': { code: '04', label: 'Glazing & Polished Brass Fins', desc: 'Full-height structural glazing shaded by warm polished-brass vertical brise-soleil fins.', explode: [0, 0.5, 3.8] },
      '05_Interior_Reading_Hall_And_Mezzanine': { code: '05', label: 'Terrazzo Reading Hall', desc: 'Terrazzo concourse, U-shaped study mezzanines, oak bookstacks & green banker lamps.', explode: [0, 1.2, 0] },
      '06_Side_Wings_And_Clerestory_Walls': { code: '06', label: 'Marble Pylons & Clerestory', desc: 'Carrara marble corner pylons and rear archive walls with tall bronze-framed clerestory windows.', explode: [0, 0.8, -2.4] },
      '07_Copper_Parapet_And_Cornice_Crown': { code: '07', label: 'Charcoal Zinc Parapet & Acroteria', desc: 'Marble parapet capped with charcoal standing-seam zinc coping & brass acroteria finials.', explode: [0, 3.2, 0] },
      '08_Sawtooth_Skylights_And_Copper_Roof': { code: '08', label: 'Charcoal Zinc Sawtooth Skylights', desc: '4-bay north-facing sawtooth clerestory skylight roof clad in charcoal standing-seam zinc.', explode: [0, 5.4, 0] },
      '09_Rooftop_HVAC_Chiller_And_PV': { code: '09', label: 'Chiller, DOAS & 10 Solar PV', desc: 'Acoustic-screened rooftop chiller, DOAS AHU, 10 solar PV panels & lightning rods.', explode: [0, 7.2, -1.8] },
      '10_Civic_Flagpoles_And_Exterior_Lighting': { code: '10', label: 'Crimson Banners & Uplights', desc: 'Twin civic flagpoles with crimson-and-gold banners, column uplights & portal sconces.', explode: [0, 0, 5.2] },
      '11_Rear_Service_BookDrop_And_Loading': { code: '11', label: 'Archive Loading Dock', desc: 'Rear freight loading bay with ribbed roll-up door, concrete dock & rubber bumpers.', explode: [0, 0.2, -4.6] },
      '12_Stormwater_FDC_And_Utility_Yard': { code: '12', label: 'Downspouts, FDC & Yard', desc: 'Downspouts with zinc collector heads, brass Siamese FDC & fenced utility transformer.', explode: [2.4, 0.2, -4.8] },
    },
  },
  bldg03b: {
    id: 'bldg03b',
    badge: 'BLDG 03B · VARIANT',
    title: 'The Linden Courtyard (Nordic Slate & Birch)',
    address: '320 Linden Row',
    dims: '26.0m × 22.0m × 23.90m',
    url: './models/bldg_03b_linden_nordic.glb',
    poster: '/models/poster_bldg_03b.png',
    cutawayHide: ['05_Terracotta_And_Charcoal_Rainscreen', '06_FloorToCeiling_Windows_And_Louvers'],
    warmLights: [
      { pos: [0.0, 3.3, -0.2], intensity: 18, distance: 15 },
      { pos: [-7.2, 22.4, -0.3], intensity: 15, distance: 14 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Nordic Courtyard', pos: [24.5, 16.5, 28.5], target: [0.0, 10.5, 0.5] },
      { key: 'courtyard', label: 'Birch Courtyard & Bikes', pos: [5.2, 4.2, 21.5], target: [0.0, 3.6, 2.0] },
      { key: 'greenroof', label: 'Sedum Roof & Birch Pergola', pos: [-18.5, 31.5, 16.5], target: [-1.5, 20.8, -1.0] },
    ],
    subsystems: {
      '01_Streetscape_Courtyard_And_Bikes': { code: '01', label: 'Courtyard, Trees & Bike Shelter', desc: 'Landscaped slate U-courtyard, birch benches, Linden trees & glass/steel commuter bike shelter.', explode: [0, -2.2, 0] },
      '02_BoardFormed_Concrete_Podium': { code: '02', label: 'Board-Formed Concrete Podium', desc: 'Ground-story architectural board-formed concrete podium over flamed dark granite.', explode: [0, 0, 0] },
      '03_Lobby_PackageRoom_And_Cafe': { code: '03', label: 'Lobby, Parcel Room & Cafe', desc: 'Courtyard residential lobby under blonde birch canopy, parcel lockers & corner cafe.', explode: [2.2, 0.3, 3.2] },
      '04_Underground_Garage_Portal_And_Ramp': { code: '04', label: 'Underground Garage Ramp', desc: 'Sloped garage ramp, security grille, 2.10m clearance bar & Red/Green signal.', explode: [4.8, 0.2, -1.8] },
      '05_Terracotta_And_Charcoal_Rainscreen': { code: '05', label: 'Nordic Slate & Birch Rainscreen', desc: 'Cool Nordic slate-blue fluted rainscreen paired with pale blonde Scandinavian birch courtyard walls.', explode: [0, 0.8, 0] },
      '06_FloorToCeiling_Windows_And_Louvers': { code: '06', label: 'Windows & Matte Black Louvers', desc: 'Deep-set casement windows & sliding perforated matte-black sun-louver shutters.', explode: [0, 0.8, 3.0] },
      '07_Cantilevered_Balconies_And_Cedar_Soffits': { code: '07', label: 'Balconies & Birch Soffits', desc: 'Staggered cantilevered balconies with pale blonde birch plank soffits & glass guardrails.', explode: [0, 0.6, 4.4] },
      '08_Interior_Apartments_And_StairCores': { code: '08', label: 'Apartments & Scissor Stairs', desc: 'White-oak floor plates, partitions & glazed central scissor stair spine.', explode: [0, 0.8, 0] },
      '09_Penthouse_Setback_And_Parapet_Coping': { code: '09', label: 'Penthouse Terraces & Coping', desc: '6th-floor wrap-around penthouse terraces & TPO cool-roof deck.', explode: [0, 3.0, 0] },
      '10_Intensive_GreenRoof_And_Pergola': { code: '10', label: 'Sedum Green Roof & Birch Pergola', desc: 'Intensive sedum green-roof beds, blonde birch communal shade pergola & BBQ island.', explode: [0, 5.2, 0] },
      '11_Rooftop_VRF_HeatPumps_And_Solar': { code: '11', label: '6 VRF Heat Pumps & 8 Solar PV', desc: 'Acoustic-screened all-electric VRF heat-pump yard & 8 tilted solar PV panels.', explode: [0, 6.8, -1.5] },
      '12_Rear_Service_Meters_Refuse_And_FDC': { code: '12', label: 'Meters, Refuse Pavilion & FDC', desc: 'Birch-slat refuse pavilion, 8-gang smart electric meters, brass FDC & downspouts.', explode: [0, 0.2, -4.6] },
    },
  },
  bldg02b: {
    id: 'bldg02b',
    badge: 'BLDG 02B · VARIANT',
    title: 'The Meridian Financial (Emerald & Titanium)',
    address: '210 Meridian Plaza',
    dims: '29.0m × 25.0m × 54.85m',
    url: './models/bldg_02b_meridian_obsidian.glb',
    poster: '/models/poster_bldg_02b.png',
    cutawayHide: ['05_Unitized_Curtain_Wall_Spandrels', '06_Curtain_Wall_Mullions_And_Glazing'],
    warmLights: [
      { pos: [0.0, 4.2, 6.2], intensity: 22, distance: 18 },
      { pos: [0.0, 49.0, 0.0], intensity: 18, distance: 18 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Emerald Tower', pos: [36.0, 28.0, 42.0], target: [0.0, 24.0, 0.0] },
      { key: 'plaza', label: 'Colonnade & Revolving Doors', pos: [14.0, 5.2, 22.0], target: [0.0, 4.2, 4.0] },
      { key: 'crown', label: 'Ice-Blue Crown & BMU', pos: [26.0, 58.0, 24.0], target: [0.0, 48.0, 0.0] },
    ],
    subsystems: {
      '01_Plaza_Curbs_And_Monument': { code: '01', label: 'Civic Plaza & Monument', desc: 'Charcoal granite plaza, curbs, ADA ramps, planters & backlit monument sign.', explode: [0, -2.5, 0] },
      '02_Travertine_Colonnade_Podium': { code: '02', label: 'Dark Basalt Colonnade', desc: 'Double-height dark basalt/travertine colonnade piers with stainless capitals.', explode: [0, 0, 0] },
      '03_Revolving_Doors_And_Bank_Portal': { code: '03', label: 'Revolving Doors & Bank Portal', desc: 'Twin 4-wing revolving glass doors, entrance marquee & Private Bank portal.', explode: [0, 0.4, 4.2] },
      '04_Tower_Core_Slabs_And_Lobby_Interior': { code: '04', label: 'Core, Slabs & Lobby', desc: '12-story concrete core, floor plates, concierge desk & elevator bank.', explode: [0, 0.8, 0] },
      '05_Unitized_Curtain_Wall_Spandrels': { code: '05', label: 'Emerald Shadow-Box Spandrels', desc: 'Deep emerald-teal shadow-box spandrel cassettes & Floor 8 X-chevrons.', explode: [0, 1.4, 3.0] },
      '06_Curtain_Wall_Mullions_And_Glazing': { code: '06', label: 'Emerald Glazing & Titanium Fins', desc: 'Unitized emerald-teal low-E glazing with brushed silver-titanium solar fins.', explode: [0, 1.4, 4.8] },
      '07_Setback_Sky_Terrace_Floor08': { code: '07', label: '8th-Floor Sky Terrace', desc: 'Landscaped 8th-floor executive terrace with glass wind-screen & pergola.', explode: [0, 2.8, 4.2] },
      '08_Illuminated_Crown_And_Louver_Screen': { code: '08', label: 'Ice-Blue Illuminated Crown', desc: 'Acoustic louver mechanical crown with cool ice-blue LED frieze illumination.', explode: [0, 4.8, 0] },
      '09_CoolRoof_Core_Penthouse_And_BMU': { code: '09', label: 'Cool-Roof, BMU & FAA Beacons', desc: 'TPO cool-roof, telescoping BMU window-washing crane & twin red FAA beacons.', explode: [0, 6.8, 0] },
      '10_Cooling_Towers_And_Chilled_Water_Plant': { code: '10', label: 'Twin Cooling Towers & Plant', desc: 'Induced-draft cooling towers, chilled-water headers & DOAS unit.', explode: [0, 8.2, -1.5] },
      '11_Rear_Loading_Dock_And_Generator': { code: '11', label: 'Loading Dock & Generator', desc: 'Rear freight truck dock, roll-up shutter & emergency generator louvers.', explode: [0, 0.2, -4.6] },
      '12_Fire_LifeSafety_And_Utility_Vaults': { code: '12', label: 'Twin FDCs & Utility Vault', desc: 'Twin brass high-rise Siamese FDCs & fenced 3-phase utility transformer.', explode: [-2.4, 0.2, -4.6] },
    },
  },
  bldg07: {
    id: 'bldg07',
    badge: 'BLDG 07 · BUILT',
    title: 'The Grand Astoria Hotel',
    address: '750 Grand Boulevard',
    dims: '24.0m × 20.0m × 32.40m',
    url: './models/bldg_07_grand_astoria_hotel.glb',
    poster: '/models/poster_bldg_07.png',
    cutawayHide: ['04_ArtDeco_Limestone_Tower_Shaft', '05_Bronze_Spandrels_And_Windows'],
    warmLights: [
      { pos: [0.0, 3.8, 7.2], intensity: 22, distance: 16 },
      { pos: [0.0, 29.0, 0.0], intensity: 20, distance: 16 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Art-Deco Hotel', pos: [26.0, 20.0, 28.0], target: [0.0, 14.5, 0.0] },
      { key: 'marquee', label: 'Brass Marquee & Red Carpet', pos: [8.5, 4.2, 16.5], target: [0.0, 3.2, 6.2] },
      { key: 'conservatory', label: 'Rooftop Glass Conservatory', pos: [15.0, 32.0, 16.0], target: [0.0, 28.0, 0.0] },
      { key: 'rear', label: 'Rear Valet Dock & FDC', pos: [-18.0, 14.0, -24.0], target: [0.0, 12.0, -4.0] },
    ],
    subsystems: {
      '01_Valet_Plaza_And_RedCarpet': { code: '01', label: 'Valet Plaza & Red Carpet', desc: 'Slate arrival plaza, red carpet runner with brass stanchions & Art-Deco streetlamps.', explode: [0, -2.0, 0] },
      '02_BlackGranite_Grand_Podium': { code: '02', label: 'Black Granite Grand Podium', desc: 'Flamed black-granite arrival podium crowned by a polished brass Art-Deco frieze.', explode: [0, 0, 0] },
      '03_ArtDeco_Marquee_And_BladeSign': { code: '03', label: 'Brass Marquee & Revolving Door', desc: 'Cantilevered brass-and-bronze hotel marquee with THE GRAND ASTORIA signage & revolving lobby drum.', explode: [0, 0.4, 4.4] },
      '04_ArtDeco_Limestone_Tower_Shaft': { code: '04', label: 'Fluted Limestone Tower Shaft', desc: 'Floors 2-6 fluted limestone Art-Deco shaft with projecting pilasters & brass Deco finials.', explode: [0, 1.0, 0] },
      '05_Bronze_Spandrels_And_Windows': { code: '05', label: 'Bronze Spandrels & Suite Windows', desc: 'Dark-bronze recessed spandrel panels & multi-story hotel suite casement glazing.', explode: [0, 1.0, 3.0] },
      '06_Floor07_Setback_And_Terrace': { code: '06', label: '7th-Floor Setback Terrace', desc: 'Executive 7th-floor setback suite level with wrap-around glass & brass balustrade terrace.', explode: [0, 3.4, 0] },
      '07_Rooftop_Glass_Conservatory': { code: '07', label: 'Rooftop Glass Conservatory', desc: '8th-floor bronze-ribbed glass conservatory & sky bar crowned by an Art-Deco brass spire.', explode: [0, 6.2, 0] },
      '08_Interior_Lobby_And_SkyBar': { code: '08', label: 'Lobby Terrazzo & Chandeliers', desc: 'Grand terrazzo lobby floor & glowing warm rooftop sky-bar chandeliers.', explode: [0, 0.8, 0] },
      '09_Side_Glazing_And_Brass_Fins': { code: '09', label: 'Side Suite Glazing', desc: 'Side elevation hotel suite windows.', explode: [2.4, 1.0, 0] },
      '10_Rooftop_HVAC_Plant': { code: '10', label: 'Rooftop Cooling Plant', desc: 'Screened rooftop HVAC equipment.', explode: [0, 5.2, -2.0] },
      '11_Rear_Service_Linen_Dock': { code: '11', label: 'Rear Valet & Linen Dock', desc: 'Rear hotel service & linen delivery bay.', explode: [0, 0.2, -4.0] },
      '12_Downspouts_And_FDC': { code: '12', label: 'Downspouts & Brass FDC', desc: 'Bronze stormwater downspouts & polished brass Siamese FDC with alarm gong.', explode: [0, 0.2, -4.4] },
    },
  },
  bldg01b: {
    id: 'bldg01b',
    badge: 'BLDG 01B · VARIANT',
    title: 'The Mercer Exchange (Verdigris Copper)',
    address: '148 Mercer Ave',
    dims: '20.9m × 18.3m × 23.43m',
    url: './models/bldg_01b_mercer_brownstone.glb',
    poster: '/models/poster_bldg_01b.png',
    cutawayHide: ['04_Upper_Brick_Shaft_And_Quoins', '05_Deep_Window_Assemblies'],
    warmLights: [
      { pos: [1.5, 3.0, 5.2], intensity: 16, distance: 12 },
      { pos: [5.4, 3.0, -1.0], intensity: 14, distance: 12 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Copper & Sandstone', pos: [21.5, 14.5, 22.0], target: [0.5, 9.5, 0.0] },
      { key: 'roof', label: 'Verdigris Copper Penthouse', pos: [16.0, 26.5, 16.0], target: [0.0, 20.0, 0.0] },
      { key: 'rear', label: 'Rear Alley & Utilities', pos: [-16.0, 12.0, -20.0], target: [0.0, 9.0, -4.0] },
    ],
    subsystems: {
      '01_Site_Streetscape_Plinth': { code: '01', label: 'Streetscape & Bistro Patio', desc: 'Granite curbs, ADA tactile plate, tree grate, streetlamp & cafe patio.', explode: [0, -2.0, 0] },
      '02_Ground_Limestone_Plinth': { code: '02', label: 'Warm Sandstone Ground Plinth', desc: 'Rusticated honey-sandstone ground piers, granite splash base & dentil belt course.', explode: [0, 0, 0] },
      '03_Storefront_And_Entries': { code: '03', label: 'Storefronts & Chamfer Canopy', desc: '45-degree chamfered corner canopy, awnings, signage & residential lobby.', explode: [2.4, 0.2, 2.4] },
      '04_Upper_Brick_Shaft_And_Quoins': { code: '04', label: 'Weathered Masonry & Quoins', desc: '360mm thick upper masonry walls with interlocking corner quoins.', explode: [0, 0.6, 0] },
      '05_Deep_Window_Assemblies': { code: '05', label: 'Deep Window Assemblies', desc: 'Recessed double-hung windows with sloped sills, keystone lintels & blinds.', explode: [0, 0.6, 2.8] },
      '06_Interior_Rooms_And_Lighting': { code: '06', label: 'Interior Slabs & Bistro', desc: 'Multi-story hardwood floor slabs, partitions, espresso bar & bookshop stacks.', explode: [0, 0.8, 0] },
      '07_Balconies_And_Planters': { code: '07', label: 'Wrought-Iron Balconies', desc: 'Cantilevered stone balconies on carved corbels with wrought-iron railings.', explode: [0, 0.4, 4.2] },
      '08_Exterior_Steel_Fire_Escape': { code: '08', label: 'Steel Fire Escape', desc: 'Multi-story open-grating fire escape with counterbalanced drop ladder.', explode: [4.2, 0.4, 0] },
      '09_Main_Cornice_And_Parapet_Crown': { code: '09', label: 'Verdigris Copper Coping & Cornice', desc: 'Classical modillion cornice & parapet capped in patinated verdigris standing-seam copper.', explode: [0, 3.0, 0] },
      '10_Roof_Deck_And_Penthouse': { code: '10', label: 'Copper Penthouse & Roof Deck', desc: 'Recessed SBS roof deck & patinated verdigris standing-seam copper elevator penthouse.', explode: [0, 5.2, 0] },
      '11_Rooftop_MEP_HVAC_And_Solar': { code: '11', label: 'RTU HVAC, Ducts & Solar PV', desc: 'Dual packaged RTU HVAC units, flanged ductwork, exhaust hood & 6 solar PV panels.', explode: [0, 6.8, 0] },
      '12_Rear_Alley_Utilities_And_Drainage': { code: '12', label: 'Rear Alley Utilities & FDC', desc: 'Downspouts, brass Siamese FDC, smart meters, gas regulator, mini-splits & dumpsters.', explode: [-2.4, 0.2, -3.6] },
    },
  },
  bldg06: {
    id: 'bldg06',
    badge: 'BLDG 06 · BUILT',
    title: 'Precinct 7 Urgent Care & Fire-EMS',
    address: '700 Civic Parkway',
    dims: '22.0m × 18.0m × 19.60m',
    url: './models/bldg_06_precinct7_ems.glb',
    poster: '/models/poster_bldg_06.png',
    cutawayHide: ['05_Glazed_Ceramic_Rainscreen_Upper', '06_Clinical_Ribbon_Windows_And_Sunshades'],
    warmLights: [
      { pos: [-2.0, 4.2, 1.5], intensity: 22, distance: 16 },
      { pos: [8.2, 3.6, 1.0], intensity: 16, distance: 12 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Fire-EMS & Clinic', pos: [22.0, 14.5, 22.5], target: [-0.8, 7.2, 0.0] },
      { key: 'bays', label: 'Drive-Thru Apparatus Bays', pos: [-6.5, 4.2, 16.5], target: [-2.2, 3.2, 4.5] },
      { key: 'urgent', label: '24/7 Urgent Care Canopy', pos: [19.5, 4.5, 9.5], target: [8.0, 2.8, 0.8] },
      { key: 'comms', label: 'Comms Tower & Solar Roof', pos: [-16.0, 22.0, 15.0], target: [-2.5, 14.5, -1.0] },
      { key: 'rear', label: 'Diesel Generator & Med-Gas', pos: [15.5, 9.5, -18.5], target: [2.0, 4.2, -5.5] },
      { key: 'interior', label: 'Apparatus & Clinic Cutaway', pos: [17.0, 10.5, 18.0], target: [-1.0, 6.2, 0.0] },
    ],
    subsystems: {
      '01_Apron_TrenchDrain_And_Streetscape': { code: '01', label: 'Apron, Trench Drain & Bollards', desc: 'Reinforced concrete apparatus driveway apron, slotted cast-iron trench drain, safety bollards, ADA tactile pad & LED streetlamps.', explode: [0, -2.0, 0] },
      '02_Precast_Concrete_Base_And_Portals': { code: '02', label: 'Precast Base & Red Bay Portals', desc: 'Architectural precast concrete ground-story structural piers with high-visibility red powder-coated aluminum apparatus bay portals.', explode: [0, 0, 1.8] },
      '03_Apparatus_Bay_BiFold_Doors_And_Beacons': { code: '03', label: 'Glazed Bi-Fold Doors & Beacons', desc: 'Two 4.2m x 4.4m red glazed sectional apparatus doors, overhead Red/Green traffic beacons & ENGINE 7 | MEDIC 7 header sign.', explode: [0, 0.3, 3.8] },
      '04_Urgent_Care_Canopy_And_Ambulance_Dropoff': { code: '04', label: '24/7 Urgent Care Canopy', desc: 'Cantilevered white-and-red ambulance drop-off weather canopy, illuminated red medical cross & automatic sliding glass doors.', explode: [4.6, 0.2, 0] },
      '05_Glazed_Ceramic_Rainscreen_Upper': { code: '05', label: 'Glazed Ceramic Rainscreen', desc: 'Upper 2 clinical stories clad in crisp glazed ivory-white ceramic rainscreen tiles & PRECINCT 7 · FIRE-EMS fascia.', explode: [0, 1.2, 0] },
      '06_Clinical_Ribbon_Windows_And_Sunshades': { code: '06', label: 'Clinical Ribbon Windows & Fins', desc: 'Continuous horizontal low-E clinical ribbon windows with extruded aluminum brise-soleil sunshades.', explode: [0, 1.0, 3.2] },
      '07_Interior_Apparatus_Bay_And_Clinic': { code: '07', label: 'Apparatus Bay, Rig & Brass Pole', desc: 'Epoxy apparatus bay floor, parked Fire Engine silhouette, polished brass fireman pole & bright cool-white LED ceiling bays.', explode: [0, 0.8, 0] },
      '08_Parapet_TPO_Roof_And_Bulkhead': { code: '08', label: 'TPO Cool-Roof & Hose Bulkhead', desc: 'White TPO cool-roof deck, perimeter ceramic parapet & stairwell/hose-drying tower bulkhead.', explode: [0, 3.2, 0] },
      '09_Rooftop_Lattice_Comms_Tower': { code: '09', label: '7.2m Lattice Dispatch Tower', desc: 'Galvanized steel lattice radio/dispatch communications tower with microwave drum & glowing red FAA obstruction beacon.', explode: [-2.0, 6.0, -1.0] },
      '10_Rooftop_Medical_HVAC_And_Solar': { code: '10', label: 'Medical HEPA/DOAS & 6 Solar PV', desc: 'Medical-grade HEPA/DOAS air-handling unit with flanged ductwork & 6 south-tilted resilient microgrid solar PV panels.', explode: [1.2, 5.2, 0] },
      '11_Emergency_Diesel_Generator_And_MedGas': { code: '11', label: 'Backup Generator & O2 Manifold', desc: 'Fenced rear resilience power yard with acoustic backup diesel generator, stainless exhaust stack & green medical O2 cylinders.', explode: [2.2, 0.2, -4.6] },
      '12_Stormwater_FDC_And_Rear_Bay_Doors': { code: '12', label: 'Rear Drive-Thru Bays & FDC', desc: 'Rear drive-thru exit bay doors, galvanized downspouts & polished brass Siamese FDC with red alarm gong.', explode: [-1.2, 0.2, -4.6] },
    },
  },
  bldg05: {
    id: 'bldg05',
    badge: 'BLDG 05 · BUILT',
    title: 'Foundry Works No. 4',
    address: '512 Foundry Row',
    dims: '26.0m × 18.0m × 24.30m',
    url: './models/bldg_05_foundry_works.glb',
    poster: '/models/poster_bldg_05.png',
    cutawayHide: ['03_Soot_Brick_Walls_And_Corbel_Cornice', '04_Factory_Sash_Windows_And_Arches'],
    warmLights: [
      { pos: [-6.8, 3.8, 3.5], intensity: 20, distance: 15 },
      { pos: [-1.0, 11.5, 2.0], intensity: 16, distance: 16 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Loft & Water Tower', pos: [24.0, 17.5, 25.0], target: [-0.8, 10.5, 0.0] },
      { key: 'taproom', label: 'Taproom & Tie-Rod Canopy', pos: [-15.0, 4.8, 16.5], target: [-6.5, 3.2, 5.5] },
      { key: 'dock', label: 'Raised Truck Loading Dock', pos: [23.0, 5.2, 7.5], target: [10.0, 3.2, 0.0] },
      { key: 'watertower', label: 'Water Tower & Cyclone', pos: [-18.0, 28.0, 14.0], target: [-3.5, 20.5, -1.5] },
      { key: 'rear', label: 'Fire Escape & Boiler Stack', pos: [-16.0, 14.0, -23.0], target: [-1.0, 10.0, -5.0] },
      { key: 'interior', label: 'Heavy-Timber Cutaway', pos: [19.0, 12.0, 21.0], target: [-1.0, 8.5, 0.0] },
    ],
    subsystems: {
      '01_Cobblestone_Apron_And_Streetscape': { code: '01', label: 'Streetscape & Taproom Patio', desc: 'Granite curbs, concrete sidewalk, industrial streetlamps, ADA tactile pad & outdoor timber/iron taproom tables.', explode: [0, -2.0, 0] },
      '02_Granite_Plinth_And_CastIron_Pilasters': { code: '02', label: 'Granite Plinth & Cast-Iron Pilasters', desc: 'Heavy rusticated dark-granite foundation plinth and projecting black cast-iron structural pilasters.', explode: [0, 0, 1.8] },
      '03_Soot_Brick_Walls_And_Corbel_Cornice': { code: '03', label: 'Soot Brick Walls & Corbels', desc: '4-story soot-weathered brick walls, stepped brick corbel cornice, seismic star tie-rod plates & ghost-sign mural.', explode: [0, 0.5, 0] },
      '04_Factory_Sash_Windows_And_Arches': { code: '04', label: '4x5 Steel Factory Sash Windows', desc: 'Multi-pane black steel factory casement windows with weathered limestone sills & cast-iron headers.', explode: [0, 0.4, 3.4] },
      '05_Brewpub_Entry_And_Steel_Canopy': { code: '05', label: 'Taproom Portal & Tie-Rod Canopy', desc: 'Industrial glazed storefront, double doors with brass pulls, corrugated canopy on diagonal tie-rods & gooseneck barn lamps.', explode: [-2.8, 0.2, 3.6] },
      '06_Raised_Loading_Dock_And_RollUp_Doors': { code: '06', label: 'Raised 1.2m Truck Loading Dock', desc: 'Concrete truck dock with steel edge angle, rubber bumpers, 2 corrugated roll-up bay doors, yellow bollards & steel stair.', explode: [4.8, 0.2, 0] },
      '07_Cantilevered_Pratt_Hoist_Beam': { code: '07', label: 'Pratt-Truss Monorail Hoist', desc: '4th-floor double timber freight hatch with cantilevered steel I-beam monorail hoist & pulley block.', explode: [2.4, 1.8, 3.4] },
      '08_Heavy_Timber_Interior_And_Lofts': { code: '08', label: 'Heavy-Timber Lofts & Copper Tanks', desc: '4 heavy-timber floor slabs, post-and-beam columns, ground-floor copper brewpub fermentation tanks & Edison pendants.', explode: [0, 1.0, 0] },
      '09_Stepped_Parapet_And_Roof_Deck': { code: '09', label: 'Parapet, Terracotta Coping & Roof', desc: 'Recessed built-up roof deck, brick parapet with terracotta coping tiles & corrugated stair bulkhead.', explode: [0, 3.0, 0] },
      '10_Rooftop_Cedar_Water_Tower': { code: '10', label: 'Cedar-Stave Rooftop Water Tower', desc: 'Weathered cedar barrel-stave water tank with 5 black steel tension hoops, conical cap & X-braced steel dunnage tower.', explode: [-2.0, 5.8, 0] },
      '11_Brick_Boiler_Chimney_And_Cyclone': { code: '11', label: 'Boiler Chimney & Cyclone Separator', desc: 'Tall iron-banded soot-brick boiler chimney stack & galvanized industrial cyclone dust separator with spiral duct.', explode: [1.5, 6.2, -1.8] },
      '12_Exterior_Fire_Escape_FDC_And_Utilities': { code: '12', label: 'Fire Escape, FDC & Dumpsters', desc: 'Rear steel industrial fire escape, galvanized downspouts, brass Siamese FDC + alarm gong & refuse dumpsters.', explode: [0, 0.2, -4.6] },
    },
  },
  bldg04: {
    id: 'bldg04',
    badge: 'BLDG 04 · BUILT',
    title: 'Central Civic Athenaeum & Metro Hub',
    address: '400 Civic Square',
    dims: '32.0m × 22.0m × 18.60m',
    url: './models/bldg_04_civic_athenaeum.glb',
    poster: '/models/poster_bldg_04.png',
    cutawayHide: ['02_Granite_Stylobate_And_Colonnade', '04_Curtain_Glazing_And_Bronze_BriseSoleil'],
    warmLights: [
      { pos: [0.0, 9.8, -0.5], intensity: 22, distance: 18 },
      { pos: [-5.5, 8.8, -0.5], intensity: 16, distance: 14 },
      { pos: [5.5, 8.8, -0.5], intensity: 16, distance: 14 },
      { pos: [14.0, 3.8, 1.2], intensity: 16, distance: 12 },
    ],
    cameras: [
      { key: 'hero', label: 'Hero Portico & Metro', pos: [28.0, 16.0, 29.0], target: [0.0, 8.2, 0.0] },
      { key: 'stairs', label: 'Grand Stairs & ADA Ramp', pos: [-12.0, 5.2, 23.5], target: [-2.0, 4.8, 4.5] },
      { key: 'metro', label: 'Civic Center Metro Hub', pos: [26.0, 5.8, 13.5], target: [13.8, 3.2, 1.5] },
      { key: 'sawtooth', label: 'Copper Sawtooth Roof', pos: [21.0, 26.5, 19.5], target: [0.0, 15.2, -0.5] },
      { key: 'rear', label: 'Archive Dock & Chiller', pos: [-21.0, 13.0, -25.0], target: [0.0, 8.5, -5.0] },
      { key: 'interior', label: 'Reading Hall Cutaway', pos: [19.0, 11.5, 22.0], target: [0.0, 6.8, -1.0] },
    ],
    subsystems: {
      '01_Civic_Plaza_Stairs_And_ADA_Ramp': { code: '01', label: 'Civic Plaza, Stairs & ADA Ramp', desc: 'Granite-curbed slate plaza, grand 12m granite stair cascade, 1:12 ADA switchback ramp with stainless handrails, 4-sided civic clock totem, planters & lamps.', explode: [0, -2.2, 0] },
      '02_Granite_Stylobate_And_Colonnade': { code: '02', label: 'Stylobate & Fluted Colonnade', desc: 'Bush-hammered granite stylobate (+1.36m), peristyle fluted Indiana limestone colonnade, carved CENTRAL CIVIC ATHENAEUM frieze, dentils & cornice.', explode: [0, 0, 2.2] },
      '03_Metro_Canopy_And_Transit_Portal': { code: '03', label: 'Civic Center Metro Hub', desc: 'Cantilevered steel-and-glass metro canopy, illuminated departure board, descending escalator/stairwell, glass wind-screens & ticket kiosks.', explode: [5.2, 0.4, 0] },
      '04_Curtain_Glazing_And_Bronze_BriseSoleil': { code: '04', label: 'Curtain Glazing & Brise-Soleil', desc: 'Full-height structural glazing behind the colonnade shaded by angled patinated bronze brise-soleil sunshade fins and twin bronze entry doors.', explode: [0, 0.5, 3.8] },
      '05_Interior_Reading_Hall_And_Mezzanine': { code: '05', label: 'Terrazzo Reading Hall & Mezzanines', desc: 'Polished terrazzo concourse floor, U-shaped 2nd & 3rd floor study mezzanines, 3-tier oak bookstacks, oak reading tables & green banker lamps.', explode: [0, 1.2, 0] },
      '06_Side_Wings_And_Clerestory_Walls': { code: '06', label: 'Limestone Pylons & Clerestory', desc: 'Monumental limestone corner pylons and rear archive walls with tall recessed bronze-framed clerestory windows.', explode: [0, 0.8, -2.4] },
      '07_Copper_Parapet_And_Cornice_Crown': { code: '07', label: 'Copper Parapet & Acroteria', desc: 'Perimeter limestone parapet capped with patinated standing-seam verdigris copper coping and classical corner acroteria finials.', explode: [0, 3.2, 0] },
      '08_Sawtooth_Skylights_And_Copper_Roof': { code: '08', label: '4-Bay Copper Sawtooth Skylights', desc: 'North-facing sawtooth clerestory skylight monitors clad in patinated standing-seam copper flooding the Reading Hall with diffuse daylight.', explode: [0, 5.4, 0] },
      '09_Rooftop_HVAC_Chiller_And_PV': { code: '09', label: 'Chiller, DOAS & 10 Solar PV', desc: 'Acoustic-louvered rear mechanical yard with 4-fan air-cooled chiller, DOAS AHU, 10 tilted solar PV panels & copper lightning rods.', explode: [0, 7.2, -1.8] },
      '10_Civic_Flagpoles_And_Exterior_Lighting': { code: '10', label: 'Flagpoles & Architectural Lighting', desc: 'Twin granite-plinth civic flagpoles with navy/gold banners, column-base uplights & bronze portal sconces.', explode: [0, 0, 5.2] },
      '11_Rear_Service_BookDrop_And_Loading': { code: '11', label: 'Archive Loading Dock & Exit', desc: 'Rear freight loading bay with ribbed coiling roll-up door, concrete dock, rubber bumpers, safety bollards & staff exit.', explode: [0, 0.2, -4.6] },
      '12_Stormwater_FDC_And_Utility_Yard': { code: '12', label: 'Copper Downspouts, FDC & Yard', desc: '4 copper downspouts with collector leader heads, polished brass Siamese FDC + alarm gong & fenced utility transformer.', explode: [2.4, 0.2, -4.8] },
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
  { key: 'skyline', label: 'Avenue Skyline (01+02+03)', pos: [38.0, 27.0, 74.0], target: [2.0, 17.0, 2.0] },
  { key: 'street', label: 'Pedestrian Streetfront', pos: [-22.0, 2.8, 34.0], target: [8.0, 8.5, 6.0] },
  { key: 'courtyard_link', label: 'Tower & Linden Courtyard', pos: [36.0, 14.0, 38.0], target: [18.0, 11.0, 2.0] },
  { key: 'rooftops', label: 'Rooftop MEP & Green-Roof', pos: [26.0, 60.0, 52.0], target: [2.0, 22.0, 0.0] },
  { key: 'service_lane', label: 'Rear Alley, Dock & Garage', pos: [-28.0, 22.0, -54.0], target: [2.0, 12.0, -4.0] },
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
const controls = new OrbitControls(camera, canvas);
controls.enableDamping = true;
controls.dampingFactor = 0.065;
controls.maxDistance = 195;
controls.minDistance = 2.5;
controls.maxPolarAngle = Math.PI * 0.495;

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

let activeMode = 'bldg07b'; // 'bldg07b' | 'bldg06b' | 'bldg05b' | 'bldg04b' | 'bldg03b' | 'bldg02b' | 'bldg07' | 'bldg01b' | 'bldg06' | 'bldg05' | 'bldg04' | 'bldg03' | 'bldg02' | 'bldg01' | 'avenue'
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
    const [rec01, rec02, rec03] = await Promise.all([
      loadBuildingGLB('bldg01'),
      loadBuildingGLB('bldg02'),
      loadBuildingGLB('bldg03'),
    ]);
    resetSubsystemTransformsAndVisibility();

    // Align all 3 buildings along a continuous 83m city avenue streetfront (Z = +12.5m front edge)
    const placements = [
      { id: 'bldg01', rec: rec01, x: -28.5, z: 3.35, prefix: '01' },
      { id: 'bldg02', rec: rec02, x: 0.0, z: 0.0, prefix: '02' },
      { id: 'bldg03', rec: rec03, x: 31.0, z: 1.5, prefix: '03' },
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

    const totalTris = rec01.tris + rec02.tris + rec03.tris;
    document.getElementById('bldg-badge').textContent = 'CITY AVENUE · 01 + 02 + 03';
    document.getElementById('bldg-title').textContent = 'Mercer · Meridian · Linden Courtyard';
    document.getElementById('bldg-addr').textContent = '83.0m Continuous 1:1 Urban Streetfront';
    document.getElementById('scene-metrics').textContent =
      `83.0m Avenue × 54.85m Peak · 36 Subsystems · ${totalTris.toLocaleString()} Tris · Real-Time PBR`;
    document.getElementById('panel-subtitle').textContent = '36 Combined Subsystems';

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

const bldgSelect = document.getElementById('bldg-select');
if (bldgSelect) {
  bldgSelect.addEventListener('change', () => {
    switchBuildingMode(bldgSelect.value, false);
  });
}

document.querySelectorAll('#bldg-group .seg-btn').forEach((btn) => {
  btn.addEventListener('click', () => {
    if (bldgSelect) bldgSelect.value = btn.dataset.bldg;
    switchBuildingMode(btn.dataset.bldg, false);
  });
});

// Auto-collapse inspector panel on narrow/mobile screens so the 3D building is visible immediately
if (window.innerWidth <= 900) {
  const insp = document.getElementById('inspector-panel');
  const toggleBtn = document.getElementById('btn-toggle-panel');
  if (insp) insp.classList.add('collapsed');
  if (toggleBtn) toggleBtn.textContent = '+';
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
togglePanelBtn.addEventListener('click', () => {
  const collapsed = panelEl.classList.toggle('collapsed');
  togglePanelBtn.textContent = collapsed ? '+' : '−';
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

// Boot directly into Building 08: The Orpheum Grand Cinema & Jazz Theater!
switchBuildingMode('bldg08', true);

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
