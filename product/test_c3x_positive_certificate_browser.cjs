"use strict";
// Exposed R72 history + synthetic admitted root, not a new game/learner study.
const {chromium}=require("playwright"),fs=require("fs");
(async()=>{
 const browser=await chromium.launch({headless:true}),page=await browser.newPage({acceptDownloads:true,viewport:{width:1360,height:920}});
 const errors=[];page.on("pageerror",e=>errors.push(e.message));
 try{
   await page.goto("http://127.0.0.1:8765/review");
   await page.locator("#pgn").fill(fs.readFileSync("/tmp/p15-positive.pgn","utf8"));
   const response=page.waitForResponse(r=>r.url().endsWith("/api/review")&&r.request().method()==="POST",{timeout:180000});
   await page.locator("#run").click();
   const actual=await response;if(actual.status()!==200)throw Error("P15_POSITIVE_REVIEW_"+actual.status());
   const data=await actual.json();
   await page.getByText("대국 전체 분석 완료",{exact:true}).waitFor();
   const row=data.timeline.at(-1);
   if(row.played_uci!=="e2f1"||row.status!=="COMPARED")throw Error("P15_POSITIVE_ROOT");
   await page.locator('#timeline button[data-ply="'+row.ply+'"]').click();
   if(!data.cards.some(c=>c.ply===row.ply)){
     const res=page.waitForResponse(r=>r.url().endsWith("/api/review/card")&&r.request().method()==="POST",{timeout:180000});
     await page.getByRole("button",{name:"이 국면 상세 해설",exact:true}).click();
     if((await res).status()!==200)throw Error("P15_POSITIVE_CARD");
     await page.getByText("선택 국면 상세 해설 완료",{exact:true}).waitFor();
   }
   const planHttp=page.waitForResponse(r=>r.url().endsWith("/api/review/plan")&&r.request().method()==="POST",{timeout:180000});
   await page.getByRole("button",{name:"두 후보의 미래 계획 비교",exact:true}).click();
   const res=await planHttp;if(res.status()!==200)throw Error("P15_POSITIVE_PLAN");
   const plan=await res.json();await page.getByText("미래 계획 비교 완료",{exact:true}).waitFor();
   const certs=plan.roots[0].local_certificates.filter(r=>r.certificate?.goals.includes("central"));
   if(!certs.length)throw Error("P15_POSITIVE_CERT_NOT_REPRODUCED");
   await page.locator("#reviewBrief button[data-goal=central]").click();
   const shown=page.locator("#reviewBrief .local-certificate");
   const expected=plan.roots.flatMap(r=>r.local_certificates).filter(r=>r.certificate?.goals.includes("central")).length;
   if(await shown.count()!==expected)throw Error("P15_POSITIVE_RENDER");
   const before=await shown.first().innerText();
   if(!before.includes("합법적인 다음 우리 수")||!before.includes("이 한 수의 범위"))throw Error("P15_POSITIVE_SCOPE");
   await shown.first().locator("button").last().click();
   if(!(await page.locator("#positionNote").innerText()).includes("4반수 이후"))throw Error("P15_POSITIVE_REPLAY");
   await page.locator("#back").click();
   const dl=page.waitForEvent("download");await page.locator("#export").click();await (await dl).saveAs("p15-positive-export.md");
   if(!fs.readFileSync("p15-positive-export.md","utf8").includes("국소 불가능성 증명"))throw Error("P15_POSITIVE_EXPORT");
   await page.locator("#saveStudy").click();await page.getByText("복기 저장 완료",{exact:true}).waitFor();
   await page.reload();await page.getByRole("button",{name:"이어 보기",exact:true}).waitFor();
   let posts=0;page.on("request",r=>{if(r.method()==="POST"&&r.url().includes("/api/"))posts++});
   await page.getByRole("button",{name:"이어 보기",exact:true}).click();await page.getByText("저장 복기를 다시 열었습니다.",{exact:true}).waitFor();
   await page.locator("#reviewBrief button[data-goal=central]").click();
   if(await page.locator("#reviewBrief .local-certificate").count()!==expected||posts!==0||errors.length)throw Error("P15_POSITIVE_RESTORE");
   fs.writeFileSync("p15-positive-receipt.json",JSON.stringify({fixture:"R72 exposed historical prefix + synthetic e2f1",ply:row.ply,expected,posts,errors,certificates:certs},null,2)+"\n");
   await page.screenshot({path:"p15-positive.png",fullPage:true});
   console.log("P15_POSITIVE_PASS",JSON.stringify({ply:row.ply,expected,posts,errors:errors.length}));
 }finally{await browser.close()}
})().catch(e=>{console.error(e);process.exit(1)});
