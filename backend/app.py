from flask import Flask, jsonify, send_from_directory, render_template, request, redirect, url_for, session
from datetime import datetime, timedelta, date
import os
import requests
from icalendar import Calendar
from functools import wraps
import json
import psycopg2
from psycopg2.extras import RealDictCursor
import ipaddress

def get_real_client_ip(req):
    """Get the real client IP, accounting for proxies"""
    forwarded_for = req.headers.get('X-Forwarded-For', '')
    if forwarded_for:
        # Get the first (original client) IP from the chain
        client_ip = forwarded_for.split(',')[0].strip()
        return client_ip
    return req.remote_addr

def is_local_network(ip_str):
    """Check if IP address is from local/private network"""
    try:
        ip = ipaddress.ip_address(ip_str)
        return ip.is_private or ip.is_loopback or ip.is_link_local
    except (ValueError, TypeError):
        return False

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "static"))
TEMPLATES_DIR = os.path.abspath(os.path.join(BASE_DIR, "..", "templates"))

app = Flask(__name__, template_folder=TEMPLATES_DIR)
app.secret_key = os.environ.get("SESSION_SECRET", os.urandom(24).hex())

DATABASE_URL = os.environ.get("DATABASE_URL")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")  # Full password for remote access
ADMIN_PIN = os.environ.get("ADMIN_PIN", "8282")  # 4-digit PIN for local access

PUBLIC_ICAL_URL = os.environ.get("PUBLIC_ICAL_URL", "")
US_HOLIDAYS_ICAL_URL = "https://calendar.google.com/calendar/ical/en.usa%23holiday%40group.v.calendar.google.com/public/basic.ics"

def get_db():
    conn = psycopg2.connect(DATABASE_URL)
    return conn

def init_db():
    conn = get_db()
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS tasks (
            id SERIAL PRIMARY KEY,
            list_name VARCHAR(20) NOT NULL CHECK (list_name IN ('inbounds', 'inbox')),
            title TEXT NOT NULL,
            notes TEXT,
            due_date DATE,
            is_completed BOOLEAN DEFAULT FALSE,
            priority INTEGER DEFAULT 4,
            sort_index INTEGER DEFAULT 0,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_tasks_list ON tasks(list_name, is_completed, sort_index)')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS inbounds (
            id SERIAL PRIMARY KEY,
            arrival_date DATE NOT NULL,
            name TEXT NOT NULL,
            afsc VARCHAR(20),
            sponsor TEXT,
            notes TEXT,
            is_arrived BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_inbounds_arrival ON inbounds(is_arrived, arrival_date)')
    conn.commit()
    cur.close()
    conn.close()

with app.app_context():
    if DATABASE_URL:
        init_db()

config = {
    "personal_calendar": os.environ.get("PUBLIC_ICAL_URL", ""),
    "holidays_calendar": US_HOLIDAYS_ICAL_URL
}

def is_all_day(dt):
    return isinstance(dt, date) and not isinstance(dt, datetime)

def to_iso(dt):
    if dt is None:
        return None
    return dt.isoformat()

def fetch_ical(url: str):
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

def admin_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if not session.get('admin_logged_in'):
            return redirect(url_for('admin_login'))
        return f(*args, **kwargs)
    return decorated_function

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
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('SELECT key, value FROM settings WHERE key LIKE %s', ('calendar_%',))
    rows = cur.fetchall()
    cur.close()
    conn.close()
    cal_settings = {row['key']: row['value'] for row in rows}
    
    personal_url = cal_settings.get("calendar_personal_url", "")
    if personal_url:
        try:
            user_cal = fetch_ical(personal_url)
            merged.extend(parse_events_from_calendar(user_cal, "personal"))
        except Exception:
            pass
    
    holidays_url = cal_settings.get("calendar_holidays_url", "")
    if holidays_url:
        try:
            hol_cal = fetch_ical(holidays_url)
            merged.extend(parse_events_from_calendar(hol_cal, "holiday"))
        except Exception:
            pass
    
    merged = filter_and_sort(merged)
    return jsonify(merged)

@app.get("/api/settings")
def get_settings():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('SELECT key, value FROM settings')
    rows = cur.fetchall()
    cur.close()
    conn.close()
    return jsonify({row['key']: row['value'] for row in rows})

@app.post("/api/tasks/<int:task_id>/complete")
def api_complete_task(task_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('UPDATE tasks SET is_completed = TRUE, updated_at = CURRENT_TIMESTAMP WHERE id = %s', (task_id,))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"ok": True})

