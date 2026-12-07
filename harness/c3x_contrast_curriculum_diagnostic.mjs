import { curriculum, diagnostics } from "./c3x_contrast_curriculum.mjs";

function extendedDiagnostics() {
  const h=["H1","H2","H3","H4","H5","H6"];
  let tested=0,loss=0,worst=1,example=null;
  for(let a=0;a<32;a++)for(let b=0;b<32;b++)for(let c=0;c<32;c++){
    const cases=[a,b,c].map((x,i)=>({id:String(i),predictions:h.map((_,j)=>String((x>>j)&1))}));
    const g=curriculum(h,cases,2),e=curriculum(h,cases,2,"exact");
    let oracle=0;
    for(let set=0;set<8;set++){
      if(cases.filter((_,i)=>set&(1<<i)).length>2)continue;
      let n=0;
      for(let i=0;i<h.length;i++)for(let j=i+1;j<h.length;j++)
        if(cases.some((x,k)=>(set&(1<<k))&&x.predictions[i]!==x.predictions[j]))n++;
      oracle=Math.max(oracle,n);
    }
    if(e.covered!==oracle||g.covered>oracle)throw Error("EXTENDED_ORACLE");
    tested++;
    if(g.covered<e.covered){loss++;const t=g.covered/e.covered;if(t<worst){worst=t;example={cases,g,e};}}
  }
  if(tested!==32768||loss!==900||Math.abs(worst-11/12)>1e-12)throw Error("EXTENDED_REGRESSION");
  return {tested,loss,worst,example,scope:"Six declared binary hypotheses; last prediction fixed to zero by column complementation. Synthetic exhaustive model only."};
}

console.log(JSON.stringify({basic:diagnostics(),extended:extendedDiagnostics()},null,2));
