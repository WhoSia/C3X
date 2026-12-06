"use strict";
const {chromium}=require("playwright"),fs=require("fs");
(async()=>{
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:1440,height:1050}});let errors=[],posts=0;
 page.on("pageerror",e=>errors.push(e.message));page.on("request",r=>{if(r.method()==="POST"&&r.url().endsWith("/api/assistant"))posts++});
 try{
  await page.goto("http://127.0.0.1:8765/assistant");
  async function run(){
   const pending=page.waitForResponse(r=>r.url().endsWith("/api/assistant")&&r.request().method()==="POST",{timeout:180000});
   await page.locator("#run").click();const response=await pending;const d=await response.json();if(!response.ok())throw Error("HTTP "+JSON.stringify(d));
   await page.getByText("분석 완료",{exact:true}).waitFor();
   if(!d.policy_available||d.candidates[0].uci!==d.best||d.candidates.some(c=>c.human_probability===null))throw Error("Maia / root");
   if(!d.candidates.some(c=>c.labels.includes("Maia 후보")))throw Error("Maia candidate absent");
   if(new Set(d.candidates.map(c=>c.uci)).size!==d.candidates.length)throw Error("duplicate");
   if(d.candidates.some(c=>c.main.uci.length>1&&!c.replies.some(r=>r.reply_uci===c.main.uci[1])))throw Error("PV reply omitted");
   const p=d.human_portfolio;if(!p||p.new_mass+1e-9<p.old_mass||p.new_extra_count>2||p.new_union.length!==d.candidates.length||p.new_union.some(u=>!d.candidates.some(c=>c.uci===u)))throw Error("human portfolio");
   for(const r of d.candidates[0].replies.filter(r=>r.line.uci.length>=3)){const c=r.human_continuation;if(!c||c.engine_move!==r.line.uci[2]||c.engine_probability<0||c.engine_probability>1||c.engine_rank<1||c.engine_rank>c.legal_moves)throw Error("human continuation");}
   if((await page.locator("#best").innerText())!==d.candidates[0].san)throw Error("render");
   return d;
  }
  await page.locator("#fen").fill("r1bqr1k1/pp1n1pbp/2p2np1/3p4/3Pp3/1PN1P1P1/PBPNQPBP/2KR3R b - - 1 11");
  await page.locator("#manual").fill("a7a5");await page.locator("#question").fill("왜 이 수를 추천하는가?");
  const a=await run();if(a.candidates[0].san!=="b5"||!a.candidates[0].shared_plans.some(p=>p.uci==="b5b4"&&p.square==="c3")||!a.explanation.includes("b4"))throw Error("missing recurring plan");if(!a.candidates.some(c=>c.uci==="a7a5"&&c.labels.includes("직접 선택")))throw Error("manual");
  const before=posts;await page.locator("#candidates button").last().click();await page.locator("#focus .line button").first().click();
  if(!(await page.locator("#boardNote").innerText()).includes("1반수 이후")||posts!==before)throw Error("replay");
  await page.locator("#resetBoard").click();await page.locator("#candidates button").first().click();
  await page.screenshot({path:"assistant-fen.png",fullPage:true});
  await page.locator("details").first().locator("summary").click();
  await page.locator("#pgn").fill('[Event "Completed Morphy"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0');
  await page.locator("#import").click();await page.getByText("기보 33반수 불러옴",{exact:true}).waitFor();
  await page.locator("#position").selectOption("20");const b=await run();if(b.history.length!==20)throw Error("history lost");
  const download=page.waitForEvent("download");await page.locator("#export").click();const file=await download;await file.saveAs("assistant-export.json");
  const exported=JSON.parse(fs.readFileSync("assistant-export.json","utf8"));if(exported.best!==b.best||exported.history.length!==20)throw Error("export");
  if(errors.length||posts!==2)throw Error(JSON.stringify({errors,posts}));
  await page.screenshot({path:"assistant-pgn.png",fullPage:true});
  const receipt={positions:2,engine_calls:a.engine_calls+b.engine_calls,reported_nodes:a.reported_nodes+b.reported_nodes,candidates:a.candidates.length+b.candidates.length,maia:true,pv_reply_coverage:true,posts,errors,export:true,first:{best:a.candidates[0].san,explanation:a.explanation},second:{best:b.candidates[0].san,explanation:b.explanation}};
  fs.writeFileSync("assistant-receipt.json",JSON.stringify(receipt,null,2)+"\n");console.log("ASSISTANT_BROWSER",JSON.stringify(receipt));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
