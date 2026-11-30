"""JSON API for the React dashboard.
Keep this file in the same folder as common.py and the other tuner scripts."""
import csv
import io
import os
import re
import subprocess
import sys
import threading
from datetime import date, datetime
from decimal import Decimal
from html import escape

import mysql.connector
from flask import Flask, Response, jsonify, request

from common import (DEFAULTS, SHOP_DB, TUNER_DB, connect, get_settings)

BASE = os.path.dirname(os.path.abspath(__file__))
app = Flask(__name__)


# ---------------------------------------------------------------- database helpers
def fetch(sql, params=None):
    conn = connect(TUNER_DB)
    cur = conn.cursor(dictionary=True)
    cur.execute(sql, params or ())
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return rows


def execute(sql, params=None):
    conn = connect(TUNER_DB)
    cur = conn.cursor()
    cur.execute(sql, params or ())
    n = cur.rowcount
    cur.close()
    conn.close()
    return n


def clean(rows):
    """Make MySQL rows JSON-friendly (Decimal -> float, datetime -> text)."""
    out = []
    for r in rows:
        item = {}
        for k, v in r.items():
            if isinstance(v, Decimal):
                v = float(v)
            elif isinstance(v, (datetime, date)):
                v = v.isoformat()
            item[k] = v
        out.append(item)
    return out


def collect():
    """Everything the dashboard (and the printable report) needs, in one dict."""
    conn = connect(TUNER_DB)
    settings = get_settings(conn)
    conn.close()

    queries = clean(fetch("""
        SELECT q.query_id, q.query_text, q.calls, q.avg_time_ms,
               p.scan_type, p.rows_examined
        FROM query_log q LEFT JOIN query_plan p ON p.query_id = q.query_id
        WHERE q.avg_time_ms > %s ORDER BY q.avg_time_ms DESC
    """, (settings["slow_ms"],)))

    counts = clean(fetch("""
        SELECT (SELECT COUNT(*) FROM query_log)      AS captured,
               (SELECT COUNT(*) FROM query_plan)     AS analyzed,
               (SELECT COUNT(*) FROM recommendation) AS recommended
    """))[0]

    raw = fetch("""
        SELECT r.rec_id, r.query_id, r.suggested_sql, r.status,
               a.time_before_ms, a.time_after_ms, a.result, a.applied_at,
               a.index_size_kb, a.insert_overhead_pct, a.extra_ms_per_10k
        FROM recommendation r LEFT JOIN tuning_action a ON a.rec_id = r.rec_id
        ORDER BY r.rec_id, a.action_id
    """)
    latest = {}                          # newest test per recommendation
    for r in raw:
        latest[r["rec_id"]] = r
    recs = clean(list(latest.values()))

    indexes = clean(fetch("""SELECT index_name, table_name, column_name, created_at
                             FROM index_registry ORDER BY index_id"""))
    rewrites = clean(fetch("""
        SELECT w.rw_id, w.query_id, w.issue, w.severity, w.advice, w.example_sql,
               q.query_text
        FROM rewrite_suggestion w JOIN query_log q ON q.query_id = w.query_id
        WHERE w.status = 'open'
        ORDER BY FIELD(w.severity, 'high', 'medium', 'low'), w.rw_id
    """))
    cleanup = clean(fetch("""SELECT cs_id, table_name, index_name, reason, detail,
                                    size_kb, drop_sql
                             FROM cleanup_suggestion WHERE status = 'open' ORDER BY cs_id"""))
    history = clean(fetch("""SELECT snap_id, taken_at, label, avg_ms, max_ms, queries,
                                    live_indexes, index_kb
                             FROM history ORDER BY snap_id DESC LIMIT 40"""))[::-1]

    return {"settings": settings, "counts": counts, "queries": queries, "recs": recs,
            "indexes": indexes, "rewrites": rewrites, "cleanup": cleanup,
            "history": history}


@app.get("/api/dashboard")
def dashboard():
    return jsonify(collect())


# ---------------------------------------------------------------- settings
@app.put("/api/settings")
def save_settings():
    body = request.get_json(silent=True) or {}
    limits = {"slow_ms": (1, 100000), "min_improvement_pct": (1, 99),
              "min_gain_ms": (0, 10000), "max_insert_overhead_pct": (1, 1000)}
    clean_values = {}
    for key, (lo, hi) in limits.items():
        try:
            value = float(body[key])
        except (KeyError, TypeError, ValueError):
            return jsonify({"error": f"{key} must be a number"}), 400
        if not lo <= value <= hi:
            return jsonify({"error": f"{key} must be between {lo} and {hi}"}), 400
        clean_values[key] = value
    if body.get("mode") not in ("auto", "approval"):
        return jsonify({"error": "mode must be auto or approval"}), 400
    clean_values["mode"] = body["mode"]
    for key, value in clean_values.items():
        execute("INSERT INTO settings (name, `value`) VALUES (%s, %s) "
                "ON DUPLICATE KEY UPDATE `value` = VALUES(`value`)", (key, str(value)))
    return jsonify({"saved": True})


