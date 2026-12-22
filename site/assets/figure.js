/* Figures in characters: a sculpted point cloud, lit and drawn with the characters of chess notation.
   Bobby's knight and the cod that stands for Stockfish are both made this way.

   Every glyph on screen can appear in a game score: files and ranks, piece letters, captures,
   castling, promotions, checks and results. Brighter surfaces get heavier glyphs.

   The renderer is a pure function of its inputs, so the website, the GIF and the still artwork
   all come from this one file. Bobby is free software under the GPLv3. */
(function (root) {
  "use strict";

  // Glyphs by the ink they leave in a cell. Several per step keep flat areas from looking tiled.
  var RAMP = ["..", ".-", "-.", ":-", "/+", "=+", "+=/", "cx+", "x?c", "71x", "ea1", "3h2", "4f5", "bd6", "KO#", "R8b", "NBg", "QN#"];
  var LEVELS = 32;                 // brightness steps
  var DIST = 5.2;                  // camera distance in model units (the model is 2 units tall)
  var FLOOR = -1;                  // height of the board

  function Figure(buffer) {
    var bytes = new Uint8Array(buffer), n = Math.floor(bytes.length / 10), view = new DataView(buffer);
    var p = (this.p = new Float32Array(n * 3)), m = (this.m = new Float32Array(n * 3)), c = (this.c = new Float32Array(n));
    for (var i = 0; i < n; i++) {
      var o = i * 10;
      for (var k = 0; k < 3; k++) {
        p[i * 3 + k] = view.getInt16(o + k * 2, true) / 32767;
        m[i * 3 + k] = view.getInt8(o + 6 + k) / 127;
      }
      c[i] = (bytes[o + 9] - 128) / 128;
    }
    this.n = n;
    this.size = 0;
  }

  /* Draw one frame into this.light (0..LEVELS-1, 0 is empty) and this.glyph (char codes).
     o: angle, tilt, scale (cells per unit, horizontally), aspect (cell height / width),
        cx, cy (cell position of the model's centre), light: [x, y, z], fade: rows to fade out,
        points: how many points to use, gain: overall brightness,
        swim: { size, phase, x, y } bends the model sideways in a wave that travels along (x, y) */
  Figure.prototype.frame = function (cols, rows, o) {
    var size = cols * rows, i;
    if (this.size !== size) {
      this.size = size;
      this.depth = new Float32Array(size);
      this.sum = new Float32Array(size);
      this.hits = new Float32Array(size);
      this.light = new Uint8Array(size);
      this.glyph = new Uint16Array(size);
    }
    var depth = this.depth, sum = this.sum, hits = this.hits, light = this.light, glyph = this.glyph;
    depth.fill(-1e9); sum.fill(0); hits.fill(0);

    var ca = Math.cos(o.angle), sa = Math.sin(o.angle), ct = Math.cos(o.tilt), st = Math.sin(o.tilt);
    var L = o.light, ll = Math.hypot(L[0], L[1], L[2]), lx = L[0] / ll, ly = L[1] / ll, lz = L[2] / ll;
    // Half vector for the highlight, with the viewer on +z
    var hl = Math.hypot(lx, ly, lz + 1), hx = lx / hl, hy = ly / hl, hz = (lz + 1) / hl;
    var P = this.p, M = this.m, C = this.c, n = Math.min(this.n, o.points || this.n), swim = o.swim;
    var sx = o.scale, sy = o.scale / o.aspect;

    for (i = 0; i < n; i++) {
      var j = i * 3, x = P[j], y = P[j + 1], z = P[j + 2], a = M[j], b = M[j + 1], d = M[j + 2];
      if (swim) {
        // Small at the head, wide at the tail. The slope of the wave tips the surface with it
        var along = x * swim.x + y * swim.y, reach = (along + 1.15) * 0.43, wave = 2.6 * along - swim.phase, sine = Math.sin(wave);
        var width = swim.size * reach * reach, slope = swim.size * (0.86 * reach * sine + 2.6 * reach * reach * Math.cos(wave));
        z += width * sine; a -= slope * d * swim.x; b -= slope * d * swim.y;
      }
      var X = ca * x + sa * z, Z = -sa * x + ca * z, A = ca * a + sa * d, D = -sa * a + ca * d;
      var Y = ct * y - st * Z, W = st * y + ct * Z, B = ct * b - st * D, E = st * b + ct * D;
      if (E < -0.12) continue;
      var f = DIST / (DIST - W);
      var ux = o.cx + X * f * sx, u = ux | 0, v = (o.cy - Y * f * sy) | 0;
      if (u < 1 || v < 0 || u >= cols - 1 || v >= rows) continue;
      var diffuse = A * lx + B * ly + E * lz;
      diffuse = diffuse > 0 ? diffuse : 0;
      var spec = A * hx + B * hy + E * hz;
      spec = spec > 0 ? spec * spec : 0; spec *= spec; spec *= spec; spec *= spec;
      var rim = 1 - (E > 0 ? E : 0);
      rim = rim * rim * (A > 0 ? 0.46 : 0.12);
      var lit = 0.075 + 0.70 * diffuse + 0.42 * spec + rim;
      var hollow = C[i];
      lit *= hollow > 0 ? 1 - 0.95 * Math.min(1, hollow * 1.6) : 1 - 0.55 * hollow;
      // A point also covers the neighbouring cell it leans towards, a little further back
      var q = v * cols + u;
      for (var part = 0; part < 2; part++) {
        if (W > depth[q] + 0.055) { depth[q] = W; sum[q] = lit; hits[q] = 1; }
        else if (W > depth[q] - 0.055) { sum[q] += lit; hits[q]++; if (W > depth[q]) depth[q] = W; }
        q += ux - u > 0.5 ? 1 : -1;
        W -= 0.05;
      }
    }

    // Close pinholes between points: an empty cell with covered neighbours takes their average
    for (var y0 = 1; y0 < rows - 1; y0++) {
      for (var x0 = 1; x0 < cols - 1; x0++) {
        i = y0 * cols + x0;
        if (hits[i]) continue;
        var near = 0, total = 0;
        for (var dyy = -cols; dyy <= cols; dyy += cols)
          for (var dxx = -1; dxx <= 1; dxx++)
            if (hits[i + dyy + dxx] > 0) { near++; total += sum[i + dyy + dxx] / hits[i + dyy + dxx]; }
        if (near >= 5) { sum[i] = -total / near; }
      }
    }
    for (i = 0; i < size; i++) if (sum[i] < 0) { sum[i] = -sum[i]; hits[i] = 1; }

    // The board: a ray through each empty cell meets the plane the piece stands on
    var fadeFrom = rows - (o.fade || 0), gain = o.gain === undefined ? 1 : o.gain;
    for (var r = 0; r < rows; r++) {
      var dy = -(r + 0.5 - o.cy) / sy, below = r > fadeFrom ? 1 - (r - fadeFrom) / (rows - fadeFrom) : 1;
      for (var s = 0; s < cols; s++) {
        var t = r * cols + s, value = 0;
        if (hits[t]) value = sum[t] / hits[t];
        else if (o.board) {
          // Camera at (0, 0, DIST) in view space, looking down -z
          var dx = (s + 0.5 - o.cx) / sx, ry = ct * dy - st * DIST, oy = st * DIST;
          // Rotate the ray into board space: direction (dx, dy, -DIST)
          if (ry < -1e-4) {
            var k = (FLOOR - oy) / ry;
            var bx = dx * k, bz = ct * DIST + (-st * dy - ct * DIST) * k;
            var wx = ca * bx - sa * bz, wz = sa * bx + ca * bz, far = Math.sqrt(bx * bx + bz * bz);
            var g = 1 - far / o.board;
            if (g > 0) {
              var tile = (Math.floor(wx / 0.92 + 0.5) + Math.floor(wz / 0.92 + 0.5)) & 1;
              // Contact shadow, longer on the side away from the light
              var ox = bx + lx * 0.30, oz = bz + lz * 0.18, sh = Math.sqrt(ox * ox + oz * oz) / 0.86;
              value = (tile ? 0.20 : 0.045) * g * g * (3 - 2 * g) * (sh < 1 ? 0.12 : sh < 1.7 ? 0.12 + 0.88 * (sh - 1) / 0.7 : 1);
            }
          }
        }
        value *= below * gain;
        value = value > 1 ? 1 : value;
        var level = value < 0.012 ? 0 : 1 + ((Math.pow(value, 0.86) * (LEVELS - 1.001)) | 0);
        if (level >= LEVELS) level = LEVELS - 1;
        light[t] = level;
        if (level) {
          var set = RAMP[Math.min(RAMP.length - 1, (level / LEVELS * RAMP.length) | 0)];
          var hash = (s * 73856093) ^ (r * 19349663);
          glyph[t] = set.charCodeAt(((hash >>> 5) & 1023) % set.length);
        }
      }
    }
    return this;
  };

  Figure.LEVELS = LEVELS;
  Figure.GLYPHS = (RAMP.join("") + "0").split("").filter(function (c, i, a) { return a.indexOf(c) === i; }).join("");
  // Text brightness for a level: dark parts recede into the ground without vanishing
  Figure.alpha = function (level) { return level ? 0.10 + 0.90 * Math.pow(level / (LEVELS - 1), 0.92) : 0; };

  /* A canvas of character cells. One sprite per glyph and brightness makes drawing a plain copy,
     and only the cells that changed are drawn. Sizes are in device pixels. */
  function Screen(canvas) {
    this.canvas = canvas;
    this.ctx = canvas.getContext("2d");
  }
  Screen.prototype.fit = function (cols, rows, cw, ch, font) {
    var glyphs = Figure.GLYPHS, atlas = this.atlas = document.createElement("canvas"), a = atlas.getContext("2d");
    this.cols = cols; this.rows = rows; this.cw = cw; this.ch = ch;
    this.canvas.width = cols * cw; this.canvas.height = rows * ch;
    atlas.width = cw * glyphs.length; atlas.height = ch * LEVELS;
    a.font = "400 " + font + 'px "IBM Plex Mono", monospace';
    a.textAlign = "center"; a.textBaseline = "alphabetic"; a.fillStyle = "#f2f0ea";
    this.slot = {};
    for (var g = 0; g < glyphs.length; g++) this.slot[glyphs.charCodeAt(g)] = g;
    for (var level = 1; level < LEVELS; level++) {
      a.globalAlpha = Figure.alpha(level);
      for (g = 0; g < glyphs.length; g++) a.fillText(glyphs[g], (g + 0.5) * cw, level * ch + ch * 0.79);
    }
    this.seen = new Uint32Array(cols * rows);
  };
  /* light and glyph: one brightness step and one character code for each cell */
  Screen.prototype.show = function (light, glyph) {
    var ctx = this.ctx, seen = this.seen, cw = this.cw, ch = this.ch;
    for (var r = 0, t = 0; r < this.rows; r++) for (var c = 0; c < this.cols; c++, t++) {
      var level = light[t], key = level ? level << 16 | glyph[t] : 0;
      if (seen[t] === key) continue;
      seen[t] = key;
      ctx.clearRect(c * cw, r * ch, cw, ch);
      if (level) ctx.drawImage(this.atlas, this.slot[glyph[t]] * cw, level * ch, cw, ch, c * cw, r * ch, cw, ch);
    }
  };
  Figure.Screen = Screen;

  if (typeof module !== "undefined" && module.exports) module.exports = Figure;
  else root.Figure = Figure;
})(this);
