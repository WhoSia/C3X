"use strict";
const test=require("node:test"),assert=require("node:assert/strict");
const {C3XReviewCards:C,C3XStudyStore:S}=require("./c3x_study_store.js");
const row={ply:1,fen_before:"fixture",played_uci:"e2e4"};
function card(rival,profile="quick"){
  return {ply:1,fen:"fixture",history_ply_count:0,profile,rival_san:rival,
          engine_report:{root_candidates:[{move_uci:"e2e4"},{move_uci:rival}]}};
}
const a=card("d2d4"),b=card("g1f3"),audit=card("g1f3","audit");
function session(schema,extras,selectedCards){
  return {schema,id:"test",pgn:"fixture",result:{schema:"c3x-game-review-v1",timeline:[row],summary:{total_plies:1},cards:[a]},
    extras,selectedCards,discoveries:[],plans:[],study:[]};
}
test("legacy session migrates without erasing card or active selection",()=>{
  const old=session("c3x-study-session-v1",[[1,b]]);
  const s=S.validate(old);
  assert.equal(s.schema,S.schema);
  assert.deepEqual(s.extras,[[C.key(b),b]]);
  assert.deepEqual(s.selectedCards,[[1,C.key(b)]]);
  assert.equal(old.schema,"c3x-study-session-v1");
  assert.equal(C.selected(1,[a],new Map(s.extras),new Map(s.selectedCards)).card,b);
});
test("distinct rivals and profiles survive validation and original remains accessible",()=>{
  const s=S.validate(session(S.schema,[[C.key(b),b],[C.key(audit),audit]],[[1,C.BASE]]));
  assert.equal(C.choices(1,[a],new Map(s.extras)).length,3);
  assert.equal(C.selected(1,[a],new Map(s.extras),new Map(s.selectedCards)).card,a);
  assert.equal(C.selected(1,[a],new Map(s.extras),new Map([[1,C.key(audit)]])).card,audit);
});
test("duplicate, forged and invalid active identities reject",()=>{
  assert.throws(()=>S.validate(session(S.schema,[[C.key(b),b],[C.key(b),b]],[])));
  assert.throws(()=>S.validate(session(S.schema,[[C.key(a),b]],[])));
  assert.throws(()=>S.validate(session(S.schema,[],[[1,C.key(b)]])));
  assert.throws(()=>S.validate(session("c3x-study-session-v1",[[1,a],[1,b]])));
  assert.throws(()=>S.validate(session(S.schema,[[C.key(b),{...b,history_ply_count:1}]],[])));
});
test("unselected extra fallback and wrong position isolation",()=>{
  assert.equal(C.selected(1,[],new Map([[C.key(b),b]]),new Map()).card,b);
  assert.equal(C.selected(2,[a],new Map([[C.key(b),b]]),new Map()),null);
});