# ---------------------------------------------------------------- approval mode
@app.post("/api/recommendations/<int:rec_id>/<action>")
def decide(rec_id, action):
    if action not in ("approve", "reject"):
        return jsonify({"error": "Unknown action"}), 404
    new_status = "approved" if action == "approve" else "rejected"
    n = execute("UPDATE recommendation SET status = %s "
                "WHERE rec_id = %s AND status IN ('pending', 'approved')",
                (new_status, rec_id))
    return jsonify({"updated": n})


@app.post("/api/rewrites/<int:rw_id>/dismiss")
def dismiss_rewrite(rw_id):
    n = execute("UPDATE rewrite_suggestion SET status = 'dismissed' WHERE rw_id = %s",
                (rw_id,))
    return jsonify({"updated": n})


# ---------------------------------------------------------------- index cleanup
@app.post("/api/cleanup/<int:cs_id>/<action>")
def cleanup_action(cs_id, action):
    if action not in ("drop", "dismiss"):
        return jsonify({"error": "Unknown action"}), 404
    rows = fetch("SELECT * FROM cleanup_suggestion WHERE cs_id = %s AND status = 'open'",
                 (cs_id,))
    if not rows:
        return jsonify({"error": "Suggestion not found or already handled"}), 404
    r = rows[0]
    if action == "dismiss":
        execute("UPDATE cleanup_suggestion SET status = 'dismissed' WHERE cs_id = %s", (cs_id,))
        return jsonify({"updated": 1})

    if not (re.fullmatch(r"\w+", r["index_name"]) and re.fullmatch(r"\w+", r["table_name"])
            and r["index_name"] != "PRIMARY"):
        return jsonify({"error": "Refusing to drop that index"}), 400
    try:
        conn = connect(SHOP_DB)
        cur = conn.cursor()
        cur.execute(f"DROP INDEX `{r['index_name']}` ON `{SHOP_DB}`.`{r['table_name']}`")
        cur.close()
        conn.close()
    except mysql.connector.Error as e:
        return jsonify({"error": f"MySQL said: {e}"}), 400
    execute("UPDATE cleanup_suggestion SET status = 'dropped' WHERE cs_id = %s", (cs_id,))
    execute("DELETE FROM index_registry WHERE index_name = %s", (r["index_name"],))
    return jsonify({"updated": 1})


# ---------------------------------------------------------------- exports
def speedup(row):
    b, a = row.get("time_before_ms"), row.get("time_after_ms")
    return round(b / a, 1) if b is not None and a else ""


@app.get("/api/export/results.csv")
def export_csv():
    data = collect()
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(["rec_id", "query_id", "index", "status", "before_ms", "after_ms",
                "speedup_x", "result", "index_size_kb", "insert_overhead_pct",
                "extra_ms_per_10k_inserts", "tested_at"])
    for r in data["recs"]:
        w.writerow([r["rec_id"], r["query_id"], r["suggested_sql"], r["status"],
                    r["time_before_ms"], r["time_after_ms"], speedup(r), r["result"],
                    r["index_size_kb"], r["insert_overhead_pct"], r["extra_ms_per_10k"],
                    r["applied_at"]])
    return Response(out.getvalue(), mimetype="text/csv",
                    headers={"Content-Disposition": "attachment; filename=tuning_results.csv"})


def table_html(headers, rows):
    if not rows:
        return "<p class='none'>None.</p>"
    head = "".join(f"<th>{escape(h)}</th>" for h in headers)
    body = "".join(
        "<tr>" + "".join(f"<td>{escape('-' if c is None or c == '' else str(c))}</td>"
                         for c in row) + "</tr>" for row in rows)
    return f"<table><tr>{head}</tr>{body}</table>"


