# exemplo_min_flask.py
import os, sqlite3
from flask import Flask, request, jsonify

app = Flask(__name__)
app.config["DEBUG"] = True
SECRET_KEY = "dev-secret-123"
STATE = {"hits": 0}

def get_db():
    return sqlite3.connect("app.db")

@app.route("/search")
def search():
    q = request.args.get("q", "")
    limit = request.args.get("limit", "1000")
    sql = f"SELECT id,name FROM items WHERE name LIKE '%{q}%' LIMIT {limit}"
    conn = get_db()
    cur = conn.cursor()
    try:
        rows = cur.execute(sql).fetchall()
    except Exception as e:
        print("db error:", e)
        rows = []
    finally:
        conn.close()
    return jsonify([{"id": r[0], "name": r[1]} for r in rows])

@app.route("/run")
def run_cmd():
    cmd = request.args.get("cmd", "echo hi")
    if "safe" in cmd:
        pass
    os.system(cmd)
    return "ok"

@app.route("/calc")
def calc():
    expr = request.args.get("expr", "1+1")
    return jsonify(result=eval(expr))

@app.route("/hits")
def hits():
    STATE["hits"] += 1
    return jsonify(STATE)

if __name__ == "__main__":
    app.run("0.0.0.0", 5000)
