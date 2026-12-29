import hmac
import json
import os
import urllib.request
from pathlib import Path

from flask import Flask, jsonify, request, send_from_directory


BASE_DIR = Path(__file__).resolve().parent
app = Flask(__name__, static_folder=None)

# Set these in Render -> Environment (never commit them).
NOTIFY_URL = os.getenv("NOTIFY_URL", "")  # Apps Script that emails jjhogantowing@yahoo.com
VAPI_WEBHOOK_SECRET = os.getenv("VAPI_WEBHOOK_SECRET", "")
ALLOWED_ORIGINS = [o.strip() for o in os.getenv(
    "ALLOWED_ORIGINS",
    "https://jjhogantowing.com,https://www.jjhogantowing.com,https://jjhogantowing.onrender.com",
).split(",") if o.strip()]


@app.after_request
def add_cors(response):
    origin = request.headers.get("Origin", "")
    if origin in ALLOWED_ORIGINS:
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Vary"] = "Origin"
        response.headers["Access-Control-Allow-Headers"] = "Content-Type"
        response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    return response


@app.route("/api/<path:_path>", methods=["OPTIONS"])
def preflight(_path):
    return ("", 204)


def notify_owner(details, summary):
    """Email the owner through the Apps Script (same format as a Vapi call report)."""
    if not NOTIFY_URL:
        return
    body = json.dumps({"message": {"type": "end-of-call-report",
                                   "analysis": {"structuredData": details, "summary": summary}}}).encode()
    req = urllib.request.Request(NOTIFY_URL, data=body, headers={"Content-Type": "application/json"})
    try:
        urllib.request.urlopen(req, timeout=15).read()
    except Exception as exc:  # never fail the customer's request because email failed
        print("[NOTIFY FAILED]", exc, flush=True)


@app.get("/")
def index():
    return send_from_directory(BASE_DIR, "web.html")


@app.get("/app.css")
def styles():
    return send_from_directory(BASE_DIR, "app.css")


@app.get("/js/<path:filename>")
def scripts(filename):
    return send_from_directory(BASE_DIR / "js", filename)


@app.post("/api/dispatch")
def dispatch():
    data = request.get_json(silent=True) or {}

    required = ("ticketId", "service", "location", "vehicle", "name", "phone")
    missing = [field for field in required if not str(data.get(field, "")).strip()]
    if missing:
        return jsonify({
            "accepted": False,
            "message": "Dispatch ticket is incomplete.",
            "missing": missing,
        }), 400

    print(
        "[JJ HOGAN DISPATCH]",
        data.get("ticketId"),
        data.get("service"),
        data.get("location"),
        data.get("vehicle"),
        data.get("name"),
        data.get("phone"),
        flush=True,
    )
    notify_owner({
        "name": data.get("name"),
        "callback_number": data.get("phone"),
        "pickup_location": data.get("location"),
        "vehicle": data.get("vehicle"),
        "problem": data.get("service"),
        "ticket": data.get("ticketId"),
        "urgent": data.get("service") == "Accident Recovery",
    }, "Online dispatch request from the website")

    return jsonify({
        "accepted": True,
        "ticketId": data["ticketId"],
        "message": "Dispatch ticket received. Live staff should follow up by phone.",
    })


@app.post("/api/job-application")
def job_application():
    data = request.get_json(silent=True) or {}
    required = ("fullName", "phone", "email", "position")
    missing = [field for field in required if not str(data.get(field, "")).strip()]
    if missing:
        return jsonify({"accepted": False, "missing": missing}), 400

    print("[JJ HOGAN JOB APPLICATION]", data.get("fullName"), data.get("position"), flush=True)
    notify_owner({
        "name": data.get("fullName"),
        "callback_number": data.get("phone"),
        "pickup_location": "Job application - " + str(data.get("position")),
        "email": data.get("email"),
    }, "Job application from the website")
    return jsonify({
        "accepted": True,
        "message": "Job application received.",
    })


@app.post("/vapi/webhook")
def vapi_webhook():
    """Optional Vapi Server URL: logs each call and forwards it to the owner email."""
    if VAPI_WEBHOOK_SECRET and not hmac.compare_digest(
            request.headers.get("X-Vapi-Secret", ""), VAPI_WEBHOOK_SECRET):
        return jsonify({"ok": False}), 401
    body = request.get_json(silent=True) or {}
    msg = body.get("message", body)
    if msg.get("type") == "end-of-call-report":
        print("[JJ HOGAN VAPI CALL]", (msg.get("analysis") or {}).get("summary"), flush=True)
        if NOTIFY_URL:
            req = urllib.request.Request(NOTIFY_URL, data=json.dumps(body).encode(),
                                         headers={"Content-Type": "application/json"})
            try:
                urllib.request.urlopen(req, timeout=15).read()
            except Exception as exc:
                print("[NOTIFY FAILED]", exc, flush=True)
    return jsonify({"ok": True})


if __name__ == "__main__":
    app.run(
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "5000")),
        debug=os.getenv("FLASK_DEBUG", "0") == "1",
    )