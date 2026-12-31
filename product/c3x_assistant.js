"use strict";
const $=id=>document.getElementById(id),pieces={K:"♔",Q:"♕",R:"♖",B:"♗",N:"♘",P:"♙",k:"♚",q:"♛",r:"♜",b:"♝",n:"♞",p:"♟"};
let report=null,history=null,positions=[],busy=false;
function add(p,t,s,c){const x=document.createElement(t);x.textContent=s;if(c)x.className=c;p.append(x);return x}
function button(p,s,fn){const x=add(p,"button",s);x.type="button";x.addEventListener("click",fn);return x}
function draw(fen,uci=null){
 const rows=fen.split(" ")[0].split("/"),board=$("board"),list=[];
 if(rows.length!==8)return;
 rows.forEach((r,i)=>{let f=0;for(const c of r){const n=/^[1-8]$/.test(c)?Number(c):1;for(let j=0;j<n;j++,f++){const sq=String.fromCharCode(97+f)+(8-i);list.push({sq,p:pieces[c]||"",dark:(i+f)%2});}}});
 if(list.length!==64)return;board.replaceChildren();for(const a of list){const x=add(board,"div",a.p,"sq "+(a.dark?"dark":"light")+(uci&&[uci.slice(0,2),uci.slice(2,4)].includes(a.sq)?" mark":""));x.title=a.sq;if(!a.p)add(x,"small",a.sq)}
}
function clear(){report=null;$("result").classList.add("hidden");$("welcome").classList.remove("hidden")}
function status(t){$("status").textContent=t}
async function post(path,obj){const r=await fetch(path,{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(obj)});const data=await r.json();if(!r.ok)throw Error(data.error||"분석 실패");return data}
function lock(v){busy=v;for(const id of ["run","import","fen","manual","elo","nodes","question","pgn"])$(id).disabled=v;$("position").disabled=v||!positions.length}
function score(s){if(s.bound!=="none")return "경계값";if(s.mate!==null)return "M"+s.mate;return s.cp===null?"미확정":(s.cp>=0?"+":"")+(s.cp/100).toFixed(2)}
function replayLine(parent,l){
 const row=add(parent,"div","","line");for(const [i,f] of l.frames.entries())button(row,f.san,()=>{draw(f.fen,f.uci);$("boardNote").textContent=(i+1)+"반수 이후 · "+f.san});
 for(const e of l.events)add(parent,"p",e.ply+"반수 "+e.san+" — "+e.facts.join(" · "),"muted");
}
function focus(i){
 const c=report.candidates[i],p=$("focus");p.replaceChildren();$("focusTitle").textContent=c.san+" · 응수별 전략";
 for(const x of $("candidates").querySelectorAll("button"))x.setAttribute("aria-pressed",String(Number(x.dataset.i)===i));
 add(p,"h3","주 변형");replayLine(p,c.main);add(p,"p","직후 합법 응수 "+c.legal_replies+"개 중 "+c.replies.length+"개 조사","muted");
 for(const r of c.replies){add(p,"h3","상대 "+r.reply);replayLine(p,r.line)}
}
function render(d){report=d;$("result").classList.remove("hidden");$("welcome").classList.add("hidden");$("best").textContent=d.candidates[0].san;$("meta").textContent=d.engine_provenance.engine_name+" · "+d.engine_provenance.evaluation_mode+" · "+d.engine_calls+"회 탐색 · "+(d.policy_available?"Maia "+d.elo:"Maia 미설치")+" · "+d.language_status+(d.claim_guard?" · 가드 "+d.claim_guard.counts.stripped+"삭제/"+d.claim_guard.counts.hedged+"완화/"+d.claim_guard.counts.labeled+"라벨":"");
 const qa=d.question_answer; $("answer").textContent=(qa&&qa.text?"질문에 대한 기본 해설기 응답\n"+qa.text+"\n\n일반 분석\n":"")+d.explanation;const g=d.claim_guard;$("modelSection").classList.toggle("hidden",!(d.model_explanation||d.guarded_explanation));$("model").textContent=(g&&d.guarded_explanation)||d.model_explanation||"";$("guardNotes").textContent=(g?g.sentences.filter(s=>s.label).map(s=>"["+s.label+"] "+s.output):[]).join(" / ");
 const p=$("candidates");p.replaceChildren();
 d.candidates.forEach((c,i)=>{const x=add(p,"div","","candidate row"),b=button(x,c.san,()=>focus(i));b.dataset.i=i;add(x,"span",score(c.score),"score");add(x,"span",c.labels.join(" / ")+(c.human_probability===null?"":" · Maia "+(100*c.human_probability).toFixed(1)+"%"),"tag")});
 focus(0);draw(d.fen);$("boardNote").textContent="분석 전 국면";
}
$("run").addEventListener("click",async()=>{if(busy)return;clear();lock(true);status("Stockfish와 조건부 수순 분석 중…");try{const req={fen:$("fen").value.trim(),elo:Number($("elo").value),nodes:Number($("nodes").value),question:$("question").value};if(history!==null)req.history=history;if($("manual").value.trim())req.manual=$("manual").value.trim();const d=await post("/api/assistant",req);render(d);status("분석 완료")}catch(e){status("분석 실패: "+e.message)}finally{lock(false)}});
$("import").addEventListener("click",async()=>{if(busy)return;lock(true);try{const d=await post("/api/pgn",{pgn:$("pgn").value});if(!["1-0","0-1","1/2-1/2"].includes(d.result))throw Error("완료된 대국만 복기할 수 있습니다.");positions=d.positions;const p=$("position");p.replaceChildren();positions.forEach((x,i)=>{const o=add(p,"option",x.display_label);o.value=i});p.value="0";selectPosition();status("기보 "+positions.length+"반수 불러옴")}catch(e){status("기보 오류: "+e.message)}finally{lock(false)}});
function selectPosition(){const x=positions[Number($("position").value)];if(!x)return;history=x.history_uci;$("fen").value=x.fen_before;$("manual").value=x.played_uci;draw(x.fen_before);clear();$("boardNote").textContent=x.display_label+" 직전"}
$("position").addEventListener("change",selectPosition);$("fen").addEventListener("input",()=>{history=null;clear();draw($("fen").value.trim());$("boardNote").textContent="직접 입력 국면"});
$("resetBoard").addEventListener("click",()=>{draw(report?report.fen:$("fen").value.trim());$("boardNote").textContent="분석 전 국면"});
async function copy(s){try{await navigator.clipboard.writeText(s);status("복사 완료")}catch(e){status("복사 실패: "+e.message)}}
$("copy").addEventListener("click",()=>{if(report){const qa=report.question_answer;copy((qa&&qa.text?qa.text+"\n\n":"")+report.explanation)}});
$("copyPrompt").addEventListener("click",()=>{if(report)copy(report.language_prompt)});
$("export").addEventListener("click",()=>{if(!report)return;const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"})),a=document.createElement("a");a.href=url;a.download="c3x-analysis.json";a.click();URL.revokeObjectURL(url)});
draw($("fen").value);
