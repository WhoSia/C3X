"use strict";
/* C3X P3: all visible chess data and decision scores come from the local API. */
const $ = id => document.getElementById(id);
const PIECES = {"K":"♔","Q":"♕","R":"♖","B":"♗","N":"♘","P":"♙",
                "k":"♚","q":"♛","r":"♜","b":"♝","n":"♞","p":"♟"};
const INITIAL = "rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1";
const CONCEPT_LABELS = {
  own_material_advantage_simple_piece_values_cp:"단순 기물 가치 차이",
  own_passed_pawn_squares:"패스폰 위치",
  own_pawn_island_count:"폰 섬 수",
  enemy_nonking_occupied_squares_attacked_by_own_pieces:"공격 그래프상 공격받는 상대 기물",
  own_nonking_pieces_attacked_but_not_defended_in_attack_graph:"공격받지만 방어가 확인되지 않는 우리 기물",
  own_king_adjacent_squares_attacked_by_enemy:"상대가 공격하는 킹 주변 칸",
  opponent_legal_response_count_after_move:"상대의 즉시 합법 응수 수"
};
const PIECE_NAMES_KO={p:"폰",n:"나이트",b:"비숍",r:"룩",q:"퀸",k:"킹"};
const CONCEPT_LIMITS = {
  own_material_advantage_simple_piece_values_cp:"고정 기물값의 합이며 위치적 보상이나 실제 엔진 평가값은 아닙니다.",
  own_passed_pawn_squares:"적 폰의 전방·인접 파일만 검사하며 실제 전진 가능성이나 지원 여부는 평가하지 않습니다.",
  own_pawn_island_count:"폰이 놓인 파일의 연결 그룹 수이며 그 자체로 약점의 크기를 뜻하지 않습니다.",
  enemy_nonking_occupied_squares_attacked_by_own_pieces:"공격 그래프 지표로, 핀 된 기물의 공격도 포함할 수 있어 합법적 포획을 보장하지 않습니다.",
  own_nonking_pieces_attacked_but_not_defended_in_attack_graph:"공격 그래프에서 방어가 확인되지 않는다는 뜻이지, 기물이 실제로 잡힌다는 뜻은 아닙니다.",
  own_king_adjacent_squares_attacked_by_enemy:"킹 주변 인접 칸의 공격 여부이며 Stockfish의 내부 킹 안전 평가값은 아닙니다.",
  opponent_legal_response_count_after_move:"응수 수는 선택지의 개수이지, 응수의 질이나 후보수의 우열을 뜻하지 않습니다."
};
function conceptValue(name,value){
  if(Array.isArray(value)){
    if(!value.length)return "없음";
    if(name==="enemy_nonking_occupied_squares_attacked_by_own_pieces"||
       name==="own_nonking_pieces_attacked_but_not_defended_in_attack_graph"){
      return value.map(token=>{
        const [square,symbol]=token.split(":");
        const side=symbol===symbol.toUpperCase()?"백":"흑";
        return square+"의 "+side+" "+(PIECE_NAMES_KO[symbol.toLowerCase()]||symbol);
      }).join(", ");
    }
    return value.join(", ");
  }
  if(name==="own_material_advantage_simple_piece_values_cp")return value+" cp";
  if(name==="own_pawn_island_count"||name==="opponent_legal_response_count_after_move")return value+"개";
  return String(value);
}
let legal = [], currentFen = INITIAL, origin = null, selected = {a:"",b:""}, latest = null, latestStrategy = null;
let currentHistory=null, ready=false, revision=0, busy=false;
let pgnPositions=[];

