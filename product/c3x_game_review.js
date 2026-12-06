"use strict";
const $=id=>document.getElementById(id);
const PIECES={K:"♔",Q:"♕",R:"♖",B:"♗",N:"♘",P:"♙",k:"♚",q:"♛",r:"♜",b:"♝",n:"♞",p:"♟"};
const REASONS={QUIET_30_100:"조용한 후보 비교",LARGE_ALTERNATIVE_GAP:"큰 대안 차이",NONFINITE_OR_BOUND:"수치 비교 유보",OTHER_CONTRAST:"추가 비교",USER_SELECTED:"직접 선택한 국면"};
let result=null,current=null,busy=false,extras=new Map(),selectedCards=new Map(),discoveries=new Map(),plans=new Map(),coachTopics=new Map(),study=new Map(),studyId=null,studyBusy=false,studyRevision=0;
function add(parent,tag,text,cls){const e=document.createElement(tag);e.textContent=text;if(cls)e.className=cls;parent.append(e);return e}
function button(parent,text,fn){const b=add(parent,"button",text);b.type="button";b.addEventListener("click",fn);return b}
function draw(fen,uci,board=$("board")){
  board.replaceChildren();
  const ranks=fen.split(" ")[0].split("/");
  const marked=uci?[uci.slice(0,2),uci.slice(2,4)]:[];
  ranks.forEach((line,r)=>{
    let f=0;
    for(const ch of line){
      const n=/^[1-8]$/.test(ch)?Number(ch):1;
      for(let j=0;j<n;j++,f++){
        const sq=String.fromCharCode(97+f)+(8-r);
        const el=add(board,"div",n===1&&PIECES[ch]?PIECES[ch]:"","sq "+((r+f)%2?"dark":"light")+(marked.includes(sq)?" marked":""));
        el.title=sq;
      }
    }
  });
}
function showRelation(packet,edge,i,names){
  const c=packet.children[i];draw(c.fen,c.uci);
  const board=$("board"),ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox","0 0 800 800");svg.setAttribute("class","relation-overlay");svg.setAttribute("aria-hidden","true");
  const center=s=>[50+100*(s.charCodeAt(0)-97),50+100*(8-Number(s[1]))];
  const make=(tag,attrs)=>{const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));svg.append(el);return el;};
  const color=edge.kind==="attack"?"#b91c1c":edge.kind==="defense"?"#0369a1":"#7c3aed";
  for(const s of edge.squares){const [x,y]=center(s);make("rect",{x:x-45,y:y-45,width:90,height:90,rx:9,fill:"none",stroke:color,"stroke-width":6,"stroke-dasharray":edge.present[i]?"none":"12 10"});}
  if(edge.present[i]){
    for(let j=1;j<edge.squares.length;j++){
      const [x,y]=center(edge.squares[j-1]),[u,v]=center(edge.squares[j]);
      const d=Math.hypot(u-x,v-y),dx=(u-x)/d,dy=(v-y)/d,tx=u-24*dx,ty=v-24*dy;
      make("line",{x1:x+24*dx,y1:y+24*dy,x2:tx,y2:ty,stroke:color,"stroke-width":9,"stroke-linecap":"round","stroke-dasharray":edge.kind==="shield"&&j===2?"16 10":"none"});
      make("polygon",{points:[ [tx,ty],[tx-22*dx-13*dy,ty-22*dy+13*dx],[tx-22*dx+13*dy,ty-22*dy-13*dx]].map(p=>p.join(",")).join(" "),fill:color});
    }
  }
  board.append(svg);$("positionNote").textContent=names[i]+" 이후 · "+(edge.present[i]?"관계 있음":"관계 없음 (칸만 표시)")+" · "+edge.squares.join(" → ");
}
function pointText(v){return v==null?"미정":(v>0?"+":"")+v+" cp"}
function plot(){
  const host=$("plot");host.replaceChildren();
  const ns="http://www.w3.org/2000/svg",svg=document.createElementNS(ns,"svg");
  svg.setAttribute("viewBox","0 0 850 180");
  svg.setAttribute("role","group");svg.setAttribute("aria-label","백 관점 실제 수의 평가 변화");
  const make=(tag,attrs)=>{const el=document.createElementNS(ns,tag);for(const [k,v] of Object.entries(attrs))el.setAttribute(k,String(v));svg.append(el);return el};
  const rows=result.timeline,finite=rows.filter(r=>r.white_played_cp!==null);
  const bound=Math.max(100,...finite.map(r=>Math.abs(r.white_played_cp)));
  const x=i=>38+i*784/Math.max(1,rows.length-1);
  const y=v=>90-68*v/bound;
  make("line",{x1:38,x2:822,y1:90,y2:90,stroke:"#8190a3","stroke-dasharray":"4 4"});
  for(const [value,label] of [[bound,"+"+bound],[0,"0"],[-bound,String(-bound)]]){
    const t=make("text",{x:3,y:y(value)+4,fill:"currentColor","font-size":10});t.textContent=label;
  }
  let prev=null;
  rows.forEach((r,i)=>{
    if(r.white_played_cp===null){prev=null;return}
    const pt=[x(i),y(r.white_played_cp)];
    if(prev)make("line",{x1:prev[0],y1:prev[1],x2:pt[0],y2:pt[1],stroke:"#8ecaff","stroke-width":2});
    const dot=make("circle",{cx:pt[0],cy:pt[1],r:result.cards.some(c=>c.ply===r.ply)?5:3,fill:"#8ecaff",tabindex:0,role:"button","aria-label":r.display_label+" "+pointText(r.white_played_cp)});
    dot.addEventListener("click",()=>selectPly(r.ply));dot.addEventListener("keydown",e=>{if(e.key==="Enter"||e.key===" "){e.preventDefault();selectPly(r.ply)}});
    prev=pt;
  });
  host.append(svg);
}
function lineButtons(parent,frames){
  if(!frames.length){add(parent,"p","후속 수순 없음");return}
  for(const [i,frame] of frames.entries()){
    button(parent,frame.san,()=>{draw(frame.fen,frame.uci);$("positionNote").textContent=(i+1)+"반수 이후 · "+frames.slice(0,i+1).map(f=>f.san).join(" ")});
  }
}
function formatReplyBounds(item,roots){
  const line=item.roots.map((r,i)=>roots[i].san+": "+(r.total?
    r.lower_numerator+"/"+r.total+" ~ "+r.upper_numerator+"/"+r.total+
    " (확인 "+r.confirmed+", 반증 "+r.refuted+", 미확정 "+r.unresolved+")":"비교 불가")).join(" · ");
  const label=item.direction==="A"?roots[0].san+" 방향 확인":item.direction==="B"?roots[1].san+" 방향 확인":item.direction==="TIE"?"확정 동률":item.direction==="INELIGIBLE"?"비교 불가":"방향 미확정";
  return item.label+" — "+line+" · "+label;
}
let recallSession=null,recallAnswer=null;
function openRecall(card,plan){
  if(busy||studyBusy||$("recallDialog").open)return;
  const brief=C3XReviewBrief.compile(card,plan);
  recallSession=new C3XRecallSession(card,brief,Boolean(crypto.getRandomValues(new Uint8Array(1))[0]&1));
  recallAnswer=null;
  const q=recallSession.prompt(),host=$("recallOptions");
  host.replaceChildren();$("recallResult").replaceChildren();$("recallReason").value="";$("recallReason").disabled=false;$("recallReveal").disabled=true;
  draw(q.fen,null,$("recallBoard"));
  for(const v of [...q.options,{id:"uncertain",san:"판단 보류"}]){
    const choice=button(host,v.san,()=>{
      recallAnswer=v.id;for(const x of host.children)x.setAttribute("aria-pressed",String(x===choice));$("recallReveal").disabled=false;
    });
    choice.dataset.answer=v.id;choice.setAttribute("aria-pressed","false");
  }
  $("recallDialog").showModal();
}
$("recallReveal").addEventListener("click",()=>{
  if(!recallSession||!recallAnswer)return;
  recallSession.answer(recallAnswer,$("recallReason").value);
  const r=recallSession.reveal(),host=$("recallResult");
  for(const x of $("recallOptions").children)x.disabled=true;
  $("recallReason").disabled=true;$("recallReveal").disabled=true;
  const labels={UNRESOLVED:"측정된 깊이에서 우열 미확정 · 정오 판정하지 않습니다.",ABSTAINED:"판단 보류 선택",ALIGNED:"측정된 엔진 우세 방향과 일치",DIFFERENT:"측정된 엔진 우세 방향과 다름"};
  const chosen=recallSession.prompt().options.find(v=>v.id===r.answer.id);
  add(host,"p","내 선택: "+(chosen?.san||"판단 보류"));
  if(r.answer.reason)add(host,"p","내 판단 근거: "+r.answer.reason);
  add(host,"h3",labels[r.comparison]);add(host,"p",r.verdict);
  for(const fact of [...r.immediate,...(r.pv?[r.pv]:[]),...r.observations,...r.captureEdges])add(host,"p",fact);
});
$("recallClose").addEventListener("click",()=>$("recallDialog").close());
$("recallDialog").addEventListener("close",()=>{recallSession=null;recallAnswer=null;$("recallReason").value="";$("recallResult").replaceChildren();$("recallOptions").replaceChildren();$("recallBoard").replaceChildren()});
function renderBrief(parent,card,plan){
  const b=C3XReviewBrief.compile(card,plan),box=add(parent,"div","","facts");box.id="reviewBrief";
  add(box,"h3","핵심 전략 비교 · 근거 연결");
  add(box,"p",b.verdict);
  for(const fact of b.immediate)add(box,"p",fact);
  if(b.pv){
    add(box,"p",b.pv.text);
    for(const l of b.pv.lines){const row=add(box,"div","","row");add(row,"strong",l.san);lineButtons(row,l.frames)}
  }
  if(b.lateDetail){
    const details=add(box,"details","");add(details,"summary","추가 변형 관측 · 우열 근거로 채택하지 않음");
    add(details,"p",b.lateDetail.text);
    for(const l of b.lateDetail.lines){const row=add(details,"div","","row");add(row,"strong",l.san);lineButtons(row,l.frames)}
  }
  if(b.observations.length){
    const section=add(box,"div","","facts");section.id="candidateObservations";
    add(section,"h4","국면별 대조 관측 · 우열 원인 미확정");
    for(const r of b.observations){
      add(section,"p",r.text);
      for(const w of r.witnesses){
        const row=add(section,"div","","row");lineButtons(row,w.frames);
      }
    }
  }
  if(b.captureEdges.length){
    const section=add(box,"div","","facts");section.id="captureGraph";
    add(section,"h4","같은 포획 응수의 대조");
    add(section,"p","동일 UCI·포획 기물 종류·위치의 응수만 대조합니다. 전체 전략이나 상대 선택 확률을 뜻하지 않습니다.","muted");
    for(const e of b.captureEdges){
      const item=add(section,"div","","branch");add(item,"p",e.text);
      if(e.conflict)add(item,"p",e.conflict,"muted");
      for(const r of e.branches){const row=add(item,"div","","row");lineButtons(row,r.frames)}
    }
  }
  if(b.relations){
    const section=add(box,"div","","facts");section.id="relationGraph";
    add(section,"h4","기물 관계 비교 · 간접 변화");
    add(section,"p",b.relations.count+"개 / 전체 "+b.relations.total+"개 · 최대 12개 표시. "+b.relations.scope,"muted");
    for(const edge of b.relations.edges){
      const item=add(section,"div","","relation-item");add(item,"p",C3XReviewBrief.relationText(edge,b.names));
      const row=add(item,"div","","row");
      for(let i=0;i<2;i++){const btn=button(row,b.names[i]+" 이후 관계 보기",()=>showRelation(b.relations,edge,i,b.names));btn.dataset.relation=edge.id;btn.dataset.branch=String(i);btn.dataset.present=String(edge.present[i]);}
    }
  }
  if(b.legalRelations?.edges.length){
    const section=add(box,"div","","facts");section.id="legalRelationResponses";
    add(section,"h4","간접 공격선과 합법 응수");
    add(section,"p",b.legalRelations.scope,"muted");
    for(const edge of b.legalRelations.edges){
      const item=add(section,"div","","relation-item");add(item,"p",C3XReviewBrief.legalRelationText(edge,b.names));
      const row=add(item,"div","","row");
      for(let i=0;i<2;i++){
        const btn=button(row,b.names[i]+" 이후 응수 근거 보기",()=>{
          showRelation(b.legalRelations,edge.geometry,i,b.names);
          $("positionNote").textContent=C3XReviewBrief.legalRelationText(edge,b.names);
        });btn.dataset.relation=edge.id;btn.dataset.branch=String(i);btn.dataset.status=edge.branches[i].status;
      }
    }
  }
  if(b.planStatus!=="MATCHED")add(box,"p",b.planStatus==="LEGACY_SCOPE_HOLD"?"이전 저장 자료의 전체 이력 계약이 없어 근거 결합을 보류했습니다. 상세 해설과 계획을 다시 분석하세요.":b.planStatus==="MISMATCH"?"다른 이력 또는 후보의 계획은 결합하지 않습니다.":"이 후보쌍의 미래 계획 근거는 아직 없습니다. 아래 전략 코치에서 분석하세요.","muted");
  else{
    const selector=add(box,"div","","row"),target=add(box,"div","","coach-answer");
    const renderGoal=g=>{
      target.replaceChildren();add(target,"p",C3XReviewBrief.goalText(g,b.names));
      if(g.bound)add(target,"p",formatReplyBounds(g.bound,plan.roots),"muted");
      for(const w of g.witnesses){add(target,"p",w.san+" · "+(w.achieved?"목표 관측":"목표 미충족 반례"));const row=add(target,"div","","row");lineButtons(row,w.frames)}
      for(const c of g.certificates){
        const proof=add(target,"div","","facts");proof.classList.add("local-certificate");
        add(proof,"strong","국소 불가능성 증명");add(proof,"p",C3XReviewBrief.certificateText(c));
        const row=add(proof,"div","","row");lineButtons(row,c.frames);
      }
      for(const btn of selector.querySelectorAll("button"))btn.setAttribute("aria-pressed",String(btn.dataset.goal===g.goal));
    };
    for(const g of b.goals){const btn=button(selector,g.label,()=>renderGoal(g));btn.dataset.goal=g.goal}
    const start=b.goals.find(g=>g.goal===b.selectedGoal);if(start)renderGoal(start);
  }
  add(box,"p",b.scope,"muted");
}
// Render a focused explanation without additional searches.
function renderStrategyTimeline(parent,card){
  const t=card.strategy_timeline,p=card.engine_report.root_candidates.map(x=>x.move_uci);
  const identity=card.evidence_receipt?.identity;
  if(t?.schema!=="c3x-strategy-timeline-v1"||t.fen!==card.fen||!identity||t.origin_fen!==identity.origin_fen||!Array.isArray(t.roots)||
     JSON.stringify(t.history_uci)!==JSON.stringify(identity.history_uci)||
     JSON.stringify(t.roots.map(x=>x.uci))!==JSON.stringify(p))return;
  const panel=add(parent,"div","","facts");panel.id="strategyTimeline";
  add(panel,"h3","이 수의 의미 — 언제 무엇이 달라지는가?");
  const tabs=add(panel,"div","","row"),answer=add(panel,"div","","coach-answer");
  const labels={material:"기물값",passed_pawns:"통과폰",pins:"절대 핀",open_rooks:"열린 파일의 룩"};
  const choices=t.roots.map((r,i)=>[String(i),r.san+"의 의미"]);
  if(t.comparison)choices.push(["compare","전략 변화 비교"]);
  function show(key){
    answer.replaceChildren();
    for(const b of tabs.querySelectorAll("button"))b.setAttribute("aria-pressed",String(b.dataset.focus===key));
    if(key==="compare"){
      const c=t.comparison;
      add(answer,"p","공통 관측 "+c.common_plies+"반수. 첫 차이와 관측 끝까지 지속되는 차이를 구별합니다.");
      for(const d of c.differences){
        add(answer,"p",labels[d.concept]+": "+d.first_ply+"반수째 ("+d.first_moves.join(" / ")+") 첫 차이. "+(d.end_equal?"관측 끝에서 같아짐":d.unequal_suffix_from+"반수째부터 관측 끝까지 다름"));
        for(let i=0;i<t.roots.length;i++){const row=add(answer,"div","","row");lineButtons(row,t.roots[i].main.states.slice(0,d.first_ply))}
      }
      if(c.fen4_reconvergence_plies.length)add(answer,"p","FEN4 상태 수렴: "+c.fen4_reconvergence_plies.join(", ")+"반수째. 대국 이력까지 동일하다는 뜻은 아닙니다.");
      if(!c.differences.length)add(answer,"p","추적한 네 개 개념에 차이가 관측되지 않았습니다.");
    }else{
      const r=t.roots[Number(key)];
      if(!r.main.first_changes.length)add(answer,"p","추적한 네 개 개념의 변화가 관측되지 않았습니다. 다른 이유는 미확정입니다.");
      for(const c of r.main.first_changes){
        add(answer,"p",c.ply+"반수째 "+c.san+": "+c.text);
        const row=add(answer,"div","","row");lineButtons(row,r.main.states.slice(0,c.ply));
      }
      add(answer,"p","상대 응수 "+r.replies.length+"개 관측"+(r.total_replies===null?"":" / 합법 응수 "+r.total_replies+"개")+".","muted");
      for(const r2 of r.replies){
        add(answer,"p","상대 "+r2.reply+" → "+(r2.continuation.join(" ")||"후속 수 미관측"));
        const row=add(answer,"div","","row");lineButtons(row,r2.states);
      }
    }
    add(answer,"p",t.scope+".","muted");
  }
  for(const [key,label] of choices){const b=button(tabs,label,()=>show(key));b.dataset.focus=key}
  const selected=card.engine_report.root_candidates.findIndex(x=>x.move_uci===current?.scout?.scout_candidates?.[0]?.uci);
  show(String(selected>=0?selected:0));
}
function selectPly(ply){
  current=result.timeline.find(r=>r.ply===ply);
  if(!current)return;
  renderStudyPosition();
  $("boardTitle").textContent=current.display_label+" 직전";
  draw(current.fen_before,current.played_uci);
  $("positionNote").textContent=(current.side_to_move==="white"?"백":"흑")+" 차례 · 실제 수 "+current.played_san;
  for(const b of $("timeline").children)b.classList.toggle("selected",Number(b.dataset.ply)===ply);
  const d=$("detail");d.replaceChildren();
  const savedChoices=C3XReviewCards.choices(ply,result.cards,extras);
  const selection=C3XReviewCards.selected(ply,result.cards,extras,selectedCards);
  const card=selection?.card;
  if(current.status==="ONLY_LEGAL_MOVE"){add(d,"p","합법 수가 하나뿐이므로 대안 비교를 하지 않았습니다.");return}
  add(d,"h3",current.played_san+" vs "+(card?.rival_san||current.rival_san));
  if(savedChoices.length>1){
    const saved=add(d,"div","","facts");saved.id="savedComparisons";
    add(saved,"strong","보존된 후보 비교 · 추가 검색 없이 전환");
    const row=add(saved,"div","","row");
    for(const item of savedChoices){
      const label=item.card.rival_san+" · "+(item.key===C3XReviewCards.BASE?"최초 해설":item.card.profile==="audit"?"심층":"예비");
      const choice=button(row,label,()=>{
        if(busy)return;
        selectedCards.set(ply,item.key);studyChanged();selectPly(ply);
      });
      choice.dataset.cardKey=item.key;
      choice.setAttribute("aria-pressed",String(item.key===selection?.key));
      choice.disabled=busy||item.key===selection?.key;
      if(item.key===selection?.key)choice.classList.add("selected");
    }
  }
  add(d,"p","최초 전수 검사 ("+current.rival_san+" 비교) · 깊이 8 대안−실제: "+pointText(current.gap_cp)+" (수를 두는 쪽 기준).");
  const actions=add(d,"div","","row");
  const quick=button(actions,"이 국면 상세 해설",()=>fetchCard(ply,"quick",card?.engine_report.root_candidates[1].move_uci||current.rival_uci));
  const audit=button(actions,"깊이 22까지 검토",()=>fetchCard(ply,"audit",card?.engine_report.root_candidates[1].move_uci||current.rival_uci));
  quick.disabled=busy||card?.profile==="quick";audit.disabled=busy||card?.profile==="audit";
  const alternatives=add(d,"div","","facts");alternatives.id="alternativeScout";
  add(alternatives,"h3","대안 탐색과 비교할 수 선택");
  const discovery=discoveries.get(ply),scout=discovery||current.scout;
  add(alternatives,"p","탐색 깊이 "+scout.depth+" · MultiPV 상위 "+scout.multipv+"개. 수를 두는 쪽의 점수이며 강제 후보 비교 점수와 다를 수 있습니다.","muted");
  if(discovery)add(alternatives,"p","최초 깊이 9 상위 후보: "+current.scout.scout_candidates.map(v=>v.san).join(", "),"muted");
  for(const v of scout.scout_candidates){
    const row=add(alternatives,"div","","row");
    add(row,"span","#"+v.rank+" "+v.san+" · "+(v.score_cp===null?"메이트 "+v.mate_plies:pointText(v.score_cp))+(v.bound!=="none"?" ("+v.bound+")":""));
    if(v.uci!==current.played_uci){
      const choice=button(row,"이 수와 비교",()=>fetchCard(ply,"quick",v.uci));choice.disabled=busy;
    }
  }
  if(discovery){
    add(alternatives,"p",discovery.rival.uci!==current.rival_uci?
      "깊이 민감성 관측: 최초 대안 "+current.rival_san+" → 새 대안 "+discovery.rival.san+". 기존 비교는 자동 변경하지 않습니다.":
      "이번 재탐색에서는 최초 대안과 일치했습니다. 다른 깊이에서도 일치한다는 보장은 없습니다.","muted");
  }
  for(const depth of [14,18]){
    const find=button(alternatives,"깊이 "+depth+"에서 새 대안 찾기",()=>findRivals(ply,depth));find.disabled=busy;
  }
  if(!card){add(d,"p","전수 예비 분석은 완료했지만 상세 해설 대상에는 선정되지 않았습니다.");return}
  const st=card.engine_report.depth_stability;
  add(d,"p",REASONS[card.reason]+" · "+(card.profile==="audit"?"심층":"예비")+" 비교 · "+(st.status==="UNRESOLVED"?"우열 미확정":st.status==="SAMPLED_A_PREFERENCE"?"측정 깊이에서 실제 수 방향 우세":"측정 깊이에서 대안 방향 우세"),"muted");
  add(d,"p","깊이별 대안−실제: "+Object.entries(st.gaps_cp).map(([depth,gap])=>"d"+depth+" "+pointText(gap===null?null:-gap)).join(" · "),"muted");
  renderStrategyTimeline(d,card);
  if(card.narrative){
    const story=add(d,"div","","facts");story.id="strategyNarrative";
    add(story,"h3","전략 해설 — 수순으로 확인하는 차이");
    add(story,"p",card.narrative.comparison);
    for(const root of card.narrative.roots){
      add(story,"strong",root.san);add(story,"p",root.immediate_text);add(story,"p",root.pv_material_text);
      for(const line of root.replies)add(story,"p",line.text);
    }
    add(story,"p","단순 기물값과 중앙 공격 그래프를 사용하며, 수순의 강제성 또는 엔진 내부 인과관계를 증명하지 않습니다.","muted");
  }
  const selectedPair=card.engine_report.root_candidates.map(x=>x.move_uci);
  const briefKey=ply+"|"+selectedPair.join("|"),briefPlan=plans.get(briefKey);
  button(d,"평가 가리고 다시 비교",()=>openRecall(card,briefPlan));
  try{renderBrief(d,card,briefPlan)}catch(e){add(d,"p","근거 요약 생성 유보: "+e.message,"muted")}
  const coach=add(d,"div","","facts");coach.id="planCoach";
  add(coach,"h3","전략 코치 — 여러 응수에서 나타나는 계획");
  const pair=card.engine_report.root_candidates.map(x=>x.move_uci),key=ply+"|"+pair.join("|");
  const storedPlan=plans.get(key),plan=C3XReviewBrief.samePair(card,storedPlan)?storedPlan:null;
  const requestPlan=button(coach,plan?"계획 다시 분석":"두 후보의 미래 계획 비교",()=>fetchPlan(ply,pair));
  requestPlan.disabled=busy||!card.evidence_receipt;
  if(!card.evidence_receipt)add(coach,"p","기존 카드는 상세 해설을 먼저 다시 분석해야 합니다.","muted");
  if(plan){
    const topic=coachTopics.get(key)||"common";
    const tabs=add(coach,"div","","row");
    for(const [id,label] of [["common","공통 계획은?"],["tradeoff","무엇이 달라지나?"],["reply","어떤 응수가 가능한가?"],["limits","어디까지 믿을 수 있나?"]]){
      const t=button(tabs,label,()=>{coachTopics.set(key,id);selectPly(ply)});
      t.setAttribute("aria-pressed",String(topic===id));
      if(topic===id)t.classList.add("selected");
    }
    const answer=add(coach,"div","","coach-answer");
    if(topic==="common"){
      for(const line of plan.answers.common_plan)add(answer,"p",line);
      for(const line of plan.answers.coverage)add(answer,"p",line,"muted");
    }else if(topic==="tradeoff"){
      for(const item of plan.answers.comparison){
        add(answer,"p",item.label+": "+plan.roots.map((r,i)=>r.san+" "+item.counts[i]+"/"+item.denominators[i]+" 경로").join(" · "));
      }
      add(answer,"p","표본 경로별 관측 결과이며 목표 달성 비용이나 우열 판정은 아닙니다.","muted");
      if(plan.answers.first_reply_bounds){
        add(answer,"h3","첫 응수 전체를 기준으로 한 확인 가능 범위");
        for(const item of plan.answers.first_reply_bounds)add(answer,"p",formatReplyBounds(item,plan.roots));
        add(answer,"p","첫 응수마다 선택된 자기 수를 고정하고 두 번째 상대 응수를 검사합니다. 누락·조기 종료의 목표는 미확정으로 남긴 논리적 범위이며 확률, 강제 전략, 평가값 우위가 아닙니다.","muted");
      }
    }else if(topic==="reply"){
      for(const r of plan.roots){
        add(answer,"h3",r.san+" 이후");
        for(const p of r.paths){
          const line=add(answer,"div","","row");lineButtons(line,p.frames);
          add(answer,"p",p.terminal!==null?"종료 결과: "+p.terminal:p.goals===null?"비교 길이 미달":"첫 응수 이후 관측 목표: "+(p.goals.map(g=>plan.answers.comparison.find(x=>x.goal===g).label).join(", ")||"없음"),"muted");
        }
      }
    }else add(answer,"p",plan.answers.limitations);
  }else add(coach,"p","별도 깊이 8의 두 층 응수 탐색으로 관측된 결과를 비교합니다. 실제 대국 이력을 보존하며, 해설 카드의 후보는 바꾸지 않습니다.","muted");
  const facts=add(d,"div","","facts");
  if(!card.facts.length)add(facts,"p","측정한 개념에서 차이를 찾지 못했습니다.");
  for(const f of card.facts){add(facts,"strong",f.label);add(facts,"p",card.played_san+": "+f.a+" / "+card.rival_san+": "+f.b);add(facts,"p",f.limit,"muted")}
  for(const branch of card.branches){
    const box=add(d,"div","","branch");add(box,"h3",branch.san+" 이후");
    add(box,"p","깊이 "+card.engine_report.forced_root_depths.at(-1)+" 주 변형","muted");lineButtons(box,branch.pv);
    add(box,"p","상대 응수 "+branch.sampled+"/"+branch.total+"개 예시","muted");
    for(const reply of branch.replies){const row=add(box,"div","","row");lineButtons(row,reply.frames)}
  }
  add(d,"p","규칙에서 측정한 차이와 제한된 엔진 수순입니다. 인과적 이유나 모든 응수의 최악값을 보장하지 않습니다.","muted");
}
function render(data){
  extras.clear();selectedCards.clear();discoveries.clear();plans.clear();coachTopics.clear();study.clear();studyId=null;studyRevision++;result=data;$("saveStudy").disabled=false;$("review").classList.remove("hidden");$("export").disabled=false;
  $("players").textContent=[data.headers.White,data.headers.Black].filter(Boolean).join(" vs ");
  const stats=$("stats");stats.replaceChildren();
  for(const [label,val] of [["전체 반수",data.summary.total_plies],["후보 비교",data.summary.compared],["상세 해설",data.summary.cards],["조용한 30–100cp",data.summary.quiet_30_100_available]]){
    const el=add(stats,"div","","stat");add(el,"span",label);add(el,"strong",String(val));
  }
  const timeline=$("timeline");timeline.replaceChildren();
  for(const r of data.timeline){const b=button(timeline,r.display_label,()=>selectPly(r.ply));b.dataset.ply=r.ply;if(data.cards.some(c=>c.ply===r.ply))b.classList.add("chosen")}
  const cards=$("cards");cards.replaceChildren();
  for(const c of data.cards){const box=add(cards,"div","","card");button(box,c.label+" · "+c.rival_san+" 비교",()=>selectPly(c.ply));add(box,"span","  "+REASONS[c.reason],"muted")}
  plot();selectPly(data.cards[0]?.ply||data.timeline[0].ply);
}
async function fetchCard(ply,profile,rival){
  if(busy||!result)return;
  const source=result,row=source.timeline.find(r=>r.ply===ply);
  if(!row||row.status!=="COMPARED")return;
  busy=true;$("run").disabled=$("pgn").disabled=$("count").disabled=true;selectPly(ply);
  $("status").textContent="선택 국면의 후보 두 개를 다시 검색합니다.";
  try{
    const response=await fetch("/api/review/card",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      fen:row.fen_before,move_a:row.played_uci,move_b:rival,
      history:source.timeline.slice(0,ply-1).map(r=>r.played_uci),analysis_profile:profile
    })});
    const data=await response.json();
    if(!response.ok)throw Error(data.error||"분석 실패");
    if(result!==source||data.ply!==ply||data.fen!==row.fen_before||data.profile!==profile||
       data.engine_report.root_candidates.map(x=>x.move_uci).join(",")!==[row.played_uci,rival].join(","))
      throw Error("상세 해설 응답이 요청한 국면과 다릅니다.");
    if(!C3XReviewCards.belongs(row,data))throw Error("상세 해설 이력 불일치");
    const key=C3XReviewCards.key(data);
    extras.set(key,data);selectedCards.set(ply,key);studyChanged();
    const timelineButton=$("timeline").querySelector('button[data-ply="'+ply+'"]');timelineButton?.classList.add("chosen");
    $("status").textContent="선택 국면 상세 해설 완료";
  }catch(e){$("status").textContent="상세 해설 실패: "+e.message}
  finally{busy=false;$("run").disabled=$("pgn").disabled=$("count").disabled=false;if(current)selectPly(current.ply)}
}
async function fetchPlan(ply,pair){
  if(busy||!result)return;
  const source=result,row=source.timeline.find(r=>r.ply===ply),key=ply+"|"+pair.join("|");
  if(!row||row.status!=="COMPARED")return;
  busy=true;$("run").disabled=$("pgn").disabled=$("count").disabled=true;selectPly(ply);
  $("status").textContent="선택 후보의 두 층 미래 계획을 비교합니다.";
  try{
    const response=await fetch("/api/review/plan",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      fen:row.fen_before,move_a:pair[0],move_b:pair[1],history:source.timeline.slice(0,ply-1).map(r=>r.played_uci)
    })});
    const data=await response.json();
    if(!response.ok)throw Error(data.error||"분석 실패");
    if(result!==source||data.schema!=="c3x-p10-plan-coach-v1"||data.fen!==row.fen_before||
       data.history_ply_count!==ply-1||data.pair.join(",")!==pair.join(","))
      throw Error("계획 응답 불일치");
    const active=C3XReviewCards.selected(ply,source.cards,extras,selectedCards)?.card;
    if(!C3XReviewBrief.samePair(active,data))throw Error("계획 전체 이력 불일치");
    plans.set(key,data);studyChanged();$("status").textContent="미래 계획 비교 완료";
  }catch(e){$("status").textContent="계획 비교 실패: "+e.message}
  finally{busy=false;$("run").disabled=$("pgn").disabled=$("count").disabled=false;if(current)selectPly(current.ply)}
}
async function findRivals(ply,depth){
  if(busy||!result)return;
  const source=result,row=source.timeline.find(r=>r.ply===ply);
  if(!row||row.status!=="COMPARED")return;
  busy=true;$("run").disabled=$("pgn").disabled=$("count").disabled=true;selectPly(ply);
  $("status").textContent="깊이 "+depth+"에서 새 대안을 탐색합니다.";
  try{
    const response=await fetch("/api/rival",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({
      fen:row.fen_before,played_uci:row.played_uci,history:source.timeline.slice(0,ply-1).map(r=>r.played_uci),scout_depth:depth
    })});
    const data=await response.json();
    if(!response.ok)throw Error(data.error||"탐색 실패");
    if(result!==source||data.fen!==row.fen_before||data.played_uci!==row.played_uci||data.depth!==depth)
      throw Error("대안 탐색 응답 불일치");
    discoveries.set(ply,data);studyChanged();$("status").textContent="새 대안 탐색 완료";
  }catch(e){$("status").textContent="대안 탐색 실패: "+e.message}
  finally{busy=false;$("run").disabled=$("pgn").disabled=$("count").disabled=false;if(current)selectPly(current.ply)}
}
function studyRecord(ply){
  if(!study.has(ply))study.set(ply,{note:"",bookmarked:false,reviewed:false});
  return study.get(ply);
}
function renderStudyPosition(){
  if(!current)return;
  const n=studyRecord(current.ply);
  $("studyNote").value=n.note;
  $("bookmark").textContent=n.bookmarked?"복습 목록에서 제외":"복습 국면에 추가";
  $("markReviewed").textContent=n.reviewed?"복습 완료 취소":"복습 완료";
  $("markReviewed").disabled=!n.bookmarked;
  renderStudyQueue();
}
function renderStudyQueue(){
  const host=$("studyQueue");host.replaceChildren();
  const marked=Array.from(study.entries()).filter(([,n])=>n.bookmarked).sort((a,b)=>a[0]-b[0]);
  const done=marked.filter(([,n])=>n.reviewed).length;
  $("studyProgress").textContent="복습 완료 "+done+"/"+marked.length+" · 직접 체크한 복습 기록";
  if(!marked.length)add(host,"p","아직 선택한 복습 국면이 없습니다.","muted");
  for(const [ply,n] of marked){
    const r=result.timeline[ply-1],row=add(host,"div","","row");
    button(row,r.display_label,()=>selectPly(ply));
    add(row,"span",n.reviewed?"완료":"복습 예정","muted");
    if(n.note)add(row,"p",n.note);
  }
}
function studyChanged(){studyRevision++;$("studyStatus").textContent="변경 사항이 있습니다. 현재 복기를 저장하세요."}
async function refreshLibrary(){
  const host=$("studyLibrary");
  try{
    const rows=await C3XStudyStore.list();host.replaceChildren();
    if(!rows.length)add(host,"p","저장된 복기가 없습니다.","muted");
    for(const s of rows){
      const row=add(host,"div","","card");add(row,"strong",s.label);
      add(row,"p",s.plies+"반수 · 복습 "+s.reviewed+"/"+s.bookmarked+" · "+s.updated,"muted");
      const actions=add(row,"div","","row");
      button(actions,"이어 보기",()=>restoreStudy(s.id));
      button(actions,"삭제",async()=>{
        if(busy||studyBusy||!confirm("이 저장 복기를 삭제할까요?"))return;
        try{await C3XStudyStore.remove(s.id);if(studyId===s.id)studyId=null;await refreshLibrary();$("studyStatus").textContent="저장 복기를 삭제했습니다."}
        catch(e){$("studyStatus").textContent="삭제 실패: "+e.message}
      });
    }
  }catch(e){$("studyStatus").textContent="보관함 읽기 실패: "+e.message}
}
async function saveStudy(){
  if(!result||busy||studyBusy)return;
  studyBusy=true;$("saveStudy").disabled=true;
  const source=result,rev=studyRevision;
  try{
    const id=studyId||crypto.randomUUID(),label=[source.headers.White,source.headers.Black].filter(Boolean).join(" vs ")||source.headers.Event||"저장 복기";
    const session={schema:C3XStudyStore.schema,id,label,updated:new Date().toISOString(),pgn:$("pgn").value,
      result:source,extras:Array.from(extras),selectedCards:Array.from(selectedCards),discoveries:Array.from(discoveries),plans:Array.from(plans),
      study:Array.from(study),selectedPly:current?.ply||1};
    await C3XStudyStore.save(session);
    if(result===source){studyId=id;$("studyStatus").textContent=rev===studyRevision?"복기 저장 완료":"복기 저장 완료 · 이후 변경 사항은 다시 저장하세요."}
    await refreshLibrary();
  }catch(e){$("studyStatus").textContent="복기 저장 실패: "+e.message}
  finally{studyBusy=false;$("saveStudy").disabled=!result}
}
async function restoreStudy(id){
  if(busy||studyBusy)return;
  if(result&&!confirm("현재 화면을 저장된 복기로 바꿀까요? 저장하지 않은 변경 사항은 사라질 수 있습니다."))return;
  studyBusy=true;$("saveStudy").disabled=true;
  const prior=result,rev=studyRevision;
  try{
    const s=await C3XStudyStore.get(id);
    if(result!==prior||studyRevision!==rev||busy)throw Error("불러오는 동안 현재 복기가 변경되었습니다.");
    $("pgn").value=s.pgn;
    render(s.result);
    extras=new Map(s.extras);selectedCards=new Map(s.selectedCards);discoveries=new Map(s.discoveries);plans=new Map(s.plans);study=new Map(s.study);studyId=id;
    for(const c of extras.values())$("timeline").querySelector('button[data-ply="'+c.ply+'"]')?.classList.add("chosen");
    selectPly(s.result.timeline[s.selectedPly-1]?.ply||s.result.timeline[0].ply);
    $("status").textContent="저장 복기를 다시 열었습니다.";
    $("studyStatus").textContent="복기 불러오기 완료 · 저장된 분석을 재사용했습니다.";
  }catch(e){$("studyStatus").textContent="복기 불러오기 실패: "+e.message}
  finally{studyBusy=false;$("saveStudy").disabled=!result}
}
$("saveStudy").addEventListener("click",saveStudy);
$("refreshStudy").addEventListener("click",refreshLibrary);
$("bookmark").addEventListener("click",()=>{
  if(!current)return;const n=studyRecord(current.ply);n.bookmarked=!n.bookmarked;if(!n.bookmarked)n.reviewed=false;studyChanged();renderStudyPosition();
});
$("markReviewed").addEventListener("click",()=>{
  if(!current)return;const n=studyRecord(current.ply);if(!n.bookmarked)return;n.reviewed=!n.reviewed;studyChanged();renderStudyPosition();
});
$("studyNote").maxLength=4000;
$("studyNote").addEventListener("input",()=>{if(current){studyRecord(current.ply).note=$("studyNote").value;studyChanged();renderStudyQueue()}});
refreshLibrary();
$("back").addEventListener("click",()=>{if(current)selectPly(current.ply)});
$("pgn").addEventListener("input",()=>{result=null;current=null;extras.clear();selectedCards.clear();discoveries.clear();plans.clear();coachTopics.clear();study.clear();studyId=null;studyRevision++;$("saveStudy").disabled=true;$("review").classList.add("hidden");$("export").disabled=true;$("status").textContent="기보가 바뀌었습니다. 다시 분석하세요."});
$("run").addEventListener("click",async()=>{
  if(busy||studyBusy||!$("pgn").value.trim())return;
  busy=true;result=null;current=null;studyRevision++;$("saveStudy").disabled=true;$("review").classList.add("hidden");$("export").disabled=true;
  $("run").disabled=$("pgn").disabled=$("count").disabled=true;
  $("status").textContent="전체 수순을 실제 Stockfish로 검사하고 상세 해설을 생성하는 중입니다.";
  try{
    const response=await fetch("/api/review",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify({pgn:$("pgn").value,max_cards:Number($("count").value)})});
    const data=await response.json();
    if(!response.ok)throw Error(data.error||"분석 실패");
    if(data.schema!=="c3x-game-review-v1"||data.timeline.length!==data.summary.total_plies)throw Error("복기 응답 불일치");
    render(data);$("status").textContent="대국 전체 분석 완료";
  }catch(e){$("status").textContent="복기 실패: "+e.message}
  finally{busy=false;$("run").disabled=$("pgn").disabled=$("count").disabled=false}
});
$("export").addEventListener("click",()=>{
  if(!result)return;const briefCards=[...result.cards,...extras.values()];const briefs=briefCards.map(c=>{try{return "\n\n"+C3XReviewBrief.markdown(c,plans.get(c.ply+"|"+c.engine_report.root_candidates.map(r=>r.move_uci).join("|")))}catch{return ""}});const url=URL.createObjectURL(new Blob([result.markdown,...briefs,...Array.from(extras.values()).sort((a,b)=>a.ply-b.ply||C3XReviewCards.key(a).localeCompare(C3XReviewCards.key(b))).map(c=>"\n\n## "+c.label+" — "+c.rival_san+" 추가 상세 해설 ("+c.profile+")\n\n"+c.markdown),...Array.from(discoveries.entries()).sort((a,b)=>a[0]-b[0]).map(([ply,scout])=>"\n\n## "+ply+"번째 반수 — 추가 대안 탐색\n\n깊이 "+scout.depth+" · "+scout.scout_candidates.map(v=>v.rank+". "+v.san+" "+(v.score_cp===null?"mate "+v.mate_plies:v.score_cp+" cp")+" ["+v.bound+"]").join("; ")),...Array.from(plans.entries()).filter(([key,p])=>briefCards.some(c=>key===c.ply+"|"+c.engine_report.root_candidates.map(r=>r.move_uci).join("|")&&C3XReviewBrief.samePair(c,p))).map(([key,p])=>"\n\n## "+key+" — 미래 계획 비교\n\n"+p.answers.coverage.join("\n\n")+"\n\n"+p.answers.common_plan.join("\n\n")+"\n\n"+p.answers.comparison.map(g=>g.label+": "+g.counts.map((n,i)=>n+"/"+g.denominators[i]).join(" / ")).join("\n\n")+"\n\n"+p.roots.map(r=>r.san+": "+r.paths.map(path=>path.frames.map(f=>f.san).join(" ")).join("; ")).join("\n\n")+"\n\n"+(p.answers.first_reply_bounds?.length?"첫 응수 전체를 기준으로 한 확인 가능 범위\n\n"+p.answers.first_reply_bounds.map(item=>formatReplyBounds(item,p.roots)).join("\n")+"\n\n논리적 범위이며 확률이나 평가값 우위가 아닙니다.\n\n":"")+p.answers.limitations),...Array.from(study.entries()).filter(([,n])=>n.bookmarked||n.note).map(([ply,n])=>"\n\n## "+result.timeline[ply-1].display_label+" — 개인 복습 기록\n\n"+(n.bookmarked?(n.reviewed?"복습 완료":"복습 예정")+"\n\n":"")+n.note)],{type:"text/markdown;charset=utf-8"}));
  const a=document.createElement("a");a.href=url;a.download="C3X-game-review.md";document.body.append(a);a.click();a.remove();URL.revokeObjectURL(url)
});
