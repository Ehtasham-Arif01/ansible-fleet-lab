"""Fleet demo app, configured via /etc/fleetapp/app.env."""
import os
import socket
import time
from html import escape

import redis
from flask import Flask, Response, jsonify

app = Flask(__name__)
STARTED = time.time()

CFG = {
    "server": os.environ.get("SERVER_NAME", socket.gethostname()),
    "ip": os.environ.get("SERVER_IP", "?"),
    "version": os.environ.get("APP_VERSION", "v?"),
    "color": os.environ.get("APP_COLOR", "#64748b"),
    "tagline": os.environ.get("APP_TAGLINE", ""),
    "os": os.environ.get("SERVER_OS", "?"),
    "cpus": os.environ.get("SERVER_CPUS", "?"),
    "mem": os.environ.get("SERVER_MEM_MB", "?"),
    "db": os.environ.get("REDIS_HOST", "?"),
}

db = redis.Redis(
    host=CFG["db"],
    port=int(os.environ.get("REDIS_PORT", "6379")),
    password=os.environ.get("REDIS_PASSWORD") or None,
    socket_timeout=0.5,
    socket_connect_timeout=0.5,
    decode_responses=True,
)


def fleet():
    """Web servers from the inventory, read on every request."""
    try:
        with open("/etc/fleetapp/fleet.txt") as f:
            return [line.strip() for line in f if line.strip() and not line.startswith("#")]
    except OSError:
        return []


def stats(count_visit):
    """Visit counters shared via Redis."""
    try:
        if count_visit:
            pipe = db.pipeline()
            pipe.incr("visits:total")
            pipe.hincrby("visits:by_server", CFG["server"], 1)
            pipe.execute()
        return {
            "db_ok": True,
            "total": int(db.get("visits:total") or 0),
            "by_server": {k: int(v) for k, v in db.hgetall("visits:by_server").items()},
        }
    except redis.RedisError as exc:
        return {"db_ok": False, "error": exc.__class__.__name__, "total": None, "by_server": {}}


def uptime():
    s = int(time.time() - STARTED)
    return f"{s // 3600}h {s % 3600 // 60}m {s % 60}s" if s >= 3600 else f"{s // 60}m {s % 60}s"


@app.get("/health")
def health():
    st = stats(False)
    body = {"status": "ok" if st["db_ok"] else "degraded", "server": CFG["server"],
            "version": CFG["version"], "db_ok": st["db_ok"]}
    # 200 even when the DB is down
    return jsonify(body)


@app.get("/api")
def api():
    st = stats(True)
    return jsonify({"server": CFG["server"], "ip": CFG["ip"], "version": CFG["version"],
                    "color": CFG["color"], **st})


@app.get("/")
def index():
    st = stats(True)
    c = {k: escape(str(v)) for k, v in CFG.items()}
    servers = fleet()
    rows_for = sorted(set(servers) | set(st["by_server"]))
    biggest = max(st["by_server"].values(), default=1) or 1
    rows = "".join(
        f'<div class="row{" me" if s == CFG["server"] else ""}"><span class="name">{escape(s)}</span>'
        f'<span class="bar"><i style="width:{100 * st["by_server"].get(s, 0) / biggest:.0f}%"></i></span>'
        f'<span class="num">{st["by_server"].get(s, 0)}</span></div>'
        for s in rows_for
    )
    if st["db_ok"]:
        db_html = (f'<div class="big">{st["total"]}</div><div class="muted">visits in total, '
                   f'counted in Redis on <b>{c["db"]}</b></div><div class="fleet">{rows}</div>')
    else:
        db_html = (f'<div class="dbdown">DATABASE UNREACHABLE</div><div class="muted">Redis on '
                   f'<b>{c["db"]}</b> does not answer ({escape(st["error"])}).<br>'
                   'Fix: run the playbook again.</div>')

    html = PAGE.format(**c, db_html=db_html, uptime=uptime(), fleet_size=len(servers))
    return Response(html, headers={"X-Served-By": CFG["server"], "Cache-Control": "no-store"})


PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{server} &middot; {version} &middot; Ansible Fleet</title>
<style>
  :root {{ --c: {color}; }}
  * {{ box-sizing: border-box; }}
  body {{ margin: 0; min-height: 100vh; font-family: system-ui, -apple-system, Segoe UI, Roboto, sans-serif;
         background: #0b1020; color: #e5e7eb; display: grid; place-items: center; padding: 24px; }}
  .wrap {{ width: min(1000px, 100%); display: grid; gap: 20px; grid-template-columns: 1.3fr 1fr; }}
  .card {{ background: #121a33; border: 1px solid #23305a; border-radius: 18px; padding: 28px; }}
  .hero {{ background: linear-gradient(140deg, var(--c), #0b1020 160%); border: 0; grid-row: span 2; }}
  .label {{ text-transform: uppercase; letter-spacing: .14em; font-size: 13px; opacity: .8; }}
  .server {{ font-size: clamp(64px, 11vw, 120px); font-weight: 800; line-height: 1; margin: 10px 0 4px; }}
  .ip {{ font-family: ui-monospace, monospace; font-size: 20px; opacity: .9; }}
  .ver {{ display: inline-block; margin-top: 22px; background: rgba(255,255,255,.18); padding: 8px 16px;
          border-radius: 999px; font-weight: 700; font-size: 22px; }}
  .tag {{ margin-top: 14px; font-size: 18px; opacity: .95; }}
  .facts {{ margin-top: 26px; display: grid; grid-template-columns: repeat(3, 1fr); gap: 10px; }}
  .facts div {{ background: rgba(0,0,0,.22); border-radius: 12px; padding: 10px 12px; font-size: 13px; }}
  .facts b {{ display: block; font-size: 17px; margin-top: 2px; }}
  .big {{ font-size: 64px; font-weight: 800; color: var(--c); filter: brightness(1.4); }}
  .muted {{ color: #94a3b8; font-size: 14px; line-height: 1.5; }}
  .fleet {{ margin-top: 18px; display: grid; gap: 8px; }}
  .row {{ display: grid; grid-template-columns: 60px 1fr 50px; gap: 10px; align-items: center; font-size: 15px; }}
  .row.me .name {{ color: #fff; font-weight: 700; }}
  .bar {{ height: 12px; background: #1e293b; border-radius: 6px; overflow: hidden; }}
  .bar i {{ display: block; height: 100%; background: var(--c); filter: brightness(1.3); transition: width .3s; }}
  .num {{ text-align: right; font-variant-numeric: tabular-nums; }}
  .dbdown {{ font-size: 26px; font-weight: 800; color: #f87171; margin: 8px 0; }}
  .flow {{ font-family: ui-monospace, monospace; font-size: 14px; line-height: 1.9; }}
  .flow b {{ color: var(--c); filter: brightness(1.5); }}
  .foot {{ grid-column: 1 / -1; display: flex; justify-content: space-between; align-items: center;
           color: #64748b; font-size: 13px; }}
  button {{ background: var(--c); color: #fff; border: 0; border-radius: 10px; padding: 10px 16px;
            font-weight: 700; cursor: pointer; font-size: 14px; }}
  @media (max-width: 760px) {{ .wrap {{ grid-template-columns: 1fr; }} .hero {{ grid-row: auto; }} }}
</style></head>
<body><div class="wrap">
  <section class="card hero">
    <div class="label">This page was served by</div>
    <div class="server">{server}</div>
    <div class="ip">{ip}</div>
    <div class="ver">{version}</div>
    <div class="tag">{tagline}</div>
    <div class="facts">
      <div>OS<b>{os}</b></div><div>vCPUs<b>{cpus}</b></div><div>Memory<b>{mem} MB</b></div>
    </div>
    <div class="facts" style="grid-template-columns:1fr 1fr">
      <div>App running for<b>{uptime}</b></div><div>Web servers in the fleet<b>{fleet_size}</b></div>
    </div>
  </section>
  <section class="card"><div class="label">Shared database</div>{db_html}</section>
  <section class="card"><div class="label">Request path</div>
    <div class="flow">browser &rarr; <b>lb</b> (nginx)<br>&nbsp;&nbsp;&rarr; <b>{server}</b> (gunicorn + flask)<br>
    &nbsp;&nbsp;&nbsp;&nbsp;&rarr; <b>db1</b> (redis)</div></section>
  <div class="foot"><span>Configured entirely by Ansible playbooks &middot; no manual steps</span>
    <button id="auto" onclick="toggle()">Auto-refresh: off</button></div>
</div>
<script>
  const on = localStorage.getItem("auto") === "1";
  document.getElementById("auto").textContent = "Auto-refresh: " + (on ? "on" : "off");
  if (on) setTimeout(() => location.reload(), 1000);
  function toggle() {{ localStorage.setItem("auto", on ? "0" : "1"); location.reload(); }}
</script>
</body></html>"""
