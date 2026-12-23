const test = require("node:test"), assert = require("node:assert");
const {squares, changed, readScene} = require("./c3x_story.js");
const START = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1", E4 = "rnbqkbnr/pppppppp/8/8/4P3/8/PPPP1PPP/RNBQKBNR b KQkq - 0 1";

test("a1 is dark and h1 light from either side", () => {
  const white = squares(START, false), black = squares(START, true);
  assert.equal(white.length, 64);
  assert.deepEqual([white[56], white[63]], [{piece: "R", dark: true}, {piece: "R", dark: false}]);
  assert.deepEqual([black[7], black[0]], [{piece: "R", dark: true}, {piece: "R", dark: false}]);
});
test("the squares of the last move are marked", () => {
  assert.deepEqual([...changed(START, E4, false)], [36, 52]);
  assert.deepEqual([...changed(START, E4, true)], [11, 27]);
  assert.equal(changed(null, E4, false).size, 0);
});
test("scene text is split without interpreting markup", () => {
  const {title, parts} = readScene("### 6...Bxd1 — 실수\n\n그러나 **Bxf7+**가 <b>있습니다</b>.");
  assert.equal(title, "6...Bxd1 — 실수");
  assert.deepEqual(parts.map((p) => p.bold), [false, true, false]);
  assert.equal(parts[2].words, "가 <b>있습니다</b>.");
});
