// Porto Verano, drawn by hand. x runs east, z runs south (towards the sea). Metres.
export const DOMAIN = { x0: -820, x1: 900, z0: -760, z1: 420, cell: 4 };

// Shoreline, west to east. Land lies to the north. Kinds: quay (vertical wall), beach, rock.
export const COAST = [
  [-900, 64, 'rock'], [-700, 66, 'quay'], [-482, 66, 'quay'], [-482, 10, 'quay'], [-62, 10, 'quay'], [-62, 190, 'quay'], [-34, 190, 'quay'], [-34, 14, 'quay'], [84, 14, 'beach'],
  [112, 0, 'beach'], [150, -14, 'beach'], [205, -32, 'beach'], [270, -44, 'beach'], [340, -47, 'beach'], [410, -39, 'beach'], [468, -18, 'beach'], [518, 12, 'beach'], [552, 46, 'rock'],
  [572, 86, 'rock'], [590, 138, 'rock'], [606, 196, 'rock'], [628, 254, 'rock'], [664, 304, 'rock'], [712, 322, 'rock'], [760, 302, 'rock'], [790, 250, 'rock'], [798, 180, 'rock'], [792, 100, 'rock'], [800, 20, 'rock'], [806, -80, 'rock'], [812, -200, 'rock'], [822, -400, 'rock'], [840, -800, 'rock'], [1100, -900, 'rock'],
];

export const NODES = {
  I0: [-706, -66], I1: [-606, -54], I2: [-476, -48], I3: [-374, -42], Wb: [-300, -36], W3: [-212, -31], W2: [-128, -27], W1: [-48, -20], L1: [84, -18],
  L2: [160, -44], L3: [240, -74], L4: [330, -84], L5: [420, -74], L6: [500, -42], L7: [556, 6], H1: [598, 66], H2: [634, 146], H3: [672, 226], H4: [716, 258], H5: [752, 218], H6: [752, 128], H7: [738, 34], H8: [706, -52], H9: [664, -132],
  Q1: [-50, -94], Qn: [14, -94], Q2: [76, -94], A1: [-122, -98], A2: [-200, -104], A3: [-292, -112], A4: [-374, -126], A0: [152, -116],
  B0: [-52, -174], Bn: [14, -172], B1: [-124, -179], B2: [-204, -184], B3: [-294, -192], B4: [-382, -206], Bq: [79, -171], Be: [153, -187],
  C0: [-54, -253], Cn: [13, -251], C1: [-130, -258], C2: [-214, -264], C3: [-302, -274], Ce: [81, -251], Cf: [152, -258],
  Dw: [-642, -150], D4: [-606, -258], D3: [-486, -340], Db: [-394, -366], D2: [-324, -376], D1: [-196, -386], Dn: [10, -372], De: [84, -356], Df: [184, -332],
  S1: [237, -150], S2: [330, -161], S3: [424, -150], S4: [512, -116], S5: [606, -58], T1: [236, -240], T2: [330, -246], T3: [430, -237], T4: [532, -196],
  M0: [268, -318], M1: [352, -302], M2: [432, -322], M3: [474, -352], M4: [402, -374], M5: [336, -390], M6: [314, -422], M7: [390, -438], M8: [472, -446], M9: [508, -476], M10: [446, -508], M11: [384, -520],
  N1: [566, -432], N2: [644, -372], N3: [696, -290], N4: [704, -200],
  F1: [-48, 60], F2: [-48, 176], K1: [-506, 34], K2: [-600, 34], K3: [-690, 30], G1: [-496, -6],
};

