/* The rules of chess for the page: legal moves, notation and the end of a game. No dependencies. */
(function (root) {
  "use strict";
  var START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
  var KNIGHT = [[1, 2], [2, 1], [2, -1], [1, -2], [-1, -2], [-2, -1], [-2, 1], [-1, 2]];
  var ROOK = [[1, 0], [-1, 0], [0, 1], [0, -1]], BISHOP = [[1, 1], [1, -1], [-1, 1], [-1, -1]], ALL = ROOK.concat(BISHOP);
  function name(f, r) { return "abcdefgh"[f] + (r + 1); }
  function isWhite(p) { return p < "a"; }

  /* A position: b is an array of 64 (a1 = 0), white to move, castling rights, en passant square, clocks */
  function parse(fen) {
    var part = fen.split(" "), b = new Array(64).fill("");
    part[0].split("/").forEach(function (row, i) {
      var f = 0;
      row.split("").forEach(function (ch) { if (/\d/.test(ch)) f += +ch; else b[(7 - i) * 8 + f++] = ch; });
    });
    return { b: b, w: part[1] === "w", castle: part[2] === "-" ? "" : part[2], ep: part[3] === "-" ? -1 : at(part[3]), half: +part[4] || 0, full: +part[5] || 1 };
  }
  function at(sq) { return "abcdefgh".indexOf(sq[0]) + (sq[1] - 1) * 8; }

  function attacked(b, sq, byWhite) {
    var f = sq & 7, r = sq >> 3;
    function is(x, y, kinds) {
      if (x < 0 || x > 7 || y < 0 || y > 7) return false;
      var p = b[y * 8 + x]; return p && isWhite(p) === byWhite && kinds.indexOf(p.toLowerCase()) >= 0;
    }
    var back = byWhite ? -1 : 1;
    if (is(f - 1, r + back, "p") || is(f + 1, r + back, "p")) return true;
    if (KNIGHT.some(function (d) { return is(f + d[0], r + d[1], "n"); })) return true;
    if (ALL.some(function (d) { return is(f + d[0], r + d[1], "k"); })) return true;
    return ALL.some(function (d, i) {
      for (var x = f + d[0], y = r + d[1]; x >= 0 && x < 8 && y >= 0 && y < 8; x += d[0], y += d[1])
        if (b[y * 8 + x]) return is(x, y, i < 4 ? "rq" : "bq");
      return false;
    });
  }
  function inCheck(p, white) { return attacked(p.b, p.b.indexOf(white ? "K" : "k"), !white); }

  /* In Chess960, castling is written as the king taking its own rook */
  function ownRook(p, from, to) { return p.b[from] === (p.w ? "K" : "k") && p.b[to] === (p.w ? "R" : "r"); }

  /* Plays a move given in coordinates, such as e2e4 or e7e8q. Returns a new position */
  function play(p, m) {
    var b = p.b.slice(), from = at(m), to = at(m.slice(2)), pc = b[from], kind = pc.toLowerCase(), take = !!b[to], ep = -1, castle = p.castle;
    b[from] = "";
    if (ownRook(p, from, to)) {
      var home = from & 56, rk = b[to]; b[to] = "";
      b[home + (to > from ? 6 : 2)] = pc; b[home + (to > from ? 5 : 3)] = rk;
      return { b: b, w: !p.w, castle: castle.replace(p.w ? /[A-Z]/g : /[a-z]/g, ""), ep: -1, half: p.half + 1, full: p.full + (p.w ? 0 : 1) };
    }
    if (kind === "p") {
      if (to === p.ep) { b[to + (p.w ? -8 : 8)] = ""; take = true; }
      if (Math.abs(to - from) === 16) ep = (from + to) / 2;
    }
    if (kind === "k" && Math.abs(to - from) === 2) {
      var short = to > from, rook = short ? to + 1 : to - 2;
      b[short ? to - 1 : to + 1] = b[rook]; b[rook] = "";
    }
    b[to] = m[4] ? (p.w ? m[4].toUpperCase() : m[4]) : pc;
    [["K", 4, 7], ["Q", 4, 0], ["k", 60, 63], ["q", 60, 56]].forEach(function (c) {
      if ([from, to].some(function (s) { return s === c[1] || s === c[2]; })) castle = castle.replace(c[0], "");
    });
    return { b: b, w: !p.w, castle: castle, ep: ep, half: take || kind === "p" ? 0 : p.half + 1, full: p.full + (p.w ? 0 : 1) };
  }

  function legal(p) {
    var out = [];
    function add(from, to) {
      var m = name(from & 7, from >> 3) + name(to & 7, to >> 3), q = play(p, m);
      if (inCheck(q, p.w)) return;
      if (p.b[from].toLowerCase() === "p" && (to > 55 || to < 8)) "qrbn".split("").forEach(function (x) { out.push(m + x); });
      else out.push(m);
    }
    p.b.forEach(function (pc, from) {
      if (!pc || isWhite(pc) !== p.w) return;
      var f = from & 7, r = from >> 3, kind = pc.toLowerCase();
      if (kind === "p") {
        var up = p.w ? 8 : -8;
        if (!p.b[from + up]) { add(from, from + up); if (r === (p.w ? 1 : 6) && !p.b[from + 2 * up]) add(from, from + 2 * up); }
        [-1, 1].forEach(function (d) {
          if (f + d < 0 || f + d > 7) return;
          var to = from + up + d; if (to === p.ep || (p.b[to] && isWhite(p.b[to]) !== p.w)) add(from, to);
        });
        return;
      }
      var far = "brq".indexOf(kind) >= 0;
      (kind === "n" ? KNIGHT : kind === "b" ? BISHOP : kind === "r" ? ROOK : ALL).forEach(function (d) {
        for (var x = f + d[0], y = r + d[1]; x >= 0 && x < 8 && y >= 0 && y < 8; x += d[0], y += d[1]) {
          var t = p.b[y * 8 + x];
          if (!t || isWhite(t) !== p.w) add(from, y * 8 + x);
          if (t || !far) break;
        }
      });
      if (kind === "k" && !attacked(p.b, from, !p.w)) {
        if (p.castle.indexOf(p.w ? "K" : "k") >= 0 && !p.b[from + 1] && !p.b[from + 2] && !attacked(p.b, from + 1, !p.w)) add(from, from + 2);
        if (p.castle.indexOf(p.w ? "Q" : "q") >= 0 && !p.b[from - 1] && !p.b[from - 2] && !p.b[from - 3] && !attacked(p.b, from - 1, !p.w)) add(from, from - 2);
      }
    });
    return out;
  }

  function san(p, m) {
    var from = at(m), to = at(m.slice(2)), kind = p.b[from].toUpperCase(), q = play(p, m), s;
    if (kind === "K" && (ownRook(p, from, to) || Math.abs(to - from) === 2)) s = to > from ? "O-O" : "O-O-O";
    else if (kind === "P") s = (m[0] !== m[2] ? m[0] + "x" : "") + m.slice(2, 4) + (m[4] ? "=" + m[4].toUpperCase() : "");
    else {
      var twins = legal(p).filter(function (o) { return o !== m && o.slice(2, 4) === m.slice(2, 4) && p.b[at(o)] === p.b[from]; }), own = "";
      if (twins.length) own = !twins.some(function (o) { return o[0] === m[0]; }) ? m[0] : !twins.some(function (o) { return o[1] === m[1]; }) ? m[1] : m.slice(0, 2);
      s = kind + own + (p.b[to] ? "x" : "") + m.slice(2, 4);
    }
    return s + (inCheck(q, q.w) ? (legal(q).length ? "+" : "#") : "");
  }

  /* A whole game in standard notation with move numbers, from its start and its moves in coordinates */
  function line(fen, moves) {
    var p = parse(fen);
    return moves.map(function (m, i) {
      var s = (p.w ? p.full + ". " : i ? "" : p.full + "... ") + san(p, m);
      p = play(p, m); return s;
    }).join(" ");
  }

  /* The same position for the rule of three: en passant counts only if a pawn can really take */
  function key(p) {
    var ep = p.ep >= 0 && legal(p).some(function (m) { return at(m.slice(2)) === p.ep && p.b[at(m)].toLowerCase() === "p"; });
    return p.b.join(",") + p.w + p.castle + (ep ? p.ep : "");
  }
  function bare(b) {
    var rest = b.map(function (pc, i) { return [pc.toLowerCase(), ((i & 7) + (i >> 3)) & 1]; }).filter(function (x) { return x[0] && x[0] !== "k"; });
    if (rest.length < 2) return !rest.length || "bn".indexOf(rest[0][0]) >= 0;
    return rest.every(function (x) { return x[0] === "b" && x[1] === rest[0][1]; });
  }
  /* The end of a game, or null. list: all positions from the start */
  function end(list) {
    var p = list[list.length - 1];
    if (!legal(p).length) return inCheck(p, p.w) ? { win: p.w ? "b" : "w", why: "checkmate" } : { win: "", why: "stalemate" };
    if (bare(p.b)) return { win: "", why: "not enough pieces to mate" };
    if (p.half >= 100) return { win: "", why: "fifty moves without a capture or pawn move" };
    if (p.half >= 8) { var k = key(p); if (list.filter(function (q) { return key(q) === k; }).length >= 3) return { win: "", why: "the same position three times" }; }
    return null;
  }
  /* For the drawing in board.js: { e1: "K", ... } */
  function squares(p) { var o = {}; p.b.forEach(function (pc, i) { if (pc) o[name(i & 7, i >> 3)] = pc; }); return o; }

  root.Rules = { START: START, parse: parse, play: play, legal: legal, san: san, line: line, end: end, inCheck: inCheck, squares: squares };
})(typeof window === "undefined" ? module.exports : window);
