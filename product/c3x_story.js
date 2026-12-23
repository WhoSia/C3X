"use strict";
// Text and positions come from the server; this file only shows them.
const GLYPHS = {k: "♚", q: "♛", r: "♜", b: "♝", n: "♞", p: "♟", K: "♚", Q: "♛", R: "♜", B: "♝", N: "♞", P: "♟"};
const ERRORS = {
  REASON_ENGINE_CANNOT_BLOCK: "이 기능에는 build_castling_engine.py로 만든 Stockfish 16이 필요합니다. 서버를 --reason-engine과 함께 켜 주세요.",
  STORY_PGN: "표준 시작 국면에서 시작하는 기보 하나를 넣어 주세요.",
};

function squares(fen, flipped) {
  const rows = fen.split(" ")[0].split("/").map((row) => row.replace(/\d/g, (n) => ".".repeat(Number(n))));
  const cells = [...rows.join("")].map((piece, i) => ({piece, dark: (Math.floor(i / 8) + i) % 2 === 1}));
  return flipped ? cells.reverse() : cells;
}

function changed(before, after, flipped) {
  if (!before) return new Set();
  const a = squares(before, flipped), b = squares(after, flipped);
  return new Set(b.map((cell, i) => (cell.piece !== a[i].piece ? i : -1)).filter((i) => i >= 0));
}

// "### 20...Nxe7 — 실수\n\nbody with **bold**" -> {title, parts}
function readScene(text) {
  const [head, ...rest] = text.split("\n\n");
  const parts = rest.join("\n\n").split("**").map((words, i) => ({words, bold: i % 2 === 1}));
  return {title: head.replace(/^#+\s*/, ""), parts};
}

function drawBoard(root, frames, index, flipped) {
  const marks = changed(index ? frames[index - 1].fen : null, frames[index].fen, flipped);
  root.replaceChildren(...squares(frames[index].fen, flipped).map((cell, i) => {
    const el = document.createElement("div");
    el.className = `sq ${cell.dark ? "dark" : "light"}${marks.has(i) ? " last" : ""}${/[A-Z]/.test(cell.piece) ? " white" : ""}`;
    el.textContent = GLYPHS[cell.piece] || "";
    return el;
  }));
}

function lineButtons(label, frames, show) {
  const box = document.createElement("div");
  const name = document.createElement("div");
  name.className = "muted";
  name.textContent = label;
  const moves = document.createElement("div");
  moves.className = "moves";
  frames.forEach((frame, i) => {
    const button = document.createElement("button");
    button.textContent = i ? frame.san : "직전";
    button.addEventListener("click", () => show(frames, i, button));
    moves.append(button);
  });
  box.append(name, moves);
  return box;
}

function sceneView(scene) {
  const section = document.createElement("section");
  section.className = "panel scene";
  const left = document.createElement("div"), right = document.createElement("div");
  const board = document.createElement("div");
  board.className = "board";
  board.setAttribute("aria-label", "체스판");
  const flipped = scene.side === "흑";
  const show = (frames, i, button) => {
    drawBoard(board, frames, i, flipped);
    section.querySelectorAll(".moves button").forEach((b) => b.setAttribute("aria-current", String(b === button)));
  };
  const {title, parts} = readScene(scene.text);
  const heading = document.createElement("h2");
  heading.textContent = title;
  const body = document.createElement("p");
  parts.forEach(({words, bold}) => {
    const el = document.createElement(bold ? "strong" : "span");
    el.textContent = words;
    body.append(el);
  });
  left.append(board);
  right.append(heading, body, lineButtons("둔 수 다음", scene.frames, show));
  if (scene.kind === "MISTAKE" || scene.kind === "INACCURACY") right.append(lineButtons("더 나은 수 다음", scene.other_frames, show));
  section.append(left, right);
  show(scene.frames, 1, section.querySelectorAll(".moves button")[1]);
  return section;
}

function storyView(report) {
  const intro = document.createElement("section");
  intro.className = "panel";
  const heading = document.createElement("h2"), text = document.createElement("p");
  heading.textContent = report.title;
  text.textContent = report.summary.replaceAll("**", "");
  intro.append(heading, text);
  return [intro, ...report.scenes.map(sceneView)];
}

async function run() {
  const button = document.getElementById("run"), status = document.getElementById("status");
  button.disabled = true;
  status.textContent = "읽는 중입니다. 창을 닫지 마세요.";
  try {
    const response = await fetch("/api/story", {method: "POST", headers: {"Content-Type": "application/json"}, body: JSON.stringify({pgn: document.getElementById("pgn").value})});
    const report = await response.json();
    if (!response.ok) throw new Error(ERRORS[report.error] || `해설을 만들지 못했습니다(${report.error}).`);
    document.getElementById("story").replaceChildren(...storyView(report));
    status.textContent = `장면 ${report.scenes.length}개를 골랐습니다.`;
  } catch (error) {
    status.textContent = error.message;
  } finally {
    button.disabled = false;
  }
}

if (typeof document !== "undefined") document.getElementById("run").addEventListener("click", run);
if (typeof module !== "undefined") module.exports = {squares, changed, readScene};
