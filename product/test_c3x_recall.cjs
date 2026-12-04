"use strict";
const test=require("node:test"),assert=require("node:assert/strict"),Session=require("./c3x_recall.js");
function fixture(status="UNRESOLVED"){
 return [{fen:"sample",engine_report:{root_candidates:[{move_uci:"e2e4"},{move_uci:"d2d4"}],depth_stability:{status}}},
 {names:["e4","d4"],verdict:"measured verdict",immediate:["fact"],pv:{text:"line"},observations:[],captureEdges:[]}];
}
test("prompt has no score, preference or actual-move label and supports swap",()=>{
 const [c,b]=fixture();const q=new Session(c,b,true);
 assert.deepEqual(q.prompt(),{fen:"sample",options:[{id:"d2d4",san:"d4"},{id:"e2e4",san:"e4"}]});
 assert.throws(()=>q.reveal(),/STATE/);q.answer("d2d4","my reasoning");
 assert.equal(q.reveal().comparison,"UNRESOLVED");assert.throws(()=>q.reveal(),/STATE/);assert.throws(()=>q.answer("e2e4"),/ANSWER/);
});
test("sampled preference alignment is not a correctness grade",()=>{
 const [c,b]=fixture("SAMPLED_A_PREFERENCE");
 for(const [choice,outcome] of [["e2e4","ALIGNED"],["d2d4","DIFFERENT"],["uncertain","ABSTAINED"]]){
  const q=new Session(c,b,true);q.answer(choice);const a=q.reveal();assert.equal(a.comparison,outcome);assert.equal(a.verdict,b.verdict);assert.equal("correct" in a,false);
 }
});
test("invalid choice and excessive reason rejected",()=>{
 const [c,b]=fixture();const q=new Session(c,b);assert.throws(()=>q.answer("e2e5"),/ANSWER/);assert.throws(()=>q.answer("uncertain","a".repeat(2001)),/ANSWER/);
});
