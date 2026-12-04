"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const B=require("./c3x_review_brief.js");
function receipt(kind){return {schema:"c3x-evidence-receipt-v1",kind,identity:{schema:"c3x-comparison-identity-v1",fen:"fixture",origin_fen:"origin",history_uci:["a","b","c","d"],pair:["e2e4","d2d4"]}};}
function card(){return {evidence_receipt:receipt("CANDIDATE_COMPARISON"),played_san:"e4",rival_san:"d4",fen:"fixture",history_ply_count:4,
engine_report:{root_candidates:[{move_uci:"e2e4"},{move_uci:"d2d4"}],depth_stability:{status:"UNRESOLVED",gaps_cp:{8:12,12:-4}}},
narrative:{roots:[{uci:"e2e4",immediate_text:"e4 fact"},{uci:"d2d4",immediate_text:"d4 fact"}],comparison:"equal horizon",equal_horizon_plies:1},
branches:[{san:"e4",pv:[{san:"e4"}]},{san:"d4",pv:[{san:"d4"}]}]};}
function plan(){return {evidence_receipt:receipt("SAMPLED_PLAN"),schema:"c3x-p10-plan-coach-v1",fen:"fixture",history_ply_count:4,pair:["e2e4","d2d4"],roots:[
{uci:"e2e4",san:"e4",paths:[{terminal:null,goals:["central"],frames:[{san:"e4"}]},{terminal:null,goals:[],frames:[{san:"e4"}]}]},
{uci:"d2d4",san:"d4",paths:[{terminal:null,goals:[],frames:[{san:"d4"}]},{terminal:"1-0",goals:null,frames:[{san:"d4"}]}]}],
answers:{comparison:[{goal:"central",counts:[999,999]}]}};}
test("contrast is recomputed, terminal excluded, concrete witnesses",()=>{
 const b=B.compile(card(),plan());assert.equal(b.planStatus,"MATCHED");assert.equal(b.selectedGoal,"central");
 assert.deepEqual(b.goals[0].counts,[1,0]);assert.deepEqual(b.goals[0].ns,[2,1]);assert.equal(b.goals[0].witnesses.length,3);
 assert.match(b.verdict,/확정되지/);assert.match(B.markdown(card(),plan()),/미충족 예시/);
});
test("wrong pair/history cannot enter summary",()=>{for(const p of [{...plan(),pair:["d2d4","e2e4"]},{...plan(),history_ply_count:5},{...plan(),fen:"other"}]){
 const b=B.compile(card(),p);assert.equal(b.planStatus,"MISMATCH");assert.deepEqual(b.goals,[]);
}});
test("absent plan and swapped narrative handled",()=>{assert.equal(B.compile(card(),null).planStatus,"MISSING");let c=card();c.narrative.roots.reverse();assert.throws(()=>B.compile(c,null),/PAIR/);});
test("zero denominator never becomes a preference",()=>{let p=plan();p.roots[1].paths=[{terminal:"1-0",goals:null,frames:[]}];const b=B.compile(card(),p);assert.equal(b.goals[0].gap,null);assert.match(B.goalText(b.goals[0],b.names),/부족/);});

test("late material detail exposes both lines without changing primary verdict",()=>{
 let c=card();
 c.narrative.late_material={text:"late detail",common_end_ply:2};
 c.narrative.late_material_highlighted=false;
 c.branches[0].pv.push({san:"e5"});c.branches[1].pv.push({san:"d5"});
 const b=B.compile(c,null);
 assert.equal(b.pv.lines[0].frames.length,1);
 assert.equal(b.lateDetail.lines[0].frames.length,2);
 assert.match(B.markdown(c,null),/late detail/);
 c.narrative.late_material_highlighted=true;
 const h=B.compile(c,null);assert.equal(h.pv.lines[0].frames.length,2);assert.equal(h.lateDetail,null);
});

test("certificate is pair/path bound and not confused with observed failure",()=>{
 const c=card(),p=plan(),root=p.roots[0],path=root.paths.find(x=>x.goals.length===0);
 path.trace_uci=["e2e4","e7e5","g1f3","b8c6","f1b5"];
 path.frames=path.trace_uci.map(san=>({san}));
 root.local_certificates=[{status:"CERTIFICATE",certificate:{schema:"c3x-local-goal-certificate-v1",root_fen:c.fen,history_origin_fen:"origin",history_uci:["a","b","c","d"],trace_uci:path.trace_uci.slice(0,4),goals:["central"],legal_count:2,rows:[{uci:"a"},{uci:"b"}]}}];
 let g=B.compile(c,p).goals[0];assert.equal(g.certificates.length,1);assert.match(B.markdown(c,p),/국소 불가능성 증명/);
 root.local_certificates[0].certificate.trace_uci[0]="d2d4";
 assert.equal(B.compile(c,p).goals[0].certificates.length,0);
});

test("same FEN and count but different exact histories cannot merge",()=>{
 const c=card(),p=plan();p.evidence_receipt.identity.history_uci=["b","a","c","d"];
 assert.equal(B.compile(c,p).planStatus,"MISMATCH");
 delete p.evidence_receipt;assert.equal(B.compile(c,p).planStatus,"LEGACY_SCOPE_HOLD");
 assert.equal(B.compile(c,p).goals.length,0);
});

