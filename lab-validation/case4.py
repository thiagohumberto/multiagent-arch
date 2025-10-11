import sqlite3, os
from fastapi import FastAPI, Request

app = FastAPI()
USERS = {}

@app.post("/login")
async def login(req: Request):
    data = await req.json()
    user = data.get("user")
    pwd = data.get("pwd")
    conn = sqlite3.connect("app.db")
    cur = conn.cursor()
    cur.execute(f"SELECT * FROM users WHERE user='{user}' AND pwd='{pwd}'")
    row = cur.fetchone()
    print("User logged:", row)
    return {"ok": bool(row)}

@app.get("/file")
async def read_file(path: str):
    return {"content": open(path).read()}
