/**
 * Real-Time 3D WebGL Virtual Try-On & Handloom Pattern Engine
 * Zero external CDN dependencies — runs locally in browser with instant
 * measurement, colour, garment style, and woven pattern updates.
 */
(function () {
  "use strict";

  function hexToRgbNorm(hex) {
    const clean = (hex || "#0f766e").replace("#", "").trim();
    if (clean.length !== 6) return [0.06, 0.46, 0.43];
    const n = parseInt(clean, 16);
    if (Number.isNaN(n)) return [0.06, 0.46, 0.43];
    return [((n >> 16) & 255) / 255, ((n >> 8) & 255) / 255, (n & 255) / 255];
  }

  function hexToCss(hex) {
    return /^#[0-9a-fA-F]{6}$/.test(hex || "") ? hex : "#0f766e";
  }

  // Create a crisp 512x512 handloom fabric texture canvas reflecting Pattern + Colours + Warp/Weft Grain
  function buildPatternCanvas(patternName, primaryHex, borderHex, size = 512) {
    const c = document.createElement("canvas");
    c.width = size;
    c.height = size;
    const ctx = c.getContext("2d");

    const base = hexToCss(primaryHex);
    const border = hexToCss(borderHex);
    const gold = "#e8c468";
    const goldLight = "#faecc0";

    ctx.fillStyle = base;
    ctx.fillRect(0, 0, size, size);

    // Subtle woven warp/weft thread grain
    ctx.strokeStyle = "rgba(255,255,255,0.06)";
    ctx.lineWidth = 1;
    for (let i = 0; i < size; i += 4) {
      ctx.beginPath();
      ctx.moveTo(i, 0);
      ctx.lineTo(i, size);
      ctx.stroke();
      ctx.beginPath();
      ctx.moveTo(0, i);
      ctx.lineTo(size, i);
      ctx.stroke();
    }

    const pat = (patternName || "").toLowerCase();

    if (pat.includes("check") || pat.includes("mangalagiri")) {
      for (let x = 0; x < size; x += 32) {
        ctx.strokeStyle = x % 64 === 0 ? border : "rgba(232,196,104,0.6)";
        ctx.lineWidth = x % 64 === 0 ? 3 : 1.5;
        ctx.beginPath();
        ctx.moveTo(x, 0);
        ctx.lineTo(x, size);
        ctx.stroke();
      }
      for (let y = 0; y < size; y += 32) {
        ctx.strokeStyle = y % 64 === 0 ? border : "rgba(232,196,104,0.5)";
        ctx.lineWidth = y % 64 === 0 ? 2.5 : 1;
        ctx.beginPath();
        ctx.moveTo(0, y);
        ctx.lineTo(size, y);
        ctx.stroke();
      }
    } else if (pat.includes("floral") || pat.includes("lotus") || pat.includes("kalamkari")) {
      const step = 64;
      for (let row = 0; row * step < size; row++) {
        const y = row * step + 32;
        const off = row % 2 ? step / 2 : 0;
        for (let x = off + 32; x < size; x += step) {
          // Delicate creeper ring + lotus petals
          ctx.fillStyle = gold;
          for (let a = 0; a < Math.PI * 2; a += Math.PI / 3) {
            ctx.beginPath();
            ctx.ellipse(
              x + Math.cos(a) * 11,
              y + Math.sin(a) * 11,
              5.5,
              3.2,
              a,
              0,
              Math.PI * 2
            );
            ctx.fill();
          }
          ctx.fillStyle = border;
          ctx.beginPath();
          ctx.arc(x, y, 5, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = goldLight;
          ctx.beginPath();
          ctx.arc(x, y, 2.2, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      if (pat.includes("kalamkari")) {
        ctx.strokeStyle = "rgba(250,236,192,0.45)";
        ctx.lineWidth = 2;
        for (let y = 32; y < size; y += 64) {
          ctx.beginPath();
          for (let x = 0; x <= size; x += 16) {
            const wy = y + Math.sin(x * 0.05) * 12;
            if (x === 0) ctx.moveTo(x, wy);
            else ctx.lineTo(x, wy);
          }
          ctx.stroke();
        }
      }
    } else if (pat.includes("peacock") || pat.includes("kanjeevaram")) {
      const step = 68;
      for (let row = 0; row * step < size; row++) {
        const y = row * step + 34;
        const off = row % 2 ? step / 2 : 0;
        for (let x = off + 34; x < size; x += step) {
          ctx.fillStyle = gold;
          ctx.beginPath();
          ctx.ellipse(x, y, 12, 8.5, -0.35, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = border;
          ctx.beginPath();
          ctx.ellipse(x + 2, y - 1, 7, 5, -0.35, 0, Math.PI * 2);
          ctx.fill();
          ctx.fillStyle = goldLight;
          ctx.beginPath();
          ctx.arc(x - 6, y - 5, 3, 0, Math.PI * 2);
          ctx.fill();
        }
      }
    } else if (pat.includes("temple")) {
      // Lustrous striped silk body + prominent temple border
      for (let y = 0; y < size; y += 28) {
        ctx.fillStyle = "rgba(255,255,255,0.06)";
        ctx.fillRect(0, y, size, 3);
      }
      for (let x = 24; x < size; x += 96) {
        ctx.fillStyle = gold;
        ctx.beginPath();
        ctx.arc(x, (x * 3) % (size - 120) + 40, 4.5, 0, Math.PI * 2);
        ctx.fill();
      }
    } else {
      // Pochampally Diamond Ikat
      const step = 56;
      for (let row = 0; row * step < size; row++) {
        const y = row * step + 28;
        const off = row % 2 ? step / 2 : 0;
        for (let x = off + 28; x < size; x += step) {
          ctx.fillStyle = gold;
          ctx.beginPath();
          ctx.moveTo(x, y - 15);
          ctx.lineTo(x + 15, y);
          ctx.lineTo(x, y + 15);
          ctx.lineTo(x - 15, y);
          ctx.closePath();
          ctx.fill();

          ctx.fillStyle = border;
          ctx.beginPath();
          ctx.moveTo(x, y - 8);
          ctx.lineTo(x + 8, y);
          ctx.lineTo(x, y + 8);
          ctx.lineTo(x - 8, y);
          ctx.closePath();
          ctx.fill();

          ctx.fillStyle = goldLight;
          ctx.fillRect(x - 2, y - 2, 4, 4);
        }
      }
    }

    // Bottom zari & temple hem band across bottom edge of UV texture (v near 1.0)
    const bandH = Math.floor(size * 0.16);
    const bandY = size - bandH;
    ctx.fillStyle = border;
    ctx.fillRect(0, bandY, size, bandH);
    ctx.fillStyle = gold;
    ctx.fillRect(0, bandY, size, 8);
    ctx.fillStyle = goldLight;
    ctx.fillRect(0, bandY + 12, size, 4);

    // Temple spires along border
    ctx.fillStyle = gold;
    const sp = 24;
    for (let x = 0; x < size; x += sp) {
      ctx.beginPath();
      ctx.moveTo(x, bandY);
      ctx.lineTo(x + sp / 2, bandY - 20);
      ctx.lineTo(x + sp, bandY);
      ctx.closePath();
      ctx.fill();
    }

    return c;
  }

  // Minimal 4x4 matrix math (column-major Float32Array for WebGL)
  function mat4Perspective(fovRad, aspect, near, far) {
    const f = 1.0 / Math.tan(fovRad / 2);
    const nf = 1 / (near - far);
    return new Float32Array([
      f / aspect, 0, 0, 0,
      0, f, 0, 0,
      0, 0, (far + near) * nf, -1,
      0, 0, 2 * far * near * nf, 0,
    ]);
  }

  function mat4Multiply(a, b) {
    const out = new Float32Array(16);
    for (let c = 0; c < 4; c++) {
      for (let r = 0; r < 4; r++) {
        out[c * 4 + r] =
          a[0 * 4 + r] * b[c * 4 + 0] +
          a[1 * 4 + r] * b[c * 4 + 1] +
          a[2 * 4 + r] * b[c * 4 + 2] +
          a[3 * 4 + r] * b[c * 4 + 3];
      }
    }
    return out;
  }

  function mat4ModelView(yaw, pitch, zoom, centerY) {
    const cy = Math.cos(yaw), sy = Math.sin(yaw);
    const cp = Math.cos(pitch), sp = Math.sin(pitch);

    const rotY = new Float32Array([
      cy, 0, -sy, 0,
      0, 1, 0, 0,
      sy, 0, cy, 0,
      0, 0, 0, 1,
    ]);
    const rotX = new Float32Array([
      1, 0, 0, 0,
      0, cp, sp, 0,
      0, -sp, cp, 0,
      0, 0, 0, 1,
    ]);
    const transModel = new Float32Array([
      1, 0, 0, 0,
      0, 1, 0, 0,
      0, 0, 1, 0,
      0, -centerY, 0, 1,
    ]);
    const transCam = new Float32Array([
      1, 0, 0, 0,
      0, 1, 0, 0,
      0, 0, 1, 0,
      0, 0, -zoom, 1,
    ]);
    return mat4Multiply(transCam, mat4Multiply(rotX, mat4Multiply(rotY, transModel)));
  }

  // Loft a smooth 3D parametric surface of rings: rings = [{ y, rx, rz, xOff, zOff, pleatAmp, pleatFreq }]
  function appendLoftedPart(pos, nrm, uv, col, idx, rings, segs, vertexColorFn, uvRepeatU = 2.0, uvRepeatV = 1.0) {
    const baseVertex = pos.length / 3;
    const totalRings = rings.length;

    for (let r = 0; r < totalRings; r++) {
      const ring = rings[r];
      const vFrac = r / Math.max(1, totalRings - 1);
      for (let s = 0; s <= segs; s++) {
        const uFrac = s / segs;
        const theta = uFrac * Math.PI * 2;
        const pleat = ring.pleatAmp ? ring.pleatAmp * Math.cos(theta * (ring.pleatFreq || 14)) : 0;
        const rx = ring.rx + pleat;
        const rz = ring.rz + pleat;
        const x = (ring.xOff || 0) + rx * Math.sin(theta);
        const z = (ring.zOff || 0) + rz * Math.cos(theta);
        const y = ring.y;

        pos.push(x, y, z);

        // Approximate outward smooth normal (refined with radial & vertical tangent)
        const nx = Math.sin(theta) / Math.max(0.05, rx);
        const nz = Math.cos(theta) / Math.max(0.05, rz);
        let ny = 0.0;
        if (r > 0 && r < totalRings - 1) {
          const prev = rings[r - 1];
          const next = rings[r + 1];
          const dr = ((next.rx + next.rz) - (prev.rx + prev.rz)) * 0.5;
          const dy = Math.max(0.01, next.y - prev.y);
          ny = -dr / dy;
        }
        const len = Math.hypot(nx, ny, nz) || 1;
        nrm.push(nx / len, ny / len, nz / len);

        uv.push(uFrac * uvRepeatU, vFrac * uvRepeatV);
        const vc = vertexColorFn(r, totalRings, theta, vFrac);
        col.push(vc[0], vc[1], vc[2], vc[3]); // vc[3] > 0.5 means textured garment
      }
    }

    const stride = segs + 1;
    for (let r = 0; r < totalRings - 1; r++) {
      for (let s = 0; s < segs; s++) {
        const a = baseVertex + r * stride + s;
        const b = a + 1;
        const c = a + stride;
        const d = c + 1;
        idx.push(a, c, b);
        idx.push(b, c, d);
      }
    }
  }

  function buildSceneMesh(opts) {
    const m = opts.measurements || {};
    const heightCm = Number(m.height_cm || 165);
    const chestCm = Number(m.chest_cm || 92);
    const waistCm = Number(m.waist_cm || 76);
    const hipCm = Number(m.hip_cm || 98);
    const shoulderCm = Number(m.shoulder_cm || 40);

    const hScale = heightCm / 165.0;
    // Anatomically proportional radii in scene meters
    const chRx = (chestCm / 92.0) * 0.165;
    const chRz = (chestCm / 92.0) * 0.118;
    const waRx = (waistCm / 76.0) * 0.132;
    const waRz = (waistCm / 76.0) * 0.098;
    const hpRx = (hipCm / 98.0) * 0.175;
    const hpRz = (hipCm / 98.0) * 0.125;
    const shHalf = (shoulderCm / 40.0) * 0.195;

    const garmentStyle = (opts.garmentStyle || "Pochampally Silk Saree").toLowerCase();
    const borderRgb = hexToRgbNorm(opts.borderHex);
    const skinRgb = [0.85, 0.67, 0.54];
    const trouserRgb = [0.16, 0.20, 0.27];
    const woodPedestal = [0.35, 0.23, 0.14];

    const pos = [], nrm = [], uv = [], col = [], idx = [];
    const segs = 36;

    // Key anatomical Y coordinates (bottom pedestal at y = 0)
    const yAnkle = 0.08 * hScale;
    const yKnee = 0.46 * hScale;
    const yHip = 0.86 * hScale;
    const yWaist = 1.04 * hScale;
    const yChest = 1.24 * hScale;
    const yShoulder = 1.38 * hScale;
    const yNeckBase = 1.44 * hScale;
    const yHeadCenter = 1.59 * hScale;

    // 1. Studio Wood Pedestal Base (texturing flag a = 0.0)
    appendLoftedPart(
      pos, nrm, uv, col, idx,
      [
        { y: 0.0, rx: 0.34, rz: 0.34 },
        { y: 0.04, rx: 0.34, rz: 0.34 },
        { y: 0.045, rx: 0.29, rz: 0.29 },
        { y: 0.06, rx: 0.01, rz: 0.01 },
      ],
      segs,
      () => [woodPedestal[0], woodPedestal[1], woodPedestal[2], 0.0]
    );

    // 2. Legs (left & right trousers / ankles)
    [-0.075, 0.075].forEach((lx) => {
      appendLoftedPart(
        pos, nrm, uv, col, idx,
        [
          { y: 0.05, rx: 0.044, rz: 0.048, xOff: lx },
          { y: yAnkle + 0.04, rx: 0.046, rz: 0.05, xOff: lx },
          { y: yKnee, rx: 0.058, rz: 0.06, xOff: lx * 1.06 },
          { y: yHip + 0.02, rx: 0.074, rz: 0.076, xOff: lx * 1.12 },
        ],
        20,
        (r) => (r === 0 ? [skinRgb[0], skinRgb[1], skinRgb[2], 0.0] : [trouserRgb[0], trouserRgb[1], trouserRgb[2], 0.0])
      );
    });

    // 3. Arms (following shoulder_cm width cleanly)
    [-1, 1].forEach((side) => {
      const sx = side * (shHalf + 0.02);
      const wx = side * (shHalf + 0.065);
      appendLoftedPart(
        pos, nrm, uv, col, idx,
        [
          { y: yWaist - 0.06, rx: 0.032, rz: 0.032, xOff: wx },
          { y: yChest - 0.04, rx: 0.040, rz: 0.040, xOff: (sx + wx) * 0.5 },
          { y: yShoulder - 0.03, rx: 0.048, rz: 0.048, xOff: sx },
          { y: yShoulder + 0.01, rx: 0.015, rz: 0.015, xOff: sx * 0.92 },
        ],
        18,
        (r) => {
          // Short sleeve cuff matching border/blouse if r >= 2
          if (r >= 2 && (garmentStyle.includes("kurta") || garmentStyle.includes("blouse") || garmentStyle.includes("saree"))) {
            return [borderRgb[0], borderRgb[1], borderRgb[2], garmentStyle.includes("kurta") ? 1.0 : 0.0];
          }
          return [skinRgb[0], skinRgb[1], skinRgb[2], 0.0];
        },
        1.0,
        0.4
      );
    });

    // 4. Sculpted Neck & Head (smooth mannequin silhouette + hair crown)
    appendLoftedPart(
      pos, nrm, uv, col, idx,
      [
        { y: yShoulder - 0.01, rx: 0.075, rz: 0.072 },
        { y: yNeckBase, rx: 0.048, rz: 0.048 },
        { y: yHeadCenter - 0.09, rx: 0.056, rz: 0.062 },
        { y: yHeadCenter - 0.03, rx: 0.074, rz: 0.088 },
        { y: yHeadCenter + 0.04, rx: 0.078, rz: 0.092 },
        { y: yHeadCenter + 0.10, rx: 0.052, rz: 0.060 },
        { y: yHeadCenter + 0.125, rx: 0.008, rz: 0.008 },
      ],
      28,
      (r) => {
        if (r >= 5) return [0.18, 0.13, 0.10, 0.0]; // sculpted hair cap
        return [skinRgb[0], skinRgb[1], skinRgb[2], 0.0];
      }
    );

    // 5. Bare midriff/upper chest body core beneath Blouse/Saree
    appendLoftedPart(
      pos, nrm, uv, col, idx,
      [
        { y: yHip, rx: hpRx * 0.96, rz: hpRz * 0.96 },
        { y: yWaist, rx: waRx * 0.97, rz: waRz * 0.97 },
        { y: yChest, rx: chRx * 0.97, rz: chRz * 0.97 },
        { y: yShoulder, rx: shHalf * 0.88, rz: chRz * 0.65 },
      ],
      segs,
      () => [skinRgb[0], skinRgb[1], skinRgb[2], 0.0]
    );

    // 6. Fitted Garment 3D Mesh (Saree / Kurta / Blouse / Gown / Lehenga)
    if (garmentStyle.includes("saree") || garmentStyle.includes("lehenga")) {
      // Fitted Contrast Choli / Blouse
      appendLoftedPart(
        pos, nrm, uv, col, idx,
        [
          { y: yWaist + 0.06, rx: waRx * 1.04, rz: waRz * 1.05 },
          { y: yChest - 0.03, rx: chRx * 1.06, rz: chRz * 1.08 },
          { y: yChest + 0.03, rx: chRx * 1.04, rz: chRz * 1.06 },
          { y: yShoulder - 0.01, rx: shHalf * 0.94, rz: chRz * 0.72 },
        ],
        segs,
        () => [borderRgb[0], borderRgb[1], borderRgb[2], 0.0]
      );

      // Pleated 3D Saree Skirt with realistic radial folds & patterned UV weave (a = 1.0)
      appendLoftedPart(
        pos, nrm, uv, col, idx,
        [
          { y: yWaist - 0.02, rx: waRx * 1.05, rz: waRz * 1.06, pleatAmp: 0.004, pleatFreq: 12 },
          { y: yHip, rx: hpRx * 1.08, rz: hpRz * 1.10, pleatAmp: 0.010, pleatFreq: 14 },
          { y: yKnee + 0.06, rx: hpRx * 1.15, rz: hpRz * 1.15, pleatAmp: 0.015, pleatFreq: 14 },
          { y: yKnee - 0.12, rx: hpRx * 1.22, rz: hpRz * 1.22, pleatAmp: 0.018, pleatFreq: 14 },
          { y: yAnkle + 0.02, rx: hpRx * 1.28, rz: hpRz * 1.28, pleatAmp: 0.021, pleatFreq: 14 },
        ],
        48,
        () => [1.0, 1.0, 1.0, 1.0],
        2.0,
        1.0
      );

      // Diagonal 3D Saree Pallu sash draped across torso from right hip over left shoulder
      if (garmentStyle.includes("saree")) {
        appendLoftedPart(
          pos, nrm, uv, col, idx,
          [
            { y: yWaist - 0.01, rx: waRx * 1.12, rz: waRz * 1.14, xOff: 0.03 },
            { y: yChest - 0.03, rx: chRx * 1.10, rz: chRz * 1.13, xOff: -0.01 },
            { y: yShoulder - 0.02, rx: shHalf * 0.56, rz: chRz * 0.92, xOff: -shHalf * 0.42 },
          ],
          segs,
          (_r, _tot, theta) => {
            // Visible sash wraps front-left and back-left across torso
            const frontWrap = Math.cos(theta) > -0.15 ? 1.0 : 0.0;
            return frontWrap > 0.5 ? [1.0, 1.0, 1.0, 1.0] : [borderRgb[0], borderRgb[1], borderRgb[2], 0.0];
          },
          1.2,
          0.75
        );
      }
    } else if (garmentStyle.includes("blouse")) {
      // Standalone Tailored Designer Blouse
      appendLoftedPart(
        pos, nrm, uv, col, idx,
        [
          { y: yWaist + 0.02, rx: waRx * 1.06, rz: waRz * 1.07 },
          { y: yChest - 0.03, rx: chRx * 1.07, rz: chRz * 1.09 },
          { y: yChest + 0.04, rx: chRx * 1.05, rz: chRz * 1.07 },
          { y: yShoulder - 0.005, rx: shHalf * 0.94, rz: chRz * 0.72 },
        ],
        42,
        () => [1.0, 1.0, 1.0, 1.0],
        2.0,
        1.0
      );
    } else {
      // Handloom Kurta / Anarkali Gown
      const isGown = garmentStyle.includes("gown");
      const hemY = isGown ? yAnkle + 0.06 : yKnee - 0.06;
      const hemFlare = isGown ? 1.38 : 1.18;
      appendLoftedPart(
        pos, nrm, uv, col, idx,
        [
          { y: hemY, rx: hpRx * hemFlare, rz: hpRz * hemFlare, pleatAmp: isGown ? 0.022 : 0.010, pleatFreq: 16 },
          { y: yKnee + 0.08, rx: hpRx * (isGown ? 1.24 : 1.12), rz: hpRz * 1.12, pleatAmp: 0.008, pleatFreq: 16 },
          { y: yHip, rx: hpRx * 1.07, rz: hpRz * 1.08, pleatAmp: 0.004, pleatFreq: 12 },
          { y: yWaist, rx: waRx * 1.06, rz: waRz * 1.07 },
          { y: yChest, rx: chRx * 1.07, rz: chRz * 1.09 },
          { y: yShoulder - 0.005, rx: shHalf * 0.95, rz: chRz * 0.74 },
        ],
        44,
        () => [1.0, 1.0, 1.0, 1.0],
        2.0,
        1.0
      );
    }

    return {
      positions: new Float32Array(pos),
      normals: new Float32Array(nrm),
      uvs: new Float32Array(uv),
      colors: new Float32Array(col),
      indices: new Uint16Array(idx),
      centerY: (yHeadCenter + 0.1) * 0.5,
    };
  }

  class Avatar3DEngine {
    constructor(canvas, opts = {}) {
      this.canvas = canvas;
      this.opts = Object.assign(
        {
          garmentStyle: "Pochampally Silk Saree",
          pattern: "Pochampally Diamond Ikat",
          colourHex: "#0f766e",
          borderHex: "#d97706",
          measurements: { height_cm: 165, chest_cm: 92, waist_cm: 76, hip_cm: 98, shoulder_cm: 40 },
        },
        opts
      );

      this.yaw = 0.35;
      this.pitch = 0.14;
      this.zoom = 2.65;
      this.autoSpin = true;
      this.dragging = false;
      this.lastX = 0;
      this.lastY = 0;
      this.rafId = null;

      this.gl = this.canvas.getContext("webgl", { antialias: true, preserveDrawingBuffer: true });
      if (this.gl) {
        this._initWebGL();
      }
      this._bindPointerControls();
      this.rebuildMesh();
      this.rebuildTexture();
      this._startLoop();
    }

    _initWebGL() {
      const gl = this.gl;
      const vsSrc = `
        attribute vec3 aPos;
        attribute vec3 aNorm;
        attribute vec2 aUv;
        attribute vec4 aCol;
        uniform mat4 uProj;
        uniform mat4 uMV;
        varying vec3 vNorm;
        varying vec3 vViewPos;
        varying vec2 vUv;
        varying vec4 vCol;
        void main() {
          vec4 mvPos = uMV * vec4(aPos, 1.0);
          vViewPos = -mvPos.xyz;
          vNorm = normalize((uMV * vec4(aNorm, 0.0)).xyz);
          vUv = aUv;
          vCol = aCol;
          gl_Position = uProj * mvPos;
        }
      `;
      const fsSrc = `
        precision mediump float;
        uniform sampler2D uTex;
        varying vec3 vNorm;
        varying vec3 vViewPos;
        varying vec2 vUv;
        varying vec4 vCol;
        void main() {
          vec3 N = normalize(vNorm);
          vec3 V = normalize(vViewPos);
          vec3 L1 = normalize(vec3(-0.55, 0.72, 0.85));
          vec3 L2 = normalize(vec3(0.65, 0.25, -0.50));

          float diff1 = max(dot(N, L1), 0.0);
          float diff2 = max(dot(N, L2), 0.0) * 0.38;
          vec3 H = normalize(L1 + V);
          float spec = pow(max(dot(N, H), 0.0), 22.0) * (vCol.a > 0.5 ? 0.28 : 0.14);
          float rim = pow(1.0 - max(dot(N, V), 0.0), 2.5) * 0.18;

          vec3 baseCol = vCol.a > 0.5 ? texture2D(uTex, vUv).rgb : vCol.rgb;
          vec3 lit = baseCol * (0.34 + 0.68 * diff1 + diff2) + vec3(1.0, 0.96, 0.88) * (spec + rim);
          gl_FragColor = vec4(clamp(lit, 0.0, 1.0), 1.0);
        }
      `;

      const compile = (type, src) => {
        const s = gl.createShader(type);
        gl.shaderSource(s, src);
        gl.compileShader(s);
        return s;
      };
      const prog = gl.createProgram();
      gl.attachShader(prog, compile(gl.VERTEX_SHADER, vsSrc));
      gl.attachShader(prog, compile(gl.FRAGMENT_SHADER, fsSrc));
      gl.linkProgram(prog);
      gl.useProgram(prog);
      this.prog = prog;

      this.loc = {
        aPos: gl.getAttribLocation(prog, "aPos"),
        aNorm: gl.getAttribLocation(prog, "aNorm"),
        aUv: gl.getAttribLocation(prog, "aUv"),
        aCol: gl.getAttribLocation(prog, "aCol"),
        uProj: gl.getUniformLocation(prog, "uProj"),
        uMV: gl.getUniformLocation(prog, "uMV"),
        uTex: gl.getUniformLocation(prog, "uTex"),
      };

      this.buf = {
        pos: gl.createBuffer(),
        norm: gl.createBuffer(),
        uv: gl.createBuffer(),
        col: gl.createBuffer(),
        idx: gl.createBuffer(),
      };
      this.tex = gl.createTexture();
      gl.enable(gl.DEPTH_TEST);
    }

    _bindPointerControls() {
      const c = this.canvas;
      const start = (x, y) => {
        this.dragging = true;
        this.autoSpin = false;
        this.lastX = x;
        this.lastY = y;
      };
      const move = (x, y) => {
        if (!this.dragging) return;
        const dx = x - this.lastX;
        const dy = y - this.lastY;
        this.lastX = x;
        this.lastY = y;
        this.yaw += dx * 0.011;
        this.pitch = Math.max(-0.55, Math.min(0.65, this.pitch + dy * 0.008));
      };
      const end = () => {
        this.dragging = false;
      };

      c.addEventListener("mousedown", (e) => start(e.clientX, e.clientY));
      window.addEventListener("mousemove", (e) => move(e.clientX, e.clientY));
      window.addEventListener("mouseup", end);

      c.addEventListener("touchstart", (e) => {
        if (e.touches[0]) start(e.touches[0].clientX, e.touches[0].clientY);
      }, { passive: true });
      window.addEventListener("touchmove", (e) => {
        if (this.dragging && e.touches[0]) move(e.touches[0].clientX, e.touches[0].clientY);
      }, { passive: true });
      window.addEventListener("touchend", end);

      c.addEventListener("wheel", (e) => {
        e.preventDefault();
        this.zoom = Math.max(1.65, Math.min(3.8, this.zoom + e.deltaY * 0.0018));
      }, { passive: false });
    }

    setViewPreset(preset) {
      this.autoSpin = preset === "spin";
      if (preset === "front") { this.yaw = 0.0; this.pitch = 0.12; this.zoom = 2.65; }
      else if (preset === "threequarter") { this.yaw = 0.45; this.pitch = 0.14; this.zoom = 2.65; }
      else if (preset === "side") { this.yaw = Math.PI / 2; this.pitch = 0.10; this.zoom = 2.65; }
      else if (preset === "back") { this.yaw = Math.PI; this.pitch = 0.12; this.zoom = 2.65; }
      else if (preset === "reset") { this.yaw = 0.35; this.pitch = 0.14; this.zoom = 2.65; this.autoSpin = true; }
    }

    update(nextOpts) {
      const mChanged = JSON.stringify(nextOpts.measurements) !== JSON.stringify(this.opts.measurements);
      const styleChanged = nextOpts.garmentStyle !== this.opts.garmentStyle;
      const texChanged =
        nextOpts.pattern !== this.opts.pattern ||
        nextOpts.colourHex !== this.opts.colourHex ||
        nextOpts.borderHex !== this.opts.borderHex;

      Object.assign(this.opts, nextOpts);
      if (mChanged || styleChanged || nextOpts.borderHex) {
        this.rebuildMesh();
      }
      if (texChanged) {
        this.rebuildTexture();
      }
    }

    rebuildMesh() {
      const mesh = buildSceneMesh(this.opts);
      this.indexCount = mesh.indices.length;
      this.centerY = mesh.centerY;

      if (!this.gl) return;
      const gl = this.gl;
      const bindAttr = (buf, data, loc, size) => {
        gl.bindBuffer(gl.ARRAY_BUFFER, buf);
        gl.bufferData(gl.ARRAY_BUFFER, data, gl.DYNAMIC_DRAW);
        gl.enableVertexAttribArray(loc);
        gl.vertexAttribPointer(loc, size, gl.FLOAT, false, 0, 0);
      };
      bindAttr(this.buf.pos, mesh.positions, this.loc.aPos, 3);
      bindAttr(this.buf.norm, mesh.normals, this.loc.aNorm, 3);
      bindAttr(this.buf.uv, mesh.uvs, this.loc.aUv, 2);
      bindAttr(this.buf.col, mesh.colors, this.loc.aCol, 4);

      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.buf.idx);
      gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, mesh.indices, gl.DYNAMIC_DRAW);
    }

    rebuildTexture() {
      const texCanvas = buildPatternCanvas(
        this.opts.pattern,
        this.opts.colourHex,
        this.opts.borderHex,
        512
      );
      this.swatchDataUrl = texCanvas.toDataURL("image/png");
      if (!this.gl) return;

      const gl = this.gl;
      gl.activeTexture(gl.TEXTURE0);
      gl.bindTexture(gl.TEXTURE_2D, this.tex);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, gl.RGBA, gl.UNSIGNED_BYTE, texCanvas);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.REPEAT);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, gl.LINEAR_MIPMAP_LINEAR);
      gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, gl.LINEAR);
      gl.generateMipmap(gl.TEXTURE_2D);
      gl.uniform1i(this.loc.uTex, 0);
    }

    getSwatchDataUrl() {
      return this.swatchDataUrl || "";
    }

    _drawFrame() {
      if (this.autoSpin && !this.dragging) {
        this.yaw += 0.008;
      }
      if (!this.gl || !this.indexCount) return;

      const gl = this.gl;
      const w = this.canvas.width;
      const h = this.canvas.height;
      gl.viewport(0, 0, w, h);
      // Warm handloom boutique background
      gl.clearColor(0.955, 0.935, 0.895, 1.0);
      gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);

      const proj = mat4Perspective(0.68, w / Math.max(1, h), 0.1, 20.0);
      const mv = mat4ModelView(this.yaw, this.pitch, this.zoom, this.centerY);

      gl.uniformMatrix4fv(this.loc.uProj, false, proj);
      gl.uniformMatrix4fv(this.loc.uMV, false, mv);

      gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, this.buf.idx);
      gl.drawElements(gl.TRIANGLES, this.indexCount, gl.UNSIGNED_SHORT, 0);
    }

    _startLoop() {
      const tick = () => {
        this._drawFrame();
        this.rafId = window.requestAnimationFrame(tick);
      };
      this.rafId = window.requestAnimationFrame(tick);
    }
  }

  window.Avatar3DEngine = Avatar3DEngine;
  window.buildHandloomPatternSwatch = buildPatternCanvas;
})();
