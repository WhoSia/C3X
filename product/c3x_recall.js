"use strict";
// A local practice interaction, not an outcome measure or a blinded learner trial.
const C3XRecallSession=class{
  #prompt;#details;#answer=null;#revealed=false;
  constructor(card,brief,swap=false){
    const roots=card.engine_report?.root_candidates;
    if(!Array.isArray(roots)||roots.length!==2||roots[0].move_uci===roots[1].move_uci||
       !Array.isArray(brief.names)||brief.names.length!==2||typeof card.fen!=="string")throw Error("P21_RECALL_CARD");
    const order=swap?[1,0]:[0,1];
    this.#prompt={fen:card.fen,options:order.map(i=>({id:roots[i].move_uci,san:brief.names[i]}))};
    const st=card.engine_report.depth_stability?.status;
    const preference=st==="SAMPLED_A_PREFERENCE"?roots[0].move_uci:st==="SAMPLED_B_PREFERENCE"?roots[1].move_uci:null;
    this.#details={preference,verdict:brief.verdict,immediate:[...brief.immediate],pv:brief.pv?.text||null,
      observations:brief.observations.map(r=>r.text),captureEdges:brief.captureEdges.map(e=>e.text)};
  }
  prompt(){return {fen:this.#prompt.fen,options:this.#prompt.options.map(x=>({...x}))}}
  answer(id,reason=""){
    if(this.#revealed||!(id==="uncertain"||this.#prompt.options.some(x=>x.id===id))||typeof reason!=="string"||reason.length>2000)throw Error("P21_RECALL_ANSWER");
    this.#answer={id,reason};return true;
  }
  reveal(){
    if(!this.#answer||this.#revealed)throw Error("P21_RECALL_STATE");
    this.#revealed=true;
    const p=this.#details.preference;
    return {answer:{...this.#answer},comparison:p===null?"UNRESOLVED":this.#answer.id==="uncertain"?"ABSTAINED":p===this.#answer.id?"ALIGNED":"DIFFERENT",
      verdict:this.#details.verdict,immediate:[...this.#details.immediate],pv:this.#details.pv,
      observations:[...this.#details.observations],captureEdges:[...this.#details.captureEdges]};
  }
};
if(typeof module!=="undefined"&&module.exports)module.exports=C3XRecallSession;
