"use strict";
const { chromium } = require("playwright");
const fs = require("fs");
(async()=>{
  const browser=await chromium.launch({headless:true});
  const page=await browser.newPage({viewport:{width:1360,height:920},acceptDownloads:true});
  const errors=[];page.on("pageerror",e=>errors.push(e.message));
  try{
    await page.goto("http://127.0.0.1:8765/review");
    const pgn='[Event "Exposed Morphy development game"]\n[Result "1-0"]\n\n1. e4 e5 2. Nf3 d6 3. d4 Bg4 4. dxe5 Bxf3 5. Qxf3 dxe5 6. Bc4 Nf6 7. Qb3 Qe7 8. Nc3 c6 9. Bg5 b5 10. Nxb5 cxb5 11. Bxb5+ Nbd7 12. O-O-O Rd8 13. Rxd7 Rxd7 14. Rd1 Qe6 15. Bxd7+ Nxd7 16. Qb8+ Nxb8 17. Rd8# 1-0';
    await page.locator("#pgn").fill(pgn);
    const resp=page.waitForResponse(r=>r.url().endsWith("/api/review")&&r.request().method()==="POST",{timeout:180000});
    await page.locator("#run").click();
    const response=await resp;
    if(response.status()!==200)throw Error("P8_HTTP_"+response.status());
    const data=await response.json();
    await page.getByText("대국 전체 분석 완료",{exact:true}).waitFor();
    if(await page.locator("#timeline button").count()!==33||
       await page.locator("#cards .card").count()!==6||
       await page.locator("#board .sq").count()!==64||
       await page.locator("#plot circle").count()!==data.timeline.filter(r=>r.white_played_cp!==null).length)
      throw Error("P8_REVIEW_RENDER_COUNTS");
    // P19: check actual server-produced candidate facts on every selected card.
    const observations=[];
    for(const c of data.cards){
      await page.locator('#timeline button[data-ply="'+c.ply+'"]').click();
      const selected=c.candidate_hypotheses.observations.filter(r=>r.status==="DIFFERENT");
      const section=page.locator("#candidateObservations");
      if((await section.count())!==Number(selected.length>0))throw Error("P19_RENDER_PRESENCE");
      for(const r of selected){
        if(!(await section.innerText()).includes(r.text))throw Error("P19_RENDER_FACT");
        if(!c.markdown.includes(r.text))throw Error("P19_EXPORT_FACT");
        observations.push({ply:c.ply,id:r.id,text:r.text,witnesses:r.witnesses.length});
      }
      if(await section.count()&&await section.locator("button").count()){
        await section.locator("button").last().click();
        if(!(await page.locator("#positionNote").innerText()).includes("3반수 이후"))throw Error("P19_WITNESS_REPLAY");
        await page.locator("#back").click();
      }
    }
    // Morphy cards are a valid zero-difference fixture; positive is tested separately.
    fs.writeFileSync("p19-observations.json",JSON.stringify(observations,null,2)+"\n");
    console.log("P19_BROWSER",JSON.stringify({observations:observations.length,witnesses:observations.reduce((a,r)=>a+r.witnesses,0)}));
    let overlayChecks=0;
    for(const c of data.cards){
      const e=c.relation_graph.edges.find(e=>e.stationary);
      if(!e)continue;
      await page.locator('#timeline button[data-ply="'+c.ply+'"]').click();
      const buttons=page.locator("#relationGraph .relation-item").first().locator("button");
      for(let i=0;i<2;i++){
        await buttons.nth(i).click();
        if(await page.locator("#board .sq").count()!==64||await page.locator("#board .relation-overlay").count()!==1||
           await page.locator("#board .relation-overlay polygon").count()!==(e.present[i]?e.squares.length-1:0))throw Error("P22_OVERLAY");
        overlayChecks++;
      }
      await page.screenshot({path:"p22-relations.png",fullPage:true});
      await page.locator("#back").click();
      if(await page.locator("#board .relation-overlay").count())throw Error("P22_STALE_OVERLAY");
    }
    if(!overlayChecks)throw Error("P22_POSITIVE_FIXTURE_MISSING");
    console.log("P22_BROWSER_PASS",JSON.stringify({overlayChecks,cleared:true}));
    let legalChecks=0,legalPosts=0;
    const countPosts=r=>{if(r.method()==="POST"&&r.url().includes("/api/"))legalPosts++};
    page.on("request",countPosts);
    for(const c of data.cards){
      const e=c.legal_relation_responses?.edges.find(e=>e.branches.some(b=>b.status==="LEGAL_CAPTURE"));
      if(!e)continue;
      await page.locator('#timeline button[data-ply="'+c.ply+'"]').click();
      const section=page.locator("#legalRelationResponses");
      const btns=section.locator("button").filter({hasNotText:"__never__"});
      if(!await section.count()||!await btns.count())throw Error("P23_RENDER");
      const all=section.locator("button");
      for(let i=0;i<await all.count();i++){
        const b=all.nth(i);if(await b.getAttribute("data-relation")!==e.id)continue;
        const index=Number(await b.getAttribute("data-branch"));
        await b.click();
        if(await page.locator("#board .sq").count()!==64||await page.locator("#board .relation-overlay").count()!==1||
          await page.locator("#board .relation-overlay polygon").count()!==(e.branches[index].geometric?1:0)||
          !(await page.locator("#positionNote").innerText()).includes("합법 포획"))throw Error("P23_BOARD");
        legalChecks++;
      }
      await page.screenshot({path:"p23-legal-relations.png",fullPage:true});
      await page.locator("#back").click();
      if(await page.locator("#board .relation-overlay").count())throw Error("P23_STALE_OVERLAY");
    }
    page.off("request",countPosts);
    if(legalPosts)throw Error("P23_UNEXPECTED_POST");
    console.log("P23_BROWSER",JSON.stringify({legalChecks,legalPosts,positive:legalChecks>0}));
    const card=data.cards[0];
    await page.locator('#timeline button[data-ply="'+card.ply+'"]').click();
    const pv=page.locator("#detail .branch button").first();
    await pv.click();
    if(!(await page.locator("#positionNote").innerText()).includes("1반수 이후"))
      throw Error("P8_PV_REPLAY_NOT_RENDERED");
    await page.locator("#back").click();
    if(!(await page.locator("#positionNote").innerText()).includes("실제 수"))
      throw Error("P8_BACK_TO_ROOT");
    const unc=data.timeline.find(r=>!data.cards.some(c=>c.ply===r.ply)&&r.status==="COMPARED");
    await page.locator('#timeline button[data-ply="'+unc.ply+'"]').click();
    if(!(await page.locator("#detail").innerText()).includes("상세 해설 대상에는 선정되지 않았습니다"))
      throw Error("P8_UNSELECTED_PREVIEW");
    const cardResponse=page.waitForResponse(r=>r.url().endsWith("/api/review/card")&&r.request().method()==="POST");
    await page.getByRole("button",{name:"이 국면 상세 해설",exact:true}).click();
    const extraResponse=await cardResponse;
    if(extraResponse.status()!==200)throw Error("P8_DRILLDOWN_HTTP_"+extraResponse.status());
    const extra=await extraResponse.json();
    await page.getByText("선택 국면 상세 해설 완료",{exact:true}).waitFor();
    if(extra.ply!==unc.ply||extra.history_ply_count!==unc.ply-1||extra.profile!=="quick"||
       await page.locator("#detail .branch button").count()===0)
      throw Error("P8_DRILLDOWN_CONTRACT");
    await page.locator("#cards button").first().click();
    if(!(await page.locator("#strategyNarrative").innerText()).includes("같은"))throw Error("P9_NARRATIVE_NOT_RENDERED");
    const initialPair=await page.locator("#detail h3").first().innerText();
    const scoutResp=page.waitForResponse(r=>r.url().endsWith("/api/rival")&&r.request().method()==="POST",{timeout:180000});
    await page.getByRole("button",{name:"깊이 14에서 새 대안 찾기",exact:true}).click();
    const scoutResponse=await scoutResp;
    if(scoutResponse.status()!==200)throw Error("P9_SCOUT_HTTP_"+scoutResponse.status());
    const scout=await scoutResponse.json();
    await page.getByText("새 대안 탐색 완료",{exact:true}).waitFor();
    if(scout.depth!==14||await page.locator("#detail h3").first().innerText()!==initialPair)
      throw Error("P9_SCOUT_CHANGED_FIXED_PAIR");
    const newRival=scout.scout_candidates.find(v=>v.uci!==card.engine_report.root_candidates[0].move_uci);
    const alternative=page.locator("#alternativeScout .row").filter({hasText:"#"+newRival.rank+" "+newRival.san+" ·"});
    const compareResp=page.waitForResponse(r=>r.url().endsWith("/api/review/card")&&r.request().method()==="POST",{timeout:180000});
    await alternative.getByRole("button",{name:"이 수와 비교"}).click();
    const compareResponse=await compareResp;
    if(compareResponse.status()!==200)throw Error("P9_COMPARE_HTTP_"+compareResponse.status());
    const newCard=await compareResponse.json();
    await page.getByText("선택 국면 상세 해설 완료",{exact:true}).waitFor();
    if(newCard.engine_report.root_candidates[1].move_uci!==newRival.uci||
       newCard.narrative.roots[1].uci!==newRival.uci)
      throw Error("P9_SELECTED_PAIR_MISMATCH");
    fs.writeFileSync("p9-rival-and-card.json",JSON.stringify({scout,newCard},null,2)+"\n");
    const planResp=page.waitForResponse(r=>r.url().endsWith("/api/review/plan")&&r.request().method()==="POST",{timeout:180000});
    await page.getByRole("button",{name:"두 후보의 미래 계획 비교",exact:true}).click();
    const planResponse=await planResp;
    if(planResponse.status()!==200)throw Error("P10_PLAN_HTTP_"+planResponse.status());
    const plan=await planResponse.json();
    await page.getByText("미래 계획 비교 완료",{exact:true}).waitFor();
    if(plan.schema!=="c3x-p10-plan-coach-v1"||plan.history_ply_count!==card.ply-1||
       plan.pair.join(",")!==newCard.engine_report.root_candidates.map(x=>x.move_uci).join(",")||
       plan.roots.some(r=>r.paths.length<1||r.paths.length>4))
      throw Error("P10_PLAN_IDENTITY");
    if(!(await page.locator("#reviewBrief").innerText()).includes("핵심 전략 비교"))throw Error("P14_BRIEF_MISSING");
    const proofReceipts=plan.roots.flatMap(r=>r.local_certificates||[]);
    if(proofReceipts.length<1)throw Error("P15_RECEIPTS_MISSING");
    let proofCount=0;
    for(const goal of ["central","material","mobility"]){
      await page.locator('#reviewBrief button[data-goal="'+goal+'"]').click();
      const expected=proofReceipts.filter(r=>r.certificate?.goals.includes(goal)).length;
      if(await page.locator("#reviewBrief .local-certificate").count()!==expected)throw Error("P15_PROOF_RENDER");
      proofCount+=expected;
    }
    fs.writeFileSync("p15-proof-receipt.json",JSON.stringify({proofCount,receipts:proofReceipts},null,2)+"\n");
    const briefGoal=page.locator("#reviewBrief button[data-goal=central]");
    await briefGoal.click();
    if(!(await page.locator("#reviewBrief .coach-answer").innerText()).includes("경로에서 관측"))throw Error("P14_GOAL_WITNESS");
    await page.getByRole("button",{name:"무엇이 달라지나?",exact:true}).click();
    if(!(await page.locator("#planCoach .coach-answer").innerText()).includes("기물값 유지 또는 증가"))
      throw Error("P10_GOAL_COMPARE");
    if(plan.answers.first_reply_bounds?.length!==3||!(await page.locator("#planCoach .coach-answer").innerText()).includes("첫 응수 전체를 기준으로 한 확인 가능 범위"))
      throw Error("P12_FIRST_REPLY_BOUNDS_NOT_RENDERED");
    for(const item of plan.answers.first_reply_bounds){
      if(item.roots.length!==2||item.roots.some(b=>b.confirmed+b.refuted+b.unresolved!==b.total))throw Error("P12_BOUND_PARTITION");
    }
    await page.getByRole("button",{name:"어떤 응수가 가능한가?",exact:true}).click();
    await page.locator("#planCoach .coach-answer .row button").first().click();
    if(!(await page.locator("#positionNote").innerText()).includes("1반수 이후"))
      throw Error("P10_PLAN_REPLAY");
    await page.getByRole("button",{name:"어디까지 믿을 수 있나?",exact:true}).click();
    if(!(await page.locator("#planCoach .coach-answer").innerText()).includes("목표 달성 비용"))
      throw Error("P10_SCOPE_NOT_RENDERED");
    await page.getByRole("button",{name:"공통 계획은?",exact:true}).click();
    fs.writeFileSync("p10-plan-coach.json",JSON.stringify(plan,null,2)+"\n");
    // Keep a second distinct manual comparison, then switch to the first without searching.
    const another=scout.scout_candidates.find(v=>v.uci!==newRival.uci&&v.uci!==card.engine_report.root_candidates[0].move_uci);
    if(!another)throw Error("P13_FIXTURE_NEEDS_TWO_DISTINCT_RIVALS");
    const anotherRow=page.locator("#alternativeScout .row").filter({hasText:"#"+another.rank+" "+another.san+" ·"});
    const anotherResp=page.waitForResponse(r=>r.url().endsWith("/api/review/card")&&r.request().method()==="POST",{timeout:180000});
    await anotherRow.getByRole("button",{name:"이 수와 비교"}).click();
    const anotherResponse=await anotherResp;
    if(anotherResponse.status()!==200)throw Error("P13_SECOND_CARD_HTTP_"+anotherResponse.status());
    const anotherCard=await anotherResponse.json();
    await page.getByText("선택 국면 상세 해설 완료",{exact:true}).waitFor();
    const firstKey=card.ply+"|"+newRival.uci+"|quick",secondKey=card.ply+"|"+another.uci+"|quick";
    if(anotherCard.engine_report.root_candidates[1].move_uci!==another.uci||
       await page.locator("#savedComparisons button").count()<3)
      throw Error("P13_CARD_RETENTION");
    let switchPosts=0;
    const countSwitch=r=>{if(r.method()==="POST"&&r.url().includes("/api/"))switchPosts++};
    page.on("request",countSwitch);
    await page.locator('#savedComparisons button[data-card-key="'+firstKey+'"]').click();
    if(switchPosts!==0||!(await page.locator("#detail h3").first().innerText()).endsWith(" vs "+newCard.rival_san)||
       !(await page.locator("#planCoach .coach-answer").innerText()).includes("첫 응수"))
      throw Error("P13_CACHED_PAIR_SWITCH");
    page.off("request",countSwitch);
    fs.writeFileSync("p13-multiple-cards.json",JSON.stringify({firstKey,secondKey,switchPosts,anotherCard},null,2)+"\n");
    const dl=page.waitForEvent("download");
    await page.locator("#export").click();
    const download=await dl;
    await download.saveAs("p8-browser-review.md");
    if(!fs.readFileSync("p8-browser-review.md","utf8").startsWith(data.markdown)||!fs.readFileSync("p8-browser-review.md","utf8").includes(extra.markdown)||!fs.readFileSync("p8-browser-review.md","utf8").includes("미래 계획 비교"))
      throw Error("P8_EXPORT_DRIFT");
    if(!fs.readFileSync("p8-browser-review.md","utf8").includes("첫 응수 전체를 기준으로 한 확인 가능 범위"))throw Error("P12_EXPORT_BOUNDS");
    if(!fs.readFileSync("p8-browser-review.md","utf8").includes(newCard.markdown)||!fs.readFileSync("p8-browser-review.md","utf8").includes(anotherCard.markdown))throw Error("P13_EXPORT_CARDS");
    await page.locator("#bookmark").click();
    await page.locator("#studyNote").fill("P11: 후보별 미래 계획과 응수 범위를 다시 비교");
    await page.locator("#markReviewed").click();
    await page.locator("#saveStudy").click();
    await page.getByText("복기 저장 완료",{exact:true}).waitFor();
    if(!(await page.locator("#studyProgress").innerText()).includes("1/1"))throw Error("P11_PROGRESS");
    await page.reload();
    await page.getByRole("button",{name:"이어 보기",exact:true}).waitFor();
    let restoreRequests=0;
    const countRequest=r=>{if(r.method()==="POST"&&r.url().includes("/api/"))restoreRequests++};
    page.on("request",countRequest);
    await page.getByRole("button",{name:"이어 보기",exact:true}).click();
    await page.getByText("저장 복기를 다시 열었습니다.",{exact:true}).waitFor();
    if(restoreRequests!==0||await page.locator("#timeline button").count()!==33||
       await page.locator("#studyNote").inputValue()!=="P11: 후보별 미래 계획과 응수 범위를 다시 비교"||
       !(await page.locator("#studyProgress").innerText()).includes("1/1")||
       !(await page.locator("#planCoach .coach-answer").innerText()).includes("첫 응수"))
      throw Error("P11_RESTORE_CONTRACT");
    await page.getByRole("button",{name:"무엇이 달라지나?",exact:true}).click();
    if(!(await page.locator("#planCoach .coach-answer").innerText()).includes("첫 응수 전체를 기준으로 한 확인 가능 범위")||restoreRequests!==0)
      throw Error("P12_RESTORE_BOUNDS");
    await page.getByRole("button",{name:"공통 계획은?",exact:true}).click();
    if(await page.locator('#savedComparisons button[data-card-key="'+firstKey+'"]').getAttribute("aria-pressed")!=="true"||await page.locator('#savedComparisons button[data-card-key="'+secondKey+'"]').count()!==1)throw Error("P13_RESTORE_CARDS");
    await page.locator('#savedComparisons button[data-card-key="'+secondKey+'"]').click();
    if(restoreRequests!==0||!(await page.locator("#detail h3").first().innerText()).endsWith(" vs "+anotherCard.rival_san))throw Error("P13_RESTORE_CACHED_SWITCH");
    await page.locator('#savedComparisons button[data-card-key="'+firstKey+'"]').click();
    page.off("request",countRequest);
    fs.writeFileSync("p11-study-receipt.json",JSON.stringify({restoreRequests,note:await page.locator("#studyNote").inputValue(),progress:await page.locator("#studyProgress").innerText(),plan:await page.locator("#planCoach .coach-answer").innerText()},null,2)+"\n");
    await page.screenshot({path:"p8-browser-desktop.png",fullPage:true});
    await page.setViewportSize({width:390,height:844});
    await page.screenshot({path:"p8-browser-mobile.png",fullPage:true});
    if(errors.length)throw Error(errors.join(";"));
    console.log("P8_BROWSER_PASS",JSON.stringify({timeline:33,cards:6,board:64,replay:true,drilldown:true,narrative:true,deep_scout:true,explicit_pair:true,plan_coach:true,study_restore:true,restore_engine_requests:0,export:true,errors:errors.length}));
  }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
