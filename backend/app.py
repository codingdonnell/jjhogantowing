"""
JJ Hogan Towing backend (Flask) - runs on Render.

Environment variables (set in the Render dashboard, never commit them):
    OWNER_PASSWORD       password for the website's Owner Portal
    NOTIFY_URL           Google Apps Script web app that emails jjhogantowing@yahoo.com
    ALLOWED_ORIGINS      comma-separated site origins allowed to call the API
    VAPI_WEBHOOK_SECRET  optional: matches the Secret set on Vapi's Server URL
    VAPI_PRIVATE_KEY     optional: lets the Owner Portal list calls straight from Vapi
    VAPI_ASSISTANT_ID    60d84772-b793-47c7-83ef-423e931a9ed4
"""
import hmac
import json
import os
import re
import threading
from datetime import datetime, timezone

import requests
from flask import Flask, abort, jsonify, request

OWNER_PASSWORD = os.getenv("OWNER_PASSWORD", "")
NOTIFY_URL = os.getenv("NOTIFY_URL", "")
WEBHOOK_SECRET = os.getenv("VAPI_WEBHOOK_SECRET", "")
VAPI_PRIVATE_KEY = os.getenv("VAPI_PRIVATE_KEY", "")
ASSISTANT_ID = os.getenv("VAPI_ASSISTANT_ID", "60d84772-b793-47c7-83ef-423e931a9ed4")
ALLOWED = [o.strip() for o in os.getenv(
    "ALLOWED_ORIGINS",
    "https://jjhogantowing.com,https://www.jjhogantowing.com,https://jjhogantowing.onrender.com",
).split(",") if o.strip()]
DATA_FILE = os.getenv("DATA_FILE", "tow_calls.jsonl")
_lock = threading.Lock()

app = Flask(__name__)


@app.after_request
def cors(resp):
    origin = request.headers.get("Origin", "")
    if origin in ALLOWED:
        resp.headers["Access-Control-Allow-Origin"] = origin
        resp.headers["Vary"] = "Origin"
        resp.headers["Access-Control-Allow-Headers"] = "Content-Type, X-Owner-Key"
        resp.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return resp


@app.route("/api/<path:_any>", methods=["OPTIONS"])
def preflight(_any):
    return ("", 204)


def now():
    return datetime.now(timezone.utc).isoformat()


def save(record):
    with _lock, open(DATA_FILE, "a", encoding="utf-8") as f:
        f.write(json.dumps(record) + "\n")


def notify(details, summary, urgent=False):
    """Email the owner through the existing Apps Script (same format as a Vapi call report)."""
    if not NOTIFY_URL:
        return
    payload = {"message": {"type": "end-of-call-report",
                           "analysis": {"structuredData": dict(details, urgent=urgent), "summary": summary}}}
    try:
        requests.post(NOTIFY_URL, json=payload, timeout=15)
    except requests.RequestException as e:
        app.logger.warning("notify failed: %s", e)


def clean(body, key, limit=300):
    return str(body.get(key) or "").strip()[:limit]


@app.get("/")
def health():
    return jsonify({"ok": True, "service": "JJ Hogan Towing API"})


@app.post("/api/dispatch")
def dispatch():
    b = request.get_json(silent=True) or {}
    name, phone, pickup = clean(b, "name"), clean(b, "phone"), clean(b, "pickup")
    if not name or not pickup or len(re.sub(r"\D", "", phone)) < 10:
        return jsonify({"error": "Name, a 10-digit callback number and pickup location are required."}), 400
    urgent = "hazard" in clean(b, "safety").lower()
    details = {
        "name": name, "callback_number": phone, "pickup_location": pickup,
        "vehicle": f'{clean(b, "vehicle")} ({clean(b, "drivetrain")})',
        "problem": clean(b, "service"), "destination": clean(b, "dropoff"),
        "keys_with_vehicle": clean(b, "keys"), "safety": clean(b, "safety"),
    }
    save({"kind": "Online tow request", "received_at": now(), "details": details})
    notify(details, "Online tow request from jjhogantowing.com", urgent)
    return jsonify({"ok": True})


@app.post("/api/apply")
def apply():
    b = request.get_json(silent=True) or {}
    if not clean(b, "name") or not clean(b, "phone"):
        return jsonify({"error": "Name and phone are required."}), 400
    details = {
        "name": clean(b, "name"), "callback_number": clean(b, "phone"),
        "pickup_location": f'Job application - {clean(b, "role")}',
        "email": clean(b, "email"), "license": clean(b, "license"),
        "availability": clean(b, "availability"), "experience": clean(b, "experience", 2000),
    }
    save({"kind": "Job application", "received_at": now(), "details": details})
    notify(details, "Job application from jjhogantowing.com/careers")
    return jsonify({"ok": True})


@app.post("/vapi/webhook")
def vapi_webhook():
    """Optional: point Vapi's Server URL here to log calls for the Owner Portal.
    It forwards each report to NOTIFY_URL so the email still goes out."""
    if WEBHOOK_SECRET and not hmac.compare_digest(request.headers.get("X-Vapi-Secret", ""), WEBHOOK_SECRET):
        abort(401)
    body = request.get_json(silent=True) or {}
    msg = body.get("message", body)
    if msg.get("type") == "end-of-call-report":
        analysis, artifact = msg.get("analysis") or {}, msg.get("artifact") or {}
        data = dict(analysis.get("structuredData") or {})
        for out in (artifact.get("structuredOutputs") or msg.get("structuredOutputs") or {}).values():
            r = out.get("result", out) if isinstance(out, dict) else None
            if isinstance(r, dict):
                data.update(r)
        call = msg.get("call") or {}
        save({"kind": "Phone call", "received_at": now(), "details": data,
              "caller_id": (call.get("customer") or {}).get("number"),
              "summary": analysis.get("summary") or msg.get("summary")})
        if NOTIFY_URL:
            try:
                requests.post(NOTIFY_URL, json=body, timeout=15)
            except requests.RequestException as e:
                app.logger.warning("forward failed: %s", e)
    return jsonify({"ok": True})


@app.get("/api/calls")
def calls():
    key = request.headers.get("X-Owner-Key", "")
    if not OWNER_PASSWORD or not hmac.compare_digest(key, OWNER_PASSWORD):
        return jsonify({"error": "unauthorized"}), 401
    rows = []
    if os.path.exists(DATA_FILE):
        with open(DATA_FILE, encoding="utf-8") as f:
            rows = [json.loads(line) for line in f if line.strip()]
    if VAPI_PRIVATE_KEY:
        try:
            r = requests.get("https://api.vapi.ai/call", params={"assistantId": ASSISTANT_ID, "limit": 25},
                             headers={"Authorization": f"Bearer {VAPI_PRIVATE_KEY}"}, timeout=20)
            for c in r.json() if r.ok else []:
                a = c.get("analysis") or {}
                rows.append({"kind": f'Vapi {c.get("type", "call")}', "received_at": c.get("createdAt"),
                             "details": dict(a.get("structuredData") or {}, ended=c.get("endedReason")),
                             "summary": a.get("summary")})
        except requests.RequestException:
            pass
    rows.sort(key=lambda r: r.get("received_at") or "", reverse=True)
    return jsonify(rows[:75])


if __name__ == "__main__":
    app.run(debug=True, port=5000)