@app.get("/api/export/report")
def export_report():
    d = collect()
    s = d["settings"]
    tested = [r for r in d["recs"] if r["time_before_ms"] is not None]
    kept = [r for r in tested if r["result"] != "rolled_back"]
    dropped = len(tested) - len(kept)

    results = [[r["rec_id"], r["suggested_sql"],
                f"{r['time_before_ms']:.2f}" if r["time_before_ms"] is not None else None,
                f"{r['time_after_ms']:.2f}" if r["time_after_ms"] is not None else None,
                speedup(r),
                f"{r['index_size_kb']:.0f}" if r["index_size_kb"] is not None else None,
                f"{r['insert_overhead_pct']:.0f}%" if r["insert_overhead_pct"] is not None else None,
                "Kept" if r["result"] == "applied" or r["result"] == "kept"
                else ("Dropped" if r["result"] == "rolled_back" else r["status"])]
               for r in d["recs"]]
    slow = [[q["query_id"], q["query_text"], q["calls"], f"{q['avg_time_ms']:.0f}",
             q["scan_type"], q["rows_examined"]] for q in d["queries"]]
    rewrites = [[w["query_id"], w["severity"], w["issue"], w["advice"]] for w in d["rewrites"]]
    cleanup = [[c["index_name"], c["reason"], c["detail"],
                f"{c['size_kb']:.0f}" if c["size_kb"] is not None else None]
               for c in d["cleanup"]]
    history = [[h["taken_at"].replace("T", " ")[:19], h["label"], f"{h['avg_ms']:.2f}",
                f"{h['max_ms']:.2f}", h["live_indexes"], f"{h['index_kb']:.0f}"]
               for h in d["history"]]

    page = f"""<!DOCTYPE html><html><head><meta charset="utf-8">
<title>Query Tuner report</title>
<style>
 body {{ font-family: Georgia, serif; max-width: 980px; margin: 32px auto; color: #172033; padding: 0 20px; }}
 h1 {{ margin-bottom: 4px }} h2 {{ margin-top: 30px; border-bottom: 2px solid #172033; padding-bottom: 4px }}
 table {{ border-collapse: collapse; width: 100%; font: 13px "Segoe UI", sans-serif; margin-top: 8px }}
 th, td {{ border: 1px solid #C9D0DC; padding: 6px 8px; text-align: left; vertical-align: top }}
 th {{ background: #EEF1F6 }} .none {{ color: #5B6578; font-family: sans-serif }}
 p, li {{ font-family: "Segoe UI", sans-serif; font-size: 14px }}
 .btn {{ font: 14px sans-serif; padding: 8px 14px }} .btn.primary {{ background: #0E9F8E; border-color: #0E9F8E; color: #fff; }} .btn.primary:hover {{ background: #12A594; }} @media print {{ .btn {{ display: none }} }}
</style></head><body>
<button class="btn primary" onclick="window.print()">Print or save as PDF</button>
<h1>Self-Optimizing Query Tuner: results report</h1>
<p>Generated {datetime.now().strftime('%d %b %Y, %H:%M')}. Database tuned: {escape(SHOP_DB)}.</p>
<h2>Summary</h2>
<ul>
 <li>{len(d['queries'])} slow queries found (average above {s['slow_ms']:g} ms).</li>
 <li>{len(tested)} indexes tested: {len(kept)} kept, {dropped} dropped.</li>
 <li>Mode: {escape(s['mode'])}. An index is kept only if the query is at least
     {s['min_improvement_pct']:g}% faster, saves at least {s['min_gain_ms']:g} ms,
     and inserts do not slow down by more than {s['max_insert_overhead_pct']:g}%.</li>
</ul>
<h2>Index tests</h2>
{table_html(['Rec', 'Index', 'Before (ms)', 'After (ms)', 'Speedup (x)', 'Size (KB)', 'Insert cost', 'Result'], results)}
<h2>Slow queries</h2>
{table_html(['ID', 'Query', 'Runs', 'Avg (ms)', 'Plan', 'Rows read'], slow)}
<h2>Query rewrite suggestions</h2>
{table_html(['Query', 'Severity', 'Issue', 'Advice'], rewrites)}
<h2>Index cleanup suggestions</h2>
{table_html(['Index', 'Reason', 'Detail', 'Size (KB)'], cleanup)}
<h2>History</h2>
{table_html(['Time', 'Point', 'Average query (ms)', 'Slowest (ms)', 'Extra indexes', 'Index size (KB)'], history)}
</body></html>"""
    return Response(page, mimetype="text/html")


# ---------------------------------------------------------------- jobs (dashboard buttons)
JOBS = {
    "workload": [["workload.py"]],
    "tune": [["tune.py"]],
    "cycle": [["capture.py"], ["snapshot.py", "before"], ["analyze.py"], ["recommend.py"],
              ["rewrite_check.py"], ["tune.py"], ["cleanup_check.py"],
              ["snapshot.py", "after"]],
    "reset": [["reset.py"]],
}
state = {"running": False, "job": None, "step": None,
         "log": [], "error": None, "finished_at": None}
lock = threading.Lock()


def run_job(name):
    try:
        for cmd in JOBS[name]:
            label = " ".join(cmd)
            state["step"] = label
            p = subprocess.run([sys.executable, *cmd], cwd=BASE, capture_output=True,
                               text=True, timeout=900)
            output = (p.stdout + p.stderr).strip()
            state["log"].append({"script": label, "ok": p.returncode == 0,
                                 "output": output[-2500:]})
            if p.returncode != 0:
                state["error"] = f"{label} failed"
                break
    except Exception as e:                       # noqa: BLE001
        state["error"] = str(e)
    finally:
        state["running"] = False
        state["step"] = None
        state["finished_at"] = datetime.now().isoformat()


@app.post("/api/run/<name>")
def start_job(name):
    if name not in JOBS:
        return jsonify({"error": "Unknown job"}), 404
    with lock:
        if state["running"]:
            return jsonify(dict(state)), 409
        state.update(running=True, job=name, step=" ".join(JOBS[name][0]),
                     log=[], error=None, finished_at=None)
    threading.Thread(target=run_job, args=(name,), daemon=True).start()
    return jsonify(dict(state))


@app.get("/api/run-status")
def run_status():
    return jsonify(dict(state))


if __name__ == "__main__":
    app.run(port=5001, debug=True)
