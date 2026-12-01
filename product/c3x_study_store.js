"use strict";
// Browser-local saved sessions. No cloud, network, or external file import.
// Structured clone retains native JSON evidence, including terminal/mate values.
// Ordered candidate and profile identity, independent of DOM and IndexedDB.
const C3XReviewCards=(()=>{
  const BASE="base", UCI=/^[a-h][1-8][a-h][1-8][qrbn]?$/;
  function key(c){
    const roots=c?.engine_report?.root_candidates;
    if(!Number.isInteger(c?.ply)||c.ply<1||!Array.isArray(roots)||roots.length!==2||
       !roots.every(r=>typeof r?.move_uci==="string"&&UCI.test(r.move_uci))||
       roots[0].move_uci===roots[1].move_uci||!["quick","audit"].includes(c.profile))
      throw Error("해설 카드 후보 또는 분석 방식 불일치");
    return c.ply+"|"+roots[1].move_uci+"|"+c.profile;
  }
  function belongs(row,c){
    if(!row||c?.ply!==row.ply||c.fen!==row.fen_before||
       c.history_ply_count!==row.ply-1||
       c.engine_report?.root_candidates?.[0]?.move_uci!==row.played_uci)return false;
    try{key(c);return true}catch{return false}
  }
  function choices(ply,originals,extras){
    const out=[],original=originals.find(c=>c.ply===ply);
    if(original)out.push({key:BASE,card:original});
    for(const [id,c] of extras)if(c.ply===ply)out.push({key:id,card:c});
    return out;
  }
  function selected(ply,originals,extras,selection){
    const items=choices(ply,originals,extras),wanted=selection.get(ply);
    return items.find(x=>x.key===wanted)||items[0]||null;
  }
  function normalize(rows,originals,rawExtras,rawSelected,legacy){
    const seenOriginal=new Set(),extras=new Map(),selectedCards=new Map();
    for(const c of originals){
      if(!belongs(rows[c?.ply-1],c)||seenOriginal.has(c.ply))
        throw Error("저장된 기본 해설의 국면 불일치");
      seenOriginal.add(c.ply);
    }
    if(!Array.isArray(rawExtras)||(!legacy&&!Array.isArray(rawSelected)))
      throw Error("저장된 비교 목록 형식 불일치");
    const legacyPlies=new Set();
    for(const entry of rawExtras){
      if(!Array.isArray(entry)||entry.length!==2)throw Error("저장된 비교 항목 형식 불일치");
      const [id,c]=entry;
      if(!belongs(rows[c?.ply-1],c))throw Error("저장된 상세 해설의 국면 불일치");
      const canonical=key(c);
      if(extras.has(canonical)||(!legacy&&id!==canonical)||
         (legacy&&(id!==c.ply||legacyPlies.has(c.ply))))
        throw Error("저장된 비교 식별자 중복 또는 불일치");
      extras.set(canonical,c);
      if(legacy){legacyPlies.add(c.ply);selectedCards.set(c.ply,canonical)}
    }
    if(!legacy)for(const entry of rawSelected){
      if(!Array.isArray(entry)||entry.length!==2)throw Error("저장된 선택 형식 불일치");
      const [ply,id]=entry;
      if(!Number.isInteger(ply)||selectedCards.has(ply)||!rows[ply-1]||
         !choices(ply,originals,extras).some(x=>x.key===id))
        throw Error("저장된 선택 해설을 찾을 수 없습니다.");
      selectedCards.set(ply,id);
    }
    return {extras:Array.from(extras),selectedCards:Array.from(selectedCards)};
  }
  return {BASE,key,belongs,choices,selected,normalize};
})();
const C3XStudyStore=(()=>{
  const DB="c3x-study-v1",STORE="reviews",SCHEMA="c3x-study-session-v2",LEGACY="c3x-study-session-v1";
  function open(){
    return new Promise((resolve,reject)=>{
      const req=indexedDB.open(DB,1);
      req.onupgradeneeded=()=>req.result.createObjectStore(STORE,{keyPath:"id"});
      req.onsuccess=()=>resolve(req.result);
      req.onerror=()=>reject(req.error);
      req.onblocked=()=>reject(Error("보관함이 다른 탭에서 사용 중입니다."));
    });
  }
  async function transact(mode,run){
    const db=await open();
    try{return await new Promise((resolve,reject)=>{
      const tx=db.transaction(STORE,mode);
      const req=run(tx.objectStore(STORE));
      tx.oncomplete=()=>resolve(req.result);
      tx.onerror=()=>reject(tx.error||req.error);
      tx.onabort=()=>reject(tx.error||Error("보관함 저장이 취소됐습니다."));
    })}finally{db.close()}
  }
  function validate(s){
    if(![SCHEMA,LEGACY].includes(s?.schema)||typeof s.id!=="string"||typeof s.pgn!=="string"||
       s.result?.schema!=="c3x-game-review-v1"||!Array.isArray(s.result.timeline)||
       !s.result.timeline.length||s.result.timeline.length!==s.result.summary?.total_plies||
       !Array.isArray(s.result.cards)||!Array.isArray(s.extras)||!Array.isArray(s.discoveries)||
       !Array.isArray(s.plans)||!Array.isArray(s.study))
      throw Error("지원하지 않는 저장 세션입니다.");
    const rows=s.result.timeline;
    if(!rows.every((r,i)=>r.ply===i+1&&typeof r.fen_before==="string"&&typeof r.played_uci==="string"))
      throw Error("저장된 대국 수순이 일치하지 않습니다.");
    const normalized=C3XReviewCards.normalize(rows,s.result.cards,s.extras,s.selectedCards,s.schema===LEGACY);
    if(!s.plans.every(([key,p])=>typeof key==="string"&&Array.isArray(p?.pair)&&p.pair.length===2&&
         Number.isInteger(p.history_ply_count)&&rows[p.history_ply_count]?.fen_before===p.fen&&
         rows[p.history_ply_count].played_uci===p.pair[0]&&
         key===(p.history_ply_count+1)+"|"+p.pair.join("|"))||
       !s.discoveries.every(([ply,d])=>rows[ply-1]?.fen_before===d?.fen&&rows[ply-1]?.played_uci===d?.played_uci)||
       !s.study.every(([ply,n])=>Number.isInteger(ply)&&ply>=1&&ply<=rows.length&&
         typeof n?.note==="string"&&n.note.length<=4000&&typeof n.bookmarked==="boolean"&&typeof n.reviewed==="boolean"))
      throw Error("저장된 국면·후보·복습 기록의 연결이 일치하지 않습니다.");
    return {...s,...normalized,schema:SCHEMA};
  }
  return {
    schema:SCHEMA,validate,
    save:s=>transact("readwrite",store=>store.put(validate(s))),
    get:async id=>{const s=await transact("readonly",store=>store.get(id));if(!s)throw Error("저장 기록이 없습니다.");return validate(s)},
    list:async()=>{const rows=await transact("readonly",store=>store.getAll());return rows.map(s=>({
      id:s.id,updated:s.updated,label:s.label,plies:s.result?.timeline?.length||0,
      bookmarked:(s.study||[]).filter(([,n])=>n.bookmarked).length,
      reviewed:(s.study||[]).filter(([,n])=>n.bookmarked&&n.reviewed).length
    })).sort((a,b)=>String(b.updated).localeCompare(String(a.updated)))},
    remove:id=>transact("readwrite",store=>store.delete(id))
  };
})();

if(typeof module!=="undefined"&&module.exports)module.exports={C3XReviewCards,C3XStudyStore};
