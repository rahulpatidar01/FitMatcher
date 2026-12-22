// 3D avatar preview in plain WebGL (no libraries). A game-style character wears real 3D garments:
// shirts, trousers, jackets and shoes are modelled around the body. Colour, fabric pattern and the
// fit of the trouser legs are taken from the user's own photo; logos and prints are not copied.
const Mannequin = (() => {
  const TOPS = ["shirt", "tshirt", "top"], LOWER = ["jeans", "trousers", "pants", "shorts", "skirt"];
  const SEG = 64;
  const calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  const TONES = [[0.96, 0.80, 0.68], [0.87, 0.67, 0.52], [0.68, 0.47, 0.34], [0.43, 0.30, 0.22]];
  const SKIN = TONES[1].slice();   // shared array: changing the tone recolours every skin mesh
  const HAIR = [0.10, 0.07, 0.05];

  // ---------- geometry ----------
  const cr = (a, b, c, d, t) => 0.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t * t * t);

  // Smooth a ring list so silhouettes are round instead of faceted.
  function refine(rings, n) {
    if (n <= 1 || rings.length < 3) return rings;
    const out = [];
    for (let i = 0; i < rings.length - 1; i++) {
      const [p0, p1, p2, p3] = [rings[Math.max(i - 1, 0)], rings[i], rings[i + 1], rings[Math.min(i + 2, rings.length - 1)]];
      for (let k = 0; k < n; k++) out.push(p1.map((_, j) => cr(p0[j], p1[j], p2[j], p3[j], k / n)));
    }
    out.push(rings[rings.length - 1]);
    return out.map((r) => [r[0], r[1], r[2], Math.max(0.001, r[3]), Math.max(0.001, r[4])]);
  }

  // A "loft" joins horizontal ellipses. ring = [y, x, z, radiusX, radiusZ]
  function loft(rings, { grow = 0, gap = 0, caps = false, smooth = 5, fold = 0, seed = 0 } = {}) {
    const g = typeof grow === "function" ? grow : () => grow;
    const rows = refine(rings, smooth).map(([y, x, z, rx, rz]) => [y, x, z, rx + g(y), rz + g(y)]);
    const pos = [], nor = [], uv = [], grid = [];
    const around = 2 * Math.PI * (rows.reduce((s, r) => s + (r[3] + r[4]) / 2, 0) / rows.length);

    rows.forEach(([y, x, z, rx, rz]) => {
      const row = [];
      for (let i = 0; i <= SEG; i++) {
        const a = Math.PI + (i / SEG) * Math.PI * 2;
        const f = fold ? 1 + fold * (0.6 * Math.sin(a * 6 + y * 17 + seed) + 0.4 * Math.sin(a * 11 - y * 9 + seed * 2)) : 1;
        row.push([x + Math.sin(a) * rx * f, y, z + Math.cos(a) * rz * f]);
      }
      grid.push(row);
    });

    const sub = (p, q) => [p[0] - q[0], p[1] - q[1], p[2] - q[2]];
    const normal = (r, i) => {
      const du = sub(grid[r][(i + 1) % SEG], grid[r][(i - 1 + SEG) % SEG]);
      const dv = sub(grid[Math.min(r + 1, grid.length - 1)][i], grid[Math.max(r - 1, 0)][i]);
      let n = [du[1] * dv[2] - du[2] * dv[1], du[2] * dv[0] - du[0] * dv[2], du[0] * dv[1] - du[1] * dv[0]];
      const out = [grid[r][i][0] - rows[r][1], 0, grid[r][i][2] - rows[r][2]];
      if (n[0] * out[0] + n[2] * out[2] < 0) n = n.map((v) => -v);
      const l = Math.hypot(...n) || 1;
      return n.map((v) => v / l);
    };
    const push = (r, i) => {
      pos.push(...grid[r][i]);
      nor.push(...normal(r, i));
      uv.push((i / SEG) * around, grid[r][i][1]);   // metres, so one fabric tile has a real size
    };

    for (let r = 0; r < grid.length - 1; r++) {
      for (let i = 0; i < SEG; i++) {
        if (gap && Math.abs(i + 0.5 - SEG / 2) < gap) continue;
        push(r, i); push(r, i + 1); push(r + 1, i);
        push(r + 1, i); push(r, i + 1); push(r + 1, i + 1);
      }
    }

    if (caps) {
      [0, grid.length - 1].forEach((r) => {
        const up = rows[r][0] > rows[r === 0 ? 1 : r - 1][0] ? 1 : -1;
        for (let i = 0; i < SEG; i++) {
          [[rows[r][1], rows[r][0], rows[r][2]], grid[r][i], grid[r][i + 1]].forEach((p) => {
            pos.push(...p); nor.push(0, up, 0); uv.push(p[0], p[2]);
          });
        }
      });
    }
    return { pos, nor, uv };
  }

  function ellipsoid(x, y, z, rx, ry, rz) {
    const rings = [];
    for (let k = 0; k <= 14; k++) {
      const a = -Math.PI / 2 + (k / 14) * Math.PI;
      rings.push([y + Math.sin(a) * ry, x, z, Math.max(0.0008, Math.cos(a) * rx), Math.max(0.0008, Math.cos(a) * rz)]);
    }
    return loft(rings, { smooth: 1 });
  }

  // Body shapes. Child uses the adult rings, scaled down afterwards (see place()).
  const SHAPES = {
    men: {
      torso: [[0.88, 0, 0, 0.150, 0.100], [0.94, 0, 0, 0.166, 0.116], [1.00, 0, 0, 0.156, 0.108], [1.08, 0, 0, 0.134, 0.094],
        [1.20, 0, 0, 0.146, 0.104], [1.32, 0, 0, 0.182, 0.118], [1.41, 0, 0, 0.204, 0.106], [1.47, 0, 0, 0.172, 0.086], [1.505, 0, 0, 0.062, 0.058]],
      arm: 1, armX: 1, leg: 1, fit: 0.019
    },
    women: {
      torso: [[0.88, 0, 0, 0.140, 0.098], [0.94, 0, 0, 0.178, 0.122], [1.00, 0, 0, 0.160, 0.112], [1.08, 0, 0, 0.118, 0.088],
        [1.20, 0, 0, 0.120, 0.092], [1.32, 0, 0, 0.156, 0.126], [1.41, 0, 0, 0.170, 0.102], [1.47, 0, 0, 0.148, 0.080], [1.505, 0, 0, 0.056, 0.054]],
      arm: 0.86, armX: 0.88, leg: 0.95, fit: 0.014
    }
  };
  SHAPES.child = { ...SHAPES.men, fit: 0.016 };
  const TORSO = [];
  const body = { arm: 1, armX: 1, leg: 1, fit: 0.019 };
  function setShape(kind) {
    const sh = SHAPES[kind];
    TORSO.splice(0, TORSO.length, ...sh.torso);
    Object.assign(body, sh);
  }
  setShape("men");

  const arm = (s) => [
    [1.465, s * 0.165 * body.armX, 0, 0.030, 0.045], [1.43, s * 0.200 * body.armX, 0, 0.056 * body.arm, 0.058 * body.arm],
    [1.32, s * 0.232 * body.armX, 0, 0.049 * body.arm, 0.050 * body.arm], [1.14, s * 0.266 * body.armX, 0, 0.039 * body.arm, 0.039 * body.arm],
    [1.04, s * 0.280 * body.armX, 0.004, 0.040 * body.arm, 0.040 * body.arm], [0.87, s * 0.305 * body.armX, 0.012, 0.026 * body.arm, 0.026 * body.arm]
  ];
  const leg = (s) => [
    [0.96, s * 0.078, 0, 0.082 * body.leg, 0.098 * body.leg], [0.86, s * 0.088, 0, 0.083 * body.leg, 0.088 * body.leg],
    [0.70, s * 0.092, 0, 0.068 * body.leg, 0.070 * body.leg], [0.52, s * 0.094, 0, 0.052 * body.leg, 0.054 * body.leg],
    [0.40, s * 0.096, -0.006, 0.056 * body.leg, 0.060 * body.leg], [0.22, s * 0.097, 0, 0.040, 0.042], [0.085, s * 0.098, 0, 0.033, 0.035]
  ];

  // Cut a ring list at a height (works for rising and falling lists).
  function clip(rings, low, high) {
    const at = (y) => {
      for (let i = 0; i < rings.length - 1; i++) {
        const [a, b] = [rings[i], rings[i + 1]];
        if ((y - a[0]) * (y - b[0]) <= 0 && a[0] !== b[0]) {
          const t = (y - a[0]) / (b[0] - a[0]);
          return a.map((v, k) => v + (b[k] - v) * t);
        }
      }
      return null;
    };
    const inside = rings.filter((r) => r[0] > low && r[0] < high);
    const asc = rings[0][0] < rings[rings.length - 1][0];
    const first = at(asc ? low : high), last = at(asc ? high : low);
    return [...(first ? [first] : []), ...inside, ...(last ? [last] : [])];
  }

  // ---------- the character ----------
  function bodyParts() {
    const skin = [
      loft(TORSO, { caps: true }),
      loft([[1.48, 0, 0.004, 0.054, 0.056], [1.54, 0, 0.008, 0.044, 0.048], [1.60, 0, 0.012, 0.042, 0.048]])
    ];
    [-1, 1].forEach((s) => {
      skin.push(loft(arm(s)), loft(leg(s), { caps: true }));
      // hand: palm + thumb
      skin.push(ellipsoid(s * 0.313 * body.armX, 0.815, 0.016, 0.026 * body.arm, 0.064, 0.034 * body.arm), ellipsoid(s * 0.292 * body.armX, 0.84, 0.046, 0.011, 0.030, 0.012));
    });
    return skin;
  }

  function headParts(kind) {
    const skin = [loft([
      [1.585, 0, 0.020, 0.030, 0.040], [1.600, 0, 0.016, 0.056, 0.062], [1.625, 0, 0.010, 0.074, 0.080],
      [1.655, 0, 0.006, 0.083, 0.090], [1.690, 0, 0.004, 0.086, 0.094], [1.725, 0, 0.002, 0.085, 0.094],
      [1.760, 0, 0.000, 0.076, 0.086], [1.788, 0, 0.000, 0.052, 0.062], [1.802, 0, 0.000, 0.020, 0.028], [1.806, 0, 0, 0.002, 0.003]
    ], { smooth: 4 })];
    const eyeWhite = [], iris = [], pupil = [], shine = [], brows = [], lips = [], hair = [], lash = [];
    const e = kind === "child" ? 1.25 : kind === "women" ? 1.1 : 1;
    [-1, 1].forEach((s) => {
      skin.push(ellipsoid(s * 0.088, 1.690, 0.002, 0.012, 0.026, 0.018));                 // ears
      eyeWhite.push(ellipsoid(s * 0.034, 1.706, 0.087, 0.0165 * e, 0.0115 * e, 0.012));
      iris.push(ellipsoid(s * 0.034, 1.706, 0.095, 0.0095 * e, 0.0105 * e, 0.006));
      pupil.push(ellipsoid(s * 0.034, 1.706, 0.099, 0.0048 * e, 0.0056 * e, 0.004));
      shine.push(ellipsoid(s * 0.034 + 0.003, 1.711, 0.101, 0.0026, 0.0026, 0.002));
      brows.push(ellipsoid(s * 0.036, 1.738 + (kind === "women" ? 0.003 : 0), 0.086, 0.021, kind === "women" ? 0.003 : 0.0042, 0.008));
      if (kind === "women") lash.push(ellipsoid(s * 0.034, 1.7195, 0.092, 0.0185, 0.0026, 0.007));
    });
    skin.push(ellipsoid(0, 1.683, 0.098, 0.0075, 0.024, 0.010), ellipsoid(0, 1.667, 0.104, 0.0115, 0.009, 0.011)); // nose
    const lipW = kind === "women" ? 0.021 : 0.019;
    lips.push(ellipsoid(0, 1.629, 0.090, lipW, 0.0045, 0.0075), ellipsoid(0, 1.622, 0.090, lipW * 0.85, kind === "women" ? 0.0055 : 0.0038, 0.0065));
    // hair
    hair.push(
      loft([[1.738, 0, -0.004, 0.090, 0.104], [1.760, 0, -0.004, 0.090, 0.103], [1.786, 0, 0, 0.066, 0.078], [1.804, 0, 0, 0.032, 0.040], [1.812, 0, 0, 0.002, 0.003]], { smooth: 4 }),
      ellipsoid(0, 1.700, -0.034, 0.091, 0.108, 0.082),
      ellipsoid(-0.082, 1.705, -0.004, 0.012, 0.044, 0.060), ellipsoid(0.082, 1.705, -0.004, 0.012, 0.044, 0.060)
    );
    if (kind === "women") {
      hair.push(
        loft([[1.74, 0, -0.050, 0.094, 0.090], [1.60, 0, -0.078, 0.098, 0.070], [1.46, 0, -0.088, 0.100, 0.062], [1.32, 0, -0.084, 0.088, 0.054], [1.22, 0, -0.074, 0.060, 0.042]], { smooth: 4 }),
        ellipsoid(-0.090, 1.60, 0.0, 0.016, 0.12, 0.05), ellipsoid(0.090, 1.60, 0.0, 0.016, 0.12, 0.05),
        ellipsoid(0, 1.773, 0.080, 0.078, 0.013, 0.025)
      );
    } else if (kind === "child") {
      hair.push(ellipsoid(-0.040, 1.772, 0.078, 0.034, 0.024, 0.030), ellipsoid(0.014, 1.780, 0.082, 0.040, 0.024, 0.030), ellipsoid(0.058, 1.768, 0.074, 0.028, 0.020, 0.026));
    } else {
      hair.push(ellipsoid(-0.045, 1.768, 0.078, 0.036, 0.020, 0.026), ellipsoid(0.010, 1.775, 0.082, 0.040, 0.022, 0.026), ellipsoid(0.056, 1.766, 0.076, 0.030, 0.020, 0.026));
    }
    return { skin, eyeWhite, iris, pupil, shine, brows, lips, hair, lash };
  }

  // ---------- garments ----------
  const sleeve = (to, grow, m) => [-1, 1].map((s) => ({ part: loft(clip(arm(s), to, 2), { grow, fold: 0.004, seed: s }), m }));

  // top: shirt, t-shirt, cropped top, jacket, coat (upper part)
  function upperGarment(kind, m, fit) {
    const hemOf = { shirt: fit.hem || 0.93, tshirt: fit.hem || 0.93, top: 1.02, jacket: 0.9, coat: 1.02 };
    const hem = hemOf[kind];
    const heavy = kind === "jacket" || kind === "coat";
    const base = heavy ? 0.034 : body.fit;
    const rings = clip(TORSO, hem, 1.47);
    rings.push([1.495, 0, 0.002, 0.088, 0.072]);
    if (kind === "shirt" || heavy) rings.push([1.528, 0, 0.006, 0.066, 0.062]);
    const flare = (y) => base + Math.max(0, hem + 0.10 - y) * (heavy ? 0.05 : 0.06);
    const parts = [{ part: loft(rings, { grow: flare, gap: heavy ? 5 : 0, fold: 0.003, seed: 1 }), m }];
    const to = kind === "tshirt" ? 1.25 : kind === "top" ? 1.34 : 0.89;
    parts.push(...sleeve(to, base - 0.006, m));
    return parts;
  }

  function shirtDetails(m) {
    const trim = { colour: m.colour.map((v) => Math.min(1, v * 1.12 + 0.03)), spec: 0.04 };
    const flat = (pts) => ({ pos: pts.flat(), nor: pts.flatMap(() => [0, 0.35, 0.94]), uv: pts.flatMap((p) => [p[0], p[1]]) });
    const collar = [-1, 1].map((s) => ({ part: flat([[s * 0.006, 1.512, 0.082], [s * 0.074, 1.526, 0.062], [s * 0.060, 1.438, 0.128]]), m: trim }));
    const buttons = [1.38, 1.29, 1.20, 1.11, 1.02].map((y) => {
      const ring = clip(TORSO, y - 0.001, y + 0.001)[0];
      return { part: ellipsoid(0, y, ring[4] + 0.026, 0.0075, 0.0075, 0.0045), m: { colour: [0.92, 0.9, 0.86], spec: 0.5, shin: 40 } };
    });
    return [...collar, ...buttons];
  }

  function lowerGarment(kind, m, fit, covered) {
    const parts = [];
    const flare = fit.flare || 1;
    const to = kind === "shorts" ? 0.57 : 0.088;
    const widen = (rings) => rings.map(([y, x, z, rx, rz]) => {
      const k = Math.min(1, Math.max(0, (0.72 - y) / 0.62)) * (flare - 1);
      return [y, x * (1 + 0.28 * k), z, rx * (1 + k), rz * (1 + k)];
    });
    parts.push({ part: loft(clip(TORSO, 0.86, covered ? 0.99 : 1.075), { grow: covered ? 0.008 : 0.011, fold: 0.003 }), m });
    [-1, 1].forEach((s) => parts.push({ part: loft(widen(clip(leg(s), to, 0.95)), { grow: 0.012, fold: 0.003, seed: s * 2 }), m }));
    const band = { colour: m.colour.map((v) => v * 0.78), spec: 0.05 };
    if (!covered) parts.push({ part: loft(clip(TORSO, 1.036, 1.082), { grow: 0.016, smooth: 2 }), m: band });
    if (flare < 0.86 && kind !== "shorts") {
      [-1, 1].forEach((s) => parts.push({ part: loft(widen(clip(leg(s), 0.088, 0.19)), { grow: 0.02, smooth: 2 }), m: band }));
    }
    if (!covered) parts.push({ part: ellipsoid(0, 1.06, 0.118, 0.010, 0.010, 0.006), m: { colour: [0.83, 0.69, 0.44], spec: 0.8, shin: 50 } });
    return parts;
  }

  function skirtGarment(m, top, hem, flare) {
    return [{ part: loft([
      [hem, 0, 0, 0.17 + flare, 0.13 + flare * 0.7], [(hem + 0.94) / 2, 0, 0, 0.18 + flare * 0.5, 0.13 + flare * 0.3],
      [0.94, 0, 0, 0.180, 0.128], [1.00, 0, 0, 0.170, 0.120], [top, 0, 0, 0.146, 0.104]
    ].filter((r) => r[0] <= top), { fold: 0.012 }), m }];
  }

  function shoeParts(m, soleCol) {
    const parts = [];
    [-1, 1].forEach((s) => {
      parts.push({ part: loft([
        [0.020, s * 0.100, 0.048, 0.050, 0.122], [0.048, s * 0.100, 0.048, 0.056, 0.124], [0.074, s * 0.099, 0.030, 0.050, 0.094],
        [0.098, s * 0.098, 0.002, 0.040, 0.046], [0.125, s * 0.098, 0, 0.037, 0.040]
      ], { caps: true, smooth: 4 }), m });
      parts.push({ part: loft([[0.0, s * 0.100, 0.048, 0.054, 0.128], [0.024, s * 0.100, 0.048, 0.056, 0.128]], { caps: true, smooth: 1 }), m: { colour: soleCol, spec: 0.1 } });
    });
    return parts;
  }

  // ---------- fabric taken from the photo ----------
  const hexToRgb = (hex) => [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255);
  const attr = (item, k) => ((item.attributes || {})[k] || {}).value;

  function baseColour(item) {
    const hex = attr(item, "colour_hex") || COLOURS[attr(item, "primary_colour")] || "#8a8a8a";
    return hexToRgb(hex);
  }

  const loadImage = (src) => new Promise((resolve) => {
    const img = new Image();
    img.crossOrigin = "anonymous";
    img.onload = () => resolve(img);
    img.onerror = () => resolve(null);
    img.src = src;
  });

  // Reads the cut-out photo: average colour, a small tile of its fabric, and the trouser leg shape.
  function readPhoto(img, kind, worldWidth) {
    const W = 200, H = Math.max(20, Math.round(W * img.height / img.width));
    const c = document.createElement("canvas");
    c.width = W; c.height = H;
    const g = c.getContext("2d", { willReadFrequently: true });
    g.drawImage(img, 0, 0, W, H);
    const d = g.getImageData(0, 0, W, H).data;
    let x0 = W, x1 = 0, y0 = H, y1 = 0, n = 0;
    const sum = [0, 0, 0];
    for (let y = 0; y < H; y++) for (let x = 0; x < W; x++) {
      const i = (y * W + x) * 4;
      if (d[i + 3] < 128) continue;
      x0 = Math.min(x0, x); x1 = Math.max(x1, x); y0 = Math.min(y0, y); y1 = Math.max(y1, y); n++;
      sum[0] += d[i]; sum[1] += d[i + 1]; sum[2] += d[i + 2];
    }
    if (n < 40) return null;
    const bw = x1 - x0 + 1, bh = y1 - y0 + 1;
    const mean = sum.map((v) => v / n / 255);

    // fabric patch from the middle of the garment
    const low = LOWER.includes(kind);
    const px = low ? [0.16, 0.40] : [0.30, 0.70], py = low ? [0.22, 0.58] : [0.30, 0.64];
    const sx = x0 + bw * px[0], sw = bw * (px[1] - px[0]), sh = bh * (py[1] - py[0]);
    const T = 64;
    const tile = document.createElement("canvas");
    tile.width = tile.height = T;
    const tg = tile.getContext("2d", { willReadFrequently: true });
    tg.drawImage(c, sx, y0 + bh * py[0], sw, sh, 0, 0, T, T);
    const td = tg.getImageData(0, 0, T, T);
    let m = [0, 0, 0], k = 0;
    for (let i = 0; i < T * T; i++) if (td.data[i * 4 + 3] > 128) { m[0] += td.data[i * 4]; m[1] += td.data[i * 4 + 1]; m[2] += td.data[i * 4 + 2]; k++; }
    m = k ? m.map((v) => v / k) : mean.map((v) => v * 255);
    return { mean, tileData: td, tileMean: m, tile, tctx: tg, bw, bh, patchWorld: (sw / bw) * worldWidth, rows: { d, W, H, y0, y1, x0, x1 } };
  }

  function leanFit(info, kind) {
    const fit = {};
    if (!info) return fit;
    const { d, W, y0, y1 } = info.rows;
    const width = (f) => {
      const y = Math.round(y0 + (y1 - y0) * f);
      let n = 0;
      for (let x = 0; x < W; x++) if (d[(y * W + x) * 4 + 3] > 128) n++;
      return n;
    };
    if (LOWER.includes(kind) && kind !== "skirt") {
      const top = width(0.18), low = width(0.92);
      if (top > 10 && low > 4) fit.flare = Math.min(1.7, Math.max(0.78, (low / top) / 0.9));
    } else if (TOPS.includes(kind)) {
      const ratio = info.bh / info.bw;
      fit.hem = ratio > 1.3 ? 0.80 : ratio < 0.88 ? 1.0 : 0.93;
    }
    return fit;
  }

  function fabric(info, pattern) {
    if (!info) return null;
    const gain = pattern === "plain" ? 0.2 : 0.9;
    const out = info.tctx.createImageData(64, 64);
    const [mr, mg, mb] = info.tileMean;
    const base = info.mean.map((v) => v * 255);
    for (let i = 0; i < 64 * 64; i++) {
      const a = info.tileData.data[i * 4 + 3] > 128;
      for (let c = 0; c < 3; c++) {
        const v = a ? base[c] + (info.tileData.data[i * 4 + c] - [mr, mg, mb][c]) * gain : base[c];
        out.data[i * 4 + c] = Math.max(0, Math.min(255, v));
      }
      out.data[i * 4 + 3] = 255;
    }
    const cv = document.createElement("canvas");
    cv.width = cv.height = 64;
    cv.getContext("2d").putImageData(out, 0, 0);
    return cv;
  }

  // ---------- WebGL ----------
  const VS = `
    attribute vec3 p; attribute vec3 n; attribute vec2 t;
    uniform mat4 mvp; uniform float yaw; uniform float breath;
    varying vec3 vn; varying vec2 vt; varying vec3 vp;
    void main() {
      float c = cos(yaw); float s = sin(yaw);
      vn = vec3(c*n.x+s*n.z, n.y, -s*n.x+c*n.z);
      vt = t; vp = p;
      vec3 q = p; q.y *= 1.0 + breath;
      gl_Position = mvp * vec4(q, 1.0);
    }`;
  const FS = `
    precision mediump float;
    varying vec3 vn; varying vec2 vt; varying vec3 vp;
    uniform vec3 colour; uniform sampler2D tex; uniform float useTex, uvScale, spec, shin, kind;
    void main() {
      if (kind > 0.5) {
        float d = length(vp.xz) / 0.66;
        if (d > 1.0) discard;
        gl_FragColor = vec4(0.0, 0.0, 0.0, 0.42 * pow(1.0 - d, 1.5));
        return;
      }
      vec3 n = normalize(vn);
      vec3 base = useTex > 0.5 ? texture2D(tex, vt * uvScale).rgb : colour;
      vec3 L1 = normalize(vec3(0.5, 0.6, 0.7));
      vec3 L2 = normalize(vec3(-0.7, 0.15, 0.45));
      vec3 L3 = normalize(vec3(0.0, 0.35, -0.9));
      float diff = 0.55*max(dot(n, L1), 0.0) + 0.22*max(dot(n, L2), 0.0) + 0.16*max(dot(n, L3), 0.0);
      vec3 amb = mix(vec3(0.30, 0.31, 0.36), vec3(0.54, 0.52, 0.50), n.y*0.5 + 0.5);
      vec3 col = base * (amb + diff * vec3(1.0, 0.97, 0.92));
      vec3 H = normalize(L1 + vec3(0.0, 0.0, 1.0));
      col += spec * pow(max(dot(n, H), 0.0), shin);
      col += vec3(0.11) * pow(1.0 - abs(n.z), 3.0);
      gl_FragColor = vec4(min(col, vec3(1.0)), 1.0);
    }`;

  function createRenderer(canvas) {
    const gl = canvas.getContext("webgl", { antialias: true, preserveDrawingBuffer: true });
    if (!gl) return null;
    const program = gl.createProgram();
    [[gl.VERTEX_SHADER, VS], [gl.FRAGMENT_SHADER, FS]].forEach(([type, source]) => {
      const shader = gl.createShader(type);
      gl.shaderSource(shader, source); gl.compileShader(shader); gl.attachShader(program, shader);
    });
    gl.linkProgram(program);
    if (!gl.getProgramParameter(program, gl.LINK_STATUS)) return null;
    gl.useProgram(program);

    const loc = (n) => gl.getUniformLocation(program, n);
    const U = Object.fromEntries(["mvp", "yaw", "breath", "colour", "useTex", "uvScale", "spec", "shin", "kind"].map((n) => [n, loc(n)]));
    const A = ["p", "n", "t"].map((n) => gl.getAttribLocation(program, n));
    const meshes = [], textures = [];

    function texture(source) {
      const tex = gl.createTexture();
      textures.push(tex);
      gl.bindTexture(gl.TEXTURE_2D, tex);
      gl.pixelStorei(gl.UNPACK_FLIP_Y_WEBGL, false);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, source);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.MIRRORED_REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.MIRRORED_REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      return tex;
    }
    const blank = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, blank);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGB, 1, 1, 0, gl.RGB, gl.UNSIGNED_BYTE, new Uint8Array([255, 255, 255]));

    // m = material: { colour, tex, uvScale, spec, shin, kind }
    function add(parts, m) {
      (Array.isArray(parts) ? parts : [parts]).forEach((part) => {
        const buffers = [part.pos, part.nor, part.uv].map((data) => {
          const b = gl.createBuffer();
          gl.bindBuffer(gl.ARRAY_BUFFER, b);
          gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(data), gl.STATIC_DRAW);
          return b;
        });
        meshes.push({ buffers, count: part.pos.length / 3, m: { spec: 0.05, shin: 16, kind: 0, uvScale: 1, ...m } });
      });
    }

    function draw(view, time) {
      const ratio = Math.min(window.devicePixelRatio || 1, 2);
      const w = Math.round(canvas.clientWidth * ratio), h = Math.round(canvas.clientHeight * ratio);
      if (!w || !h) return;
      if (canvas.width !== w || canvas.height !== h) { canvas.width = w; canvas.height = h; }
      gl.viewport(0, 0, w, h);
      gl.enable(gl.DEPTH_TEST);
      gl.clearColor(0, 0, 0, 0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

      const f = 1 / Math.tan(0.30), aspect = w / h, near = 0.1, far = 20;
      const a = (far + near) / (near - far), b = (2 * far * near) / (near - far);
      const c = Math.cos(view.yaw), s = Math.sin(view.yaw), x = f / Math.max(aspect, 0.001), d = view.distance;
      gl.uniformMatrix4fv(U.mvp, false, [x*c, 0, -a*s, s, 0, f, 0, 0, x*s, 0, a*c, -c, 0, -f*view.height, -a*d+b, d]);
      gl.uniform1f(U.yaw, view.yaw);
      gl.uniform1f(U.breath, calm ? 0 : Math.sin(time * 0.0017) * 0.003);

      const drawMesh = (m) => {
        m.buffers.forEach((buf, i) => {
          gl.bindBuffer(gl.ARRAY_BUFFER, buf);
          gl.enableVertexAttribArray(A[i]);
          gl.vertexAttribPointer(A[i], i === 2 ? 2 : 3, gl.FLOAT, false, 0, 0);
        });
        const mat = m.m;
        gl.bindTexture(gl.TEXTURE_2D, mat.tex || blank);
        gl.uniform1f(U.useTex, mat.tex ? 1 : 0);
        gl.uniform1f(U.uvScale, mat.uvScale);
        gl.uniform3fv(U.colour, mat.colour || [1, 1, 1]);
        gl.uniform1f(U.spec, mat.spec);
        gl.uniform1f(U.shin, mat.shin);
        gl.uniform1f(U.kind, mat.kind);
        gl.drawArrays(gl.TRIANGLES, 0, m.count);
      };
      meshes.filter((m) => m.m.kind === 0).forEach(drawMesh);
      gl.enable(gl.BLEND);
      gl.blendFunc(gl.SRC_ALPHA, gl.ONE_MINUS_SRC_ALPHA);
      gl.depthMask(false);
      meshes.filter((m) => m.m.kind === 1).forEach(drawMesh);
      gl.depthMask(true);
      gl.disable(gl.BLEND);
    }

    const clear = () => {
      meshes.forEach((m) => m.buffers.forEach((b) => gl.deleteBuffer(b)));
      meshes.length = 0;
      textures.forEach((t) => gl.deleteTexture(t));
      textures.length = 0;
    };
    const destroy = () => gl.getExtension("WEBGL_lose_context")?.loseContext();
    return { add, texture, draw, destroy, clear };
  }

  // One garment per body area; jackets sit over tops.
  function wearable(items) {
    const pick = (list) => items.find((i) => list.includes(i.category));
    const dress = pick(["dress"]);
    return { dress, lower: !dress && pick(LOWER), top: !dress && pick(TOPS), outer: pick(["jacket", "coat"]), shoes: pick(["shoes"]) };
  }

  // Indian wear has no model of its own yet: it is drawn with the closest western shape (a dupatta is not drawn).
  const LOOKS_LIKE = { blouse: "top", kurti: "top", kurta: "top", polo: "tshirt", hoodie: "top",
    palazzo: "pants", leggings: "pants", pyjama: "pants", dhoti: "pants",
    saree: "dress", lehenga: "dress", gown: "dress", salwar: "dress", anarkali: "dress", jumpsuit: "dress", coord_set: "dress",
    kurta_set: "dress", sherwani: "coat", suit: "coat", blazer: "jacket", nehru_jacket: "jacket" };
  async function dressUp(renderer, items, kind) {
    items = items.map((i) => (LOOKS_LIKE[i.category] ? { ...i, category: LOOKS_LIKE[i.category] } : i));
    const worn = wearable(items);
    setShape(kind);
    const SC = kind === "child" ? 0.64 : kind === "women" ? 0.97 : 1;
    const HS = kind === "child" ? 1.32 : kind === "women" ? 1.05 : 1.06;
    const move = (parts, head) => (Array.isArray(parts) ? parts : [parts]).map((part) => ({
      ...part,
      pos: part.pos.map((v, i) => { let x = v; if (head) { const pv = [0, 1.58, 0.01][i % 3]; x = (x - pv) * HS + pv; } return x * SC; })
    }));
    const add = (parts, m, head = false) => renderer.add(move(parts, head), m);

    // stage: dark podium with a gold rim and a soft shadow
    renderer.add(loft([[-0.03, 0, 0.0, 0.54, 0.54], [0.0, 0, 0.0, 0.54, 0.54]], { caps: true, smooth: 1 }), { colour: [0.83, 0.69, 0.44], spec: 0.9, shin: 40 });
    renderer.add(loft([[0.0, 0, 0.0, 0.50, 0.50], [0.006, 0, 0.0, 0.50, 0.50]], { caps: true, smooth: 1 }), { colour: [0.09, 0.12, 0.19], spec: 0.25, shin: 20 });
    const ground = { pos: [-1, 0.012, -1, 1, 0.012, -1, -1, 0.012, 1, 1, 0.012, -1, 1, 0.012, 1, -1, 0.012, 1], nor: Array(6).fill([0, 1, 0]).flat(), uv: Array(12).fill(0) };

    const skin = { colour: SKIN, spec: 0.12, shin: 18 };
    const head = headParts(kind);
    add(bodyParts(), skin);
    add(head.skin, skin, true);
    add(head.eyeWhite, { colour: [0.97, 0.96, 0.94], spec: 0.5, shin: 40 }, true);
    add(head.iris, { colour: [0.22, 0.13, 0.08], spec: 0.5, shin: 40 }, true);
    add(head.pupil, { colour: [0.03, 0.02, 0.02], spec: 0.6, shin: 40 }, true);
    add(head.shine, { colour: [1, 1, 1], spec: 0, shin: 8 }, true);
    add(head.brows, { colour: HAIR }, true);
    add(head.lips, { colour: [0.62, 0.30, 0.28], spec: 0.35, shin: 30 }, true);
    add(head.lash, { colour: [0.05, 0.04, 0.04], spec: 0.1 }, true);
    add(head.hair, { colour: HAIR, spec: 0.35, shin: 22 }, true);

    // materials from each worn item's own photo
    const wornList = [worn.dress, worn.lower, worn.top, worn.outer].filter(Boolean);
    const mats = new Map();
    await Promise.all(wornList.map(async (item) => {
      const kind = item.category;
      let info = null;
      if (item.cutout_url && FIT_OK.includes(kind)) {
        const img = await loadImage(Api.image(item.cutout_url));
        if (img) info = readPhoto(img, kind, LOWER.includes(kind) ? 0.46 : 0.6);
      }
      const colour = info ? info.mean : baseColour(item);
      const cv = fabric(info, attr(item, "pattern") || "plain");
      const m = { colour, spec: 0.05, shin: 14 };
      if (cv) { m.tex = renderer.texture(cv); m.uvScale = 1 / info.patchWorld; }
      mats.set(item, { m, fit: leanFit(info, kind) });
    }));

    const place = (list) => list.forEach(({ part, m }) => add(part, m));
    const basicTop = { colour: [0.86, 0.87, 0.90], spec: 0.04 };
    const basicLow = { colour: [0.16, 0.18, 0.24], spec: 0.04 };

    if (worn.dress) {
      const { m, fit } = mats.get(worn.dress);
      place(upperGarment("top", m, fit)); place(skirtGarment(m, 1.07, 0.5, 0.09));
    } else {
      if (worn.lower) {
        const { m, fit } = mats.get(worn.lower);
        place(worn.lower.category === "skirt" ? skirtGarment(m, 1.07, 0.58, 0.05) : lowerGarment(worn.lower.category, m, fit, !!(worn.top || worn.outer)));
      } else place(lowerGarment("shorts", basicLow, {}, true));
      if (worn.top) {
        const { m, fit } = mats.get(worn.top);
        place(upperGarment(worn.top.category, m, fit));
        if (worn.top.category === "shirt" && !worn.outer) place(shirtDetails(m));
      } else place(upperGarment("tshirt", basicTop, {}));
    }
    if (worn.outer) {
      const { m, fit } = mats.get(worn.outer);
      place(upperGarment(worn.outer.category, m, fit));
      if (worn.outer.category === "coat") {
        place([{ part: loft([[0.52, 0, 0, 0.215, 0.165], [0.94, 0, 0, 0.206, 0.152], [1.02, 0, 0, 0.190, 0.140]], { gap: 4, fold: 0.01 }), m }]);
      }
    }

    const shoeCol = worn.shoes ? baseColour(worn.shoes) : [0.93, 0.93, 0.95];
    place(shoeParts({ colour: shoeCol, spec: 0.3, shin: 26 }, [0.82, 0.83, 0.86]));
    renderer.add(ground, { kind: 1 });
  }
  const FIT_OK = ["shirt", "tshirt", "top", "jacket", "coat", "dress", "jeans", "trousers", "pants", "shorts", "skirt"];

  // ---------- viewer dialog ----------
  function open(items) {
    const canvas = h("canvas", { class: "mannequin-canvas", tabindex: 0, role: "img", "aria-label": t("mannequin.title") });
    const HOME = { men: { distance: 3.15, height: 0.87 }, women: { distance: 3.15, height: 0.85 }, child: { distance: 2.7, height: 0.56 } };
    const gendersIn = new Set(items.map((i) => i.gender));
    let kind = gendersIn.has("women") && !gendersIn.has("men") ? "women" : "men";
    const view = { yaw: 0, ...HOME[kind] };
    const clamp = () => {
      const home = HOME[kind];
      view.distance = Math.min(4.2, Math.max(1.1, view.distance));
      const room = Math.max(0, (home.distance - view.distance) * 0.38);
      view.height = Math.min(home.height + room, Math.max(home.height - room, view.height));
    };

    let renderer = null, frame = 0, spinning = false, ready = false, alive = true;
    const tick = (now) => {
      if (!alive || !renderer) return;
      if (spinning) view.yaw += 0.012;
      clamp();
      renderer.draw(view, now);
      canvas.dataset.yaw = view.yaw.toFixed(2);
      canvas.dataset.distance = view.distance.toFixed(2);
      if (ready) canvas.dataset.ready = "1";
      frame = requestAnimationFrame(tick);
    };

    const zoom = (factor) => () => { view.distance *= factor; clamp(); };
    const turn = (angle) => () => { view.yaw += angle; };

    // drag, pinch, wheel, keyboard
    const pointers = new Map();
    let pinch = 0;
    const spread = () => { const [a, b] = [...pointers.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
    canvas.addEventListener("pointerdown", (e) => {
      canvas.setPointerCapture(e.pointerId);
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 2) pinch = spread();
    });
    canvas.addEventListener("pointermove", (e) => {
      const last = pointers.get(e.pointerId);
      if (!last) return;
      const dx = e.clientX - last.x, dy = e.clientY - last.y;
      pointers.set(e.pointerId, { x: e.clientX, y: e.clientY });
      if (pointers.size === 2) {
        const now = spread();
        if (now > 0 && pinch > 0) view.distance *= pinch / now;
        pinch = now;
      } else {
        view.yaw += dx * 0.012;
        view.height += dy * view.distance * 0.0011;
      }
      clamp();
    });
    ["pointerup", "pointercancel"].forEach((n) => canvas.addEventListener(n, (e) => pointers.delete(e.pointerId)));
    canvas.addEventListener("wheel", (e) => { e.preventDefault(); zoom(e.deltaY > 0 ? 1.08 : 0.92)(); }, { passive: false });
    canvas.addEventListener("keydown", (e) => {
      const keys = { ArrowLeft: turn(-0.25), ArrowRight: turn(0.25), "+": zoom(0.85), "=": zoom(0.85), "-": zoom(1.18),
        ArrowUp: () => { view.height += 0.08; }, ArrowDown: () => { view.height -= 0.08; } };
      if (keys[e.key]) { e.preventDefault(); keys[e.key](); }
    });

    const control = (key, symbol, action) => h("button", { class: "btn ghost sm", type: "button", "data-action": key,
      "aria-label": t("mannequin." + key), title: t("mannequin." + key), onclick: action }, symbol);
    const spin = control("spin", "360°", () => { spinning = !spinning; spin.setAttribute("aria-pressed", String(spinning)); });

    const tones = h("div", { class: "row skin-row", role: "group", "aria-label": t("mannequin.skin") },
      TONES.map((tone, i) => h("button", { type: "button", class: "skin-dot" + (i === 1 ? " on" : ""), "aria-label": t("mannequin.skin") + " " + (i + 1),
        style: `background:rgb(${tone.map((v) => Math.round(v * 255)).join(",")})`,
        onclick: (e) => {
          SKIN.splice(0, 3, ...tone);
          e.currentTarget.parentNode.querySelectorAll(".skin-dot").forEach((d) => d.classList.toggle("on", d === e.currentTarget));
        } })));

    // Men / Women / Child: rebuilds the avatar for the chosen body.
    let chain = Promise.resolve();
    const build = () => {
      chain = chain.then(async () => {
        if (!renderer) return;
        ready = false;
        delete canvas.dataset.ready;
        renderer.clear();
        await dressUp(renderer, items, kind);
        ready = true;
      });
    };
    const typeBtns = ["men", "women", "child"].map((k) => h("button", { type: "button", class: "btn sm " + (k === kind ? "gold" : "ghost"),
      "data-kind": k, "aria-pressed": String(k === kind),
      onclick: () => {
        if (k === kind) return;
        kind = k;
        Object.assign(view, { yaw: 0, ...HOME[kind] });
        typeBtns.forEach((b) => { const on = b.dataset.kind === k; b.className = "btn sm " + (on ? "gold" : "ghost"); b.setAttribute("aria-pressed", String(on)); });
        build();
      } }, t(k === "child" ? "mannequin.child" : "gender." + k)));

    const accessories = items.some((i) => i.category === "accessory");
    const dialog = h("dialog", { class: "viewer" },
      h("div", { class: "row between" }, h("h2", {}, t("mannequin.title")),
        h("button", { class: "btn ghost sm", type: "button", onclick: () => dialog.close() }, t("common.close"))),
      h("div", { class: "row types", role: "group" }, typeBtns),
      h("div", { class: "viewer-stage" }, canvas),
      h("div", { class: "row viewer-controls", dir: "ltr" },
        control("left", "⟲", turn(-Math.PI / 4)), control("right", "⟳", turn(Math.PI / 4)), spin,
        control("zoomIn", "+", zoom(0.82)), control("zoomOut", "−", zoom(1.22)),
        control("reset", "↺", () => { spinning = false; spin.setAttribute("aria-pressed", "false"); Object.assign(view, { yaw: 0, ...HOME[kind] }); })),
      tones,
      h("div", { class: "viewer-items" }, items.map((i) => h("figure", {}, h("img", { src: Api.image(i.image_url), alt: itemName(i) }), h("figcaption", {}, itemName(i))))),
      h("p", { class: "small muted" }, t("mannequin.hint")),
      h("p", { class: "small muted" }, t("mannequin.note2"), accessories ? " " + t("mannequin.noAccessory") : ""));

    dialog.addEventListener("close", () => {
      alive = false;
      cancelAnimationFrame(frame);
      renderer?.destroy();
      renderer = null;
      dialog.remove();
    });

    document.body.append(dialog);
    dialog.showModal();
    renderer = createRenderer(canvas);
    if (!renderer) { canvas.replaceWith(h("p", { class: "muted" }, t("mannequin.unsupported"))); return; }
    const active = renderer;
    frame = requestAnimationFrame(tick);
    build();
  }

  const button = (items) => h("button", { class: "btn block mannequin-open", type: "button", onclick: () => open(items) }, t("mannequin.open"));
  return { open, button };
})();