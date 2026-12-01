"use strict";
// Browser-local saved sessions. No cloud, network, or external file import.
// Structured clone retains native JSON evidence, including terminal/mate values.
const C3XStudyStore=(()=>{
  const DB="c3x-study-v1",STORE="reviews",SCHEMA="c3x-study-session-v1";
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
    if(s?.schema!==SCHEMA||typeof s.id!=="string"||typeof s.pgn!=="string"||
       s.result?.schema!=="c3x-game-review-v1"||!Array.isArray(s.result.timeline)||
       !s.result.timeline.length||s.result.timeline.length!==s.result.summary?.total_plies||
       !Array.isArray(s.result.cards)||!Array.isArray(s.extras)||!Array.isArray(s.discoveries)||
       !Array.isArray(s.plans)||!Array.isArray(s.study))
      throw Error("지원하지 않는 저장 세션입니다.");
    const rows=s.result.timeline;
    if(!rows.every((r,i)=>r.ply===i+1&&typeof r.fen_before==="string"&&typeof r.played_uci==="string"))
      throw Error("저장된 대국 수순이 일치하지 않습니다.");
    const cardOK=(ply,c)=>Number.isInteger(ply)&&rows[ply-1]?.fen_before===c?.fen&&
      c?.ply===ply&&c.engine_report?.root_candidates?.[0]?.move_uci===rows[ply-1].played_uci&&
      c.history_ply_count===ply-1;
    if(!s.result.cards.every(c=>cardOK(c.ply,c))||!s.extras.every(([ply,c])=>cardOK(ply,c))||
       !s.plans.every(([key,p])=>typeof key==="string"&&Array.isArray(p?.pair)&&p.pair.length===2&&
         Number.isInteger(p.history_ply_count)&&rows[p.history_ply_count]?.fen_before===p.fen&&
         rows[p.history_ply_count].played_uci===p.pair[0]&&
         key===(p.history_ply_count+1)+"|"+p.pair.join("|"))||
       !s.discoveries.every(([ply,d])=>rows[ply-1]?.fen_before===d?.fen&&rows[ply-1]?.played_uci===d?.played_uci)||
       !s.study.every(([ply,n])=>Number.isInteger(ply)&&ply>=1&&ply<=rows.length&&
         typeof n?.note==="string"&&n.note.length<=4000&&typeof n.bookmarked==="boolean"&&typeof n.reviewed==="boolean"))
      throw Error("저장된 국면·후보·복습 기록의 연결이 일치하지 않습니다.");
    return s;
  }
  return {
    schema:SCHEMA,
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
