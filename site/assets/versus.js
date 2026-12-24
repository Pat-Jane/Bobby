/* Bobby against Stockfish: two figures, one character for each game, and both games of an opening side by side.
   The numbers come from the page, the games from data/games. See tools/site/export_games.py for the format. */
(function () {
  "use strict";
  var root = document.querySelector("[data-versus]");
  if (!root || !window.Board || !window.Figure) return;
  var $ = function (q, el) { return (el || root).querySelector(q); };
  var all = function (q, el) { return Array.prototype.slice.call((el || root).querySelectorAll(q)); };
  var calm = matchMedia("(prefers-reduced-motion: reduce)").matches || /[?&]still/.test(location.search);
  var group = function (n) { return String(n).replace(/\B(?=(\d{3})+$)/g, ","); };
  var density = function () { return Math.min(window.devicePixelRatio || 1, 2); };

  /* The knight and the cod. They sway a little, and the cod swims */
  var POSE = {
    knight: { angle: -0.2, sway: 0.17, tilt: 0.13, light: [-0.5, 0.62, 0.7], gain: 1.15, size: 0.47, x: 0.5, y: 0.505, points: 60000 },
    cod: { angle: 0.05, sway: 0.13, tilt: 0.13, light: [-0.4, 0.42, 0.9], gain: 1.45, size: 0.475, x: 0.53, y: 0.5, swim: { size: 0.17, phase: 0, x: 0.72, y: 0.69 } }
  };
  var figures = all("[data-figure]").map(function (canvas) {
    return { canvas: canvas, screen: new Figure.Screen(canvas), pose: POSE[canvas.dataset.pose], view: {}, shown: 0 };
  });
  function pose(f, time) {
    var p = f.pose, v = f.view, slow = time / 1000;
    v.angle = p.angle + p.sway * Math.sin(slow * 0.42);
    v.gain = p.gain * f.shown;
    if (p.swim) { v.swim = p.swim; p.swim.phase = slow * 2.1; }
    f.model.frame(f.screen.cols, f.screen.rows, v);
    f.screen.show(f.model.light, f.model.glyph);
  }
  function fit(f) {
    var dpr = density(), w = f.canvas.parentNode.clientWidth, h = f.canvas.parentNode.clientHeight, size = h < 300 ? 6 : 7.5;
    var cw = Math.max(3, Math.round(size * 0.61 * dpr)), ch = Math.round(size * 1.05 * dpr), p = f.pose, v = f.view;
    f.screen.fit(Math.ceil(w * dpr / cw), Math.ceil(h * dpr / ch), cw, ch, size * dpr);
    f.canvas.style.width = f.canvas.width / dpr + "px"; f.canvas.style.height = f.canvas.height / dpr + "px";
    v.scale = Math.min(h, w * 1.02) * p.size * dpr / cw; v.aspect = ch / cw; v.tilt = p.tilt; v.light = p.light; v.points = p.points;
    v.cx = f.screen.cols * p.x; v.cy = f.screen.rows * p.y;
  }

  /* One character for each game. A column is always one percent of the match, so a taller block is more games.
     Bobby's wins fill it from the left, Stockfish's from the right, draws the middle, in the order they were played */
  var block = $("[data-games]"), grid = new Figure.Screen(block), COLS = 100, HIGH = 30;
  var GLYPH = { w: 49, d: 61, l: 48 }, LIGHT = { w: 0.98, d: 0.3, l: 0.62 };
  var log = "", spot = [], owner = [], rows = 1, count = { w: 0, d: 0, l: 0 }, drawn = 0, light, glyph, hover = -1;
  function place() {
    var n = log.length, next = { w: 0, l: n - 1 };
    rows = Math.ceil(n / COLS); spot = new Array(n); owner = new Array(n);
    next.d = (log.match(/w/gi) || []).length;
    for (var i = 0; i < n; i++) {
      var k = log[i].toLowerCase(), at = k === "l" ? next.l-- : next[k]++;
      spot[i] = at; owner[at] = i;
    }
  }
  function cell(at) { return (HIGH - rows + at % rows) * COLS + Math.floor(at / rows); }
  function fitBlock() {
    var dpr = Math.min(window.devicePixelRatio || 1, 3), wide = block.parentNode.clientWidth * dpr;
    var cw = Math.max(3, Math.min(Math.round(6 * dpr), Math.floor(wide / COLS))), font = cw / 0.61, ch = Math.round(font * 1.1);
    grid.fit(COLS, HIGH, cw, ch, font);
    block.style.width = block.width / dpr + "px"; block.style.height = block.height / dpr + "px";
  }
  function clear() {
    light = new Uint8Array(COLS * HIGH); glyph = new Uint16Array(COLS * HIGH); count = { w: 0, d: 0, l: 0 }; drawn = 0;
  }
  function fill(upTo) {
    for (var i = drawn; i < upTo; i++) {
      var k = log[i].toLowerCase(), c = cell(spot[i]);
      light[c] = Math.round(LIGHT[k] * (Figure.LEVELS - 1)); glyph[c] = GLYPH[k]; count[k]++;
    }
    drawn = upTo;
    paint();
    for (var key in count) $("[data-count=" + key + "]").textContent = group(count[key]);
  }
  /* The opening on the boards stands out in reverse, the one under the pointer in full light */
  function paint() {
    var marks = {}, ink = grid.ctx, cw = grid.cw, ch = grid.ch, l = light.slice();
    if (hover >= 0) [hover, hover ^ 1].forEach(function (i) { if (i < drawn) l[cell(spot[i])] = Figure.LEVELS - 1; });
    grid.show(l, glyph);
    [2 * pair, 2 * pair + 1].concat(hover >= 0 ? [hover, hover ^ 1] : []).forEach(function (i) { if (i < drawn) marks[i] = 1; });
    Object.keys(marks).forEach(function (i) {
      var c = cell(spot[i]), x = c % COLS * cw, y = Math.floor(c / COLS) * ch;
      ink.clearRect(x, y, cw, ch); ink.fillStyle = "#f2f0ea"; ink.fillRect(x, y, cw, ch);
      ink.fillStyle = "#080807"; ink.font = "500 " + cw / 0.61 + 'px "IBM Plex Mono", monospace'; ink.textAlign = "center";
      ink.fillText(String.fromCharCode(glyph[c]), x + cw / 2, y + ch * 0.79);
      grid.seen[c] = 0xffffffff; // drawn over, so show() has to restore it
    });
  }
  function play(ms) {
    cancelAnimationFrame(play.id);
    clear();
    if (calm) return fill(log.length);
    var from = performance.now();
    (function step(now) {
      var t = Math.min(1, Math.max(0, (now - from) / ms)), n = Math.round(log.length * (1 - Math.pow(1 - t, 2.2)));
      if (n > drawn) fill(n);
      if (t < 1) play.id = requestAnimationFrame(step);
    })(from);
  }
  function under(e) {
    var r = block.getBoundingClientRect(), c = Math.floor((e.clientX - r.left) / r.width * COLS), y = Math.floor((e.clientY - r.top) / r.height * HIGH) - (HIGH - rows);
    var at = c * rows + y;
    return c < 0 || c >= COLS || y < 0 || y >= rows || owner[at] === undefined || owner[at] >= drawn ? -1 : owner[at];
  }
  function told(i) {
    var k = log[i], result = { w: "won", d: "drew", l: "lost" }[k.toLowerCase()];
    return "Game " + group(i + 1) + ": Bobby had " + (k < "a" ? "White" : "Black") + " and " + result + ". Click to replay it.";
  }
  block.addEventListener("pointermove", function (e) {
    var i = under(e);
    if (i === hover) return;
    hover = i; block.style.cursor = i < 0 ? "" : "pointer";
    caption.textContent = i < 0 ? tab.dataset.told : told(i);
    paint();
  });
  block.addEventListener("pointerleave", function () { if (hover < 0) return; hover = -1; caption.textContent = tab.dataset.told; paint(); });
  block.addEventListener("click", function (e) {
    var i = under(e);
    if (i < 0) return;
    show(log[i] < "a" ? 0 : 1); open(i >> 1, true);
    var r = duel.getBoundingClientRect();
    if (r.top > innerHeight * 0.55 || r.bottom < 0) duel.scrollIntoView({ block: r.height < innerHeight - 90 ? "center" : "start", behavior: calm ? "auto" : "smooth" });
  });

  /* The eight matches */
  var tabs = all("[role=tab]", $("[data-matches]")), tab = tabs[0], caption = $("[data-told-here]"), index;
  function choose(t, ms) {
    tab = t; hover = -1; pair = 0;
    tabs.forEach(function (b) { b.setAttribute("aria-selected", b === t); b.tabIndex = b === t ? 0 : -1; });
    caption.textContent = t.dataset.told;
    log = index.matches[t.dataset.match];
    block.setAttribute("aria-label", t.dataset.told + " One character for each game.");
    place(); drawn = 0;
    if (ms) play(ms);
    return open(0, false);
  }
  $("[data-matches]").addEventListener("click", function (e) { var t = e.target.closest("[role=tab]"); if (t && index && t !== tab) choose(t, 1100); });
  $("[data-matches]").addEventListener("keydown", function (e) {
    var step = { ArrowRight: 1, ArrowDown: 1, ArrowLeft: -1, ArrowUp: -1 }[e.key];
    if (!step || !index) return;
    e.preventDefault();
    var t = tabs[(tabs.indexOf(tab) + step + tabs.length) % tabs.length];
    choose(t, 1100); t.focus();
  });

  /* Two boards, one opening */
  var SQUARES = "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_", PROMOTION = { "*": "q", "+": "r", ".": "b", "~": "n" };
  var ENDS = { m: "by checkmate", s: "by stalemate", r: "by repetition", f: "by the fifty-move rule", i: "with no mating material left", d: "by adjudication", a: "by resignation" };
  var POINTS = { "1": ["1", "0"], "=": ["\u00bd", "\u00bd"], "0": ["0", "1"] };
  var duel = $("[data-duel]"), range = $("input", duel), button = $("[data-play]", duel), out = $("output", duel);
  var pair = 0, games = [], ply = 0, long = 0, timer = null, parts = {}, wanted = 0;
  var ICON = { play: '<svg width="10" height="11" viewBox="0 0 10 11" fill="currentColor" aria-hidden="true"><path d="M1 .5v10l8.500-5z"/></svg>',
    pause: '<svg width="9" height="11" viewBox="0 0 9 11" fill="currentColor" aria-hidden="true"><path d="M0 .5h3v10H0zM6 .5h3v10H6z"/></svg>' };
  var square = function (c) { var i = SQUARES.indexOf(c); return "abcdefgh"[i % 8] + ((i >> 3) + 1); };
  function read(fen, line) {
    var moves = [], k = 3, f = fen.split(" ");
    while (k < line.length) { var m = square(line[k]) + square(line[k + 1]); k += 2; if (PROMOTION[line[k]]) m += PROMOTION[line[k++]]; moves.push(m); }
    return { fen: fen, white: line[0] === "W", result: line[1], end: line[2], moves: moves, first: +f[5] || 1, black: f[1] === "b" ? 1 : 0 };
  }
  function part(match, n) {
    var key = match + "-" + n;
    return parts[key] || (parts[key] = fetch("data/games/" + key + ".txt").then(function (r) { if (!r.ok) throw Error(r.status); return r.text(); })
      .then(function (t) { return t.trimEnd().split("\n"); }).catch(function (e) { delete parts[key]; throw e; }));
  }
  function moveNumber(g, n) { return g.first + Math.floor((n - 1 + g.black) / 2); }
  function story(g) {
    var who = g.result === "=" ? "Drawn " : (g.result === "1" ? "Bobby" : "Stockfish") + " won ";
    return "<b>Bobby had " + (g.white ? "White" : "Black") + ".</b> " + who + ENDS[g.end] + " on move " + moveNumber(g, g.moves.length) + ".";
  }
  /* Chess.com's analysis board reads a game from the address */
  function chesscom(g) {
    var bobby = "Bobby 0.1.0", other = $("span", tab).textContent === "Stockfish 19" ? "Stockfish 19" : "Stockfish dev", black = { "1": "0-1", "0": "1-0" };
    var tags = { Event: "Bobby vs Stockfish", Site: "https://pat-jane.github.io/Bobby/", White: g.white ? bobby : other, Black: g.white ? other : bobby,
      Result: g.result === "=" ? "1/2-1/2" : g.white ? black[1 - g.result] : black[g.result] };
    if (/960/.test(tab.dataset.match)) tags.Variant = "Chess960";
    tags.SetUp = "1"; tags.FEN = g.fen.split(" ").length < 6 ? g.fen + " 0 1" : g.fen;
    var pgn = Object.keys(tags).map(function (k) { return "[" + k + ' "' + tags[k] + '"]\n'; }).join("") + "\n" + Rules.line(tags.FEN, g.moves) + " " + tags.Result;
    return "https://www.chess.com/analysis?pgn=" + encodeURIComponent(pgn).replace(/%20/g, "+");
  }
  function open(n, run) {
    var last = log.length / 2 - 1, ticket = ++wanted, id = tab.dataset.match;
    pair = (n + last + 1) % (last + 1);
    stop(); if (drawn) paint();
    return part(id, Math.floor(pair / index.per)).then(function (lines) {
      if (ticket !== wanted) return;
      var at = 3 * (pair % index.per);
      games = [read(lines[at], lines[at + 1]), read(lines[at], lines[at + 2])];
      if (!games[0].white) games.reverse(); // Bobby has White on the left
      long = Math.max(games[0].moves.length, games[1].moves.length);
      range.max = long;
      $("[data-opening]", duel).textContent = "Opening " + group(pair + 1) + " of " + group(last + 1);
      var sum = games.reduce(function (s, g) { return s + { "1": 2, "=": 1, "0": 0 }[g.result]; }, 0), half = function (v) { return (v > 1 || v === 0 ? v >> 1 : "") + (v % 2 ? "\u00bd" : ""); };
      $("[data-sum]", duel).textContent = half(sum) + "\u2009\u2013\u2009" + half(4 - sum);
      $("[data-sum-note]", duel).innerHTML = "<b>" + (sum > 2 ? "Bobby is ahead" : sum < 2 ? "Stockfish is ahead" : "Level") + "</b><br><small>in this opening</small>";
      games.forEach(function (g, i) {
        var el = all("[data-side]", duel)[i];
        $("[data-top]", el).textContent = POINTS[g.result][g.white ? 1 : 0];
        $("[data-low]", el).textContent = POINTS[g.result][g.white ? 0 : 1];
        all("[data-story]", duel)[i].innerHTML = story(g);
        var link = all("[data-chesscom]", duel)[i];
        link.href = chesscom(g); link.setAttribute("aria-label", "Check the game where Bobby had " + (g.white ? "White" : "Black") + " on Chess.com, opens in a new tab");
      });
      ply = run && !calm ? 0 : long;
      draw();
      if (run && !calm) start();
    }).catch(function () { $("[data-opening]", duel).textContent = "The games could not be loaded"; });
  }
  function draw() {
    games.forEach(function (g, i) {
      var b = Board.parse(g.fen), n = Math.min(ply, g.moves.length), el = all("[data-side]", duel)[i];
      for (var k = 0; k < n; k++) Board.apply(b, g.moves[k]);
      $(".at", el).innerHTML = Board.svg(b, { lit: n ? g.moves[n - 1] : "", label: "Bobby with " + (g.white ? "White" : "Black") + ", position after " + n + " moves of both sides" });
      el.classList.toggle("over", n === g.moves.length);
    });
    var g = games[0].moves.length >= games[1].moves.length ? games[0] : games[1];
    range.value = ply;
    out.textContent = ply ? "move " + moveNumber(g, ply) : "opening";
    range.setAttribute("aria-valuetext", out.textContent);
  }
  function stop() { clearTimeout(timer); timer = null; button.innerHTML = ICON.play; button.setAttribute("aria-label", "Play both games"); }
  function start() {
    if (ply >= long) { ply = 0; draw(); }
    button.innerHTML = ICON.pause; button.setAttribute("aria-label", "Pause");
    (function step() { timer = setTimeout(function () { if (ply < long && !document.hidden) { ply++; draw(); } if (ply < long) step(); else stop(); }, 190); })();
  }
  /* Small screens show one of the two boards */
  function show(i) { duel.dataset.show = i; all("[data-pick]", duel).forEach(function (b, k) { b.setAttribute("aria-pressed", k === i); }); }
  all("[data-pick]", duel).forEach(function (b, i) { b.addEventListener("click", function () { show(i); }); });
  $("[data-prev]", duel).addEventListener("click", function () { if (index) open(pair - 1, true); });
  $("[data-next]", duel).addEventListener("click", function () { if (index) open(pair + 1, true); });
  button.addEventListener("click", function () { if (games.length) timer ? stop() : start(); });
  range.addEventListener("input", function () { if (!games.length) return; stop(); ply = +range.value; draw(); });
  stop();

  /* Load shortly before the section comes into view, move only while it is there */
  var stage = $("[data-stage]"), visible = false, last = 0;
  function tick(now) {
    if (visible && !document.hidden && now - last > 40) {
      last = now;
      figures.forEach(function (f) { if (f.model) { f.shown = Math.min(1, f.shown + 0.03 + f.shown * 0.04); pose(f, now); } });
    }
    requestAnimationFrame(tick);
  }
  function load() {
    var fonts = document.fonts ? Promise.all([document.fonts.load('400 9px "IBM Plex Mono"', "KQN#1a=0"), document.fonts.load('500 9px "IBM Plex Mono"', "1=0")]) : Promise.resolve();
    fonts.then(function () {
      figures.forEach(function (f) {
        fetch(f.canvas.dataset.figure).then(function (r) { return r.arrayBuffer(); }).then(function (b) {
          f.model = new Figure(b); f.shown = calm ? 1 : 0;
          fit(f); pose(f, 0);
        }).catch(function () {});
      });
      fetch("data/games/index.json").then(function (r) { return r.json(); }).then(function (d) {
        index = d; fitBlock();
        if (calm) return choose(tab, 1);
        var seen = new IntersectionObserver(function (e) { if (e[0].isIntersecting) { seen.disconnect(); if (!drawn) play(2600); } }, { threshold: 0.35 });
        seen.observe(block);
        return choose(tab, 0).then(function () {
          var once = new IntersectionObserver(function (e) { if (e[0].isIntersecting) { once.disconnect(); if (!timer && ply === long) start(); } }, { threshold: 0.5 });
          once.observe(duel);
        });
      }).catch(function (e) { root.classList.add("still"); console.warn(e); });
      if (!calm) requestAnimationFrame(tick);
    });
    var wait;
    addEventListener("resize", function () {
      clearTimeout(wait);
      wait = setTimeout(function () {
        figures.forEach(function (f) { if (f.model) { fit(f); pose(f, performance.now()); } });
        if (index) { fitBlock(); if (drawn) paint(); }
      }, 120);
    });
  }
  new IntersectionObserver(function (e) { visible = e[0].isIntersecting; }).observe(stage);
  var near = new IntersectionObserver(function (e) { if (e[0].isIntersecting) { near.disconnect(); load(); } }, { rootMargin: "900px 0px" });
  near.observe(root);
})();
