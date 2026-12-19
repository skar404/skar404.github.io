// Arrivals page: the screen switcher and the globe. No libraries and no network calls
// besides the page's own images. Without scripts the page shows the first screen and a still globe.
(() => {
  'use strict';
  const reduceMotion = matchMedia('(prefers-reduced-motion: reduce)').matches;

  // ---- Screens ---------------------------------------------------------------
  const screens = {
    days: 'The Passport tab: 13 days left in Thailand, estimated last day Wednesday, December 30.',
    calendar: 'The calendar: April and May colored by country, with a visit to Italy of 22 days.',
    reminders: 'Settings: reminders 2 weeks, 1 week and 1 day before the limit, and where the days come from.',
    map: 'The map: a globe with routes and a list of 8 countries with the days spent in each.',
    share: 'Sharing a travel passport picture: 8 countries, 462 days.'
  };
  const phoneImage = document.querySelector('[data-screen-image]');
  const tabs = [...document.querySelectorAll('[data-screen]')];
  const stage = document.querySelector('.screen-stage');
  // Fetch the other screens once the section is near, so switching is instant.
  if (phoneImage && 'IntersectionObserver' in window) {
    const warm = new IntersectionObserver((entries) => {
      if (!entries.some((e) => e.isIntersecting)) return;
      warm.disconnect();
      Object.keys(screens).forEach((name) => { new Image().src = `img/screens/${name}.webp`; });
    }, { rootMargin: '400px' });
    warm.observe(phoneImage);
  }
  tabs.forEach((tab) => tab.addEventListener('click', () => {
    const name = tab.dataset.screen;
    tabs.forEach((t) => t.setAttribute('aria-pressed', String(t === tab)));
    phoneImage.classList.add('is-loading');
    phoneImage.onload = () => phoneImage.classList.remove('is-loading');
    phoneImage.src = `img/screens/${name}.webp`;
    phoneImage.alt = screens[name];
    // On a phone the picture sits above the list: bring it back into view.
    const box = stage.getBoundingClientRect();
    if (box.bottom < 60 || box.top > innerHeight - 60) {
      stage.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
    }
  }));

  // ---- Globe -----------------------------------------------------------------
  const canvas = document.querySelector('canvas.globe');
  const poster = document.querySelector('.globe-poster');
  if (!canvas || !canvas.getContext) return;

  const RAD = Math.PI / 180;
  // A made-up year, the same as on the app screens.
  const stops = [
    ['New York', 40.75, -73.98], ['Lisbon', 38.72, -9.14], ['London', 51.51, -0.13],
    ['Rome', 41.9, 12.5], ['Cape Town', -33.92, 18.42], ['Bangkok', 13.75, 100.5],
    ['Bali', -8.65, 115.22], ['Mexico City', 19.43, -99.13], ['New York', 40.75, -73.98]
  ];

  const SIZE = canvas.width;            // drawing size in canvas pixels
  const TEX = 2;                        // the sphere is sampled at half size, then scaled up
  const S = SIZE / TEX;
  const R = S * 0.47;                   // sphere radius in sample pixels
  let lon0 = -40, lat0 = 22;            // the point facing the viewer, degrees
  let target = null;                    // where a picked country turns the globe
  let selected = null;
  let texture = null, texW = 0, texH = 0;

  const ctx = canvas.getContext('2d');
  const work = document.createElement('canvas');
  work.width = work.height = S;
  const wctx = work.getContext('2d');
  const frame = wctx.createImageData(S, S);

  // Unit vectors of every sample pixel inside the disc, computed once.
  const px = [], py = [], pz = [], idx = [];
  for (let j = 0; j < S; j++) {
    for (let i = 0; i < S; i++) {
      const x = (i + 0.5 - S / 2) / R, y = (S / 2 - j - 0.5) / R, d = x * x + y * y;
      if (d < 1) { px.push(x); py.push(y); pz.push(Math.sqrt(1 - d)); idx.push((j * S + i) * 4); }
    }
  }

  function drawSphere() {
    const data = frame.data;
    const s0 = Math.sin(lat0 * RAD), c0 = Math.cos(lat0 * RAD), l0 = lon0 * RAD;
    for (let k = 0; k < idx.length; k++) {
      const x = px[k], yv = py[k], zv = pz[k];
      const y = yv * c0 + zv * s0, z = -yv * s0 + zv * c0;
      const lat = Math.asin(y), lon = l0 + Math.atan2(x, z);
      let u = ((lon / (2 * Math.PI) + 0.5) % 1 + 1) % 1;
      const v = 0.5 - lat / Math.PI;
      const t = ((Math.min(texH - 1, (v * texH) | 0) * texW) + ((u * texW) | 0)) * 4;
      // Soft light from the upper left, darker toward the edge.
      const light = 0.78 + 0.27 * Math.max(0, zv * 0.8 - x * 0.35 + yv * 0.3);
      const o = idx[k];
      data[o] = Math.min(255, texture[t] * light); data[o + 1] = Math.min(255, texture[t + 1] * light);
      data[o + 2] = Math.min(255, texture[t + 2] * light); data[o + 3] = 255;
    }
    wctx.putImageData(frame, 0, 0);
  }

  // Screen position of a place, or null when it is on the far side.
  function project(lat, lon) {
    const p = lat * RAD, l = (lon - lon0) * RAD;
    const x = Math.cos(p) * Math.sin(l), y = Math.sin(p), z = Math.cos(p) * Math.cos(l);
    const s0 = Math.sin(lat0 * RAD), c0 = Math.cos(lat0 * RAD);
    const y2 = y * c0 - z * s0, z2 = y * s0 + z * c0;
    const r = R * TEX;
    return { x: SIZE / 2 + x * r, y: SIZE / 2 - y2 * r, z: z2, front: z2 > 0 };
  }

  // Points of the great circle between two places, lifted a little above the ground.
  function arc(a, b, steps = 48) {
    const v = (lat, lon) => [Math.cos(lat * RAD) * Math.cos(lon * RAD), Math.cos(lat * RAD) * Math.sin(lon * RAD), Math.sin(lat * RAD)];
    const A = v(a[1], a[2]), B = v(b[1], b[2]);
    const w = Math.acos(Math.min(1, A[0] * B[0] + A[1] * B[1] + A[2] * B[2]));
    const out = [];
    for (let s = 0; s <= steps; s++) {
      const f = s / steps;
      const ka = Math.sin((1 - f) * w) / Math.sin(w), kb = Math.sin(f * w) / Math.sin(w);
      const P = [ka * A[0] + kb * B[0], ka * A[1] + kb * B[1], ka * A[2] + kb * B[2]];
      const lift = 1 + 0.06 * Math.sin(Math.PI * f) * Math.min(1, w);
      out.push([Math.asin(P[2] / Math.hypot(...P)) * 180 / Math.PI, Math.atan2(P[1], P[0]) * 180 / Math.PI, lift]);
    }
    return out;
  }
  const routes = stops.slice(1).map((s, n) => arc(stops[n], s));

  function render() {
    drawSphere();
    ctx.clearRect(0, 0, SIZE, SIZE);
    ctx.imageSmoothingQuality = 'high';
    ctx.save();
    ctx.beginPath(); ctx.arc(SIZE / 2, SIZE / 2, R * TEX, 0, Math.PI * 2); ctx.clip();
    ctx.drawImage(work, 0, 0, SIZE, SIZE);
    ctx.restore();
    // A thin rim, like the atmosphere in the app.
    ctx.beginPath(); ctx.arc(SIZE / 2, SIZE / 2, R * TEX + 1, 0, Math.PI * 2);
    ctx.strokeStyle = 'rgba(255,255,255,.85)'; ctx.lineWidth = 3; ctx.stroke();

    ctx.lineCap = 'round'; ctx.lineJoin = 'round';
    for (const route of routes) {
      ctx.beginPath();
      let pen = false;
      for (const [lat, lon, lift] of route) {
        const p = project(lat, lon);
        const k = 1 + (lift - 1) * Math.max(0, p.z);   // flatten the lift toward the edge
        const x = SIZE / 2 + (p.x - SIZE / 2) * k, y = SIZE / 2 + (p.y - SIZE / 2) * k;
        if (p.front) { pen ? ctx.lineTo(x, y) : ctx.moveTo(x, y); pen = true; } else pen = false;
      }
      ctx.strokeStyle = 'rgba(20,24,20,.35)'; ctx.lineWidth = 9; ctx.stroke();
      ctx.strokeStyle = '#fff'; ctx.lineWidth = 4; ctx.stroke();
    }
    ctx.font = '600 30px -apple-system, BlinkMacSystemFont, "Inter", sans-serif';
    for (const [name, lat, lon] of stops.slice(0, -1)) {
      const p = project(lat, lon);
      if (!p.front) continue;
      const on = selected === name;
      ctx.beginPath(); ctx.arc(p.x, p.y, on ? 14 : 10, 0, Math.PI * 2);
      ctx.fillStyle = '#fff'; ctx.fill();
      ctx.lineWidth = 5; ctx.strokeStyle = '#202820'; ctx.stroke();
      if (on) {
        const w = ctx.measureText(name).width + 26;
        ctx.fillStyle = 'rgba(248,247,242,.94)';
        ctx.beginPath(); ctx.roundRect(p.x + 20, p.y - 25, w + 4, 50, 12); ctx.fill();
        ctx.fillStyle = '#202820'; ctx.fillText(name, p.x + 33, p.y + 10);
      }
    }
  }

  // Turning: slow spin, drag with mouse or finger, or a picked country.
  let dragging = null, last = 0, visible = false, idleSince = 0, drawn = '';
  function tick(now) {
    if (!visible) { last = 0; return; }
    const dt = last ? Math.min(64, now - last) : 16;
    last = now;
    if (target) {
      let dl = ((target.lon - lon0 + 540) % 360) - 180;
      lon0 += dl * Math.min(1, dt / 220);
      lat0 += (target.lat - lat0) * Math.min(1, dt / 220);
      if (Math.abs(dl) < 0.1 && Math.abs(target.lat - lat0) < 0.1) target = null;
    } else if (!dragging && !reduceMotion && now - idleSince > 2500) {
      lon0 += dt * 0.006;
    }
    const view = `${lon0.toFixed(3)} ${lat0.toFixed(3)} ${selected}`;
    if (view !== drawn) { drawn = view; render(); }
    requestAnimationFrame(tick);
  }

  canvas.addEventListener('pointerdown', (e) => {
    dragging = { x: e.clientX, y: e.clientY, lon: lon0, lat: lat0 };
    target = null;
    canvas.setPointerCapture(e.pointerId);
    canvas.classList.add('is-dragging');
  });
  canvas.addEventListener('pointermove', (e) => {
    if (!dragging) return;
    const k = 180 / canvas.getBoundingClientRect().width;
    lon0 = dragging.lon - (e.clientX - dragging.x) * k;
    lat0 = Math.max(-60, Math.min(70, dragging.lat + (e.clientY - dragging.y) * k));
  });
  const release = () => { dragging = null; idleSince = performance.now(); canvas.classList.remove('is-dragging'); };
  canvas.addEventListener('pointerup', release);
  canvas.addEventListener('pointercancel', release);

  const countryButtons = [...document.querySelectorAll('.country-list button')];
  const cityFor = { 'United States': 'New York', Indonesia: 'Bali', Portugal: 'Lisbon', Italy: 'Rome',
    Mexico: 'Mexico City', 'South Africa': 'Cape Town', Thailand: 'Bangkok', 'United Kingdom': 'London' };
  countryButtons.forEach((b) => {
    b.setAttribute('aria-pressed', 'false');
    b.addEventListener('click', () => {
      countryButtons.forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
      target = { lat: Math.max(-60, Math.min(70, +b.dataset.lat)), lon: +b.dataset.lon };
      selected = cityFor[b.firstChild.textContent.trim()];
      idleSince = performance.now() + 4000;
      if (reduceMotion) { lon0 = target.lon; lat0 = target.lat; target = null; render(); }
    });
  });

  // Load the texture only when the globe is about to be seen.
  const img = new Image();
  img.decoding = 'async';
  img.onload = () => {
    const c = document.createElement('canvas');
    texW = c.width = img.naturalWidth; texH = c.height = img.naturalHeight;
    const g = c.getContext('2d');
    g.drawImage(img, 0, 0);
    texture = g.getImageData(0, 0, texW, texH).data;
    canvas.hidden = false;
    if (poster) poster.hidden = true;
    render();
    const io = new IntersectionObserver(([e]) => {
      const was = visible;
      visible = e.isIntersecting;
      if (visible && !was) requestAnimationFrame(tick);
    });
    io.observe(canvas);
  };
  const near = new IntersectionObserver((entries) => {
    if (!entries.some((e) => e.isIntersecting)) return;
    near.disconnect();
    img.src = 'img/earth.jpg';
  }, { rootMargin: '600px' });
  near.observe(canvas.parentElement);
})();