@app.post("/api/inbounds/<int:inbound_id>/arrived")
def api_mark_arrived(inbound_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('UPDATE inbounds SET is_arrived = TRUE WHERE id = %s', (inbound_id,))
    conn.commit()
    cur.close()
    conn.close()
    return jsonify({"ok": True})

@app.get("/api/tasks")
def get_tasks():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    
    cur.execute('''
        SELECT id, arrival_date, name, afsc, sponsor, notes
        FROM inbounds 
        WHERE is_arrived = FALSE
        ORDER BY arrival_date
    ''')
    inbound_rows = cur.fetchall()
    
    cur.execute('''
        SELECT id, title, notes, due_date, priority, recurrence
        FROM tasks 
        WHERE list_name = 'inbox' AND is_completed = FALSE
        ORDER BY priority ASC, due_date ASC NULLS LAST, created_at
    ''')
    tasker_rows = cur.fetchall()
    cur.close()
    conn.close()
    
    inbounds = []
    for row in inbound_rows:
        inbounds.append({
            "id": row["id"],
            "arrival_date": str(row["arrival_date"]) if row["arrival_date"] else None,
            "name": row["name"],
            "afsc": row["afsc"],
            "sponsor": row["sponsor"],
            "notes": row["notes"]
        })
    
    taskers = []
    for row in tasker_rows:
        taskers.append({
            "id": row["id"],
            "content": row["title"],
            "notes": row["notes"],
            "due": {"date": str(row["due_date"])} if row["due_date"] else None,
            "priority": row["priority"],
            "recurrence": row["recurrence"]
        })
    
    return jsonify({"inbounds": inbounds, "taskers": taskers})

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    error = None
    client_ip = get_real_client_ip(request)
    is_local = is_local_network(client_ip)
    
    # Check if credentials are configured
    if is_local and not ADMIN_PIN:
        error = "Admin PIN not configured."
        return render_template("login.html", error=error, disabled=True, is_local=is_local)
    if not is_local and not ADMIN_PASSWORD:
        error = "Admin password not configured. Set ADMIN_PASSWORD environment variable."
        return render_template("login.html", error=error, disabled=True, is_local=is_local)
    
    if request.method == "POST":
        submitted = request.form.get("password", "")
        # Check against PIN for local, password for remote
        expected = ADMIN_PIN if is_local else ADMIN_PASSWORD
        if submitted == expected:
            session['admin_logged_in'] = True
            return redirect(url_for('admin_page'))
        error = "Incorrect PIN" if is_local else "Incorrect password"
    return render_template("login.html", error=error, is_local=is_local)

@app.get("/admin/logout")
def admin_logout():
    session.pop('admin_logged_in', None)
    return redirect(url_for('admin_login'))

@app.get("/admin")
@admin_login_required
def admin_page():
    conn = get_db()
    cur = conn.cursor(cursor_factory=RealDictCursor)
    cur.execute('SELECT * FROM inbounds WHERE is_arrived = FALSE ORDER BY arrival_date')
    inbounds = cur.fetchall()
    cur.execute('SELECT * FROM tasks WHERE list_name = %s AND is_completed = FALSE ORDER BY priority ASC, due_date ASC NULLS LAST, created_at', ('inbox',))
    taskers = cur.fetchall()
    cur.execute('SELECT key, value FROM settings')
    settings_rows = cur.fetchall()
    settings = {row['key']: row['value'] for row in settings_rows}
    cur.close()
    conn.close()
    return render_template("admin.html", inbounds=inbounds, taskers=taskers, settings=settings)

@app.post("/admin/settings")
@admin_login_required
def update_settings():
    settings_to_update = [
        ('timezone', request.form.get("timezone", "").strip()),
        ('weather_lat', request.form.get("weather_lat", "").strip()),
        ('weather_lon', request.form.get("weather_lon", "").strip()),
        ('weather_location_name', request.form.get("weather_location_name", "").strip()),
        ('calendar_personal_url', request.form.get("calendar_personal_url", "").strip()),
        ('calendar_personal_name', request.form.get("calendar_personal_name", "").strip()),
        ('calendar_holidays_url', request.form.get("calendar_holidays_url", "").strip()),
        ('calendar_holidays_name', request.form.get("calendar_holidays_name", "").strip()),
    ]
    
    conn = get_db()
    cur = conn.cursor()
    for key, value in settings_to_update:
        cur.execute('INSERT INTO settings (key, value) VALUES (%s, %s) ON CONFLICT (key) DO UPDATE SET value = %s', (key, value, value))
    conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/tasks")
@admin_login_required
def add_task():
    list_name = request.form.get("list_name", "inbox")
    title = request.form.get("title", "").strip()
    due_date = request.form.get("due_date") or None
    priority = int(request.form.get("priority", 4))
    recurrence = request.form.get("recurrence") or None
    
    if title:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO tasks (list_name, title, due_date, priority, recurrence)
            VALUES (%s, %s, %s, %s, %s)
        ''', (list_name, title, due_date, priority, recurrence))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/tasks/<int:task_id>/complete")
@admin_login_required
def complete_task(task_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('UPDATE tasks SET is_completed = TRUE, updated_at = CURRENT_TIMESTAMP WHERE id = %s', (task_id,))
    conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/tasks/<int:task_id>/delete")
@admin_login_required
def delete_task(task_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('DELETE FROM tasks WHERE id = %s', (task_id,))
    conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/inbounds")
@admin_login_required
def add_inbound():
    arrival_date = request.form.get("arrival_date")
    name = request.form.get("name", "").strip()
    afsc = request.form.get("afsc", "").strip()
    sponsor = request.form.get("sponsor", "").strip()
    
    if name and arrival_date:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''
            INSERT INTO inbounds (arrival_date, name, afsc, sponsor)
            VALUES (%s, %s, %s, %s)
        ''', (arrival_date, name, afsc or None, sponsor or None))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/inbounds/<int:inbound_id>/arrived")
