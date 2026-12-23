/* A game against Bobby. The rules are in rules.js, the drawing in board.js, the engine in a worker. */
(function () {
  "use strict";
  var $ = function (q) { return document.querySelector(q); }, calm = matchMedia("(prefers-reduced-motion: reduce)").matches;
  var field = $("[data-field]"), boardEl = $("[data-board]"), over = $("[data-over]"), gate = $("[data-gate]");
  var levels = { "1350": "about 1350", "1700": "about 1700", "2100": "about 2100", "2500": "about 2500", "2900": "about 2900", full: "full strength" };

  /* The header's menu on small screens, as on the front page */
  var menu = $("[data-menu]"), nav = $("#nav");
  function fold(open) { nav.classList.toggle("open", open); menu.setAttribute("aria-expanded", open); menu.textContent = open ? "Close" : "Menu"; }
  menu.addEventListener("click", function () { fold(!nav.classList.contains("open")); });
  document.addEventListener("click", function (e) { if (!$("[data-head]").contains(e.target)) fold(false); });

  var set = { side: "w", level: "1700", time: "1000", show: false }, moves = [], list, sans, over_ = null;
  var worker = null, ready = false, ask = 0, thinking = false, fresh = true, flip = false, picked = "", drag = null, choice = null, best = null;

  function save() { try { localStorage.setItem("bobby-game", JSON.stringify({ set: set, moves: moves, resigned: !!(over_ && over_.resigned) })); } catch (e) {} }
  function rebuild() {
    list = [Rules.parse(Rules.START)]; sans = [];
    moves.forEach(function (m) { var p = list[list.length - 1]; sans.push(Rules.san(p, m)); list.push(Rules.play(p, m)); });
    over_ = Rules.end(list);
  }
  function now() { return list[list.length - 1]; }
  function mine() { return !over_ && !choice && now().w === (set.side === "w"); }

  /* Drawing */
  function draw(slide) {
    var p = now(), last = moves[moves.length - 1] || "";
    boardEl.innerHTML = Board.svg(Rules.squares(p), { lit: last, flip: flip, label: "Chess board. " + (last ? "Last move " + sans[sans.length - 1] + "." : "Starting position.") });
    if (slide && last && !calm) {
      var a = Board.xy(last.slice(0, 2), flip), z = Board.xy(last.slice(2, 4), flip), g = boardEl.querySelector('[data-piece="' + last.slice(2, 4) + '"]');
      if (g && g.animate) { g.parentNode.parentNode.appendChild(g.parentNode); g.animate([{ transform: "translate(" + (a[0] - z[0]) + "px," + (a[1] - z[1]) + "px)" }, { transform: "translate(0,0)" }], { duration: 190, easing: "cubic-bezier(.2,.9,.25,1)" }); }
    }
    marks(); panel();
  }
  function marks() {
    var s = "", p = now(), sq = Rules.squares(p);
    function box(at, look) { var c = Board.xy(at, flip); s += '<rect x="' + (c[0] + 2.5) + '" y="' + (c[1] + 2.5) + '" width="95" height="95" fill="none" ' + look + "/>"; }
    if (picked) {
      box(picked, 'stroke="#f2f0ea" stroke-width="5"');
      targets(picked).forEach(function (t) {
        var c = Board.xy(t, flip);
        s += sq[t] ? '<rect x="' + (c[0] + 4) + '" y="' + (c[1] + 4) + '" width="92" height="92" fill="none" stroke="#f2f0ea" stroke-opacity=".6" stroke-width="4" stroke-dasharray="20 52 20 0"/>'
          : '<rect x="' + (c[0] + 42) + '" y="' + (c[1] + 42) + '" width="16" height="16" fill="#f2f0ea" fill-opacity=".7"/>';
      });
    }
    if (Rules.inCheck(p, p.w)) Object.keys(sq).forEach(function (k) { if (sq[k] === (p.w ? "K" : "k")) box(k, 'stroke="#f2f0ea" stroke-width="5" stroke-dasharray="7 7"'); });
    over.innerHTML = '<svg viewBox="0 0 800 800" aria-hidden="true">' + s + "</svg>";
    field.classList.toggle("mine", mine());
  }
  function short(n) { return n >= 1e6 ? (n / 1e6).toFixed(1) + "M" : n >= 1e4 ? Math.round(n / 1e3) + "K" : String(n); }
  function score() {
    if (!best) return "\u2013";
    var v = best.white ? best.v : -best.v, sign = v > 0 ? "+" : v < 0 ? "\u2212" : "";
    return best.k === "mate" ? (sign || "\u2212") + "M" + Math.abs(v) : sign + (Math.abs(v) / 100).toFixed(2);
  }
  function panel() {
    var p = now(), me = p.w === (set.side === "w"), head, text = "";
    if (over_) {
      var won = over_.win === set.side;
      head = !over_.win ? "Draw" : won ? "You win" : "Bobby wins";
      text = over_.resigned ? "You resigned." : over_.why[0].toUpperCase() + over_.why.slice(1) + ".";
    } else if (me) {
      head = Rules.inCheck(p, p.w) ? "Check. Your move" : "Your move";
      text = moves.length ? "Bobby played " + sans[sans.length - 1] + "." : "You have White.";
    } else {
      head = worker && !ready ? "Bobby is loading" : ready ? "Bobby is thinking" : "Bobby to move";
      text = ready ? "" : worker ? "It answers as soon as it is ready." : "Load Bobby to get an answer.";
    }
    $("[data-head-line]").textContent = head; $("[data-text]").textContent = text;
    $("[data-bobby]").classList.toggle("turn", !over_ && !me); $("[data-you]").classList.toggle("turn", !over_ && me);
    $("[data-level-name]").textContent = levels[set.level];
    $("[data-you-colour]").textContent = set.side === "w" ? "White" : "Black";
    $("[data-depth]").textContent = best ? best.d : "\u2013"; $("[data-nodes]").textContent = best ? short(best.n) : "\u2013"; $("[data-nps]").textContent = best && best.ms > 20 ? short(best.nps) : "\u2013";
    var ev = $("[data-eval]"); ev.textContent = set.show ? score() : "Show"; ev.setAttribute("aria-label", set.show ? "Evaluation " + score() + ", hide it" : "Show the evaluation"); ev.setAttribute("aria-pressed", set.show);
    var html = "";
    for (var i = 0; i < sans.length; i += 2)
      html += "<li><em>" + (i / 2 + 1) + ".</em><b" + (i === sans.length - 1 ? ' class="on"' : "") + ">" + sans[i] + "</b><b" + (i + 1 === sans.length - 1 ? ' class="on"' : "") + ">" + (sans[i + 1] || "") + "</b></li>";
    var box = $("[data-moves]"); box.innerHTML = html ? "<ol>" + html + "</ol>" : "<p>No moves yet.</p>"; box.scrollTop = box.scrollHeight;
    $("[data-back]").disabled = !moves.some(function (m, k) { return (k % 2 === 0) === (set.side === "w"); });
    $("[data-resign]").disabled = !!over_ || !moves.length; $("[data-copy]").disabled = !moves.length;
    document.querySelectorAll("[data-side]").forEach(function (b) { b.setAttribute("aria-pressed", b.dataset.side === set.side); });
    $("[data-level]").value = set.level; $("[data-time]").value = set.time;
  }

  /* The player's moves */
  function targets(from) { return Rules.legal(now()).filter(function (m) { return m.slice(0, 2) === from; }).map(function (m) { return m.slice(2, 4); }); }
  function own(sq) { var p = Rules.squares(now())[sq]; return p && (p < "a") === (set.side === "w"); }
  function attempt(from, to, slide) {
    var fit = Rules.legal(now()).filter(function (m) { return m.slice(0, 4) === from + to; });
    picked = "";
    if (!fit.length) { marks(); return false; }
    if (fit.length > 1) { promote(from + to); return true; }
    commit(fit[0], slide); return true;
  }
  function commit(m, slide) { moves.push(m); step(slide); }
  function step(slide) { picked = ""; rebuild(); draw(slide); save(); reply(); }
  function promote(m) {
    var c = Board.xy(m.slice(2, 4), flip), box = document.createElement("div"), white = set.side === "w", down = c[1] === 0;
    box.className = "choose"; box.style.left = c[0] / 8 + "%"; box.style[down ? "top" : "bottom"] = 0;
    box.innerHTML = "qrbn".split("").map(function (k) { return '<button type="button" data-to="' + k + '" aria-label="' + { q: "Queen", r: "Rook", b: "Bishop", n: "Knight" }[k] + '"><svg viewBox="0 0 100 100">' + Board.piece(white ? k.toUpperCase() : k) + "</svg></button>"; }).join("");
    choice = box; field.appendChild(box); marks(); box.firstChild.focus();
    box.addEventListener("click", function (e) { var b = e.target.closest("button"); if (b) { closeChoice(); commit(m + b.dataset.to, true); } });
  }
  function closeChoice() { if (choice) { choice.remove(); choice = null; } }
  function squareAt(e) {
    var r = boardEl.getBoundingClientRect(), x = Math.floor((e.clientX - r.left) / r.width * 8), y = Math.floor((e.clientY - r.top) / r.height * 8);
    if (x < 0 || x > 7 || y < 0 || y > 7) return "";
    return flip ? "hgfedcba"[x] + (y + 1) : "abcdefgh"[x] + (8 - y);
  }
  function place(e) { var r = field.getBoundingClientRect(); drag.el.style.left = (e.clientX - r.left) / r.width * 100 - 6.25 + "%"; drag.el.style.top = (e.clientY - r.top) / r.height * 100 - 6.25 + "%"; }
  field.addEventListener("pointerdown", function (e) {
    if (e.target.closest("[data-gate], .choose") || e.button) return;
    if (choice) { closeChoice(); draw(); return; }
    var sq = squareAt(e); if (!sq || !mine()) return;
    e.preventDefault();
    if (picked && picked !== sq && targets(picked).indexOf(sq) >= 0) { attempt(picked, sq, true); return; }
    if (!own(sq)) { picked = ""; marks(); return; }
    drag = { from: sq, again: picked === sq, el: null, x: e.clientX, y: e.clientY }; picked = sq; marks();
    field.setPointerCapture(e.pointerId);
  });
  field.addEventListener("pointermove", function (e) {
    if (!drag) return;
    if (!drag.el) {
      if (Math.hypot(e.clientX - drag.x, e.clientY - drag.y) < 5) return;
      drag.el = document.createElement("div"); drag.el.className = "held";
      drag.el.innerHTML = '<svg viewBox="0 0 100 100">' + Board.piece(Rules.squares(now())[drag.from]) + "</svg>";
      field.appendChild(drag.el);
      var g = boardEl.querySelector('[data-piece="' + drag.from + '"]'); if (g) g.style.opacity = .25;
    }
    place(e);
  });
  function drop(e, cancel) {
    if (!drag) return;
    var d = drag; drag = null;
    if (!d.el) { if (d.again) { picked = ""; marks(); } return; }
    d.el.remove(); var g = boardEl.querySelector('[data-piece="' + d.from + '"]'); if (g) g.style.opacity = "";
    var to = squareAt(e); if (!cancel && to && to !== d.from) attempt(d.from, to, false);
  }
  field.addEventListener("pointerup", function (e) { drop(e, false); });
  field.addEventListener("pointercancel", function (e) { drop(e, true); });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") { closeChoice(); picked = ""; fold(false); draw(); } });
  $("[data-type]").addEventListener("submit", function (e) {
    e.preventDefault();
    var box = $("[data-type] input"), t = box.value.trim(), bare = function (s) { return s.replace(/[+#=x\s-]/g, "").replace(/0/g, "O"); };
    if (!t || !mine()) return;
    var p = now(), fit = Rules.legal(p).filter(function (m) { return m === t.toLowerCase() || bare(Rules.san(p, m)) === bare(t); });
    if (fit.length === 1) { box.value = ""; commit(fit[0], true); } else { $("[data-text]").textContent = "\u201c" + t + "\u201d is not a legal move here."; box.select(); }
  });

  /* The engine */
  var bar = $("[data-loading]");
  function meter(part, what, much) {
    bar.querySelector("[data-what]").textContent = what; bar.querySelector("[data-part]").textContent = much;
    bar.querySelector("i").style.width = part + "%"; bar.querySelector(".meter").setAttribute("aria-valuenow", part);
  }
  function load() {
    gate.hidden = true; bar.hidden = false; meter(0, "Loading Bobby", "");
    worker = new Worker("engine.js"); worker.postMessage({ load: true });
    worker.onerror = function () { fail("stopped"); };
    worker.onmessage = function (e) {
      var d = e.data;
      if (d.failed) fail(d.failed);
      else if (d.ready) { ready = true; bar.hidden = true; panel(); reply(); }
      else if (d.total) {
        var part = Math.min(100, Math.round(d.got / d.total * 100));
        meter(part, part > 99 ? "Starting Bobby" : d.kept ? "From this browser" : "Downloading", Math.round(d.got / 1e6) + " of " + Math.round(d.total / 1e6) + " MB");
      } else if (d.id === ask && d.line) hear(d.line);
    };
    panel();
  }
  function fail(why) {
    if (worker) worker.terminate();
    worker = null; ready = thinking = false; fresh = true;
    var text = { old: "This browser is too old for Bobby. Current versions of Chrome, Edge, Firefox and Safari work.", network: "The download stopped. Check the connection and try again.", memory: "Bobby did not get enough memory. Close other tabs, or use a computer.", stopped: "Bobby stopped. Your game is still here." }[why];
    bar.hidden = true; gate.hidden = false;
    gate.innerHTML = "<b>That did not work</b><p>" + text + '</p><button class="solid" type="button" data-load>Try again</button>'; panel();
  }
  var since = 0;
  function reply() {
    ask++; thinking = false;
    if (!ready || over_ || now().w === (set.side === "w")) return;
    thinking = true; since = performance.now(); panel();
    var full = set.level === "full", go = (fresh ? "ucinewgame\n" : "") + "setoption name UCI_LimitStrength value " + !full + "\n" + (full ? "" : "setoption name UCI_Elo value " + set.level + "\n");
    fresh = false;
    worker.postMessage({ id: ask, lines: go + "position startpos moves " + moves.join(" ") + "\ngo movetime " + set.time });
  }
  function hear(line) {
    var m = /^info depth (\d+) .*?multipv 1 .*?score (cp|mate) (-?\d+).*? nodes (\d+) nps (\d+).*? time (\d+)/.exec(line);
    if (m) { best = { d: +m[1], k: m[2], v: +m[3], n: +m[4], nps: +m[5], ms: +m[6], white: now().w }; panel(); return; }
    if (line.indexOf("bestmove ") !== 0) return;
    var move = line.split(" ")[1], mineNow = ask;
    setTimeout(function () { // an answer at once feels like none
      if (ask !== mineNow || !thinking) return;
      thinking = false;
      if (Rules.legal(now()).indexOf(move) < 0) { fail("stopped"); return; }
      commit(move, true); $("[data-said]").textContent = "Bobby played " + sans[sans.length - 1];
    }, Math.max(0, 450 - (performance.now() - since)));
  }

  /* Controls */
  function start() { closeChoice(); moves = []; best = null; fresh = true; flip = set.side === "b"; step(false); }
  gate.addEventListener("click", function (e) { if (e.target.closest("[data-load]")) load(); });
  $("[data-new]").addEventListener("click", start);
  document.querySelectorAll("[data-side]").forEach(function (b) { b.addEventListener("click", function () { if (set.side !== b.dataset.side) { set.side = b.dataset.side; start(); } }); });
  $("[data-level]").addEventListener("change", function (e) { set.level = e.target.value; panel(); save(); });
  $("[data-time]").addEventListener("change", function (e) { set.time = e.target.value; save(); });
  $("[data-eval]").addEventListener("click", function () { set.show = !set.show; panel(); save(); });
  $("[data-flip]").addEventListener("click", function () { closeChoice(); flip = !flip; draw(); });
  $("[data-back]").addEventListener("click", function () { closeChoice(); do moves.pop(); while (moves.length && (moves.length % 2 === 0) !== (set.side === "w")); best = null; step(false); });
  $("[data-resign]").addEventListener("click", function () { closeChoice(); over_ = { win: set.side === "w" ? "b" : "w", why: "", resigned: true }; ask++; thinking = false; picked = ""; draw(); save(); });
  $("[data-copy]").addEventListener("click", function () {
    var b = this, res = !over_ ? "*" : !over_.win ? "1/2-1/2" : over_.win === "w" ? "1-0" : "0-1", bobby = "Bobby 0.1.0 (" + levels[set.level] + ")", d = new Date();
    var day = d.getFullYear() + "." + String(d.getMonth() + 1).padStart(2, "0") + "." + String(d.getDate()).padStart(2, "0");
    var text = '[Event "Game on Bobby\'s page"]\n[Site "https://pat-jane.github.io/Bobby/play/"]\n[Date "' + day + '"]\n[Round "-"]\n[White "' + (set.side === "w" ? "You" : bobby) + '"]\n[Black "' + (set.side === "w" ? bobby : "You") + '"]\n[Result "' + res + '"]\n\n' +
      sans.map(function (s, i) { return (i % 2 ? "" : i / 2 + 1 + ". ") + s; }).join(" ") + " " + res + "\n";
    var say = function (t) { b.textContent = t; setTimeout(function () { b.textContent = "Copy game"; }, 1600); };
    if (navigator.clipboard) navigator.clipboard.writeText(text).then(function () { say("Copied"); }, function () { say("Blocked"); }); else say("Blocked");
  });

  try {
    var old = JSON.parse(localStorage.getItem("bobby-game"));
    if (old) {
      if (old.set.side === "b" || old.set.side === "w") set.side = old.set.side;
      if (levels[old.set.level]) set.level = old.set.level;
      if (["300", "1000", "3000", "10000"].indexOf(old.set.time) >= 0) set.time = old.set.time;
      set.show = !!old.set.show; moves = old.moves; rebuild();
      list.slice(0, -1).forEach(function (p, i) { if (Rules.legal(p).indexOf(moves[i]) < 0) throw 0; });
      if (old.resigned && !over_) over_ = { win: set.side === "w" ? "b" : "w", why: "", resigned: true };
    }
  } catch (e) { moves = []; }
  if (!moves.length) rebuild();
  flip = set.side === "b"; draw();
})();
