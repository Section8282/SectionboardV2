from flask import Flask, jsonify, send_from_directory, render_template, request, redirect, url_for, session
from datetime import datetime, timedelta, date
import os
import requests
from icalendar import Calendar
from functools import wraps
import json

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "static"))

app = Flask(__name__)

PUBLIC_ICAL_URL = os.environ.get("PUBLIC_ICAL_URL", "")

# Public US Federal Holidays iCal feed (Google)
US_HOLIDAYS_ICAL_URL = "https://calendar.google.com/calendar/ical/en.usa%23holiday%40group.v.calendar.google.com/public/basic.ics"

def is_all_day(dt):
    return isinstance(dt, date) and not isinstance(dt, datetime)

def to_iso(dt):
    if dt is None:
        return None
    return dt.isoformat()

def fetch_ical(url: str):
    # Convert webcal:// to https://
    url = url.replace("webcal://", "https://")
    r = requests.get(url, timeout=20)
    r.raise_for_status()
    return Calendar.from_ical(r.text)

def parse_events_from_calendar(cal, source: str):
    out = []
    for comp in cal.walk():
        if comp.name != "VEVENT":
            continue

        summary = str(comp.get("SUMMARY", "")).strip() or "Event"

        dtstart_prop = comp.get("DTSTART")
        if not dtstart_prop:
            continue
        dtstart = dtstart_prop.dt

        dtend_prop = comp.get("DTEND")
        dtend = dtend_prop.dt if dtend_prop else None

        all_day = is_all_day(dtstart)

        item = {
            "title": summary,
            "start": to_iso(dtstart),
            "end": to_iso(dtend),
            "allDay": all_day,
            "source": source
        }
        out.append(item)
    return out

def filter_and_sort(events):
    now = datetime.now()
    past_cutoff = now - timedelta(days=30)
    future_cutoff = now + timedelta(days=210)

    filtered = []
    for e in events:
        s = e.get("start")
        if not s:
            continue
        try:
            if len(s) == 10:
                d = datetime.fromisoformat(s + "T00:00:00")
            else:
                d = datetime.fromisoformat(s.replace("Z", "+00:00"))
            if past_cutoff <= d <= future_cutoff:
                filtered.append(e)
        except Exception:
            filtered.append(e)

    def sort_key(ev):
        s = ev.get("start", "")
        if len(s) == 10:
            return s + "T00:00:00"
        return s

    filtered.sort(key=sort_key)
    return filtered

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        password = request.headers.get('Authorization')
        if password != "admin123":
            return jsonify({"error": "Unauthorized"}), 401
        return f(*args, **kwargs)
    return decorated_function

# Simple in-memory storage (in production, use a database)
config = {
    "personal_calendar": os.environ.get("PUBLIC_ICAL_URL", ""),
    "holidays_calendar": "https://calendar.google.com/calendar/ical/en.usa%23holiday%40group.v.calendar.google.com/public/basic.ics",
    "todos": []
}

@app.get("/")
def index():
    return send_from_directory(STATIC_DIR, "index.html")

@app.get("/wallpaper.jpg")
def wallpaper():
    return send_from_directory(STATIC_DIR, "wallpaper.jpg")

@app.get("/api/health")
def health():
    return jsonify({"ok": True})

@app.get("/api/events")
def events():
    merged = []

    try:
        personal_url = config.get("personal_calendar")
        if personal_url:
            user_cal = fetch_ical(personal_url)
            merged.extend(parse_events_from_calendar(user_cal, "icloud"))
    except Exception as e:
        return jsonify({"error": f"Failed to fetch personal calendar: {e}"}), 500

    try:
        holidays_url = config.get("holidays_calendar")
        if holidays_url:
            hol_cal = fetch_ical(holidays_url)
            merged.extend(parse_events_from_calendar(hol_cal, "holiday"))
    except Exception:
        pass

    merged = filter_and_sort(merged)
    return jsonify(merged)

@app.get("/api/calendar")
def get_calendar():
    return jsonify({
        "personal_calendar": config.get("personal_calendar", ""),
        "holidays_calendar": config.get("holidays_calendar", "")
    })

@app.post("/api/calendar")
@admin_required
def update_calendar():
    data = request.get_json()
    calendar_type = data.get("type", "")
    url = data.get("url", "")
    if calendar_type == "personal":
        config["personal_calendar"] = url
    elif calendar_type == "holidays":
        config["holidays_calendar"] = url
    return jsonify({"success": True})

def get_todoist_token():
    """Get Todoist access token from Replit connector"""
    hostname = os.environ.get("REPLIT_CONNECTORS_HOSTNAME")
    repl_identity = os.environ.get("REPL_IDENTITY")
    web_repl_renewal = os.environ.get("WEB_REPL_RENEWAL")
    
    if repl_identity:
        x_replit_token = f"repl {repl_identity}"
    elif web_repl_renewal:
        x_replit_token = f"depl {web_repl_renewal}"
    else:
        return None
    
    if not hostname:
        return None
    
    try:
        resp = requests.get(
            f"https://{hostname}/api/v2/connection?include_secrets=true&connector_names=todoist",
            headers={
                "Accept": "application/json",
                "X_REPLIT_TOKEN": x_replit_token
            },
            timeout=10
        )
        data = resp.json()
        connection = data.get("items", [{}])[0]
        settings = connection.get("settings", {})
        token = settings.get("access_token") or settings.get("oauth", {}).get("credentials", {}).get("access_token")
        return token
    except Exception:
        return None

@app.get("/api/todoist/tasks")
def get_todoist_tasks():
    """Fetch tasks from Todoist"""
    token = get_todoist_token()
    if not token:
        return jsonify({"error": "Todoist not connected"}), 401
    
    try:
        resp = requests.get(
            "https://api.todoist.com/rest/v2/tasks",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10
        )
        tasks = resp.json()
        return jsonify(tasks)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.get("/api/todoist/projects")
def get_todoist_projects():
    """Fetch projects from Todoist"""
    token = get_todoist_token()
    if not token:
        return jsonify({"error": "Todoist not connected"}), 401
    
    try:
        resp = requests.get(
            "https://api.todoist.com/rest/v2/projects",
            headers={"Authorization": f"Bearer {token}"},
            timeout=10
        )
        projects = resp.json()
        return jsonify(projects)
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.get("/api/todos")
def api_get_todos():
    return jsonify(config["todos"])

@app.post("/api/todos")
@admin_required
def api_add_todo():
    data = request.get_json()
    config["todos"].append({
        "text": data.get("text", ""),
        "completed": False,
        "created_at": datetime.now().isoformat()
    })
    return jsonify({"success": True})

@app.put("/api/todos")
@admin_required
def api_update_todo():
    data = request.get_json()
    index = data.get("index", 0)
    if 0 <= index < len(config["todos"]):
        config["todos"][index]["completed"] = not config["todos"][index]["completed"]
    return jsonify({"success": True})

@app.delete("/api/todos")
@admin_required
def api_delete_todo():
    data = request.get_json()
    index = data.get("index", 0)
    if 0 <= index < len(config["todos"]):
        config["todos"].pop(index)
    return jsonify({"success": True})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)