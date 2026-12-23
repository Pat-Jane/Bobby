// Runs the web build in Node: node web/test.cjs FOLDER NETWORK_FILE BENCH
// The bench has to match the other builds, and a game has to go on after it.
const fs = require("fs"), path = require("path");
const [folder, net, bench] = process.argv.slice(2);
(async () => {
  let lines = [];
  const engine = await require(path.resolve(folder, "bobby.js"))({ print: (l) => lines.push(l), printErr: (l) => lines.push(l) });
  engine.FS.writeFile(path.basename(net), fs.readFileSync(net));
  engine.ccall("bobby_start");
  engine.FS.unlink(path.basename(net));
  const send = (text) => { lines = []; engine.ccall("bobby_command", null, ["string"], [text]); return lines; };
  const fail = (why) => { console.error(why, lines.slice(-10)); process.exit(1); };
  if (!send("uci").includes("uciok")) fail("no uciok");
  if (!send("position startpos moves e2e4\ngo movetime 200").some((l) => /^bestmove [a-h]/.test(l))) fail("no move");
  if (!send("setoption name UCI_LimitStrength value true\nsetoption name UCI_Elo value 1320\ngo movetime 50").some((l) => /^bestmove/.test(l))) fail("no weak move");
  send("setoption name UCI_LimitStrength value false\nucinewgame");
  const out = send("bench"), nodes = (out.find((l) => l.startsWith("Nodes searched")) || "").split(":")[1];
  console.log(out.slice(-3).join("\n"), "\nmemory", Math.round(engine.HEAP8 ? engine.HEAP8.length / 2 ** 20 : 0), "MB");
  if (+nodes !== +bench) fail(`bench is ${nodes}, not ${bench}`);
  if (!send("position startpos\ngo nodes 5000").some((l) => /^bestmove/.test(l))) fail("no move after the bench");
  console.log("passed");
})();
