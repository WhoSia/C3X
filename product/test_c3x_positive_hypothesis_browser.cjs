"use strict";
// Actual R76 exposed source history plus synthetic final d5. No new learner claim.
const {chromium}=require("playwright"),fs=require("fs");
(async()=>{
 const browser=await chromium.launch({headless:true}),page=await browser.newPage({acceptDownloads:true,viewport:{width:1360,height:920}});
 const errors=[];page.on("pageerror",e=>errors.push(e.message));
 const response=(suffix)=>page.waitForResponse(r=>r.url().endsWith(suffix)&&r.request().method()==="POST",{timeout:180000});
 try{
  await page.goto("http://127.0.0.1:8765/review");
  await page.locator("#pgn").fill(fs.readFileSync("/tmp/p19-positive.pgn","utf8"));
  const [http]=await Promise.all([response("/api/review"),page.locator("#run").click()]);
  if(http.status()!==200)throw Error("P19_REVIEW_HTTP_"+http.status());
  const data=await http.json();await page.getByText("대국 전체 분석 완료",{exact:true}).waitFor();
  const row=data.timeline.at(-1);if(row.played_uci!=="d4d5")throw Error("P19_ROOT");
  await page.locator('#timeline button[data-ply="'+row.ply+'"]').click();
  if(!data.cards.some(c=>c.ply===row.ply)){
   const [res]=await Promise.all([response("/api/review/card"),page.getByRole("button",{name:"이 국면 상세 해설",exact:true}).click()]);
   if(res.status()!==200)throw Error("P19_INITIAL_CARD");
   await page.getByText("선택 국면 상세 해설 완료",{exact:true}).waitFor();
  }
  const [scoutHttp]=await Promise.all([response("/api/rival"),page.getByRole("button",{name:"깊이 14에서 새 대안 찾기",exact:true}).click()]);
  if(scoutHttp.status()!==200)throw Error("P19_SCOUT");
  const scout=await scoutHttp.json();await page.getByText("새 대안 탐색 완료",{exact:true}).waitFor();
  const rival=scout.scout_candidates.find(v=>v.uci==="c3d2");if(!rival)throw Error("P19_RIVAL_NOT_REPRODUCED");
  const choice=page.locator("#alternativeScout .row").filter({hasText:"#"+rival.rank+" "+rival.san+" ·"});
  const [res]=await Promise.all([response("/api/review/card"),choice.getByRole("button",{name:"이 수와 비교"}).click()]);
  if(res.status()!==200)throw Error("P19_CARD");
  const card=await res.json();await page.getByText("선택 국면 상세 해설 완료",{exact:true}).waitFor();
  const f=card.candidate_hypotheses.observations.find(r=>r.id==="capture_liability");
  if(f.values.join(",")!=="100,0"||f.witnesses[0].trace_uci.join(",")!=="d4d5,b4a2,c3b3")throw Error("P19_ACTUAL_WITNESS");
  const edge=card.capture_graph.edges.find(e=>e.capture.uci==="b4a2");
  if(!edge||edge.branches[0].loss_cp!==100)throw Error("P20_CAPTURE_GRAPH");
  const graph=page.locator("#captureGraph");
  if(!(await graph.innerText()).includes(edge.text))throw Error("P20_GRAPH_RENDER");
  await graph.locator("button").nth(2).click();
  if(!(await page.locator("#positionNote").innerText()).includes("3반수 이후"))throw Error("P20_GRAPH_REPLAY");
  await page.locator("#back").click();
  const section=page.locator("#candidateObservations");
  if(!(await section.innerText()).includes(f.text))throw Error("P19_RENDER");
  await section.locator("button").last().click();
  if(!(await page.locator("#positionNote").innerText()).includes("3반수 이후"))throw Error("P19_REPLAY");
  await page.locator("#back").click();
  const dl=page.waitForEvent("download");await page.locator("#export").click();await (await dl).saveAs("p19-positive.md");
  if(!fs.readFileSync("p19-positive.md","utf8").includes(f.text)||!fs.readFileSync("p19-positive.md","utf8").includes(edge.text))throw Error("P19_P20_EXPORT");
  await page.locator("#saveStudy").click();await page.getByText("복기 저장 완료",{exact:true}).waitFor();
  await page.reload();await page.getByRole("button",{name:"이어 보기",exact:true}).waitFor();
  let posts=0;page.on("request",r=>{if(r.method()==="POST"&&r.url().includes("/api/"))posts++});
  await page.getByRole("button",{name:"이어 보기",exact:true}).click();await page.getByText("저장 복기를 다시 열었습니다.",{exact:true}).waitFor();
  if(!(await section.innerText()).includes(f.text)||!(await graph.innerText()).includes(edge.text)||posts||errors.length)throw Error("P19_P20_RESTORE");
  await page.getByRole("button",{name:"평가 가리고 다시 비교",exact:true}).click();
  const recall=page.locator("#recallDialog");
  if(!await recall.isVisible()||await page.locator("#recallBoard .sq").count()!==64||await page.locator("#recallBoard .marked").count()!==0||
     (await page.locator("#recallResult").innerText())!==""||!(await page.locator("#recallReveal").isDisabled()))throw Error("P21_PROMPT");
  await page.locator('#recallOptions button[data-answer="uncertain"]').click();
  await page.locator("#recallReason").fill("비교 근거를 먼저 확인하고 싶다.");
  await page.locator("#recallReveal").click();
  const revealed=await page.locator("#recallResult").innerText();
  if(!revealed.includes("내 선택: 판단 보류")||!revealed.includes("내 판단 근거: 비교 근거를 먼저 확인하고 싶다.")||!revealed.includes(edge.text)||posts!==0)throw Error("P21_REVEAL "+JSON.stringify({revealed,posts}));
  await page.locator("#recallClose").click();
  if(await recall.isVisible())throw Error("P21_CLOSE");
  console.log("P21_RECALL_PASS",JSON.stringify({posts,board:64,unmarked:true,reveal:true}));
  fs.writeFileSync("p19-positive-receipt.json",JSON.stringify({ply:row.ply,observation:f,captureEdge:edge,posts,errors},null,2)+"\n");
  await page.screenshot({path:"p19-positive.png",fullPage:true});
  console.log("P19_POSITIVE_PASS",JSON.stringify({ply:row.ply,values:f.values,posts,errors:errors.length}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