// type: [half width, pavement width, surface, painted lines]
export const TYPES = {
  quay: { hw: 5, sw: 3.4, mat: 'asphalt', lines: 1, speed: 13 }, prom: { hw: 5.2, sw: 4.2, mat: 'asphalt', lines: 1, speed: 14 }, main: { hw: 4.4, sw: 2.7, mat: 'asphalt', lines: 1, speed: 11 },
  street: { hw: 3.8, sw: 2.1, mat: 'asphalt', lines: 0, speed: 9 }, lane: { hw: 3.0, sw: 1.3, mat: 'cobble', lines: 0, speed: 6 }, road: { hw: 4, sw: 0, mat: 'asphalt', lines: 2, speed: 17 }, port: { hw: 5, sw: 0, mat: 'concrete', lines: 0, speed: 10 },
};
export const ROADS = [
  { name: 'Riva Lunga', type: 'quay', n: ['I0', 'I1', 'I2', 'I3', 'Wb', 'W3', 'W2', 'W1', 'L1'] },
  { name: 'Lungomare', type: 'prom', n: ['L1', 'L2', 'L3', 'L4', 'L5', 'L6', 'L7', 'H1'] },
  { name: 'Strada del Faro', type: 'road', n: ['H1', 'H2', 'H3', 'H4', 'H5', 'H6', 'H7', 'H8', 'H9'] },
  { name: 'Via Salina', type: 'main', n: ['A4', 'A3', 'A2', 'A1', 'Q1', 'Qn', 'Q2', 'A0'] },
  { name: 'Viale dei Pini', type: 'main', n: ['A0', 'S1', 'S2', 'S3', 'S4', 'S5', 'H8'] },
  { name: 'Via dei Cordai', type: 'street', n: ['B4', 'B3', 'B2', 'B1', 'B0', 'Bn', 'Bq', 'Be'] },
  { name: 'Via Alta', type: 'lane', n: ['C3', 'C2', 'C1', 'C0', 'Cn', 'Ce', 'Cf'] },
  { name: 'Via Belvedere', type: 'street', n: ['Cf', 'T1', 'T2', 'T3', 'T4', 'H9'] },
  { name: 'Statale 9', type: 'road', n: ['I1', 'Dw', 'D4', 'D3', 'Db', 'D2', 'D1', 'Dn', 'De', 'Df', 'M0', 'M1'] },
  { name: 'Corso Verano', type: 'main', n: ['Qn', 'Bn', 'Cn', 'Dn'] },
  { name: 'Via San Biagio', type: 'street', n: ['I3', 'A4', 'B4', 'Db'] },
  { name: 'Via Tintori', type: 'lane', n: ['Wb', 'A3', 'B3', 'C3', 'D2'] },
  { name: 'Via Carbon', type: 'street', n: ['W3', 'A2', 'B2', 'C2', 'D1'] },
  { name: 'Salita del Duomo', type: 'lane', n: ['W2', 'A1', 'B1', 'C1'] },
  { name: 'Via Crosera', type: 'lane', n: ['W1', 'Q1', 'B0', 'C0'] },
  { name: 'Via Molino', type: 'street', n: ['L1', 'Q2', 'Bq', 'Ce', 'De'] },
  { name: 'Via Lauro', type: 'street', n: ['A0', 'Be', 'Cf', 'Df'] },
  { name: 'Via Bagni', type: 'street', n: ['L2', 'A0'] }, { name: 'Via Sirena', type: 'street', n: ['L3', 'S1', 'T1'] },
  { name: 'Via Miramar', type: 'street', n: ['L5', 'S3', 'T3'] }, { name: 'Via Conchiglia', type: 'street', n: ['L6', 'S4', 'T4'] }, { name: 'Via Scoglio', type: 'street', n: ['H1', 'S5'] },
  { name: 'Strada Alta', type: 'road', n: ['T2', 'M1', 'M2', 'M3', 'M4', 'M5', 'M6', 'M7', 'M8', 'M9', 'M10', 'M11'] },
  { name: 'Costa Alta', type: 'road', n: ['M8', 'N1', 'N2', 'N3', 'N4', 'H9'] },
  { name: 'Molo Traghetti', type: 'port', n: ['W1', 'F1', 'F2'] }, { name: 'Porto Nuovo', type: 'port', n: ['I2', 'G1', 'K1', 'K2', 'K3'] },
];

/** Districts choose what gets built on each side of a street. First match wins. */
export const DISTRICTS = [
  { k: 'none', poly: [[-34, -30], [62, -30], [62, -84], [-34, -84]] },                    // Piazza del Porto
  { k: 'none', poly: [[252, -92], [408, -92], [410, -150], [250, -150]] },                // Grand Hotel grounds
  { k: 'none', poly: [[434, -84], [492, -60], [500, -108], [434, -140]] },                // Casino
  { k: 'none', poly: [[-184, -268], [-62, -262], [-62, -372], [-184, -372]] },            // Church hill
  { k: 'none', poly: [[-476, -36], [90, -14], [90, 200], [-476, 40]] },                   // Harbour front
  { k: 'none', poly: [[84, 40], [84, -12], [160, -38], [240, -68], [330, -78], [420, -68], [500, -36], [560, 14], [560, 80]] }, // Beach
  { k: 'none', poly: [[612, 74], [730, 44], [742, 140], [738, 250], [680, 216]] },        // Campsite and light
  { k: 'port', poly: [[-820, -40], [-384, -30], [-384, -150], [-590, -150], [-660, -120], [-820, -120]] }, { k: 'port', poly: [[-820, 80], [-470, 80], [-470, -44], [-820, -44]] },
  { k: 'old', poly: [[-384, -36], [-46, -20], [10, -94], [10, -262], [-60, -262], [-190, -270], [-310, -280], [-390, -212]] },
  { k: 'town', poly: [[-60, -20], [150, -30], [152, -186], [152, -262], [90, -340], [8, -340], [4, -96]] },
  { k: 'hotel', poly: [[84, -20], [160, -48], [240, -78], [330, -88], [420, -78], [500, -46], [556, 2], [600, -58], [512, -122], [424, -156], [330, -167], [237, -156], [152, -122]] },
  { k: 'villa', poly: [[152, -118], [237, -152], [330, -163], [424, -152], [512, -118], [606, -58], [700, -58], [664, -128], [534, -200], [440, -330], [330, -330], [150, -330]] },
  { k: 'edge', poly: [[-600, -240], [-390, -210], [-302, -276], [90, -262], [90, -420], [-600, -420]] },
  { k: 'wild', poly: [[-2000, -2000], [2000, -2000], [2000, 2000], [-2000, 2000]] },
];
export const PLACES = [
  { name: 'Piazza del Porto', x: 14, z: -56 }, { name: 'Ferry pier', x: -48, z: 120 }, { name: 'Grand Hotel Meridiana', x: 330, z: -122 }, { name: 'Luna pier', x: 300, z: 60 }, { name: 'Casinò Lido', x: 464, z: -98 },
  { name: 'Marn’s yard', x: -330, z: -14 }, { name: 'Porto Nuovo', x: -590, z: 0 }, { name: 'San Biagio', x: -122, z: -318 }, { name: 'The light', x: 714, z: 284 }, { name: 'Camping Sirena', x: 684, z: 104 }, { name: 'Radio Verano', x: 372, z: -536 }, { name: 'Molo Vecchio', x: -300, z: 172 },
];