test("candidate-specific evidence bound to full identity and factual scope",()=>{
 const c=card(),p=plan();
 c.candidate_hypotheses={schema:"c3x-candidate-hypotheses-v1",receipt:receipt("CANDIDATE_HYPOTHESES"),observations:[
 {id:"rook_file",status:"DIFFERENT",kind:"RULE_FACT",values:[[],["a1:open"]],text:"rook fact",witnesses:[]}]};
 assert.equal(B.compile(c,p).observations.length,1);
 assert.match(B.markdown(c,p),/rook fact/);
 c.candidate_hypotheses.receipt.identity.history_uci.reverse();
 assert.equal(B.compile(c,p).observations.length,0);
});

test("same capture graph requires exact scope and replay branch identity",()=>{
 const c=card();const frames=[{uci:"e2e4",san:"e4"},{uci:"d5e4",san:"dxe4"},{uci:"g1f3",san:"Nf3"}];
 c.capture_graph={schema:"c3x-same-capture-graph-v1",receipt:receipt("SAME_CAPTURE_CONTRAST"),edges:[{
  id:"d5e4:p:P:e4",capture:{uci:"d5e4"},text:"capture contrast",branches:[
   {root:"e2e4",status:"MATCHED_CAPTURE",loss_cp:100,trace_uci:frames.map(x=>x.uci),frames},
   {root:"d2d4",status:"ILLEGAL",loss_cp:null,trace_uci:["d2d4"],frames:[{uci:"d2d4",san:"d4"}]}]}]};
 assert.equal(B.compile(c,null).captureEdges.length,1);
 assert.match(B.markdown(c,null),/capture contrast/);
 c.capture_graph.edges[0].branches[0].frames[1].uci="a7a6";
 assert.equal(B.compile(c,null).captureEdges.length,0);
});

test("relation graph binds child FEN and suppresses malformed relation",()=>{
 const c=card();c.branches[0].pv[0].fen="A";c.branches[1].pv[0].fen="B";
 c.relation_graph={schema:"c3x-relational-contrast-v1",receipt:receipt("RELATIONAL_CONTRAST"),scope:"geometry",
 children:[{uci:"e2e4",fen:"A"},{uci:"d2d4",fen:"B"}],edges:[{id:"edge",kind:"attack",squares:["a1","a8"],pieces:["R","r"],present:[true,false],before:false,stationary:true}]};
 assert.equal(B.compile(c,null).relations.count,1);assert.match(B.markdown(c,null),/a1 → a8/);
 c.relation_graph.children[0].fen="wrong";assert.equal(B.compile(c,null).relations,null);
 c.relation_graph.children[0].fen="A";c.relation_graph.edges[0].squares[0]="x9";assert.equal(B.compile(c,null).relations,null);
});

test("P23 only accepts complete relation-bound legal capture and actual sample membership",()=>{
 const c=card();c.fen="fixture w";c.evidence_receipt.identity.fen=c.fen;
 c.branches[0].pv[0].fen="A";c.branches[1].pv[0].fen="B";
 const e={id:"attack:a8:a1:r:R",kind:"attack",squares:["a8","a1"],pieces:["r","R"],present:[true,false],before:false,stationary:true};
 const rec=kind=>{const r=receipt(kind);r.identity.fen=c.fen;return r};
 c.relation_graph={schema:"c3x-relational-contrast-v1",receipt:rec("RELATIONAL_CONTRAST"),scope:"geometry",
 children:[{uci:"e2e4",fen:"A",terminal:false},{uci:"d2d4",fen:"B",terminal:false}],edges:[e]};
 c.engine_report.root_candidates[0].opponent_reply_probe={reply_lines:[{opponent_reply_uci:"a8a1"}],opponent_replies_total:3};
 c.engine_report.root_candidates[1].opponent_reply_probe={reply_lines:[{opponent_reply_uci:"h7h6"}],opponent_replies_total:2};
 const branches=[{status:"LEGAL_CAPTURE",geometric:true,legal_captures:[{uci:"a8a1",san:"Rxa1",sample_status:"SAMPLED"}],sample_size:1,total_legal_replies:3},
 {status:"GEOMETRY_ABSENT",geometric:false,legal_captures:[],sample_size:1,total_legal_replies:2}];
 c.legal_relation_responses={schema:"c3x-legal-relation-responses-v1",receipt:rec("LEGAL_RELATION_RESPONSES"),scope:"sample only",edges:[{id:e.id,squares:e.squares,pieces:e.pieces,branches}]};
 assert.equal(B.compile(c,null).legalRelations.edges.length,1);
 assert.match(B.markdown(c,null),/Rxa1/);
 branches[0].legal_captures[0].sample_status="NOT_IN_SAMPLE";assert.equal(B.compile(c,null).legalRelations,null);
 branches[0].legal_captures[0].sample_status="SAMPLED";
 c.legal_relation_responses.receipt.identity.history_uci.reverse();assert.equal(B.compile(c,null).legalRelations,null);
 c.legal_relation_responses.receipt.identity.history_uci.reverse();
 c.legal_relation_responses.edges=[];assert.equal(B.compile(c,null).legalRelations,null);
});
