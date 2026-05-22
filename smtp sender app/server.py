#!/usr/bin/env python3
"""
ESA Lab SMTP Tester — Backend Server
Run this inside your lab network to send real SMTP to ESA
"""

import smtplib
import json
import time
import threading
import queue
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from email.header import Header
from flask import Flask, request, jsonify, Response, stream_with_context
from flask_cors import CORS

app = Flask(__name__)
CORS(app)

# ── Global send state ────────────────────────────────────────────────────────
send_state = {
    "running": False,
    "paused":  False,
    "stopped": False,
    "total":   0,
    "sent":    0,
    "bounce":  0,
    "pending": 0,
    "results": [],
}
log_queue = queue.Queue()


def push_log(level, msg):
    """Push a log line to the SSE queue."""
    log_queue.put({"level": level, "msg": msg, "time": time.strftime("%H:%M:%S")})


def send_worker(config):
    """Background thread that does real SMTP delivery."""
    host      = config["smtp_host"]
    port      = int(config["smtp_port"])
    from_addr = config["from_addr"]
    from_name = config["from_name"]
    subject   = config["subject"]
    body      = config["body"]
    recipients= config["recipients"]
    headers   = config.get("custom_headers", {})
    username  = config.get("username", "")
    password  = config.get("password", "")
    auth      = config.get("auth", "none")

    send_state["total"]   = len(recipients)
    send_state["pending"] = len(recipients)
    send_state["sent"]    = 0
    send_state["bounce"]  = 0
    send_state["results"] = [{"email": r, "status": "pending", "code": None, "msg": ""} for r in recipients]

    push_log("info", f"Connecting to {host}:{port}...")

    try:
        smtp = smtplib.SMTP(host, port, timeout=15)
        smtp.set_debuglevel(0)
        code, banner = smtp.ehlo()
        push_log("ok", f"{code} {banner.decode(errors='replace')}")

        if auth == "plain":
            push_log("info", f"AUTH PLAIN as {username}")
            smtp.login(username, password)
            push_log("ok", "235 Authentication successful")
        elif auth == "login":
            push_log("info", f"AUTH LOGIN as {username}")
            smtp.login(username, password)
            push_log("ok", "235 Authentication successful")

    except Exception as e:
        push_log("err", f"Connection failed: {e}")
        send_state["running"] = False
        return

    for i, entry in enumerate(send_state["results"]):
        if send_state["stopped"]:
            break

        while send_state["paused"] and not send_state["stopped"]:
            time.sleep(0.3)
        if send_state["stopped"]:
            break

        rcpt = entry["email"]
        push_log("info", f"[{i+1}/{send_state['total']}] → {rcpt}")

        # Build message
        msg = MIMEMultipart("alternative")
        msg["From"]    = f"{from_name} <{from_addr}>"
        msg["To"]      = rcpt
        msg["Subject"] = str(Header(subject, "utf-8"))

        for h_name, h_val in headers.items():
            msg[h_name] = h_val

        msg.attach(MIMEText(body, "html", "utf-8"))

        try:
            smtp.sendmail(from_addr, [rcpt], msg.as_string())
            push_log("ok", f"250 Message accepted for {rcpt}")
            entry["status"] = "sent"
            entry["code"]   = 250
            entry["msg"]    = "Delivered"
            send_state["sent"] += 1

        except smtplib.SMTPRecipientsRefused as e:
            code = list(e.recipients.values())[0][0]
            err  = list(e.recipients.values())[0][1].decode(errors="replace")
            push_log("err", f"{code} {err} — {rcpt}")
            entry["status"] = "bounce"
            entry["code"]   = code
            entry["msg"]    = err

        except smtplib.SMTPSenderRefused as e:
            push_log("err", f"{e.smtp_code} {e.smtp_error.decode(errors='replace')}")
            entry["status"] = "error"
            entry["code"]   = e.smtp_code
            entry["msg"]    = str(e.smtp_error)

        except smtplib.SMTPDataError as e:
            push_log("err", f"{e.smtp_code} {e.smtp_error.decode(errors='replace')} — {rcpt}")
            entry["status"] = "bounce"
            entry["code"]   = e.smtp_code
            entry["msg"]    = str(e.smtp_error)

        except Exception as e:
            push_log("err", f"Error sending to {rcpt}: {e}")
            entry["status"] = "error"
            entry["code"]   = 0
            entry["msg"]    = str(e)

        finally:
            if entry["status"] in ("bounce", "error"):
                send_state["bounce"] += 1
            send_state["pending"] = send_state["total"] - send_state["sent"] - send_state["bounce"]

        # Small delay between sends to be polite to ESA
        time.sleep(0.3)

    try:
        smtp.quit()
        push_log("ok", "221 Session closed")
    except Exception:
        pass

    if send_state["stopped"]:
        push_log("warn", f"Session stopped — {send_state['sent']} sent, {send_state['bounce']} bounced")
    else:
        push_log("ok", f"Done — {send_state['sent']} delivered, {send_state['bounce']} bounced out of {send_state['total']}")

    send_state["running"] = False


# ── API Routes ────────────────────────────────────────────────────────────────

@app.route("/api/send", methods=["POST"])
def api_send():
    if send_state["running"]:
        return jsonify({"error": "Already sending"}), 409

    config = request.json
    if not config.get("recipients"):
        return jsonify({"error": "No recipients"}), 400

    # Reset state
    send_state["running"] = True
    send_state["paused"]  = False
    send_state["stopped"] = False
    while not log_queue.empty():
        log_queue.get_nowait()

    thread = threading.Thread(target=send_worker, args=(config,), daemon=True)
    thread.start()
    return jsonify({"status": "started"})


@app.route("/api/pause", methods=["POST"])
def api_pause():
    send_state["paused"] = True
    push_log("warn", "Paused by user")
    return jsonify({"status": "paused"})


@app.route("/api/resume", methods=["POST"])
def api_resume():
    send_state["paused"] = False
    push_log("info", "Resumed by user")
    return jsonify({"status": "resumed"})


@app.route("/api/stop", methods=["POST"])
def api_stop():
    send_state["stopped"] = True
    send_state["paused"]  = False
    return jsonify({"status": "stopped"})


@app.route("/api/status")
def api_status():
    return jsonify({
        "running": send_state["running"],
        "paused":  send_state["paused"],
        "total":   send_state["total"],
        "sent":    send_state["sent"],
        "bounce":  send_state["bounce"],
        "pending": send_state["pending"],
        "results": send_state["results"],
    })


@app.route("/api/logs")
def api_logs():
    """Server-Sent Events stream for live SMTP log."""
    def generate():
        yield "data: {\"level\":\"info\",\"msg\":\"Log stream connected\",\"time\":\"--:--:--\"}\n\n"
        while True:
            try:
                item = log_queue.get(timeout=1)
                yield f"data: {json.dumps(item)}\n\n"
            except queue.Empty:
                yield ": ping\n\n"

    return Response(
        stream_with_context(generate()),
        mimetype="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        }
    )


@app.route("/api/test-connection", methods=["POST"])
def api_test():
    """Quick test: just connect and EHLO."""
    data = request.json
    host = data.get("smtp_host", "192.168.81.50")
    port = int(data.get("smtp_port", 25))
    try:
        smtp = smtplib.SMTP(host, port, timeout=10)
        code, banner = smtp.ehlo()
        smtp.quit()
        return jsonify({"ok": True, "banner": f"{code} {banner.decode(errors='replace')}"})
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)})


if __name__ == "__main__":
    print("=" * 50)
    print("  ESA Lab SMTP Tester — Backend")
    print("  http://localhost:5000")
    print("=" * 50)
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
