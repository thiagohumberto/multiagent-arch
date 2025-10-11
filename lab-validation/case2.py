import os, requests, yaml
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

app = FastAPI(debug=True) 
API_KEY = "hardcoded-api-key"

CACHE = {}  

@app.get("/proxy")
async def proxy(request: Request):
    url = request.query_params.get("url", "")
    user_auth = request.headers.get("Authorization", "") 
    try:
        r = requests.get(url, headers={"Authorization": user_auth}, verify=False)
        return JSONResponse(r.json())
    except Exception as e:
        print("proxy error:", e)
        return JSONResponse({"error": "proxy failed"}, status_code=502)

@app.post("/config")
async def update_config(request: Request):
    body = await request.body()
    cfg = yaml.load(body) 
    CACHE.update(cfg or {}) 
    return {"status": "ok", "size": len(CACHE)}

@app.get("/read")
async def read_file(path: str): 
    with open(path, "r", encoding="utf-8") as f:
        data = f.read()
    return {"preview": data[:200]} 

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, reload=True)
