"use strict";
// Deterministic presentation compiler. No new search, causal or value claim.
const C3XReviewBrief=(()=>{
  const SCOPE="관측된 수순·유한 탐색의 비교입니다. 엔진 내부의 선호 원인이나 실제 학습 효과를 입증하지 않습니다.";
  const labels={central:"중앙 공격 범위 확대",material:"기물값 유지 또는 증가",mobility:"마이너피스 활동 범위 확대"};
  function pair(card){return card?.engine_report?.root_candidates?.map(r=>r.move_uci)||[]}
  function sameArray(a,b){return Array.isArray(a)&&Array.isArray(b)&&a.length===b.length&&a.every((v,i)=>v===b[i]);}
  function identityOf(record,kind,p){
    const r=record?.evidence_receipt,i=r?.identity;
    if(r?.schema!=="c3x-evidence-receipt-v1"||r.kind!==kind||i?.schema!=="c3x-comparison-identity-v1"||
       i.fen!==record.fen||typeof i.origin_fen!=="string"||!sameArray(i.pair,p)||
       !Array.isArray(i.history_uci)||i.history_uci.length!==record.history_ply_count)return null;
    return i;
  }
  function samePair(card,plan){
    const p=pair(card);
    const a=identityOf(card,"CANDIDATE_COMPARISON",p),b=identityOf(plan,"SAMPLED_PLAN",p);
    return !!a&&!!b&&a.origin_fen===b.origin_fen&&sameArray(a.history_uci,b.history_uci)&&p.length===2&&plan?.schema==="c3x-p10-plan-coach-v1"&&plan.fen===card.fen&&plan.history_ply_count===card.history_ply_count&&
      Array.isArray(plan.pair)&&plan.pair.length===2&&p.every((u,i)=>u===plan.pair[i]&&u===plan.roots?.[i]?.uci);
  }
  function pathWitness(root,goal,want){
    const p=root.paths.find(p=>p.terminal===null&&Array.isArray(p.goals)&&p.goals.includes(goal)===want);
    return p?{san:root.san,achieved:want,frames:p.frames}:null;
  }
  function certificates(plan,root,g){
    return (root.local_certificates||[]).flatMap(r=>{
      const c=r.certificate;
      if(r.status!=="CERTIFICATE"||c?.schema!=="c3x-local-goal-certificate-v1"||
         c.root_fen!==plan.fen||c.history_origin_fen!==plan.evidence_receipt.identity.origin_fen||
         !sameArray(c.history_uci,plan.evidence_receipt.identity.history_uci)||
         c.trace_uci?.length!==4||c.trace_uci[0]!==root.uci||
         !Array.isArray(c.goals)||!c.goals.includes(g)||!Number.isInteger(c.legal_count)||c.legal_count<1||
         c.rows?.length!==c.legal_count||new Set(c.rows.map(v=>v.uci)).size!==c.legal_count)return [];
      const path=root.paths.find(p=>p.trace_uci?.slice(0,4).join(",")===c.trace_uci.join(","));
      if(!path||path.goals===null||path.goals.includes(g))return [];
      return [{san:root.san,frames:path.frames.slice(0,4),legalCount:c.legal_count,goal:g}];
    });
  }
  function certificateText(c){
    return c.san+" · 이 응수까지 고정하면 합법적인 다음 우리 수 "+c.legalCount+"개 모두 해당 목표를 달성하지 못한다. 이 한 수의 범위에서만 성립한다.";
  }
  function goalRecords(plan){
    const roots=plan.roots;
    return Object.keys(labels).map(g=>{
      const counts=roots.map(r=>r.paths.filter(p=>p.terminal===null&&Array.isArray(p.goals)&&p.goals.includes(g)).length);
      const ns=roots.map(r=>r.paths.filter(p=>p.terminal===null&&Array.isArray(p.goals)).length);
      const bound=plan.answers?.first_reply_bounds?.find(b=>b.goal===g);
      const gap=ns.every(n=>n>0)?counts[0]/ns[0]-counts[1]/ns[1]:null;
      const witnesses=roots.flatMap(r=>[pathWitness(r,g,true),pathWitness(r,g,false)].filter(Boolean));
      return {goal:g,label:labels[g],counts,ns,gap,bound,witnesses,certificates:roots.flatMap(r=>certificates(plan,r,g))};
    });
  }
  function candidateObservations(card,p){
    const packet=card.candidate_hypotheses;
    const a=identityOf(card,"CANDIDATE_COMPARISON",p);
    const h=packet?.receipt?.identity;
    if(!a||packet?.schema!=="c3x-candidate-hypotheses-v1"||
       packet.receipt?.kind!=="CANDIDATE_HYPOTHESES"||h?.schema!==a.schema||
       h.fen!==a.fen||h.origin_fen!==a.origin_fen||!sameArray(h.pair,a.pair)||!sameArray(h.history_uci,a.history_uci))return [];
    return (packet.observations||[]).filter(r=>r.status==="DIFFERENT"&&
      ["RULE_FACT","BOUNDED_LEGAL_FACT"].includes(r.kind)&&typeof r.text==="string"&&Array.isArray(r.values)&&r.values.length===2&&
      Array.isArray(r.witnesses)&&r.witnesses.every(w=>[0,1].includes(w.candidate)&&
        Array.isArray(w.frames)&&Array.isArray(w.trace_uci)&&w.trace_uci[0]===p[w.candidate]&&
        sameArray(w.frames.map(f=>f.uci),w.trace_uci)));
  }
  function captureEdges(card,p){
    const graph=card.capture_graph,a=identityOf(card,"CANDIDATE_COMPARISON",p),h=graph?.receipt?.identity;
    if(!a||graph?.schema!=="c3x-same-capture-graph-v1"||graph.receipt?.kind!=="SAME_CAPTURE_CONTRAST"||
      h?.schema!==a.schema||h.fen!==a.fen||h.origin_fen!==a.origin_fen||
      !sameArray(h.pair,a.pair)||!sameArray(h.history_uci,a.history_uci)||!Array.isArray(graph.edges))return [];
    const seen=new Set();
    return graph.edges.filter(e=>{
      if(typeof e.id!=="string"||seen.has(e.id)||typeof e.text!=="string"||
        !Array.isArray(e.branches)||e.branches.length!==2||typeof e.capture?.uci!=="string")return false;
      if(!e.branches.every((r,i)=>r.root===p[i]&&Array.isArray(r.trace_uci)&&r.trace_uci[0]===p[i]&&
         Array.isArray(r.frames)&&sameArray(r.frames.map(f=>f.uci),r.trace_uci)&&
         ["TERMINAL","ILLEGAL","DIFFERENT_CAPTURE","UNDEFINED_TERMINAL","MATCHED_CAPTURE"].includes(r.status)&&
         (r.status==="MATCHED_CAPTURE"?Number.isInteger(r.loss_cp)&&r.loss_cp>=0&&r.trace_uci.length===3&&r.trace_uci[1]===e.capture.uci:r.loss_cp===null)))return false;
      seen.add(e.id);return true;
    });
  }
  function relationGraph(card,p){
    const g=card.relation_graph,a=identityOf(card,"CANDIDATE_COMPARISON",p),h=g?.receipt?.identity;
    if(!a||g?.schema!=="c3x-relational-contrast-v1"||g.receipt?.kind!=="RELATIONAL_CONTRAST"||
       h?.schema!==a.schema||h.fen!==a.fen||h.origin_fen!==a.origin_fen||!sameArray(h.pair,a.pair)||
       !sameArray(h.history_uci,a.history_uci)||!Array.isArray(g.children)||g.children.length!==2||
       !g.children.every((c,i)=>c.uci===p[i]&&c.fen===card.branches?.[i]?.pv?.[0]?.fen)||
       !Array.isArray(g.edges)||typeof g.scope!=="string")return null;
    const seen=new Set(),valid=g.edges.every(e=>{
      if(typeof e.id!=="string"||seen.has(e.id)||!["attack","defense","shield"].includes(e.kind)||
         !Array.isArray(e.squares)||e.squares.length!==(e.kind==="shield"?3:2)||
         !e.squares.every(s=>typeof s==="string"&&/^[a-h][1-8]$/.test(s))||new Set(e.squares).size!==e.squares.length||
         !Array.isArray(e.pieces)||e.pieces.length!==e.squares.length||!e.pieces.every(s=>/^[KQRBNPkqrbnp]$/.test(s))||
         !Array.isArray(e.present)||e.present.length!==2||!e.present.every(v=>typeof v==="boolean")||
         e.present[0]===e.present[1]||typeof e.stationary!=="boolean"||typeof e.before!=="boolean")return false;
      seen.add(e.id);return true;
    });
    if(!valid)return null;
    const stationary=g.edges.filter(e=>e.stationary);
    return {children:g.children,scope:g.scope,total:g.edges.length,count:stationary.length,edges:stationary.slice(0,12)};
  }
  function legalRelations(card,p,geometry){
    const g=card.legal_relation_responses,a=identityOf(card,"CANDIDATE_COMPARISON",p),h=g?.receipt?.identity;
    if(!geometry||!a||g?.schema!=="c3x-legal-relation-responses-v1"||g.receipt?.kind!=="LEGAL_RELATION_RESPONSES"||
       h?.schema!==a.schema||h.fen!==a.fen||h.origin_fen!==a.origin_fen||!sameArray(h.pair,a.pair)||!sameArray(h.history_uci,a.history_uci)||
       !Array.isArray(g.edges)||typeof g.scope!=="string")return null;
    const victim=a.fen.split(" ")[1]==="w"?/^[PNBRQ]$/:/^[pnbrq]$/;
    const expected=card.relation_graph.edges.filter(e=>e.stationary&&e.kind==="attack"&&victim.test(e.pieces[1]));
    if(g.edges.length!==expected.length)return null;
    const seen=new Set();
    for(const e of g.edges){
      const src=expected.find(r=>r.id===e.id);
      if(!src||seen.has(e.id)||!sameArray(e.squares,src.squares)||!sameArray(e.pieces,src.pieces)||
         !Array.isArray(e.branches)||e.branches.length!==2)return null;
      seen.add(e.id);
      for(const [i,b] of e.branches.entries()){
        const terminal=geometry.children[i].terminal,probe=card.engine_report.root_candidates[i]?.opponent_reply_probe;
        if(b.geometric!==src.present[i]||!Array.isArray(b.legal_captures))return null;
        if(terminal){if(b.status!=="TERMINAL"||b.legal_captures.length)return null;continue;}
        if(!["GEOMETRY_ABSENT","GEOMETRIC_NOT_LEGAL","LEGAL_CAPTURE"].includes(b.status)||
           (b.status==="GEOMETRY_ABSENT")!==!src.present[i]||
           (b.status==="LEGAL_CAPTURE")!==(b.legal_captures.length>0)||
           !Number.isInteger(b.total_legal_replies)||b.total_legal_replies<1)return null;
        const tokens=probe?.reply_lines?.map(r=>r.opponent_reply_uci);
        if(!tokens||b.sample_size!==tokens.length||b.total_legal_replies!==probe.opponent_replies_total)return null;
        const moves=new Set();
        for(const c of b.legal_captures){
          if(typeof c.uci!=="string"||!(/^[a-h][1-8][a-h][1-8][qrbn]?$/).test(c.uci)||
             c.uci.slice(0,4)!==src.squares.join("")||moves.has(c.uci)||typeof c.san!=="string"||
             c.sample_status!==(tokens.includes(c.uci)?"SAMPLED":"NOT_IN_SAMPLE"))return null;
          moves.add(c.uci);
        }
      }
    }
    return {scope:g.scope,children:geometry.children,edges:g.edges.map(e=>({...e,geometry:expected.find(r=>r.id===e.id)}))};
  }
  function legalRelationText(edge,names){
    const labels={TERMINAL:"종료 국면",GEOMETRY_ABSENT:"공격선 없음",GEOMETRIC_NOT_LEGAL:"공격선은 있으나 합법 포획 없음",LEGAL_CAPTURE:"합법 포획"};
    return edge.squares.join(" → ")+" · "+edge.branches.map((b,i)=>names[i]+": "+labels[b.status]+
      (b.legal_captures.length?" — "+b.legal_captures.map(c=>c.san+" ("+(c.sample_status==="SAMPLED"?"기존 표본 포함":"표본에 없음·순위 미확인")+")").join(", "):"")).join(" / ");
  }
  function relationText(e,names){
    const label={attack:"공격선",defense:"같은 편 기물에 대한 방어선",shield:"차폐 관계"}[e.kind];
    return e.squares.join(" → ")+" "+label+" · "+names.map((n,i)=>n+(e.present[i]?": 있음":": 없음")).join(" / ")+" · 관련 기물 위치 유지";
  }
  function compile(card,plan){
    const p=pair(card);
    if(p.length!==2||p[0]===p[1])throw Error("P14_PAIR_IDENTITY");
    const ns=card.narrative?.roots;
    if(ns&&(!Array.isArray(ns)||ns.length!==2||ns.some((r,i)=>r.uci!==p[i])))throw Error("P14_NARRATIVE_PAIR");
    const names=[card.played_san,card.rival_san];
    const d=card.engine_report.depth_stability;
    const preference=d.status==="SAMPLED_A_PREFERENCE"?names[0]:d.status==="SAMPLED_B_PREFERENCE"?names[1]:null;
    const gaps=Object.entries(d.gaps_cp||{}).map(([depth,value])=>({depth,value}));
    const verdict=preference?"측정 깊이에서는 "+preference+" 방향의 우세가 관측됐다.":"측정 깊이에서 두 수의 우열이 확정되지 않았다.";
    const immediate=ns?ns.map(r=>r.immediate_text):[];
    const horizon=card.narrative?.late_material_highlighted?card.narrative.late_material.common_end_ply:card.narrative?.equal_horizon_plies;
    const pv=ns?{text:card.narrative.comparison,lines:card.branches.map(b=>({san:b.san,frames:b.pv.slice(0,horizon)}))}:null;
    const late=card.narrative?.late_material;
    const lateDetail=late&&!card.narrative.late_material_highlighted?{
      text:late.text,lines:card.branches.map(b=>({san:b.san,frames:b.pv.slice(0,late.common_end_ply)}))}:null;
    const validPlan=samePair(card,plan);
    const goals=validPlan?goalRecords(plan):[];
    const ranked=goals.filter(g=>g.gap!==null&&g.gap!==0).sort((a,b)=>Math.abs(b.gap)-Math.abs(a.gap));
    const geometry=relationGraph(card,p);
    return {names,pair:p,verdict,gaps,immediate,pv,lateDetail,observations:candidateObservations(card,p),captureEdges:captureEdges(card,p),relations:geometry,legalRelations:legalRelations(card,p,geometry),goals,selectedGoal:ranked[0]?.goal||goals[0]?.goal||null,
      planStatus:validPlan?"MATCHED":plan?(card.evidence_receipt&&plan.evidence_receipt?"MISMATCH":"LEGACY_SCOPE_HOLD"):"MISSING",scope:SCOPE};
  }
  function goalText(g,names){
    if(g.gap===null)return g.label+": 비교 가능한 경로가 한쪽 이상 부족하다.";
    const counts=names.map((n,i)=>n+" "+g.counts[i]+"/"+g.ns[i]).join(" · ");
    return g.label+": "+counts+" 경로에서 관측. "+(g.gap===0?"표본 비율은 같다.":"표본 비율 차이는 전체 응수나 평가값의 우위를 뜻하지 않는다.");
  }
  function markdown(card,plan){
    const b=compile(card,plan);
    const lines=["### "+b.names.join(" vs ")+" — 근거 연결 요약",b.verdict,...b.immediate];
    if(b.pv)lines.push(b.pv.text,...b.pv.lines.map(l=>l.san+": "+l.frames.map(f=>f.san).join(" ")));
    if(b.lateDetail)lines.push("추가 변형 관측 (우열 근거로 채택하지 않음)",b.lateDetail.text,...b.lateDetail.lines.map(l=>l.san+": "+l.frames.map(f=>f.san).join(" ")));
    for(const r of b.observations){lines.push("국면별 대조 관측: "+r.text);for(const w of r.witnesses)lines.push(w.frames.map(f=>f.san).join(" "));}
    for(const e of b.captureEdges){lines.push("같은 포획 응수 대조: "+e.text);if(e.conflict)lines.push(e.conflict);for(const r of e.branches)lines.push(r.frames.map(f=>f.san).join(" "));}
    if(b.relations){lines.push("기물 관계 대조: "+b.relations.count+" / "+b.relations.total+"개",b.relations.scope);for(const e of b.relations.edges)lines.push(relationText(e,b.names));}
    if(b.legalRelations?.edges.length){lines.push("간접 공격선과 합법 응수",b.legalRelations.scope);for(const e of b.legalRelations.edges)lines.push(legalRelationText(e,b.names));}
    for(const g of b.goals){
      lines.push(goalText(g,b.names));
      for(const w of g.witnesses)lines.push(w.san+" · 목표 "+(w.achieved?"관측":"미충족")+" 예시: "+w.frames.map(f=>f.san).join(" "));
      for(const c of g.certificates)lines.push("국소 불가능성 증명: "+certificateText(c)+" 수순: "+c.frames.map(f=>f.san).join(" "));
    }
    if(b.planStatus!=="MATCHED")lines.push("이 후보쌍의 미래 계획 근거 미확보.");
    lines.push(b.scope);
    return lines.join("\n\n");
  }
  return {compile,samePair,goalText,certificateText,relationText,legalRelationText,markdown};
})();
if(typeof module!=="undefined"&&module.exports)module.exports=C3XReviewBrief;
