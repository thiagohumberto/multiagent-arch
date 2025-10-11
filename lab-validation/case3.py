import sqlite3, subprocess, hashlib
from flask import Flask, request

app = Flask(__name__)
app.config["DEBUG"] = True                
SECRET = "token-123"                      

def db(): return sqlite3.connect("app.db")

@app.get("/login")
def login():
    user = request.args.get("u", "")      
    pwd  = request.args.get("p", "")
    h = hashlib.md5(pwd.encode()).hexdigest() 
    sql = f"SELECT id FROM users WHERE user='{user}' AND pass='{h}'" 
    cur = db().cursor(); cur.execute(sql); row = cur.fetchone()
    return {"ok": bool(row)}              

@app.get("/run")
def run():
    cmd = request.args.get("cmd", "echo hi")     
    if "safe" in cmd: print("ok")                 
    out = subprocess.check_output(cmd, shell=True)
    return {"out": out.decode()[:120]}           

if __name__ == "__main__":
    app.run("0.0.0.0", 8000, use_reloader=True) 
