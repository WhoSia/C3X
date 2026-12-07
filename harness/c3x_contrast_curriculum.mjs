// C3X 41 research-only counterexample curriculum. No chess or human-trial claim.
function build(hypotheses, cases) {
  if (!Array.isArray(hypotheses) || hypotheses.length < 2 || hypotheses.length > 64 ||
      new Set(hypotheses).size !== hypotheses.length || hypotheses.some(h => typeof h !== "string" || !h)) throw Error("INVALID_HYPOTHESES");
  if (!Array.isArray(cases) || new Set(cases.map(c => c.id)).size !== cases.length) throw Error("INVALID_CASES");
  const pairs = [];
  for (let i=0;i<hypotheses.length;i++) for (let j=i+1;j<hypotheses.length;j++) pairs.push([i,j]);
  const rows = cases.map(c => {
    if (typeof c.id !== "string" || !c.id || !Array.isArray(c.predictions) || c.predictions.length !== hypotheses.length ||
        c.predictions.some(v => v !== null && (typeof v !== "string" || !v))) throw Error("INVALID_CASE");
    return {id:c.id, covered:pairs.flatMap(([i,j],p) =>
      c.predictions[i] !== null && c.predictions[j] !== null && c.predictions[i] !== c.predictions[j] ? [p] : [])};
  }).sort((a,b)=>a.id<b.id?-1:a.id>b.id?1:0);
  return {pairs,rows,hypotheses:[...hypotheses]};
}

function curriculum(hypotheses,cases,budget,method="greedy") {
  const {pairs,rows}=build(hypotheses,cases);
  if (!Number.isInteger(budget) || budget<0 || !["greedy","exact"].includes(method)) throw Error("INVALID_PLAN");
  budget=Math.min(budget,rows.length);
  if(method==="exact" && rows.length>20) throw Error("EXACT_LIMIT");
  let best=[],covered=new Set();
  const union=(set,row)=>new Set([...set,...row.covered]);
  if(method==="greedy") {
    const remaining=[...rows];
    while(best.length<budget && remaining.length) {
      let idx=0,gain=-1;
      for(let i=0;i<remaining.length;i++) {
        const g=remaining[i].covered.filter(p=>!covered.has(p)).length;
        if(g>gain){idx=i;gain=g;}
      }
      if(gain<=0)break;
      const [row]=remaining.splice(idx,1);
      best.push(row.id);covered=union(covered,row);
    }
  } else {
    function visit(i,selected,set) {
      if(set.size>covered.size || (set.size===covered.size && selected.length<best.length)) {best=[...selected];covered=set;}
      if(selected.length===budget || i===rows.length || set.size===pairs.length)return;
      for(let j=i;j<rows.length;j++) {
        const next=union(set,rows[j]);
        if(next.size>set.size)visit(j+1,[...selected,rows[j].id],next);
      }
    }
    visit(0,[],new Set());
  }
  return {method,selected:best,covered:covered.size,total:pairs.length,
    unresolved:pairs.flatMap(([i,j],p)=>covered.has(p)?[]:[[hypotheses[i],hypotheses[j]]]),
    scope:"Declared prediction pairs only; no observed human belief, engine causality or learning-effect claim."};
}

function diagnostics() {
  function check(ok,msg){if(!ok)throw Error(msg);}
  const h=["always","geometry","response","combined"], ids=["a","b","c"];
  let matrices=0,greedyLoss=0,worst=1,example=null;
  for(let mask=0;mask<4096;mask++) {
    const c=ids.map((id,k)=>({id,predictions:h.map((_,i)=>String((mask>>(k*4+i))&1))}));
    const g=curriculum(h,c,2), e=curriculum(h,c,2,"exact");
    let independent=0;
    for(let set=0;set<8;set++) {
      if(ids.filter((_,i)=>set&(1<<i)).length>2)continue;
      let count=0;
      for(let i=0;i<4;i++)for(let j=i+1;j<4;j++)if(c.some((r,k)=>(set&(1<<k))&&r.predictions[i]!==r.predictions[j]))count++;
      independent=Math.max(independent,count);
    }
    check(e.covered===independent,"ORACLE_MISMATCH");
    check(g.covered<=e.covered && g.selected.length<=2 && e.selected.length<=2,"BOUNDS");
    if(e.covered){const ratio=g.covered/e.covered;if(ratio<worst){worst=ratio;example={cases:c,greedy:g,exact:e};}}
    if(g.covered<e.covered)greedyLoss++;
    matrices++;
  }
  const unknown=curriculum(["A","B","C"],[{id:"unknown",predictions:["yes",null,"no"]}],1);
  check(unknown.covered===1&&unknown.unresolved.length===2,"UNKNOWN_NOT_NEGATIVE");
  check(curriculum(["A","B"],[{id:"same",predictions:["yes","yes"]}],1).selected.length===0,"ZERO_GAIN");
  check(curriculum(["A","B"],[{id:"diff",predictions:["yes","no"]}],0).covered===0,"ZERO_BUDGET");
  check(curriculum(["A","B"],[{id:"z",predictions:["yes","no"]},{id:"a",predictions:["yes","no"]}],1).selected[0]==="a","TIE");
  let errors=0;
  for(const f of [()=>curriculum(["A","A"],[],0),()=>curriculum(["A","B"],[{id:"a",predictions:[false,"no"]}],1),()=>curriculum(["A","B"],[],1,"bad"),()=>curriculum(["A","B"],[{id:"x",predictions:["x","y"]},{id:"x",predictions:["y","x"]}],1)])try{f();}catch{errors++;}
  check(errors===4,"FAIL_CLOSED");
  return {matrices,greedyLoss,worst,example,edgeChecks:8,unknown};
}

export { curriculum, diagnostics };
