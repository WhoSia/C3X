"use strict";
const {chromium}=require("playwright");
const fs=require("fs");
(async()=>{
 const browser=await chromium.launch({headless:true});
 const page=await browser.newPage({viewport:{width:1360,height:920}});
 let errors=[],posts=0;
 page.on("pageerror",e=>errors.push(e.message));
 page.on("request",r=>{if(r.method()==="POST"&&r.url().includes("/api/"))posts++});
 try{
  await page.goto("http://127.0.0.1:8765/review");
  await page.locator("#pgn").fill('[Event "Completed Morphy fixture"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0');
  const response=page.waitForResponse(r=>r.url().endsWith("/api/review")&&r.request().method()==="POST",{timeout:180000});
  await page.locator("#run").click();
  const resp=await response;if(!resp.ok())throw Error("P25_HTTP");
  const data=await resp.json();
  await page.getByText("대국 전체 분석 완료",{exact:true}).waitFor();
  const before=posts;let focus=0,comparisons=0,replays=0;
  for(const c of data.cards){
   await page.locator('#timeline button[data-ply="'+c.ply+'"]').click();
   const section=page.locator("#strategyTimeline");
   if(await section.count()!==1)throw Error("P25_SECTION");
   for(let i=0;i<2;i++){
    await section.locator('button[data-focus="'+i+'"]').click();
    if(await section.locator('button[data-focus="'+i+'"]').getAttribute("aria-pressed")!=="true")throw Error("P25_FOCUS");
    const root=c.strategy_timeline.roots[i];
    for(const change of root.main.first_changes)if(!(await section.innerText()).includes(change.text))throw Error("P25_CHANGE");
    focus++;
    const replay=section.locator(".coach-answer .row button").first();
    if(await replay.count()){await replay.click();if(!(await page.locator("#positionNote").innerText()).includes("1반수 이후"))throw Error("P25_REPLAY");replays++;}
   }
   await section.locator('button[data-focus="compare"]').click();
   if(!(await section.innerText()).includes("공통 관측 "+c.strategy_timeline.comparison.common_plies+"반수"))throw Error("P25_COMPARE");
   if(!c.markdown.includes("추천수의 의미와 시간적 변화"))throw Error("P25_EXPORT");
   comparisons++;
  }
  if(posts!==before||errors.length||!replays)throw Error("P25_SIDE_EFFECT "+JSON.stringify({before,posts,errors,replays}));
  await page.screenshot({path:"p25-browser.png",fullPage:true});
  const receipt={cards:data.cards.length,focus,comparisons,replays,additionalPosts:posts-before,errors};
  fs.writeFileSync("p25-receipt.json",JSON.stringify(receipt,null,2)+"\n");console.log("P25_BROWSER",JSON.stringify(receipt));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exitCode=1});