function status(text) { $("status").textContent = text; }
async function post(path, payload) {
  const res = await fetch(path, {method:"POST",
    headers:{"Content-Type":"application/json"},
    body:JSON.stringify(payload)});
  let body;
  try { body = await res.json(); } catch (_) {throw Error("서버의 JSON 응답을 해석할 수 없습니다.");}
  if(!res.ok) throw Error(body.error || "서버 오류: "+res.status);
  return body;
}
function parseFenBoard(fen) {
  const parts = fen.split(" ");
  if (parts.length < 2) throw Error("FEN 형식이 올바르지 않습니다.");
  const ranks = parts[0].split("/");
  if(ranks.length !== 8) throw Error("체스판 FEN의 행 수가 8이 아닙니다.");
  return ranks.map(line=>{
    let out=[];
    for(const c of line) {
      if(/[1-8]/.test(c)) for(let k=0;k<Number(c);k++) out.push("");
      else if(Object.hasOwn(PIECES,c)) out.push(c);
      else throw Error("FEN에 알 수 없는 기물 기호가 있습니다.");
    }
    if(out.length !== 8) throw Error("FEN의 각 행은 정확히 8칸이어야 합니다.");
    return out;
  });
}
function boardDraw(fen) {
  const ranks=parseFenBoard(fen), el=$("board"); el.replaceChildren();
  for(let r=0;r<8;r++)for(let f=0;f<8;f++){
    const sq=String.fromCharCode(97+f)+(8-r);
    const b=document.createElement("button");
    b.type="button";
    b.className="square "+((r+f)%2?"dark":"light");
    const piece=ranks[r][f];
    b.textContent=piece?PIECES[piece]:"";
    b.title=sq+(piece?" · "+piece:"");
    b.setAttribute("aria-label",sq+(piece?" 기물 "+piece:" 비어 있음"));
    if(sq===origin)b.classList.add("origin");
    if(selected.a.startsWith(sq))b.classList.add("pick-a");
    if(selected.b.startsWith(sq))b.classList.add("pick-b");
    b.addEventListener("click",()=>squareClick(sq));
    el.append(b);
  }
}
function activeTarget() {
  return document.querySelector('input[name="target"]:checked')?.value || "a";
}
function squareClick(sq) {
  if(!ready||busy)return;
  if(!origin) {
    if(!legal.some(x=>x.uci.startsWith(sq))) {
      status("이 칸에서 둘 수 있는 합법 수가 없습니다."); return;
    }
    origin=sq; boardDraw(currentFen);status("도착 칸을 고르세요: "+sq);
    return;
  }
  const possible=legal.filter(x=>x.uci.slice(0,2)===origin &&
                                  x.uci.slice(2,4)===sq);
  if(possible.length) {
    const chosen=possible.find(x=>x.uci.endsWith("q")) || possible[0];
    const target=activeTarget();selected[target]=chosen.uci;
    $(target==="a"?"moveA":"moveB").value=chosen.uci;
    status("후보 "+target.toUpperCase()+": "+chosen.san+" ("+chosen.uci+")");
  } else status("합법 수가 아닙니다. 다시 출발 칸부터 선택하세요.");
  origin=null;boardDraw(currentFen);checkReady();
}
function checkReady() {
  $("analyze").disabled=!(ready && !busy && selected.a && selected.b && selected.a!==selected.b);
  $("scoutRival").disabled=!(ready && !busy && selected.a);
  $("analysisProfile").disabled=busy;
  $("pgnInput").disabled=busy;
  $("importPgn").disabled=busy;
  $("pgnMove").disabled=busy||pgnPositions.length===0;
  $("loadPgnMove").disabled=busy||!$("pgnMove").value;
  $("strategy").disabled=$("analyze").disabled;
  $("mirror").disabled=$("analyze").disabled||currentHistory!==null;
  $("moveA").disabled=$("moveB").disabled=!ready||busy;
}
function selectMenu(id, target) {
  const el=$(id);el.replaceChildren();
  const placeholder=document.createElement("option");
  placeholder.value=""; placeholder.textContent="후보 수를 선택하세요";el.append(placeholder);
  for(const {uci,san} of legal) {
    const opt=document.createElement("option");opt.value=uci;opt.textContent=san+" · "+uci;el.append(opt);
  }
  el.value="";
  el.onchange=()=>{
    selected[target]=el.value;
    if(target==="a"){
      selected.b="";$("moveB").value="";
      $("rivalStatus").textContent="후보 A가 바뀌었습니다. 이전 대안은 초기화했습니다. 필요하면 새 엔진 대안을 찾으세요.";
    }
    origin=null;boardDraw(currentFen);checkReady();
  };
}
function invalidatePosition(){
  revision++;ready=false;latest=null;latestStrategy=null;legal=[];origin=null;
  $("results").classList.add("hidden");$("empty").classList.remove("hidden");
  $("strategyExport").disabled=true;$("historyScope").textContent="입력 확인 필요";
  checkReady();
}
async function loadFen(preselectedPlayedUci=null) {
  invalidatePosition();
  const token=revision;
  status("FEN과 합법 수를 확인하는 중입니다.");
  const raw=$("history").value.trim();
  const history=raw?raw.split(/\s+/):null;
  try {
    const payload={fen:$("fen").value.trim()};
    if(history!==null)payload.history=history;
    const result=await post("/api/legal",payload);
    if(token!==revision)return;
    if(result.history_ply_count!==(history?.length||0))throw Error("대국 이력 검증 불일치");
    currentFen=result.fen;$("fen").value=result.fen;legal=result.legal_moves;
    currentHistory=history;ready=true;
    $("historyScope").textContent=history===null?"대국 이력 미제공 — 이전 반복은 확인할 수 없음":history.length+"개 반수 이력 검증 완료";
    origin=null;selected={a:"",b:""};latest=null;latestStrategy=null;
    $("strategyExport").disabled=true;
    $("strategyResult").classList.add("hidden");$("strategyResult").replaceChildren();
    $("mirrorResult").classList.add("hidden");$("mirrorResult").replaceChildren();
    selectMenu("moveA","a"); selectMenu("moveB","b");
    if(preselectedPlayedUci!==null){
      const played=legal.find(x=>x.uci===preselectedPlayedUci);
      if(!played)throw Error("기보의 실제 수가 현재 국면의 합법 수와 일치하지 않습니다.");
      selected.a=played.uci;$("moveA").value=played.uci;
      $("rivalStatus").textContent="기보의 실제 대국 수 "+played.san+"를 후보 A로 지정했습니다.";
    }else{
      $("rivalStatus").textContent="후보 A와 B를 선택하거나 후보 A의 엔진 대안을 찾으세요.";
    }
    boardDraw(currentFen);
    $("results").classList.add("hidden");$("empty").classList.remove("hidden");
    status(legal.length+"개 합법 수 · "+(result.turn==="white"?"백":"흑")+" 차례");
  } catch(err) { if(token===revision)status("국면 오류: "+err.message); }
  finally{if(token===revision)checkReady();}
}
async function importPGN() {
  const pgn=$("pgnInput").value;
  if(!pgn.trim()){status("먼저 PGN 기보를 입력하세요.");return;}
  invalidatePosition();
  pgnPositions=[];
  $("pgnMove").replaceChildren();
  $("pgnMove").disabled=true;$("loadPgnMove").disabled=true;
  $("pgnStatus").textContent="PGN의 주 수순과 모든 합법 수를 검증하는 중입니다.";
  const token=revision;busy=true;checkReady();
  try{
    const data=await post("/api/pgn",{pgn});
    if(token!==revision)return;
    if(data.schema!=="c3x-pgn-mainline-import-v1"||!Array.isArray(data.positions)||!data.positions.length)
      throw Error("PGN 응답 스키마가 올바르지 않습니다.");
    pgnPositions=data.positions;
    const header=[data.headers?.White,data.headers?.Black].filter(Boolean).join(" vs ");
    const option=document.createElement("option");
    option.value="";option.textContent="해설할 수를 선택하세요";$("pgnMove").append(option);
    for(let i=0;i<pgnPositions.length;i++){
      const move=pgnPositions[i],opt=document.createElement("option");
      opt.value=String(i);opt.textContent=move.display_label+" · "+move.ply+"번째 반수";
      $("pgnMove").append(opt);
    }
    $("pgnMove").disabled=false;
    $("pgnStatus").textContent=(header?header+" · ":"")+data.ply_count+
      "개 반수 확인. 주 수순만 불러왔으며 과거 수순을 보존합니다.";
    $("loadPgnMove").disabled=true;
    status("PGN을 읽었습니다. 해설할 수를 선택하세요.");
  }catch(err){
    if(token===revision)$("pgnStatus").textContent="PGN 불러오기 실패: "+err.message;
    if(token===revision)status("PGN 검증 실패: "+err.message);
  }finally{busy=false;checkReady();}
}
async function loadPGNMove(){
  if(busy)return;
  const index=Number($("pgnMove").value);
  if(!Number.isInteger(index)||index<0||index>=pgnPositions.length){
    status("PGN에서 해설할 수를 선택하세요.");return;
  }
  const move=pgnPositions[index];
  $("fen").value=move.fen_before;
  $("history").value=move.history_uci.join(" ");
  await loadFen(move.played_uci);
  if(ready)status("기보 "+move.display_label+"의 직전 국면을 불러왔습니다. 후보 B를 선택하거나 엔진 대안을 찾으세요.");
}
async function scoutRival(){
  if(!ready||busy||!selected.a)return;
  const token=revision,fen=currentFen,played=selected.a,history=currentHistory;
  busy=true;checkReady();status("후보 A와 다른 원본 Stockfish 대안을 깊이 9에서 찾는 중입니다.");
  try{
    const payload={fen,played_uci:played};
    if(history!==null)payload.history=history.slice();
    const data=await post("/api/rival",payload);
    if(token!==revision||fen!==currentFen||played!==selected.a)
      throw Error("검색 중 국면 또는 후보 A가 변경되었습니다.");
    if(data.schema!=="c3x-distinct-rival-scout-v1"||data.played_uci!==played||
       !data.rival||data.rival.uci===played||!legal.some(x=>x.uci===data.rival.uci))
      throw Error("엔진 대안의 합법성 또는 출처 검증에 실패했습니다.");
    selected.b=data.rival.uci;$("moveB").value=data.rival.uci;
    $("rivalStatus").textContent="후보 B: "+data.rival.san+" · MultiPV 순위 "+data.rival.rank+
      " · 깊이 "+data.depth+" · 점수(수 두는 쪽 기준) "+(data.rival.score_cp===null?"메이트":data.rival.score_cp+" cp")+
      ". 상위 3개 안의 첫 별도 후보이며 전역 최선 증명은 아닙니다.";
    status("별도 엔진 대안을 후보 B로 지정했습니다.");
  }catch(err){if(token===revision)status("엔진 대안 검색 실패: "+err.message);}
  finally{busy=false;checkReady();}
}
function makeCell(text) {
  const td=document.createElement("td");td.textContent=String(text);return td;
}
function vstr(v) {return v===null||v===undefined?"메이트/미정":String(v);}
function appendText(parent,tag,content) {
  const el=document.createElement(tag);el.textContent=content;parent.append(el);return el;
}
function render(r) {
  latest=r;
  latestStrategy=null;
  $("strategyExport").disabled=true;
  $("strategyResult").classList.add("hidden");$("strategyResult").replaceChildren();
  $("empty").classList.add("hidden");$("results").classList.remove("hidden");
  const e=r.engine_report, c=r.concept_report, roots=e.root_candidates;
  const provenance=e.engine_provenance;
  const scope=$("evaluationProvenance");
  scope.textContent=provenance?
    "평가 방식: "+provenance.evaluation_mode+" · "+provenance.engine_name+
    " · "+provenance.threads+" thread · "+provenance.hash_mib+" MiB · 실행 파일 SHA-256: "+provenance.engine_binary_sha256+
    (provenance.nnue_sha256?" · NNUE SHA-256: "+provenance.nnue_sha256:"")+
    " · 파일 식별 정보이며 소스 빌드 인증은 아님":
    "평가 방식과 실행 파일 출처를 확인할 수 없습니다.";
  scope.textContent+=" · 분석 프로필: "+(e.depth_stability?.profile==="audit"?"심층 8/10/14/18/22":"빠른 예비 8/10");

  $("historyResult").textContent=e.input_history_scope==="PROVIDED_MOVE_STACK"?
    e.input_history_ply_count+"개 반수 이력 사용. "+roots.filter(x=>x.facts.threefold_position_after_move).map(x=>x.facts.san+" 이후 동일 국면 세 번째 도달 (무승부 청구 관련, 자동 종료 아님).").join(" "):
    "대국 이력 미제공: 과거 반복에 의한 무승부 권리는 확인할 수 없습니다.";
  $("compareTitle").textContent=roots.map((x,i)=>(i?"B: ":"A: ")+x.facts.san+" ("+x.move_uci+")").join("   /   ");
  const gaps=e.candidate_A_minus_B_cp_by_depth_or_null;
  $("gap8").textContent=vstr(gaps["8"])+(gaps["8"]==null?"":" cp");
  $("gap10").textContent=vstr(gaps["10"])+(gaps["10"]==null?"":" cp");
  const stable=e.depth_stability;
  const reasonLabels={INCOMPLETE:"깊이 미완료",BOUND_ONLY:"상·하한 점수만 확인",MATE_OR_NONFINITE:"메이트 또는 비유한 점수",DEPTH_SIGN_REVERSAL:"깊이 간 우열 전환",SMALL_GAP:"20cp 이하 차이",SHALLOW_ONLY:"얕은 탐색만 수행",INSUFFICIENT_EVIDENCE:"증거 부족"};
  if(!stable || stable.status==="UNRESOLVED"){
    const detail=stable?stable.reasons.map(x=>reasonLabels[x]||x).join(" · "):"이전 형식의 결과";
    $("uncertainty").textContent="우열 미확정 — "+detail+". 무승부 증명이 아니며 조건별 계획을 비교합니다.";
  }else{
    const side=stable.status==="SAMPLED_A_PREFERENCE"?"A":"B";
    $("uncertainty").textContent="측정 깊이에서만 후보 "+side+" 우세. 독립 심판이나 전체 최적성의 보증은 없습니다.";
  }
  if(stable?.finite_observed_range_cp){
    const [lo,hi]=stable.finite_observed_range_cp;
    $("uncertainty").textContent+=" 관측 범위 ["+lo+", "+hi+"] cp (신뢰구간 아님).";
  }
  const tbody=$("scores");tbody.replaceChildren();
  function scoreLabel(row,k){
    const s=row.forced_root_evaluations[k];
    if(!s)return "미측정";
    const value=vstr(s.mover_cp_or_null_if_mate);
    return s.bound && s.bound!=="none"?value+" ("+s.bound+" bound)":value;
  }
  for(const depth of e.forced_root_depths) {
    const tr=document.createElement("tr"),k=String(depth);
    [depth,scoreLabel(roots[0],k),scoreLabel(roots[1],k),vstr(gaps[k])].forEach(v=>tr.append(makeCell(vstr(v))));
    tbody.append(tr);
  }
  $("shared").textContent=Object.keys(c.concept_dimensions_shared_suppressed).length+
    "개 공통 지표는 차별 원인에서 제외했습니다.";
  const concepts=$("concepts");concepts.replaceChildren();
  const diff=Object.entries(c.concept_dimensions_different);
  if(!diff.length)appendText(concepts,"p","현재 측정한 7개 지표에는 차이가 없습니다.");
  for(const [name,x] of diff) {
    const item=document.createElement("div");item.className="tile";
    appendText(item,"strong",CONCEPT_LABELS[name]||name.replaceAll("_"," "));
    appendText(item,"p","A: "+conceptValue(name,x.first)+" · B: "+conceptValue(name,x.second));
    if(CONCEPT_LIMITS[name])appendText(item,"p",CONCEPT_LIMITS[name]);
    concepts.append(item);
  }
  const branches=$("branches");branches.replaceChildren();
  for(let i=0;i<2;i++) {
    const root=roots[i],probe=root.opponent_reply_probe;
    const column=document.createElement("div");column.className="tile";
    appendText(column,"h3",(i===0?"후보 A ":"후보 B ")+root.facts.san);
    appendText(column,"p",probe.opponent_replies_total+"개 합법 응수 중 "+probe.sampled_reply_count+"개 검색");
    const ul=document.createElement("ul");
    for(const line of probe.reply_lines) {
      const li=document.createElement("li");
      const cp=line.after_opponent_reply_fresh_engine_value?.mover_cp_or_null_if_mate;
      li.textContent=line.opponent_reply_san+" → "+
        (line.measured_own_contingent_followup_uci_or_null||"종료")+
        " · "+vstr(cp)+(cp===null||cp===undefined?"":" cp");
      ul.append(li);
    }
    column.append(ul);branches.append(column);
  }
  $("raw").textContent=JSON.stringify(r,null,2);
}
function renderStrategy(data) {
  if(data.schema!=="c3x030-p4a-cui-inspired-two-opponent-layer-product-tree-v1")
    throw Error("전략나무 응답 스키마가 다릅니다.");
  if(!Array.isArray(data.roots) || data.roots.length!==2 ||
     data.roots[0].root_uci!==selected.a || data.roots[1].root_uci!==selected.b)
    throw Error("후보 수와 실제 전략나무가 일치하지 않습니다.");
  const panel=$("strategyResult");panel.replaceChildren();
  appendText(panel,"p","실제 원본 Stockfish 재검색 · 전체 "+data.total_leaf_paths+
    "개 말단 수순 · 독립 심판 없이 원본 엔진이 선택한 상대 응수만 검사");
  for(const [idx,root] of data.roots.entries()) {
    const area=document.createElement("div");area.className="tile source-tree-candidate";
    appendText(area,"h3",(idx===0?"후보 A ":"후보 B ")+root.root_san+
      " — "+root.leaf_count+"개 조건부 미래 계획");
    for(const first of root.tree) {
      if(first.terminal) {
        appendText(area,"p","종료 국면: "+first.terminal_result);
        continue;
      }
      const firstReply=first.opponent_move.action_san;
      const own=first.own_best_move_or_null?.action_san||"종료";
      const block=document.createElement("div");
      appendText(block,"p","상대 "+first.opponent_rank_1based+"순위: "+firstReply+
        " → 내 최선 대응 "+own);
      const second=document.createElement("ul");
      for(const deeper of first.next_opponent_replies) {
        const li=document.createElement("li");
        if(deeper.terminal){
          li.textContent="종료 국면: "+deeper.terminal_result;
        }else{
          li.textContent="다음 상대 "+deeper.opponent_rank_1based+"순위: "+
            deeper.opponent_move.action_san+" → 내 후속 대응 "+
            (deeper.own_best_move_or_null?.action_san||"종료")+
            " ("+deeper.trace_uci.join(" ")+")";
        }
        second.append(li);
      }
      block.append(second);area.append(block);
    }
    panel.append(area);
  }
  const comments=data.evidence_verified_strategy_explanation;
  if(!comments || comments.schema!=="c3x030-p6-evidence-linked-conditional-strategy-annotation-v1" ||
     comments.fully_replay_verified_annotations!==8 ||
     comments.roots.some((x,i)=>x.root_uci!==data.roots[i].root_uci ||
       x.atomic_conditional_annotations.length!==4) ||
     !data.evidence_verified_strategy_markdown)
    throw Error("실제 전략 수순의 한국어 주석 검증 계약이 맞지 않습니다.");
  appendText(panel,"h3","실측 수순을 규칙으로 재생해 확인한 조건부 설명");
  appendText(panel,"p","다음 문장은 엔진의 실제 수 선택을 조건부로 설명하며, 사람이 이해한 전략적 원인이나 독립 심판 평가를 주장하지 않습니다.");
  for(const root of comments.roots) {
    const box=document.createElement("div");box.className="tile source-annotation-candidate";
    appendText(box,"h3","후보 "+root.root_san+" · 실제 수순 기반 설명");
    const ul=document.createElement("ul");
    for(const atom of root.atomic_conditional_annotations) {
      if(atom.proof_kind!=="REPLAYED_CHESS_RULES_PLUS_SOURCE_SELECTED_MOVES" ||
         atom.physical_original_stockfish_decision_causality_claimed!==false)
        throw Error("근거가 없는 주석이 발견되었습니다.");
      const li=document.createElement("li");
      li.textContent=atom.korean_explanation;
      li.className="evidence-strategy-clause";
      ul.append(li);
    }
    box.append(ul);panel.append(box);
  }
  latestStrategy=data;
  $("strategyExport").disabled=false;
  panel.classList.remove("hidden");
}
$("strategy").addEventListener("click",async()=>{
  if(!ready||busy)return;
  const btn=$("strategy");busy=true;const token=revision;checkReady();
  status("Cui 방식의 상대 응수 두 계층을 원본 Stockfish에서 실제 검색 중입니다.");
  try {
    const beforeA=selected.a,beforeB=selected.b,beforeFen=currentFen;
    const payload={fen:beforeFen,move_a:beforeA,move_b:beforeB};
    if(currentHistory!==null)payload.history=currentHistory.slice();
    const tree=await post("/api/strategy",payload);
    if(tree.history_ply_count!==(currentHistory?.length||0)||tree.history_uci?.join(",")!==(currentHistory||[]).join(",")||
       tree.evidence_verified_strategy_explanation?.source_history_uci?.join(",")!==(currentHistory||[]).join(","))
      throw Error("전략나무와 주석의 대국 이력 불일치");
    if(token!==revision || currentFen!==beforeFen || selected.a!==beforeA || selected.b!==beforeB)
      throw Error("분석 도중 후보 수가 변경되었습니다. 다시 실행하세요.");
    renderStrategy(tree);
    status("두 번째 상대 응수까지 실제 전략나무 검색을 완료했습니다.");
  }catch(err){if(token===revision)status("전략나무 검색 실패: "+err.message);}
  finally{busy=false;checkReady();}
});
function renderMirror(data) {
  if(data.case_id!=="user_selected_fen_local_not_frozen" ||
     data.original_root_candidates.join(",")!==selected.a+","+selected.b ||
     !data.same_semantic_root_player_perspective)
    throw Error("대칭 국면의 후보 수 동일성 검증이 실패했습니다.");
  const area=$("mirrorResult");area.replaceChildren();
  appendText(area,"p","측정 기준: 원래 A−B와 색상·수직 대칭 후 A−B · 원본 Stockfish, 각 깊이마다 4번 재검색");
  const t=document.createElement("table");
  const head=document.createElement("tr");
  for(const name of ["깊이","원본 A−B","대칭 A−B","변화량","부호 역전"]) {
    const th=document.createElement("th");th.textContent=name;head.append(th);
  }
  const thead=document.createElement("thead");thead.append(head);t.append(thead);
  const body=document.createElement("tbody");
  for(const depth of ["8","10","12"]) {
    const row=data.per_depth[depth];
    if(!row || row.four_real_source_queries!==true)
      throw Error("대칭 검색 실측 근거가 부족합니다.");
    const tr=document.createElement("tr");
    const values=[depth,row.original_A_minus_B_cp_or_null,
                  row.mirrored_A_minus_B_cp_or_null,
                  row.mirrored_gap_minus_original_gap_cp_or_null,
                  row.strict_opposite_sign_or_null===null?"메이트":
                  (row.strict_opposite_sign_or_null?"역전":"없음")];
    for(const value of values) {
      const td=document.createElement("td");
      td.textContent=value===null?"미정":String(value);
      tr.append(td);
    }
    body.append(tr);
  }
  t.append(body);area.append(t);
  appendText(area,"p","주의: 제한된 탐색 깊이에서 대칭 평가 차이가 발생할 수 있으나, 이는 자동으로 엔진 버그나 인과 설명 실패를 입증하지 않습니다.");
  area.classList.remove("hidden");
}
$("strategyExport").addEventListener("click",()=>{
  if(!latestStrategy || !latestStrategy.evidence_verified_strategy_markdown)return;
  const body=latestStrategy.evidence_verified_strategy_markdown;
  const blob=new Blob([body],{type:"text/markdown;charset=utf-8"});
  const url=URL.createObjectURL(blob);
  const a=document.createElement("a");
  a.href=url;a.download="C3X-verified-conditional-strategy.md";
  document.body.append(a);a.click();a.remove();URL.revokeObjectURL(url);
});
$("mirror").addEventListener("click",async()=>{
  if(!ready||busy||currentHistory!==null)return;
  const button=$("mirror");busy=true;const token=revision;checkReady();
  const originalFen=currentFen, a=selected.a,b=selected.b;
  status("원본과 색상 대칭의 두 후보를 깊이별로 실제 재검색 중입니다.");
  try {
    const data=await post("/api/mirror",{fen:originalFen,move_a:a,move_b:b});
    if(token!==revision || originalFen!==currentFen || a!==selected.a || b!==selected.b)
      throw Error("분석 중 후보 수가 변경됐습니다.");
    renderMirror(data);
    status("원본·대칭 국면의 평가 차이 민감도 검색을 완료했습니다.");
  }catch(err){if(token===revision)status("대칭 민감도 검색 실패: "+err.message);}
  finally{busy=false;checkReady();}
});
function exportMarkdown() {
  if(!latest)return;
  const blob=new Blob([latest.learner_markdown],{type:"text/markdown;charset=utf-8"});
  const url=URL.createObjectURL(blob);
  const a=document.createElement("a");a.href=url;a.download="C3X-two-move-explanation.md";
  document.body.append(a);a.click();a.remove();URL.revokeObjectURL(url);
}
$("load").addEventListener("click",()=>loadFen());
$("importPgn").addEventListener("click",importPGN);
$("loadPgnMove").addEventListener("click",loadPGNMove);
$("pgnMove").addEventListener("change",()=>{$("loadPgnMove").disabled=!$("pgnMove").value||busy;});
$("pgnInput").addEventListener("input",()=>{
  pgnPositions=[];$("pgnMove").replaceChildren();
  $("pgnMove").disabled=true;$("loadPgnMove").disabled=true;
  $("pgnStatus").textContent="PGN 내용이 바뀌었습니다. 다시 읽어야 합니다.";
});
$("scoutRival").addEventListener("click",scoutRival);
$("analysisProfile").addEventListener("change",()=>{
  latest=null;
  $("results").classList.add("hidden");$("empty").classList.remove("hidden");
  status("평가 깊이 설정이 바뀌었습니다. 새 프로필로 다시 분석하세요.");
  checkReady();
});
$("fen").addEventListener("input",invalidatePosition);
$("history").addEventListener("input",invalidatePosition);
$("reset").addEventListener("click",()=>{$("fen").value=INITIAL;$("history").value="";loadFen();});
$("analyze").addEventListener("click",async()=>{
  if(!ready||busy)return;
  busy=true;const token=revision;checkReady();status("원본 Stockfish가 두 후보와 상대 응수를 실제 분석 중입니다.");
  try{
    const payload={fen:currentFen,move_a:selected.a,move_b:selected.b,
                   analysis_profile:$("analysisProfile").value};
    if(currentHistory!==null)payload.history=currentHistory.slice();
    const data=await post("/api/analyze",payload);
    if(token!==revision)return;
    if(data.engine_report?.input_history_ply_count!==(currentHistory?.length||0))throw Error("분석 이력 불일치");
    if(data.schema!=="c3x030-p3-local-interactive-product-v1")
      throw Error("예상과 다른 분석 프로토콜 응답입니다.");
    render(data);status("실제 Stockfish와 체스 규칙 분석이 완료되었습니다.");
  }catch(err){if(token===revision)status("분석 실패: "+err.message);}
  finally{busy=false;checkReady();}
});
$("export").addEventListener("click",exportMarkdown);
$("fen").value=INITIAL;loadFen();
