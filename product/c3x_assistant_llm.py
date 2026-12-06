"""Optional single-call local language model transport. No remote API or request-selected URL."""
import http.client,json
class LocalOllama:
    def __init__(self,model,port=11434):
        if not isinstance(model,str) or not model.strip() or len(model)>128 or type(port) is not int or not 1024<=port<=65535:raise ValueError("ASSISTANT_LLM_CONFIG")
        self.model=model;self.port=port
    def __call__(self,prompt):
        data=json.dumps({"model":self.model,"prompt":prompt,"stream":False,"options":{"temperature":0.2,"num_predict":900}},ensure_ascii=False).encode()
        conn=http.client.HTTPConnection("127.0.0.1",self.port,timeout=120)
        try:
            conn.request("POST","/api/generate",data,{"Content-Type":"application/json"})
            res=conn.getresponse()
            raw=res.read(1048577)
            if res.status!=200 or len(raw)>1048576:raise RuntimeError("ASSISTANT_LLM_RESPONSE")
            result=json.loads(raw)
            if not isinstance(result,dict):raise RuntimeError("ASSISTANT_LLM_SCHEMA")
            if result.get("error") or result.get("done") is not True:raise RuntimeError("ASSISTANT_LLM_INCOMPLETE")
            answer=result.get("response")
            if not isinstance(answer,str) or not answer.strip():raise RuntimeError("ASSISTANT_LLM_EMPTY")
            return answer
        except http.client.HTTPException as exc:
            raise RuntimeError("ASSISTANT_LLM_TRANSPORT") from exc
        finally:conn.close()
