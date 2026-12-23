/* The board: positions, moves and a drawing of them. The analysis and the match games share it. */
(function () {
  "use strict";
  var PIECES = {"p":"M256 92C302 92 336 126 336 170C336 214 302 248 256 248C210 248 176 214 176 170C176 126 210 92 256 92ZM204 266C236 284 276 284 308 266C334 296 346 330 350 372C351 384 344 392 332 392H180C168 392 161 384 162 372C166 330 178 296 204 266ZM176 410H336C368 410 392 430 398 458C401 472 392 482 378 482H134C120 482 111 472 114 458C120 430 144 410 176 410Z","r":"M128 96C128 86 135 78 146 78H184C195 78 202 86 202 96V124H232V96C232 86 239 78 250 78H262C273 78 280 86 280 96V124H310V96C310 86 317 78 328 78H366C377 78 384 86 384 96V176C384 194 372 206 354 206H158C140 206 128 194 128 176ZM176 224H336C340 280 346 330 356 374C358 384 352 392 342 392H170C160 392 154 384 156 374C166 330 172 280 176 224ZM166 410H346C378 410 402 430 408 458C411 472 402 482 388 482H124C110 482 101 472 104 458C110 430 134 410 166 410Z","b":"M256 42C276 42 290 56 290 74C290 86 284 96 274 102C318 136 352 186 352 240C352 262 348 280 340 296L262 218C255 211 244 211 237 218C230 225 230 236 237 243L318 324C302 336 282 342 256 342C196 342 160 300 160 240C160 186 194 136 238 102C228 96 222 86 222 74C222 56 236 42 256 42ZM190 344C230 366 282 366 322 344C330 354 336 364 340 374C344 384 338 392 328 392H184C174 392 168 384 172 374C176 364 182 354 190 344ZM166 410H346C378 410 402 430 408 458C411 472 402 482 388 482H124C110 482 101 472 104 458C110 430 134 410 166 410Z","q":"M256 52C276 52 292 68 292 88C292 102 284 114 272 120L318 236L388 142C380 136 376 126 376 116C376 98 390 84 408 84C426 84 440 98 440 116C440 133 427 147 411 148L372 318C310 292 202 292 140 318L101 148C85 147 72 133 72 116C72 98 86 84 104 84C122 84 136 98 136 116C136 126 132 136 124 142L194 236L240 120C228 114 220 102 220 88C220 68 236 52 256 52ZM144 338C206 312 306 312 368 338L360 376C358 386 350 392 340 392H172C162 392 154 386 152 376ZM158 410H354C386 410 410 430 416 458C419 472 410 482 396 482H116C102 482 93 472 96 458C102 430 126 410 158 410Z","k":"M240 34H272C278 34 282 38 282 44V70H308C314 70 318 74 318 80V104C318 110 314 114 308 114H282V146H230V114H204C198 114 194 110 194 104V80C194 74 198 70 204 70H230V44C230 38 234 34 240 34ZM256 200C276 164 312 146 350 150C402 156 434 198 426 248C422 276 406 300 384 322C312 296 200 296 128 322C106 300 90 276 86 248C78 198 110 156 162 150C200 146 236 164 256 200ZM142 340C208 316 304 316 370 340L362 376C360 386 352 392 342 392H170C160 392 152 386 150 376ZM158 410H354C386 410 410 430 416 458C419 472 410 482 396 482H116C102 482 93 472 96 458C102 430 126 410 158 410Z","n":"M206 28C222 66 250 88 290 102C366 128 430 178 458 240C476 284 452 322 408 322C366 322 342 290 300 290C254 290 228 320 219 362C212 396 216 424 226 452C230 466 222 478 208 478H110C90 478 78 466 74 446C54 324 70 204 146 112C168 84 192 60 206 28ZM306 338C346 338 382 356 406 384C428 410 438 434 440 452C442 468 430 478 414 478H284C270 478 262 470 260 458C254 430 252 408 258 384C264 356 282 338 306 338Z"};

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
  /* A move in coordinates. Castling is a king move of two squares, or in Chess960 the king taking its own rook */
  function apply(b, m) {
    var from = m.slice(0, 2), to = m.slice(2, 4), p = b[from], kind = p.toLowerCase(), rank = from[1];
    var own = b[to] && (b[to] < "a") === (p < "a");
    if (kind === "k" && (own || Math.abs(from.charCodeAt(0) - to.charCodeAt(0)) === 2)) {
      var short = to > from, rook = own ? to : (short ? "h" : "a") + rank, r = b[rook];
      delete b[from]; delete b[rook];
      b[(short ? "g" : "c") + rank] = p; b[(short ? "f" : "d") + rank] = r;
      return;
    }
    if (kind === "p" && from[0] !== to[0] && !b[to]) delete b[to[0] + rank];
    b[to] = m[4] ? (p === "P" ? m[4].toUpperCase() : m[4]) : p;
    delete b[from];
  }
  function xy(sq, flip) { var x = "abcdefgh".indexOf(sq[0]) * 100, y = (8 - sq[1]) * 100; return flip ? [700 - x, 700 - y] : [x, y]; }
  function piece(p) {
    return '<path transform="translate(9 8) scale(.162)" d="' + PIECES[p.toLowerCase()] + '" ' +
      (p < "a" ? 'fill="#f2f0ea"' : 'fill="#080807" stroke="#f2f0ea" stroke-opacity=".8" stroke-width="13" stroke-linejoin="round"') + "/>";
  }

  /* o: { lit: a move whose squares light up, arrow: a move to point at, label, flip: seen from Black's side } */
  function svg(b, o) {
    var s = "", lit = o.lit || "";
    for (var r = 0; r < 8; r++) for (var f = 0; f < 8; f++) {
      var sq = o.flip ? "hgfedcba"[f] + (r + 1) : "abcdefgh"[f] + (8 - r), dark = (r + f) & 1, on = lit.slice(0, 2) === sq || lit.slice(2, 4) === sq;
      s += '<rect x="' + f * 100 + '" y="' + r * 100 + '" width="100" height="100" fill="' + (on ? (dark ? "#55554f" : "#6b6b63") : dark ? "#1b1b19" : "#393935") + '"/>';
      if (f === 0) s += '<text x="6" y="' + (r * 100 + 20) + '" class="co">' + sq[1] + "</text>";
      if (r === 7) s += '<text x="' + (f * 100 + 86) + '" y="793" class="co">' + sq[0] + "</text>";
    }
    Object.keys(b).forEach(function (sq) {
      var c = xy(sq, o.flip);
      s += '<g transform="translate(' + c[0] + " " + c[1] + ')"><g data-piece="' + sq + '">' + piece(b[sq]) + "</g></g>";
    });
    if (o.arrow) {
      var a = xy(o.arrow.slice(0, 2), o.flip), z = xy(o.arrow.slice(2, 4), o.flip), dx = z[0] - a[0], dy = z[1] - a[1], len = Math.hypot(dx, dy), ux = dx / len, uy = dy / len;
      var x1 = a[0] + 50 + ux * 40, y1 = a[1] + 50 + uy * 40, x2 = z[0] + 50 - ux * 10, y2 = z[1] + 50 - uy * 10;
      s += '<g stroke="#080807" stroke-width="13" fill="none"><path d="M' + x1 + " " + y1 + "L" + x2 + " " + y2 + '"/></g>';
      s += '<path d="M' + x1 + " " + y1 + "L" + (x2 - ux * 14) + " " + (y2 - uy * 14) + '" stroke="#f2f0ea" stroke-width="6" fill="none"/>';
      s += '<path d="M' + x2 + " " + y2 + "L" + (x2 - ux * 26 - uy * 13) + " " + (y2 - uy * 26 + ux * 13) + "L" + (x2 - ux * 26 + uy * 13) + " " + (y2 - uy * 26 - ux * 13) + 'Z" fill="#f2f0ea" stroke="#080807" stroke-width="3"/>';
    }
    return '<svg viewBox="0 0 800 800" role="img" aria-label="' + o.label + '"><style>.co{font:400 15px "IBM Plex Mono",monospace;fill:rgba(242,240,234,.38)}</style>' + s + "</svg>";
  }

  window.Board = { parse: parse, apply: apply, svg: svg, piece: piece, xy: xy };
})();
