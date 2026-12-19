// The Arrivals map on the web: the app's low-poly globe and relief, drawn with plain WebGL.
// Ported from GlobeKit (WorldTerrain colors, WorldScene camera rig, light and sky, GlobeFlight).
// Loads only files of this site: two small images of the whole Earth and the relief of each place
// shown (arrivals/map/<id>.bin, cut from the app's ETOPO 2022 file by tools/arrivals_terrain.py).
(() => {
  'use strict';

  const section = document.querySelector('.map-section');
  if (!section) return;
  const canvas = section.querySelector('canvas.map');
  const poster = section.querySelector('.map-poster');
  const label = section.querySelector('.map-label');
  const toggle = section.querySelector('.map-toggle');
  const placeButtons = [...section.querySelectorAll('[data-place]')];

  if (matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  const gl = canvas.getContext('webgl', { antialias: true, alpha: false, powerPreference: 'high-performance' });
  if (!gl || !gl.getExtension('OES_element_index_uint')) return;

  // ---- Places (keep in step with tools/arrivals_terrain.py) ----------------------------------
  const ROWS = 211, SPAN = 7;
  const PLACES = [
    { id: 'alps', name: 'The Alps', where: 'Switzerland and Italy', lat: 45.98, lon: 7.66, cols: 303, yaw: 200 },
    { id: 'everest', name: 'Mount Everest', where: 'Nepal and China', lat: 27.99, lon: 86.93, cols: 239, yaw: 10 },
    { id: 'fuji', name: 'Mount Fuji', where: 'Japan', lat: 35.36, lon: 138.73, cols: 259, yaw: 150 },
    { id: 'hawaii', name: 'Big Island', where: 'Hawaii, United States', lat: 19.6, lon: -155.5, cols: 224, yaw: 300 },
    { id: 'patagonia', name: 'Patagonia', where: 'Chile and Argentina', lat: -50.95, lon: -73.1, cols: 334, yaw: 80 },
    { id: 'fjords', name: 'The fjords', where: 'Norway', lat: 61.9, lon: 6.9, cols: 447, yaw: 250 },
    { id: 'kilimanjaro', name: 'Kilimanjaro', where: 'Tanzania', lat: -3.07, lon: 37.35, cols: 211, yaw: 20 },
    { id: 'bali', name: 'Bali and Lombok', where: 'Indonesia', lat: -8.4, lon: 115.45, cols: 213, yaw: 160 },
  ];

  // ---- Constants from GlobeKit -----------------------------------------------------------
  const RAD = Math.PI / 180;
  const EXAGGERATION = 0.006 * (0.5 * RAD / 24) * 6371000;   // WorldTerrain.defaultExaggeration, ~x14
  const WORLD_PER_METER = EXAGGERATION / 6371000;
  const REST_PITCH = 30;                                     // WorldScene.restPitch is 36: a lower look, for the show
  const CLOSE = 0.045, CLOSE_END = 0.027;                    // camera distance at a place, Earth radii
  const DWELL = 9;                                           // seconds spent circling a place
  const rgb = (r, g, b) => [r, g, b];
  const P = {                                                // LowPolyPalette
    grass: rgb(0.47, 0.70, 0.36), grassDark: rgb(0.36, 0.60, 0.30), forest: rgb(0.20, 0.46, 0.27),
    sand: rgb(0.91, 0.80, 0.56), sandDark: rgb(0.82, 0.68, 0.45), rock: rgb(0.56, 0.53, 0.50),
    rockDark: rgb(0.42, 0.40, 0.39), dirt: rgb(0.55, 0.40, 0.28), snow: rgb(0.90, 0.91, 0.94),
    ice: rgb(0.74, 0.82, 0.90), water: rgb(0.22, 0.55, 0.80),
  };
  const SKY = [0.53, 0.76, 0.95];                            // WorldScene.skyColor, daytime

  // ---- Small math --------------------------------------------------------------------------
  const add = (a, b) => [a[0] + b[0], a[1] + b[1], a[2] + b[2]];
  const sub = (a, b) => [a[0] - b[0], a[1] - b[1], a[2] - b[2]];
  const mul = (a, k) => [a[0] * k, a[1] * k, a[2] * k];
  const dot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
  const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
  const len = (a) => Math.hypot(a[0], a[1], a[2]);
  const norm = (a) => { const l = len(a) || 1; return [a[0] / l, a[1] / l, a[2] / l]; };
  const mix = (a, b, t) => [a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, a[2] + (b[2] - a[2]) * t];
  const clamp = (x, a, b) => Math.max(a, Math.min(b, x));
  const smoothstep = (a, b, x) => { const t = clamp((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t); };
  // GlobeGeo: +Y north pole, longitude 0 toward +Z, east toward +X.
  const direction = (lat, lon) => [Math.cos(lat * RAD) * Math.sin(lon * RAD), Math.sin(lat * RAD), Math.cos(lat * RAD) * Math.cos(lon * RAD)];
  const latLon = (v) => { const u = norm(v); return [Math.asin(clamp(u[1], -1, 1)) / RAD, Math.atan2(u[0], u[2]) / RAD]; };
  function frame(up) {
    let east = cross([0, 1, 0], up);
    east = len(east) < 1e-6 ? [1, 0, 0] : norm(east);
    return { up, east, north: cross(up, east) };
  }

  // Value noise, world-anchored (WorldTerrain.valueNoise/fbm; a different hash, the same shape).
  function hash(i, j, salt) {
    let h = Math.imul(i | 0, 0x27d4eb2d) ^ Math.imul(j | 0, 0x165667b1) ^ Math.imul(salt, 0x9e3779b9);
    h = Math.imul(h ^ (h >>> 15), 0x85ebca6b); h = Math.imul(h ^ (h >>> 13), 0xc2b2ae35); h ^= h >>> 16;
    return (h >>> 0) / 4294967296;
  }
  function valueNoise(x, y, o) {
    const x0 = Math.floor(x), y0 = Math.floor(y);
    let fx = x - x0, fy = y - y0;
    fx = fx * fx * (3 - 2 * fx); fy = fy * fy * (3 - 2 * fy);
    const a = hash(x0, y0, o), b = hash(x0 + 1, y0, o), c = hash(x0, y0 + 1, o), d = hash(x0 + 1, y0 + 1, o);
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
  }
  const fbm = (lat, lon) => 0.5 * valueNoise(lat / 0.6, lon / 0.6, 1) + 0.27 * valueNoise(lat / 0.2, lon / 0.2, 2)
    + 0.15 * valueNoise(lat / 0.07, lon / 0.07, 3) + 0.08 * valueNoise(lat / 0.025, lon / 0.025, 4);
  // The app's snowline; in the middle latitudes up to 400 m lower, as these samples average away the peaks.
  const snowline = (lat) => Math.max(600, 5200 - 85 * Math.max(0, Math.abs(lat) - 25)) - 400 * smoothstep(32, 42, Math.abs(lat));

  // ---- Whole-Earth images: the day mosaic (colors) and the 0.25 degree heightmap --------------
  let day = null, relief = null;
  function pixels(img) {
    const c = document.createElement('canvas');
    c.width = img.naturalWidth; c.height = img.naturalHeight;
    const g = c.getContext('2d', { willReadFrequently: true });
    g.drawImage(img, 0, 0);
    return { w: c.width, h: c.height, d: g.getImageData(0, 0, c.width, c.height).data };
  }
  function bilinear(img, lat, lon, channel) {
    const x = (lon + 180) / 360 * img.w - 0.5, y = (90 - lat) / 180 * img.h - 0.5;
    const x0 = Math.floor(x), y0 = Math.floor(y), fx = x - x0, fy = y - y0;
    const at = (px, py) => {
      const i = (clamp(py, 0, img.h - 1) * img.w + ((px % img.w) + img.w) % img.w) * 4;
      return channel === undefined ? [img.d[i], img.d[i + 1], img.d[i + 2]] : img.d[i + channel];
    };
    if (channel !== undefined) {
      return (at(x0, y0) * (1 - fx) + at(x0 + 1, y0) * fx) * (1 - fy) + (at(x0, y0 + 1) * (1 - fx) + at(x0 + 1, y0 + 1) * fx) * fy;
    }
    const top = mix(at(x0, y0), at(x0 + 1, y0), fx), bottom = mix(at(x0, y0 + 1), at(x0 + 1, y0 + 1), fx);
    return mul(mix(top, bottom, fy), 1 / 255);
  }
  // EarthImageSampler.classify
  function classify(c) {
    const [r, g, b] = c, v = Math.max(r, g, b), mn = Math.min(r, g, b), delta = v - mn, s = v > 0 ? delta / v : 0;
    let h = 0;
    if (delta > 0) {
      if (v === r) h = ((g - b) / delta) % 6; else if (v === g) h = (b - r) / delta + 2; else h = (r - g) / delta + 4;
      h /= 6; if (h < 0) h += 1;
    }
    if (v > 0.8 && s < 0.18) return 'ice';
    if (h >= 0.5 && h <= 0.75 && s > 0.35) return 'water';
    if (v < 0.3 && s > 0.4 && h > 0.45) return 'water';
    if (h >= 0.04 && h <= 0.16 && v > 0.55 && s > 0.2) return 'desert';
    if (h >= 0.16 && h <= 0.45 && s > 0.2) return 'vegetation';
    return 'rock';
  }
  // WorldTerrain.globeColor
  function globeColor(raw) {
    const kind = classify(raw);
    const style = kind === 'water' ? mul(P.water, 0.75) : kind === 'ice' ? P.snow : kind === 'desert' ? P.sand
      : kind === 'vegetation' ? P.grassDark : P.dirt;
    return mix(mul(raw, 1.25), style, 0.45).map((x) => clamp(x, 0, 1));
  }
  // The sea as it looks on the app's map screen (a light blue), a little deeper than the palette's water.
  const SEA = mix(P.water, [0.40, 0.68, 0.90], 0.55);
  const SHALLOW = mix(SEA, mul(P.sand, 0.95), 0.42);

  // Heightmap meters (EarthElevationSampler: sea level is 12, about 42 m a step); the sea is the image's.
  const coarseMeters = (lat, lon) => (bilinear(relief, lat, lon, 0) - 12) * 42;

  // One face of terrain, as WorldTerrain.face colors it. depth: meters of water over the ground (0 = dry).
  function faceColor(lat, lon, meters, slope, raw, depth, coarse) {
    if (depth > 0) return mix(SHALLOW, SEA, smoothstep(2, 45, depth));
    const kind = classify(raw);
    const variation = coarse ? 0.5 : valueNoise(lat / 0.05, lon / 0.05, 9);
    let c;
    if (meters > snowline(lat) || kind === 'ice') c = slope < 0.75 ? P.rockDark : (variation > 0.6 ? P.ice : P.snow);
    else if (slope < 0.72) c = variation > 0.5 ? P.rock : P.rockDark;
    else {
      const pal = kind === 'vegetation' || kind === 'water' ? (variation > 0.62 ? P.forest : variation > 0.42 ? P.grassDark : P.grass)
        : kind === 'desert' ? (variation > 0.55 ? P.sandDark : P.sand)
        : kind === 'rock' ? (variation > 0.6 ? P.rock : variation > 0.4 ? P.dirt : mul(P.grassDark, 0.95)) : P.snow;
      c = mix(globeColor(raw), pal, 0.55);
    }
    const jitter = coarse ? 0 : (hash(Math.floor(lat * 977), Math.floor(lon * 977), 5) - 0.5) * 0.07;
    return c.map((x) => clamp(x * (1 + jitter), 0, 1));
  }

  // ---- Meshes: flat-shaded triangle soup, positions relative to an origin ----------------------
  function meshBuilder(count) {
    return { pos: new Float32Array(count * 9), col: new Uint8Array(count * 12), nrm: new Int8Array(count * 12), n: 0 };
  }
  function pushTri(m, origin, a, b, c, color, alpha) {
    let n = cross(sub(b, a), sub(c, a));
    if (dot(n, add(add(a, b), c)) < 0) { const t = b; b = c; c = t; n = mul(n, -1); }
    n = norm(n);
    const k = m.n * 9;
    for (const [i, p] of [[0, a], [1, b], [2, c]]) {
      m.pos[k + i * 3] = p[0] - origin[0]; m.pos[k + i * 3 + 1] = p[1] - origin[1]; m.pos[k + i * 3 + 2] = p[2] - origin[2];
      const j = m.n * 12 + i * 4;
      m.col[j] = color[0] * 255; m.col[j + 1] = color[1] * 255; m.col[j + 2] = color[2] * 255; m.col[j + 3] = alpha[i] * 255;
      m.nrm[j] = n[0] * 127; m.nrm[j + 1] = n[1] * 127; m.nrm[j + 2] = n[2] * 127;
    }
    m.n++;
  }
  function upload(m, origin) {
    const buf = (data) => { const b = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, b); gl.bufferData(gl.ARRAY_BUFFER, data, gl.STATIC_DRAW); return b; };
    return { pos: buf(m.pos.subarray(0, m.n * 9)), col: buf(m.col.subarray(0, m.n * 12)), nrm: buf(m.nrm.subarray(0, m.n * 12)), count: m.n * 3, origin };
  }

  // The globe's colors: the day mosaic restyled pixel by pixel as WorldTerrain.globeColor does.
  function globeTexture() {
    const c = document.createElement('canvas');
    c.width = day.w; c.height = day.h;
    const g = c.getContext('2d');
    const out = g.createImageData(day.w, day.h);
    for (let i = 0; i < day.w * day.h * 4; i += 4) {
      const raw = [day.d[i] / 255, day.d[i + 1] / 255, day.d[i + 2] / 255];
      const kind = classify(raw);
      const col = kind === 'water' ? mix(globeColor(raw), SEA, 0.8) : mix(globeColor(raw), kind === 'vegetation' ? P.grass : kind === 'desert' ? P.sand : kind === 'ice' ? P.snow : P.rock, 0.25);
      out.data[i] = col[0] * 255; out.data[i + 1] = col[1] * 255; out.data[i + 2] = col[2] * 255; out.data[i + 3] = 255;
    }
    g.putImageData(out, 0, 0);
    const tex = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, tex);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, c);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
    gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
    return tex;
  }

  // The globe: an icosahedron split 6 times, heights from the heightmap, colors from the day image.
  function buildGlobe() {
    const t = (1 + Math.sqrt(5)) / 2;
    let verts = [[-1, t, 0], [1, t, 0], [-1, -t, 0], [1, -t, 0], [0, -1, t], [0, 1, t], [0, -1, -t], [0, 1, -t], [t, 0, -1], [t, 0, 1], [-t, 0, -1], [-t, 0, 1]].map(norm);
    let faces = [[0, 11, 5], [0, 5, 1], [0, 1, 7], [0, 7, 10], [0, 10, 11], [1, 5, 9], [5, 11, 4], [11, 10, 2], [10, 7, 6], [7, 1, 8],
      [3, 9, 4], [3, 4, 2], [3, 2, 6], [3, 6, 8], [3, 8, 9], [4, 9, 5], [2, 4, 11], [6, 2, 10], [8, 6, 7], [9, 8, 1]];
    for (let level = 0; level < 6; level++) {
      const cache = new Map(), next = [];
      const mid = (a, b) => {
        const key = a < b ? a * 1e6 + b : b * 1e6 + a;
        if (!cache.has(key)) { cache.set(key, verts.length); verts.push(norm(add(verts[a], verts[b]))); }
        return cache.get(key);
      };
      for (const [a, b, c] of faces) {
        const ab = mid(a, b), bc = mid(b, c), ca = mid(c, a);
        next.push([a, ab, ca], [b, bc, ab], [c, ca, bc], [ab, bc, ca]);
      }
      faces = next;
    }
    const info = verts.map((v) => {
      const [lat, lon] = latLon(v);
      const raw = bilinear(day, lat, lon);
      const sea = classify(raw) === 'water';
      const meters = sea ? 0 : Math.max(15, coarseMeters(lat, lon));
      return { p: mul(v, 1 + meters * WORLD_PER_METER), raw, sea, meters };
    });
    const m = meshBuilder(faces.length);
    const one = [1, 1, 1];
    for (const [a, b, c] of faces) {
      const A = info[a], B = info[b], C = info[c];
      const centroid = norm(add(add(A.p, B.p), C.p));
      const [lat, lon] = latLon(centroid);
      const n = norm(cross(sub(B.p, A.p), sub(C.p, A.p)));
      const raw = mul(add(add(A.raw, B.raw), C.raw), 1 / 3);
      const wet = (A.sea + B.sea + C.sea) / 3;
      const color = wet > 0.5 ? SEA : faceColor(lat, lon, (A.meters + B.meters + C.meters) / 3, Math.max(0.8, Math.abs(dot(n, centroid))), raw, 0, true);
      pushTri(m, [0, 0, 0], A.p, B.p, C.p, color, one);
    }
    return upload(m, [0, 0, 0]);
  }

  // A place: the app's ground formula over real elevation, faded into the globe at its border.
  const placeData = new Map();
  function loadPlace(place) {
    if (!placeData.has(place.id)) {
      placeData.set(place.id, fetch(`map/${place.id}.bin`).then((r) => r.arrayBuffer()).then((b) => new Int16Array(b)));
    }
    return placeData.get(place.id);
  }
  function groundOf(place, h, lat, lon, edge) {
    // WorldTerrain.rawGround with the coast from elevation and a quarter of the generated relief.
    const coast = 1 - smoothstep(0, 2, h);
    const w = smoothstep(0.3, 0.7, coast);
    const land = Math.max(25, h);
    const relief = (80 + 0.35 * land) * (fbm(lat, lon) - 0.5) * 2 * 0.25;
    let meters = Math.max(15, land + relief) * (1 - w) - 180 * w;
    // Toward the border, settle onto the globe's own coarse height so the two meet.
    const coarse = Math.max(15, coarseMeters(lat, lon));
    const k = smoothstep(0.72, 1, edge);
    if (w < 0.5) meters = meters * (1 - k) + coarse * k;
    return { meters, wet: w, depth: Math.max(0, -h) };
  }
  // Built a few rows at a time between frames, so the flight never stalls.
  const pauseForFrame = () => new Promise((ok) => setTimeout(ok, 0));
  async function buildPlace(place, heights) {
    const cols = place.cols, lonSpan = SPAN / Math.cos(place.lat * RAD);
    const north = place.lat + SPAN / 2, west = place.lon - lonSpan / 2;
    const origin = direction(place.lat, place.lon);
    const grid = new Array(ROWS * cols);
    for (let r = 0; r < ROWS; r++) {
      if (r % 24 === 23) await pauseForFrame();
      for (let c = 0; c < cols; c++) {
        const lat = north - SPAN * r / (ROWS - 1), lon = west + lonSpan * c / (cols - 1);
        const ex = Math.abs(c / (cols - 1) * 2 - 1), ey = Math.abs(r / (ROWS - 1) * 2 - 1);
        const edge = Math.max(ex, ey);
        const g = groundOf(place, heights[r * cols + c], lat, lon, edge);
        const dir = direction(lat, lon);
        g.p = mul(dir, 1 + Math.max(0, g.meters) * WORLD_PER_METER);
        g.ground = mul(dir, 1 + g.meters * WORLD_PER_METER);
        g.lat = lat; g.lon = lon;
        g.alpha = 1 - smoothstep(0.8, 1, edge);
        grid[r * cols + c] = g;
      }
    }
    const m = meshBuilder((ROWS - 1) * (cols - 1) * 2);
    const face = (A, B, C) => {
      const centroid = mul(add(add(A.p, B.p), C.p), 1 / 3);
      const up = norm(centroid);
      const n = norm(cross(sub(B.ground, A.ground), sub(C.ground, A.ground)));
      const lat = (A.lat + B.lat + C.lat) / 3, lon = (A.lon + B.lon + C.lon) / 3;
      const wet = (A.wet + B.wet + C.wet) / 3;
      const meters = (A.meters + B.meters + C.meters) / 3;
      const raw = bilinear(day, lat, lon);
      const color = faceColor(lat, lon, meters, Math.abs(dot(n, up)), raw, wet > 0.5 ? (A.depth + B.depth + C.depth) / 3 + 1 : 0);
      pushTri(m, origin, A.p, B.p, C.p, color, [A.alpha, B.alpha, C.alpha]);
    };
    for (let r = 0; r < ROWS - 1; r++) {
      if (r % 12 === 11) await pauseForFrame();
      for (let c = 0; c < cols - 1; c++) {
        const a = grid[r * cols + c], b = grid[r * cols + c + 1], d = grid[(r + 1) * cols + c], e = grid[(r + 1) * cols + c + 1];
        // Alternate the diagonal for the faceted look of the app's triangle grid.
        if ((r + c) % 2) { face(a, b, e); face(a, e, d); } else { face(a, b, d); face(b, e, d); }
      }
    }
    const radius = new Float32Array(grid.length);
    grid.forEach((g, i) => { radius[i] = len(g.p); });
    return { id: place.id, mesh: upload(m, origin), radius, cols, north, west, lonSpan };
  }
  // Ground radius under a direction: the place's grid when it covers it, otherwise the globe's.
  function groundRadius(dir, built) {
    const [lat, lon] = latLon(dir);
    if (built) {
      const fy = (built.north - lat) / SPAN * (ROWS - 1), fx = (((lon - built.west) % 360) + 360) % 360 / built.lonSpan * (built.cols - 1);
      if (fy >= 0 && fy <= ROWS - 1 && fx >= 0 && fx <= built.cols - 1) {
        return built.radius[Math.round(fy) * built.cols + Math.round(fx)];
      }
    }
    return 1 + Math.max(15, coarseMeters(lat, lon)) * WORLD_PER_METER;
  }

  // ---- Shaders: Lambert light in linear color, fog to the sky, as WorldScene sets them up ----------
  const vs = `
    attribute vec3 aPos; attribute vec4 aCol; attribute vec3 aNrm;
    uniform mat4 uProj, uView; uniform vec3 uOffset; uniform vec4 uSink[2];
    varying vec4 vCol; varying vec3 vNrm; varying float vDist; varying vec3 vDir;
    void main() {
      vec3 p = aPos;
      // Under a place's relief the globe steps aside, so its big faces never poke through.
      vec3 d = normalize(p);
      if (dot(d, uSink[0].xyz) > uSink[0].w || dot(d, uSink[1].xyz) > uSink[1].w) p = d * 0.985;
      vec4 eye = uView * vec4(p + uOffset, 1.0);
      vCol = aCol; vNrm = aNrm / 127.0; vDist = length(eye.xyz); vDir = d;
      gl_Position = uProj * eye;
    }`;
  const fs = `
    #ifdef GL_FRAGMENT_PRECISION_HIGH
    precision highp float;
    #else
    precision mediump float;
    #endif
    uniform vec3 uSun, uSunColor, uFogColor; uniform vec2 uFog; uniform float uAlpha, uTextured;
    uniform sampler2D uTex;
    varying vec4 vCol; varying vec3 vNrm; varying float vDist; varying vec3 vDir;
    void main() {
      vec3 albedo = vCol.rgb;
      if (uTextured > 0.5) {
        vec3 d = normalize(vDir);
        vec2 uv = vec2(atan(d.x, d.z) * 0.15915494 + 0.5, 0.5 - asin(clamp(d.y, -1.0, 1.0)) * 0.31830988);
        albedo = texture2D(uTex, uv).rgb;
      }
      vec3 base = pow(albedo, vec3(2.2));
      vec3 lit = base * (uSunColor * 1.15 * max(dot(normalize(vNrm), uSun), 0.0) + vec3(0.75, 0.82, 1.0) * 0.18);
      vec3 color = pow(lit, vec3(1.0 / 2.2));
      float fog = uFog.y > 0.0 ? smoothstep(uFog.x, uFog.y, vDist) : 0.0;
      gl_FragColor = vec4(mix(color, uFogColor, fog), vCol.a * uAlpha);
    }`;
  function program() {
    const p = gl.createProgram();
    for (const [type, src] of [[gl.VERTEX_SHADER, vs], [gl.FRAGMENT_SHADER, fs]]) {
      const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); gl.attachShader(p, s);
    }
    gl.linkProgram(p);
    const loc = {};
    for (const n of ['aPos', 'aCol', 'aNrm']) loc[n] = gl.getAttribLocation(p, n);
    for (const n of ['uProj', 'uView', 'uOffset', 'uSun', 'uSunColor', 'uFogColor', 'uFog', 'uAlpha', 'uTextured', 'uTex', 'uSink']) loc[n] = gl.getUniformLocation(p, n);
    return { p, loc };
  }

  // ---- Camera: WorldScene.cameraRig and GlobeFlight ---------------------------------------
  const smoothS = (d) => { const t = clamp((Math.log(d) - Math.log(0.1)) / (Math.log(2.2) - Math.log(0.1)), 0, 1); return t * t * (3 - 2 * t); };
  const fovFor = (aspect) => Math.max(50, 2 * Math.atan(Math.tan(15 * RAD) / Math.max(0.1, aspect)) / RAD);
  function cameraRig(focusDir, focusGround, yaw, pitch, distance) {
    const s = smoothS(distance);
    const focus = mul(focusDir, focusGround);
    const f = frame(focusDir);
    const pe = (pitch * (1 - s) + 90 * s) * RAD, yr = yaw * RAD;
    const horizontal = sub(mul(f.east, Math.sin(yr)), mul(f.north, Math.cos(yr)));
    const dir = norm(add(mul(horizontal, Math.cos(pe)), mul(f.up, Math.sin(pe))));
    const position = mix(add(focus, mul(dir, distance)), mul(dir, 1 + distance), s);
    const hint = norm(add(add(mul(f.up, 1 - s), mul(horizontal, -s)), [0, 0.001, 0]));
    return { position, target: focus, hint, s };
  }
  function flight(fromDir, toDir, w0, w1) {
    const RHO = 1.4, rho2 = RHO * RHO, MAX = 3.0;
    const angle = Math.atan2(len(cross(fromDir, toDir)), dot(fromDir, toDir));
    let side = sub(toDir, mul(fromDir, dot(fromDir, toDir)));
    side = len(side) > 1e-6 ? norm(side) : norm(cross(cross(fromDir, [0, 1, 0]), fromDir));
    let r0 = 0, length;
    if (angle < 1e-6) length = Math.abs(Math.log(w1 / w0)) / RHO;
    else {
      const b0 = (w1 * w1 - w0 * w0 + rho2 * rho2 * angle * angle) / (2 * w0 * rho2 * angle);
      const b1 = (w1 * w1 - w0 * w0 - rho2 * rho2 * angle * angle) / (2 * w1 * rho2 * angle);
      r0 = Math.log(Math.sqrt(b0 * b0 + 1) - b0);
      length = (Math.log(Math.sqrt(b1 * b1 + 1) - b1) - r0) / RHO;
    }
    const raw = (s) => {
      const c = Math.cosh(r0);
      return { u: w0 / (rho2 * angle) * (c * Math.tanh(RHO * s + r0) - Math.sinh(r0)), w: w0 * c / Math.cosh(RHO * s + r0) };
    };
    let hump = 1;
    if (angle >= 1e-6) {
      for (let i = 1; i < 64; i++) {
        const p = i / 64, base = Math.log(w0) + (Math.log(w1) - Math.log(w0)) * p;
        const h = Math.log(raw(p * length).w) - base, room = Math.log(MAX) - base;
        if (h > room && h > 0) hump = Math.min(hump, Math.max(0, room) / h);
      }
    }
    // The app's 1.2-3.5 s, slowed down for a page that plays by itself.
    const duration = clamp(1.9 * (0.55 * length + 0.6), 2.6, 7);
    return {
      duration,
      sample(elapsed) {
        const t = clamp(elapsed / duration, 0, 1);
        const p = t * t * t * (t * (t * 6 - 15) + 10);
        let u, w;
        if (angle < 1e-6) { u = p; w = w0 * Math.exp(Math.log(w1 / w0) * p); }
        else {
          const r = raw(p * length), base = Math.log(w0) + (Math.log(w1) - Math.log(w0)) * p;
          u = clamp(r.u, 0, 1); w = Math.exp(base + (Math.log(r.w) - base) * hump);
        }
        const phi = u * angle;
        return { dir: norm(add(mul(fromDir, Math.cos(phi)), mul(side, Math.sin(phi)))), distance: w, p };
      },
    };
  }

  function lookAt(eye, target, up) {
    const z = norm(sub(eye, target)), x = norm(cross(up, z)), y = cross(z, x);
    // Rotation only: positions are drawn relative to the eye (see uOffset).
    return new Float32Array([x[0], y[0], z[0], 0, x[1], y[1], z[1], 0, x[2], y[2], z[2], 0, 0, 0, 0, 1]);
  }
  function perspective(fovy, aspect, near, far) {
    const f = 1 / Math.tan(fovy / 2), nf = 1 / (near - far);
    return new Float32Array([f / aspect, 0, 0, 0, 0, f, 0, 0, 0, 0, (far + near) * nf, -1, 0, 0, 2 * far * near * nf, 0]);
  }

  // ---- State and loop ----------------------------------------------------------------------
  // The tour: intro spin, then for each place a flight (up, along, down) and a slow circle.
  let prog, globe, globeTex, current = -1;
  let shown = [];            // built places drawn now: the one left behind and the one ahead
  let focusDir = direction(PLACES[0].lat, PLACES[0].lon - 40), distance = 2.6, yaw = PLACES[0].yaw;
  let mode = 'intro', modeStart = 0, fly = null, flyYaw0 = 0, flyYaw1 = 0;
  let paused = false, held = false, visible = false, running = false, last = 0, clock = 0, ticket = 0;
  const builds = new Map();
  const built = (place) => {
    if (!builds.has(place.id)) builds.set(place.id, loadPlace(place).then((h) => buildPlace(place, h)));
    return builds.get(place.id);
  };
  const here = () => shown[shown.length - 1] || null;

  function showLabel(place) {
    label.querySelector('b').textContent = place.name;
    label.querySelector('span').textContent = place.where;
    placeButtons.forEach((b) => b.setAttribute('aria-pressed', String(b.dataset.place === place.id)));
  }

  async function flyTo(index) {
    const mine = ++ticket;
    mode = 'wait';
    const place = PLACES[index];
    const next = await built(place);
    if (mine !== ticket) return;                    // a newer choice won
    shown = [here(), next].filter(Boolean).slice(-2);
    fly = flight(focusDir, direction(place.lat, place.lon), distance, CLOSE);
    flyYaw0 = yaw;
    flyYaw1 = yaw + ((((place.yaw - yaw) % 360) + 540) % 360 - 180);
    current = index;
    mode = 'fly'; modeStart = clock;
    showLabel(place);
    const ahead = PLACES[(index + 1) % PLACES.length];
    built(ahead);                                   // the next one, built while circling this one
    // Let go of the others: a place's mesh is a few megabytes on the graphics card.
    const keep = new Set([...shown.map((b) => b.id), place.id, ahead.id]);
    for (const [id, promise] of builds) {
      if (keep.has(id)) continue;
      builds.delete(id);
      promise.then((b) => { if (!shown.includes(b)) for (const k of ['pos', 'col', 'nrm']) gl.deleteBuffer(b.mesh[k]); });
    }
    (window.__arrivalsMapLog = window.__arrivalsMapLog || []).push([Math.round(clock * 10) / 10, place.id]);
  }

  function draw() {
    const w = canvas.width, h = canvas.height, aspect = w / h;
    const ground = groundRadius(focusDir, here());
    const rig = cameraRig(focusDir, ground, yaw, REST_PITCH, distance);
    let eye = rig.position;
    const floor = groundRadius(norm(eye), here()) + distance * 0.08;   // never under the terrain
    if (len(eye) < floor) eye = mul(norm(eye), floor);
    const s = rig.s;
    const view = lookAt(eye, rig.target, rig.hint);
    const near = Math.max(0.0002, distance * 0.03), far = distance * 40 + s * 60;
    const proj = perspective(fovFor(aspect) * RAD, aspect, near, far);

    const bg = mix(SKY, [0, 0, 0], s);
    gl.viewport(0, 0, w, h);
    gl.clearColor(bg[0], bg[1], bg[2], 1);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
    // Light over the viewer's shoulder (GlobeLighting.camera).
    const fwd = norm(sub(rig.target, eye)), right = norm(cross(fwd, rig.hint)), upv = cross(right, fwd);
    const sun = norm(add(add(norm(eye), mul(upv, 0.45)), mul(right, -0.35)));
    gl.useProgram(prog.p);
    const L = prog.loc;
    gl.uniformMatrix4fv(L.uProj, false, proj);
    gl.uniformMatrix4fv(L.uView, false, view);
    gl.uniform3fv(L.uSun, new Float32Array(sun));
    gl.uniform3fv(L.uSunColor, new Float32Array([1, 1, 1]));
    gl.uniform3fv(L.uFogColor, new Float32Array(bg));
    // The app fogs from 4 to 14 camera distances; nearer here, where the relief ends sooner.
    gl.uniform2f(L.uFog, s < 0.5 ? distance * 2.2 : 0, s < 0.5 ? distance * 8 : 0);
    const bind = (mesh) => {
      gl.uniform3f(L.uOffset, mesh.origin[0] - eye[0], mesh.origin[1] - eye[1], mesh.origin[2] - eye[2]);
      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.pos); gl.enableVertexAttribArray(L.aPos); gl.vertexAttribPointer(L.aPos, 3, gl.FLOAT, false, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.col); gl.enableVertexAttribArray(L.aCol); gl.vertexAttribPointer(L.aCol, 4, gl.UNSIGNED_BYTE, true, 0, 0);
      gl.bindBuffer(gl.ARRAY_BUFFER, mesh.nrm); gl.enableVertexAttribArray(L.aNrm); gl.vertexAttribPointer(L.aNrm, 3, gl.BYTE, false, 4, 0);
    };
    gl.enable(gl.DEPTH_TEST); gl.enable(gl.CULL_FACE); gl.cullFace(gl.BACK); gl.frontFace(gl.CCW);
    gl.disable(gl.BLEND);
    gl.uniform1f(L.uAlpha, 1);
    // Sink the globe under the places drawn now, inside their border band.
    const sinks = new Float32Array(8).fill(0);
    sinks[3] = sinks[7] = 2;                         // cos > 2: never
    const fadeIn = 1 - smoothstep(0.22, 0.5, s);
    if (fadeIn > 0.98) {
      shown.slice(-2).forEach((b, i) => {
        const o = norm(b.mesh.origin);
        sinks.set([o[0], o[1], o[2], Math.cos((SPAN / 2 - 1.3) * RAD)], i * 4);
      });
    }
    gl.uniform4fv(L.uSink, sinks);
    gl.uniform1f(L.uTextured, 1);
    gl.activeTexture(gl.TEXTURE0); gl.bindTexture(gl.TEXTURE_2D, globeTex); gl.uniform1i(L.uTex, 0);
    bind(globe); gl.drawArrays(gl.TRIANGLES, 0, globe.count);
    gl.uniform1f(L.uTextured, 0);
    gl.uniform4fv(L.uSink, new Float32Array([0, 0, 0, 2, 0, 0, 0, 2]));

    // The places' relief over the globe: fades in on the way down, and out at its border.
    const fade = 1 - smoothstep(0.22, 0.5, s);
    const facing = shown.filter((b) => dot(norm(b.mesh.origin), norm(eye)) > 0.2);
    if (facing.length && fade > 0.002) {
      gl.clear(gl.DEPTH_BUFFER_BIT);
      gl.colorMask(false, false, false, false);
      for (const b of facing) { bind(b.mesh); gl.drawArrays(gl.TRIANGLES, 0, b.mesh.count); }   // depth first
      gl.colorMask(true, true, true, true);
      gl.depthFunc(gl.LEQUAL);
      gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.uniform1f(L.uAlpha, fade);
      for (const b of facing) { bind(b.mesh); gl.drawArrays(gl.TRIANGLES, 0, b.mesh.count); }
      gl.depthFunc(gl.LESS);
    }
  }

  function step(dt) {
    if (!paused) clock += dt;
    if (mode === 'fly' && fly) {
      const f = fly.sample(clock - modeStart);
      focusDir = f.dir; distance = f.distance;
      yaw = flyYaw0 + (flyYaw1 - flyYaw0) * f.p;
      if (clock - modeStart >= fly.duration) { mode = 'dwell'; modeStart = clock; fly = null; shown = shown.slice(-1); }
    } else if (mode === 'dwell') {
      const t = clamp((clock - modeStart) / DWELL, 0, 1);
      if (!paused) yaw += dt * 5;                   // a slow circle around the place
      distance = CLOSE * Math.pow(CLOSE_END / CLOSE, t * t * (3 - 2 * t));
      if (t >= 1) flyTo((current + 1) % PLACES.length);
    } else if (mode === 'intro' && !paused) {
      const [lat, lon] = latLon(focusDir);
      focusDir = direction(lat, lon + dt * 8);      // the globe turning east, as when the app is idle
    }
  }

  function tick(now) {
    if (!visible) { running = false; last = 0; return; }
    const dt = last ? Math.min(0.05, (now - last) / 1000) : 0;
    last = now;
    if (!held) step(dt);
    draw();
    requestAnimationFrame(tick);
  }
  function wake() {
    if (running || !visible) return;
    running = true;
    requestAnimationFrame(tick);
  }

  function resize() {
    const r = canvas.getBoundingClientRect(), k = Math.min(2, devicePixelRatio || 1);
    const w = Math.round(r.width * k), h = Math.round(r.height * k);
    if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
  }

  function start() {
    prog = program();
    globe = buildGlobe();
    globeTex = globeTexture();
    canvas.hidden = false;
    if (poster) poster.hidden = true;
    section.classList.add('is-live');
    resize();
    new ResizeObserver(resize).observe(canvas);
    toggle.hidden = false;
    toggle.addEventListener('click', () => {
      paused = !paused;
      toggle.setAttribute('aria-pressed', String(paused));
      toggle.textContent = paused ? 'Play' : 'Pause';
    });
    placeButtons.forEach((b) => b.addEventListener('click', () => {
      const i = PLACES.findIndex((p) => p.id === b.dataset.place);
      if (i >= 0 && !(mode === 'fly' && current === i)) flyTo(i);
    }));
    new IntersectionObserver(([e]) => { visible = e.isIntersecting; wake(); }).observe(canvas);
    built(PLACES[0]);
    setTimeout(() => { if (mode === 'intro') flyTo(0); }, 1500);
  }

  // Load everything only when the map is about to be seen.
  const near = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting)) return;
    near.disconnect();
    const load = (src) => new Promise((ok, fail) => { const i = new Image(); i.onload = () => ok(i); i.onerror = fail; i.src = src; });
    Promise.all([load('map/earth-day.jpg'), load('map/relief.png')]).then(([d, r]) => {
      day = pixels(d); relief = pixels(r);
      start();
    }).catch(() => { /* the still picture stays */ });
  }, { rootMargin: '500px' });
  near.observe(section);

  // For the page's own tests: jump straight to a moment of the tour.
  window.__arrivalsMap = { flyTo: (i) => flyTo(i), state: () => ({ mode, current, distance, clock }),
    hold: (v) => { held = v; },
    step: (seconds) => { for (let t = 0; t < seconds; t += 1 / 30) step(1 / 30); draw(); } };
})();
