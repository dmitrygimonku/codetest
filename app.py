#test comment
import os
import subprocess
import sys
import uuid
from contextlib import contextmanager

import mysql.connector
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
app.config["MAX_CONTENT_LENGTH"] = 20 * 1024 * 1024  # 20 MB per request

DB = dict(
    host=os.getenv("DB_HOST", "readandconnect.mysql.pythonanywhere-services.com"),
    user=os.getenv("DB_USER", "readandconnect"),
    password=os.getenv("DB_PASSWORD", "KUBaikal2311!"),
    database=os.getenv("DB_NAME", "readandconnect$codetest2"),
)
# Running submitted code executes it ON THE SERVER. Off unless explicitly enabled.
ENABLE_RUN = os.getenv("ENABLE_RUN") == "1"


@contextmanager
def cursor():
    con = mysql.connector.connect(**DB)
    cur = con.cursor()
    try:
        yield cur
        con.commit()
    finally:
        cur.close()
        con.close()


@app.get("/")
def index():
    sid = str(uuid.uuid4())  # new session on every page open
    with cursor() as cur:
        cur.execute(
            "INSERT INTO sessions (session_id, user_agent) VALUES (%s, %s)",
            (sid, (request.user_agent.string or "")[:255]),
        )
    return render_template("index.html", session_id=sid, enable_run=ENABLE_RUN)
  


@app.post("/api/submit")
def submit():
    d = request.get_json(force=True)
    sid, events, code = d.get("session_id"), d.get("events", []), d.get("final_code", "")
    with cursor() as cur:
        cur.execute("SELECT submitted_at FROM sessions WHERE session_id=%s", (sid,))
        row = cur.fetchone()
        if row is None:
            return jsonify(error="Unknown session. Reload the page."), 404
        if row[0] is not None:
            return jsonify(error="This session was already submitted."), 409
        cur.executemany(
            """INSERT INTO events
               (session_id, seq, t_ms, from_line, from_ch, to_line, to_ch, inserted, removed, origin)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)""",
            [
                (sid, i, int(e["t"]), int(e["fl"]), int(e["fc"]), int(e["tl"]), int(e["tc"]),
                 e["ins"], e["rem"], e.get("o"))
                for i, e in enumerate(events)
            ],
        )
        cur.execute(
            "UPDATE sessions SET submitted_at=NOW(), final_code=%s WHERE session_id=%s",
            (code, sid),
        )
    return jsonify(ok=True, events=len(events))


@app.get("/api/session/<sid>")
def get_session(sid):
    """Full change history, for building a replay or report."""
    with cursor() as cur:
        cur.execute("SELECT created_at, submitted_at, final_code FROM sessions WHERE session_id=%s", (sid,))
        s = cur.fetchone()
        if s is None:
            return jsonify(error="Not found"), 404
        cur.execute(
            """SELECT seq, t_ms, from_line, from_ch, to_line, to_ch, inserted, removed, origin
               FROM events WHERE session_id=%s ORDER BY seq""", (sid,))
        cols = ["seq", "t_ms", "from_line", "from_ch", "to_line", "to_ch", "inserted", "removed", "origin"]
        events = [dict(zip(cols, r)) for r in cur.fetchall()]
    return jsonify(session_id=sid, created_at=s[0], submitted_at=s[1], final_code=s[2], events=events)


@app.get("/replay")
@app.get("/replay/<sid>")
def replay(sid=None):
    return render_template("replay.html", session_id=sid or request.args.get("session_id", ""))


@app.post("/api/run")
def run():
    if not ENABLE_RUN:
        return jsonify(error="Run is disabled on this server (set ENABLE_RUN=1)."), 403
    code = (request.get_json(force=True).get("code") or "")
    try:
        p = subprocess.run([sys.executable, "-I", "-c", code],
                           capture_output=True, text=True, timeout=5)
        return jsonify(stdout=p.stdout[:20000], stderr=p.stderr[:20000], returncode=p.returncode)
    except subprocess.TimeoutExpired:
        return jsonify(stdout="", stderr="Stopped: code ran longer than 5 seconds.", returncode=-1)


if __name__ == "__main__":
    app.run(debug=True)
