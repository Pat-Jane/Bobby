// Perft counts and game endings for the rules in site/play/rules.js: node web/rules-test.cjs
const { Rules: R } = require("../site/play/rules.js");
const perft = (p, d) => d === 0 ? 1 : R.legal(p).reduce((n, m) => n + perft(R.play(p, m), d - 1), 0);
let bad = 0;
const is = (what, got, want) => { if (got !== want) { bad++; console.error(what, "is", got, "not", want); } };
for (const [fen, d, n] of [
  [R.START, 4, 197281],
  ["r3k2r/p1ppqpb1/bn2pnp1/3PN3/1p2P3/2N2Q1p/PPPBBPPP/R3K2R w KQkq - 0 1", 3, 97862],
  ["8/2p5/3p4/KP5r/1R3p1k/8/4P1P1/8 w - - 0 1", 5, 674624],
  ["r3k2r/Pppp1ppp/1b3nbN/nP6/BBP1P3/q4N2/Pp1P2PP/R2Q1RK1 w kq - 0 1", 4, 422333],
  ["rnbq1k1r/pp1Pbppp/2p5/8/2B5/8/PPP1NnPP/RNBQK2R w KQ - 1 8", 3, 62379],
]) is(fen, perft(R.parse(fen), d), n);
const game = (moves, fen) => moves.split(" ").filter(Boolean).reduce((l, m) => l.concat(R.play(l[l.length - 1], m)), [R.parse(fen || R.START)]);
const why = (l) => (R.end(l) || {}).why;
is("mate", why(game("f2f3 e7e5 g2g4 d8h4")), "checkmate");
is("stalemate", why(game("", "7k/5Q2/6K1/8/8/8/8/8 b - - 0 1")), "stalemate");
is("bare", why(game("", "8/8/4k3/8/8/3NK3/8/8 w - - 0 1")), "not enough pieces to mate");
is("three", why(game("g1f3 g8f6 f3g1 f6g8 g1f3 g8f6 f3g1 f6g8")), "the same position three times");
is("two", why(game("g1f3 g8f6 f3g1 f6g8")), undefined);
is("fifty", why(game("e1e2", "8/8/4k3/8/8/8/3R4/4K3 w - - 99 80")), "fifty moves without a capture or pawn move");
const san = (fen, m) => R.san(R.parse(fen), m);
is("file", san("4k3/8/8/8/8/8/8/R3K2R w KQ - 0 1", "e1g1"), "O-O");
is("twins", san("4k3/8/8/8/8/8/4K3/R6R w - - 0 1", "a1d1"), "Rad1");
is("promotion", san("7k/P7/8/8/8/8/8/K7 w - - 0 1", "a7a8q"), "a8=Q+");
is("en passant", san("4k3/8/8/3pP3/8/8/8/4K3 w - d6 0 1", "e5d6"), "exd6");
is("Chess960 castling", R.line("7k/8/8/8/8/8/8/1R2KR2 w FB - 0 1", ["e1f1", "h8h7", "f1e1"]), "1. O-O Kh7 2. Rfe1");
is("Chess960 long castling", R.line("4k3/8/8/8/8/8/8/1RK5 w B - 0 7", ["c1b1", "e8e7", "d1d2"]), "7. O-O-O Ke7 8. Rd2");
if (bad) process.exit(1); console.log("passed");