@admin_login_required
def mark_arrived(inbound_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('UPDATE inbounds SET is_arrived = TRUE WHERE id = %s', (inbound_id,))
    conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/inbounds/<int:inbound_id>/delete")
@admin_login_required
def delete_inbound(inbound_id):
    conn = get_db()
    cur = conn.cursor()
    cur.execute('DELETE FROM inbounds WHERE id = %s', (inbound_id,))
    conn.commit()
    cur.close()
    conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/inbounds/<int:inbound_id>/edit")
@admin_login_required
def edit_inbound(inbound_id):
    arrival_date = request.form.get("arrival_date")
    name = request.form.get("name", "").strip()
    afsc = request.form.get("afsc", "").strip()
    sponsor = request.form.get("sponsor", "").strip()
    
    if name and arrival_date:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''
            UPDATE inbounds SET arrival_date = %s, name = %s, afsc = %s, sponsor = %s
            WHERE id = %s
        ''', (arrival_date, name, afsc or None, sponsor or None, inbound_id))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin_page'))

@app.post("/admin/tasks/<int:task_id>/edit")
@admin_login_required
def edit_task(task_id):
    title = request.form.get("title", "").strip()
    due_date = request.form.get("due_date") or None
    priority = int(request.form.get("priority", 4))
    recurrence = request.form.get("recurrence") or None
    
    if title:
        conn = get_db()
        cur = conn.cursor()
        cur.execute('''
            UPDATE tasks SET title = %s, due_date = %s, priority = %s, recurrence = %s, updated_at = CURRENT_TIMESTAMP
            WHERE id = %s
        ''', (title, due_date, priority, recurrence, task_id))
        conn.commit()
        cur.close()
        conn.close()
    return redirect(url_for('admin_page'))

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
