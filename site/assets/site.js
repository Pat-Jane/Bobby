/* Page behaviour: install command, analysis board, small figures. No dependencies. */
(function () {
  "use strict";
  var $ = function (q, el) { return (el || document).querySelector(q); };
  var all = function (q, el) { return Array.prototype.slice.call((el || document).querySelectorAll(q)); };
  var calm = matchMedia("(prefers-reduced-motion: reduce)").matches;

  /* Header rule and section highlighting */
  var head = $("[data-head]"), links = all(".nav a");
  var spots = links.map(function (a) { return $(a.getAttribute("href")); });
  function onScroll() {
    head.classList.toggle("set", scrollY > 8);
    var at = -1;
    spots.forEach(function (s, i) { if (s.getBoundingClientRect().top < innerHeight * 0.4) at = i; });
    if (scrollY + innerHeight > document.documentElement.scrollHeight - 200) at = -1;
    links.forEach(function (a, i) { a.classList.toggle("on", i === at); });
  }
  addEventListener("scroll", onScroll, { passive: true });
  onScroll();

  /* The section links fold into a menu on small screens */
  var menu = $("[data-menu]"), nav = $("#nav");
  function fold(open) { nav.classList.toggle("open", open); menu.setAttribute("aria-expanded", open); menu.textContent = open ? "Close" : "Menu"; }
  menu.addEventListener("click", function () { fold(!nav.classList.contains("open")); });
  nav.addEventListener("click", function () { fold(false); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape" && nav.classList.contains("open")) { fold(false); menu.focus(); } });
  document.addEventListener("click", function (e) { if (!head.contains(e.target)) fold(false); });

  var watch = new IntersectionObserver(function (list) {
    list.forEach(function (e) { if (e.isIntersecting) { e.target.classList.add("in-view"); watch.unobserve(e.target); } });
  }, { rootMargin: "0px 0px -8% 0px" });
  all(".rise").forEach(function (el) { watch.observe(el); });

  /* Install command and download, matched to the visitor's system */
  var SITE = "__OWNER_LC__.github.io/Bobby", FILES = "https://github.com/__OWNER__/Bobby/releases/download/v";
  var version = $("[data-version]").textContent.trim();
  var OS = {
    windows: { name: "Windows", cmd: "irm https://" + SITE + "/install.ps1 | iex", hint: "Paste this in PowerShell. It picks the build for your processor.", file: "windows-x86-64-avx2.zip" },
    linux: { name: "Linux", cmd: "curl -fsSL https://" + SITE + "/install.sh | sh", hint: "Paste this in a terminal. It picks the build for your processor.", file: "linux-x86-64-avx2.tar.gz" },
    macos: { name: "macOS", cmd: "curl -fsSL https://" + SITE + "/install.sh | sh", hint: "Paste this in Terminal. For Macs with Apple silicon.", file: "macos-apple-silicon.tar.gz" }
  };
  var agent = navigator.userAgent, phone = /Android|iPhone|iPad|iPod/.test(agent);
  var mine = /Mac/.test(agent) && !phone ? "macos" : /Linux|X11|CrOS/.test(agent) && !phone ? "linux" : "windows";
  var select = $("[data-os]"), command = $("[data-command]"), hint = $("[data-hint]");
  function setOs(id) {
    var o = OS[id];
    select.value = id; hint.textContent = o.hint;
    command.textContent = o.cmd.replace("https://" + SITE, "\u2026"); command.title = o.cmd; // shortened on screen only
    all("[data-download]").forEach(function (a) {
      a.href = phone ? "#download" : FILES + version + "/bobby-" + version + "-" + o.file;
      a.title = phone ? "" : "Bobby " + version + " for " + o.name;
      if (a.hasAttribute("data-download-label")) a.textContent = phone ? "See the downloads" : "Download for " + o.name;
    });
  }
  setOs(mine);
  select.addEventListener("change", function () { setOs(select.value); });
  command.addEventListener("copy", function (e) { e.clipboardData.setData("text/plain", OS[select.value].cmd); e.preventDefault(); });
  var resetHint;
  $("[data-copy]").addEventListener("click", function () {
    var text = OS[select.value].cmd;
    var done = function (ok) {
      hint.textContent = ok ? "Copied." : "Copying is blocked here. Select the command instead.";
      clearTimeout(resetHint);
      resetHint = setTimeout(function () { hint.textContent = OS[select.value].hint; }, 2200);
    };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(function () { done(true); }, function () { done(false); });
    else done(false);
  });

  /* Figure 2.2: the real blending weight, drawn from the engine's own formula */
  var blend = $("[data-blend]");
  if (blend) {
    var lo = 16, hi = 21, height = 7, width = 24, from = 13.5, to = 23.5, out = "";
    for (var r = height; r >= 0; r--) {
      var row = "";
      for (var c = 0; c < width; c++) {
        var w = Math.max(0, Math.min(1, (hi - (from + (to - from) * c / (width - 1))) / (hi - lo)));
        var level = w * height;
        row += Math.abs(level - r) < 0.5 ? "<b>#</b>" : r < level ? ":" : " ";
      }
      out += row + (r === height ? " shallow" : r === 0 ? " deep" : "") + "\n";
    }
    blend.innerHTML = out + "|".padEnd(6) + "|".padEnd(11) + "|\n<b>16K</b>".padEnd(13) + "<b>64K</b>".padEnd(18) + "<b>2M</b> nodes";
  }

  /* The mark in characters, for the closing section */
  var mark = $("[data-mark]");
  if (mark) {
    var im = new Image();
    im.onload = function () {
      var w = 58, h = 47, cv = document.createElement("canvas"), k = 4;
      cv.width = w * k; cv.height = h * k;
      var x = cv.getContext("2d", { willReadFrequently: true });
      x.drawImage(im, 0, 0, w * k, h * k);
      var px = x.getImageData(0, 0, w * k, h * k).data, set = "KQRBN", text = "";
      for (var r = 0; r < h; r++) {
        for (var c = 0; c < w; c++) {
          var a = 0;
          for (var i = 0; i < k * k; i++) a += px[((r * k + (i / k | 0)) * w * k + c * k + i % k) * 4 + 3];
          a /= 255 * k * k;
          text += a > 0.72 ? set[(r * 7 + c * 3 + (r * c) % 5) % 5] : a > 0.4 ? "x" : a > 0.14 ? "." : " ";
        }
        text += "\n";
      }
      mark.textContent = text;
    };
    im.src = "assets/mark.svg";
  }

  /* Analysis board */
  var study = $("[data-study]");
  if (!study) return;
  var PIECES = {"p":"M256 92C302 92 336 126 336 170C336 214 302 248 256 248C210 248 176 214 176 170C176 126 210 92 256 92ZM204 266C236 284 276 284 308 266C334 296 346 330 350 372C351 384 344 392 332 392H180C168 392 161 384 162 372C166 330 178 296 204 266ZM176 410H336C368 410 392 430 398 458C401 472 392 482 378 482H134C120 482 111 472 114 458C120 430 144 410 176 410Z","r":"M128 96C128 86 135 78 146 78H184C195 78 202 86 202 96V124H232V96C232 86 239 78 250 78H262C273 78 280 86 280 96V124H310V96C310 86 317 78 328 78H366C377 78 384 86 384 96V176C384 194 372 206 354 206H158C140 206 128 194 128 176ZM176 224H336C340 280 346 330 356 374C358 384 352 392 342 392H170C160 392 154 384 156 374C166 330 172 280 176 224ZM166 410H346C378 410 402 430 408 458C411 472 402 482 388 482H124C110 482 101 472 104 458C110 430 134 410 166 410Z","b":"M256 42C276 42 290 56 290 74C290 86 284 96 274 102C318 136 352 186 352 240C352 262 348 280 340 296L262 218C255 211 244 211 237 218C230 225 230 236 237 243L318 324C302 336 282 342 256 342C196 342 160 300 160 240C160 186 194 136 238 102C228 96 222 86 222 74C222 56 236 42 256 42ZM190 344C230 366 282 366 322 344C330 354 336 364 340 374C344 384 338 392 328 392H184C174 392 168 384 172 374C176 364 182 354 190 344ZM166 410H346C378 410 402 430 408 458C411 472 402 482 388 482H124C110 482 101 472 104 458C110 430 134 410 166 410Z","q":"M256 52C276 52 292 68 292 88C292 102 284 114 272 120L318 236L388 142C380 136 376 126 376 116C376 98 390 84 408 84C426 84 440 98 440 116C440 133 427 147 411 148L372 318C310 292 202 292 140 318L101 148C85 147 72 133 72 116C72 98 86 84 104 84C122 84 136 98 136 116C136 126 132 136 124 142L194 236L240 120C228 114 220 102 220 88C220 68 236 52 256 52ZM144 338C206 312 306 312 368 338L360 376C358 386 350 392 340 392H172C162 392 154 386 152 376ZM158 410H354C386 410 410 430 416 458C419 472 410 482 396 482H116C102 482 93 472 96 458C102 430 126 410 158 410Z","k":"M240 34H272C278 34 282 38 282 44V70H308C314 70 318 74 318 80V104C318 110 314 114 308 114H282V146H230V114H204C198 114 194 110 194 104V80C194 74 198 70 204 70H230V44C230 38 234 34 240 34ZM256 200C276 164 312 146 350 150C402 156 434 198 426 248C422 276 406 300 384 322C312 296 200 296 128 322C106 300 90 276 86 248C78 198 110 156 162 150C200 146 236 164 256 200ZM142 340C208 316 304 316 370 340L362 376C360 386 352 392 342 392H170C160 392 152 386 150 376ZM158 410H354C386 410 410 430 416 458C419 472 410 482 396 482H116C102 482 93 472 96 458C102 430 126 410 158 410Z","n":"M206 28C222 66 250 88 290 102C366 128 430 178 458 240C476 284 452 322 408 322C366 322 342 290 300 290C254 290 228 320 219 362C212 396 216 424 226 452C230 466 222 478 208 478H110C90 478 78 466 74 446C54 324 70 204 146 112C168 84 192 60 206 28ZM306 338C346 338 382 356 406 384C428 410 438 434 440 452C442 468 430 478 414 478H284C270 478 262 470 260 458C254 430 252 408 258 384C264 356 282 338 306 338Z"};
  var list = $(".list", study), boardEl = $(".board", study), plot = $(".plot", study), range = $("input", study);
  var play = $("[data-play]", study), lineEl = $("[data-line]", study), depthOut = $("output", study);
  var data, pos = 0, at = 0, ply = 0, timer = null;
  var ICON = { play: '<svg width="10" height="11" viewBox="0 0 10 11" fill="currentColor" aria-hidden="true"><path d="M1 .5v10l8.500-5z"/></svg>',
    pause: '<svg width="9" height="11" viewBox="0 0 9 11" fill="currentColor" aria-hidden="true"><path d="M0 .5h3v10H0zM6 .5h3v10H6z"/></svg>' };

  function parse(fen) {
    var b = {};
    fen.split(" ")[0].split("/").forEach(function (row, r) {
      var f = 0;
      row.split("").forEach(function (ch) {
        if (/\d/.test(ch)) f += +ch; else { b["abcdefgh"[f] + (8 - r)] = ch; f++; }
      });
    });
    return b;
  }
  function apply(b, m) {
    var from = m.slice(0, 2), to = m.slice(2, 4), p = b[from];
    if (p.toLowerCase() === "k" && Math.abs(from.charCodeAt(0) - to.charCodeAt(0)) === 2) {
      var short = to[0] === "g", rank = from[1];
      b[(short ? "f" : "d") + rank] = b[(short ? "h" : "a") + rank];
      delete b[(short ? "h" : "a") + rank];
    }
    if (p.toLowerCase() === "p" && from[0] !== to[0] && !b[to]) delete b[to[0] + from[1]];
    b[to] = m[4] ? (p === "P" ? m[4].toUpperCase() : m[4]) : p;
    delete b[from];
  }
  function xy(sq) { return ["abcdefgh".indexOf(sq[0]) * 100, (8 - sq[1]) * 100]; }

  function drawBoard() {
    var p = data.positions[pos], ln = p.lines[at], b = parse(p.fen), s = "", last = null;
    for (var i = 0; i < ply; i++) { apply(b, ln.pv[i]); last = ln.pv[i]; }
    var next = ply === 0 ? ln.pv[0] : null, lit = next || last || "";
    for (var r = 0; r < 8; r++) for (var f = 0; f < 8; f++) {
      var sq = "abcdefgh"[f] + (8 - r), dark = (r + f) & 1, on = lit.slice(0, 2) === sq || lit.slice(2, 4) === sq;
      s += '<rect x="' + f * 100 + '" y="' + r * 100 + '" width="100" height="100" fill="' + (on ? (dark ? "#55554f" : "#6b6b63") : dark ? "#1b1b19" : "#393935") + '"/>';
      if (f === 0) s += '<text x="6" y="' + (r * 100 + 20) + '" class="co">' + (8 - r) + "</text>";
      if (r === 7) s += '<text x="' + (f * 100 + 86) + '" y="793" class="co">' + "abcdefgh"[f] + "</text>";
    }
    Object.keys(b).forEach(function (sq) {
      var c = xy(sq), white = b[sq] === b[sq].toUpperCase();
      s += '<path transform="translate(' + (c[0] + 9) + " " + (c[1] + 8) + ') scale(.162)" d="' + PIECES[b[sq].toLowerCase()] + '" ' +
        (white ? 'fill="#f2f0ea"' : 'fill="#080807" stroke="#f2f0ea" stroke-opacity=".8" stroke-width="13" stroke-linejoin="round"') + "/>";
    });
    if (next) {
      var a = xy(next.slice(0, 2)), z = xy(next.slice(2, 4)), dx = z[0] - a[0], dy = z[1] - a[1], len = Math.hypot(dx, dy), ux = dx / len, uy = dy / len;
      var x1 = a[0] + 50 + ux * 40, y1 = a[1] + 50 + uy * 40, x2 = z[0] + 50 - ux * 10, y2 = z[1] + 50 - uy * 10;
      s += '<g stroke="#080807" stroke-width="13" fill="none"><path d="M' + x1 + " " + y1 + "L" + x2 + " " + y2 + '"/></g>';
      s += '<path d="M' + x1 + " " + y1 + "L" + (x2 - ux * 14) + " " + (y2 - uy * 14) + '" stroke="#f2f0ea" stroke-width="6" fill="none"/>';
      s += '<path d="M' + x2 + " " + y2 + "L" + (x2 - ux * 26 - uy * 13) + " " + (y2 - uy * 26 + ux * 13) + "L" + (x2 - ux * 26 + uy * 13) + " " + (y2 - uy * 26 - ux * 13) + 'Z" fill="#f2f0ea" stroke="#080807" stroke-width="3"/>';
    }
    boardEl.innerHTML = '<svg viewBox="0 0 800 800" role="img" aria-label="Position after ' + (ply ? ln.san.slice(0, ply).join(" ") : "the last move played") + '"><style>.co{font:400 15px "IBM Plex Mono",monospace;fill:rgba(242,240,234,.38)}</style>' + s + "</svg>";
  }

  function white(ln, p) { return p.fen.split(" ")[1] === "w" ? ln.v : -ln.v; }
  function scoreText(ln, p) {
    var v = white(ln, p);
    if (ln.k === "mate") return (v > 0 ? "+" : "\u2212") + "M" + Math.abs(v);
    return (v > 0 ? "+" : v < 0 ? "\u2212" : "") + (Math.abs(v) / 100).toFixed(2);
  }
  function short(n) { return n >= 1e6 ? (n / 1e6).toFixed(n >= 1e7 ? 1 : 2) + "M" : n >= 1e4 ? Math.round(n / 1e3) + "K" : String(n).replace(/(\d)(\d{3})$/, "$1,$2"); }
  function bare(m) { return m.replace(/[+#]$/, ""); }
  function settled(p) {
    var i = p.lines.length;
    while (i > 0 && bare(p.lines[i - 1].san[0]) === p.played) i--;
    return i < p.lines.length ? p.lines[i].d : null;
  }

  function drawPlot() {
    var p = data.positions[pos], n = p.lines.length, W = 400, H = 96, top = 10, foot = 74;
    var val = p.lines.map(function (l) { return l.k === "mate" ? (white(l, p) > 0 ? 1200 : -1200) : Math.max(-1200, Math.min(1200, white(l, p))); });
    var hi = Math.max(60, Math.max.apply(0, val)), lo = Math.min(-60, Math.min.apply(0, val));
    var X = function (i) { return n < 2 ? 0 : i / (n - 1) * W; }, Y = function (v) { return top + (hi - v) / (hi - lo) * (foot - top); };
    var path = val.map(function (v, i) { return (i ? "L" : "M") + X(i).toFixed(1) + " " + Y(v).toFixed(1); }).join("");
    var s = settled(p), mark = "", ink = "rgba(242,240,234,";
    if (s) {
      var i = p.lines.findIndex(function (l) { return l.d === s; }), right = X(i) > W * 0.62;
      mark = '<path d="M' + X(i) + " " + top + "V" + foot + '" stroke="' + ink + '.3)" stroke-dasharray="3 4" vector-effect="non-scaling-stroke"/>';
      mark += '<span style="left:' + X(i) / W * 100 + "%;" + (right ? "transform:translateX(-100%);padding-right:7px" : "padding-left:7px") + '">' + p.played + (s === p.lines[0].d ? " from the start" : " from depth " + s) + "</span>";
    }
    var svgMark = mark.split("<span")[0], label = mark.indexOf("<span") >= 0 ? "<span" + mark.split("<span")[1] : "";
    plot.innerHTML = '<div class="area"><svg viewBox="0 0 400 96" preserveAspectRatio="none" aria-hidden="true">' +
      '<path d="M0 ' + Y(0) + "H" + W + '" stroke="' + ink + '.16)" vector-effect="non-scaling-stroke"/>' + svgMark +
      '<path d="' + path + '" fill="none" stroke="#f2f0ea" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></svg><i class="zero" style="top:' + Y(0) + 'px">0</i><i class="dot"></i>' + label + "</div>";
    plot.pts = { X: X, Y: Y, val: val, W: W, H: H };
  }

  function draw() {
    var p = data.positions[pos], ln = p.lines[at], black = p.fen.split(" ")[1] === "b", no = +p.fen.split(" ")[5];
    $("[data-score]", study).textContent = scoreText(ln, p);
    var v = white(ln, p), who = Math.abs(v) < 30 && ln.k !== "mate" ? "level" : (v > 0 ? "White" : "Black") + (Math.abs(v) > 300 || ln.k === "mate" ? " is winning" : " is better");
    $("[data-verdict]", study).innerHTML = "<b>" + (black ? "Black" : "White") + " to move</b><br>" + who;
    var html = "";
    ln.san.forEach(function (m, i) {
      var whiteMove = black ? i % 2 === 1 : i % 2 === 0, num = no + Math.floor((i + (black ? 1 : 0)) / 2);
      html += '<span class="mv">' + (whiteMove ? "<em>" + num + ".</em>" : i === 0 ? "<em>" + num + "\u2026</em>" : "") +
        '<button type="button" data-ply="' + (i + 1) + '"' + (ply === i + 1 ? ' class="on"' : "") + ">" + m + "</button></span> ";
    });
    lineEl.innerHTML = html;
    $("[data-nodes]", study).textContent = short(ln.n);
    $("[data-time]", study).textContent = ln.ms < 1000 ? ln.ms + " ms" : (ln.ms / 1000).toFixed(1) + " s";
    $("[data-nps]", study).textContent = ln.ms < 20 ? "\u2013" : short(ln.nps);
    depthOut.textContent = "depth " + ln.d;
    range.value = at; range.setAttribute("aria-valuetext", "depth " + ln.d);
    var q = plot.pts, dot = $(".dot", plot);
    dot.style.left = q.X(at) / q.W * 100 + "%"; dot.style.top = q.Y(q.val[at]) + "px";
    drawBoard();
  }

  function stop() { clearTimeout(timer); timer = null; play.innerHTML = ICON.play; play.setAttribute("aria-label", "Play the search from depth 1"); }
  function start() {
    var n = data.positions[pos].lines.length;
    at = 0; ply = 0; draw();
    play.innerHTML = ICON.pause; play.setAttribute("aria-label", "Pause");
    (function step() {
      timer = setTimeout(function () { if (at < n - 1) { at++; draw(); step(); } else stop(); }, at < 6 ? 170 : 240);
    })();
  }
  function choose(i, auto) {
    stop(); pos = i; ply = 0;
    var p = data.positions[i];
    at = p.lines.length - 1; range.min = 0; range.max = at;
    all("button", list).forEach(function (b, k) { b.setAttribute("aria-selected", k === i); b.tabIndex = k === i ? 0 : -1; });
    drawPlot(); draw();
    if (auto && !calm) start();
  }

  fetch("data/analysis.json").then(function (r) { return r.json(); }).then(function (d) {
    data = d;
    list.innerHTML = d.positions.map(function (p, i) {
      return '<button type="button" role="tab"><i>1.' + (i + 1) + "</i><div><b>" + p.name + "</b><span>" + p.note + "</span></div></button>";
    }).join("");
    all("button", list).forEach(function (b, i) { b.addEventListener("click", function () { choose(i, true); }); });
    list.addEventListener("keydown", function (e) {
      var n = data.positions.length, to = e.key === "ArrowDown" || e.key === "ArrowRight" ? pos + 1 : e.key === "ArrowUp" || e.key === "ArrowLeft" ? pos - 1 : null;
      if (to === null) return;
      e.preventDefault(); choose((to + n) % n, true); all("button", list)[pos].focus();
    });
    range.addEventListener("input", function () { stop(); ply = 0; at = +range.value; draw(); });
    plot.addEventListener("pointermove", function (e) {
      if (!e.buttons && e.pointerType !== "mouse") return;
      var r = $("svg", plot).getBoundingClientRect(), n = data.positions[pos].lines.length;
      var i = Math.round(Math.max(0, Math.min(1, (e.clientX - r.left) / r.width)) * (n - 1));
      if (i !== at) { stop(); ply = 0; at = i; draw(); }
    });
    play.addEventListener("click", function () { timer ? stop() : start(); });
    lineEl.addEventListener("click", function (e) {
      var b = e.target.closest("button"); if (!b) return;
      stop(); ply = ply === +b.dataset.ply ? 0 : +b.dataset.ply; draw();
      var again = $('[data-ply="' + b.dataset.ply + '"]', lineEl); if (again) again.focus();
    });
    addEventListener("resize", function () { draw(); });
    choose(0, false);
    var once = new IntersectionObserver(function (e) { if (e[0].isIntersecting) { once.disconnect(); if (!calm) start(); } }, { threshold: 0.45 });
    once.observe(boardEl);
  }).catch(function () { study.hidden = true; });
})();
